"""Per-source sensor health monitor.

Each source (GPS, VIO, LiDAR) gets a health score in [0, 1], a discrete
state (HEALTHY, DEGRADED, QUARANTINED), and a variance multiplier used by
the fusion filter to inflate that source's covariance.

Rules:
- Degraded sources are fused with inflated covariance, never trusted
  at face value.
- Dead sources are quarantined (excluded from fusion) immediately.
- Reintegration requires sustained good evidence: healthy samples
  spanning reintegration_time_s (default 2.0 s). A single good sample
  never reintegrates a quarantined source.
- An external hold (set_hold, used by the GPS / odometry
  consistency check) keeps a source quarantined no matter what it
  self-reports. After clear_hold the normal sustained-reintegration
  rule still applies, counted from the first healthy sample after
  the clear.
- Every quarantine and reintegration is appended to events with its
  time and cause ("self_report", "stale", or the hold cause), so
  detections and false quarantines are attributable.

All thresholds live in HealthConfig and are tunable from one place.
Threshold rationale (documented, not tuned to the test set):
- GPS accuracy radius: phone GPS is 0.5-1.8 m in open sky, so a radius
  under 2 m is healthy. 10 m means degraded (tree cover / multipath).
  25 m means the fix is unusable as an anchor, so it is quarantined.
  Phone GPS is far worse than RTK; these thresholds are phone-scale.
- VIO feature count: below 10 tracked features, frame-to-frame motion
  is unreliable. Below 20 is degraded. 50 or more is healthy. These
  are proxies for ARKit tracking quality on the phone and for the
  organizer SLAM feature count on the robot.
- LiDAR depth confidence fraction: fraction of depth returns marked
  confident. Below 0.15 the depth map is mostly holes. Above 0.70 it
  is usable as a VIO corroborator. iPhone LiDAR range is about 5 m,
  so this score says nothing about anything beyond 5 m.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

SOURCES = ("gps", "vio", "lidar")


class HealthState(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    QUARANTINED = "quarantined"


@dataclass
class HealthConfig:
    """Tunable health thresholds. All times in seconds, all lengths in m."""

    # GPS: horizontal accuracy radius reported with each fix.
    gps_healthy_acc_m: float = 2.0
    gps_degraded_acc_m: float = 10.0
    gps_dead_acc_m: float = 25.0
    gps_stale_s: float = 2.0

    # VIO: ARKit tracking state plus tracked-feature-count proxy.
    vio_healthy_features: int = 50
    vio_degraded_features: int = 20
    vio_dead_features: int = 10
    vio_stale_s: float = 0.5

    # LiDAR: fraction of depth returns with high confidence, in [0, 1].
    lidar_healthy_conf: float = 0.70
    lidar_degraded_conf: float = 0.30
    lidar_dead_conf: float = 0.15
    lidar_stale_s: float = 1.0

    # Score at or below this value means dead: quarantine immediately.
    dead_score: float = 0.05
    # Score at or above this value counts as a healthy sample for
    # reintegration purposes.
    healthy_score: float = 0.60
    # Sustained good evidence required before a quarantined source is
    # allowed back into fusion.
    reintegration_time_s: float = 2.0
    # Cap on the variance multiplier, so one bad score cannot push the
    # filter covariance to infinity while the source is merely degraded.
    max_variance_multiplier: float = 100.0


@dataclass
class SourceHealth:
    source: str
    state: HealthState = HealthState.HEALTHY
    score: float = 1.0
    variance_multiplier: float = 1.0
    last_seen_s: float | None = None
    # Start time of the current run of healthy samples, or None.
    healthy_run_start_s: float | None = None
    # Time the source was quarantined, or None.
    quarantined_at_s: float | None = None
    # Counters for reporting.
    n_quarantines: int = 0
    quarantined_duration_s: float = 0.0
    # External hold cause (set_hold), or None.
    hold_cause: str | None = None


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def gps_score(accuracy_m: float, cfg: HealthConfig) -> float:
    """Score from GPS accuracy radius. 1.0 when healthy, 0.0 when dead.

    Piecewise linear: 1.0 at or below gps_healthy_acc_m, 0.5 at
    gps_degraded_acc_m, 0.0 at or above gps_dead_acc_m.
    """
    if not math.isfinite(accuracy_m) or accuracy_m <= 0:
        return 0.0
    if accuracy_m <= cfg.gps_healthy_acc_m:
        return 1.0
    if accuracy_m <= cfg.gps_degraded_acc_m:
        frac = (accuracy_m - cfg.gps_healthy_acc_m) / (
            cfg.gps_degraded_acc_m - cfg.gps_healthy_acc_m
        )
        return 1.0 - 0.5 * frac
    if accuracy_m >= cfg.gps_dead_acc_m:
        return 0.0
    frac = (accuracy_m - cfg.gps_degraded_acc_m) / (
        cfg.gps_dead_acc_m - cfg.gps_degraded_acc_m
    )
    return 0.5 * (1.0 - frac)


_VIO_TRACKING_SCORE = {
    "normal": 1.0,
    "limited": 0.5,
    "not_available": 0.0,
}


def vio_score(tracking_state: str, feature_count: int, cfg: HealthConfig) -> float:
    """Score from VIO tracking state and feature-count proxy.

    The score is the min of the tracking-state score and the
    feature-count score, so either one failing pulls the source down.
    """
    state_score = _VIO_TRACKING_SCORE.get(tracking_state.lower(), 0.0)
    if feature_count >= cfg.vio_healthy_features:
        feat_score = 1.0
    elif feature_count <= cfg.vio_dead_features:
        feat_score = 0.0
    elif feature_count <= cfg.vio_degraded_features:
        frac = (feature_count - cfg.vio_dead_features) / (
            cfg.vio_degraded_features - cfg.vio_dead_features
        )
        feat_score = 0.5 * frac
    else:
        frac = (feature_count - cfg.vio_degraded_features) / (
            cfg.vio_healthy_features - cfg.vio_degraded_features
        )
        feat_score = 0.5 + 0.5 * frac
    return min(state_score, feat_score)


def lidar_score(confidence_fraction: float, cfg: HealthConfig) -> float:
    """Score from LiDAR depth-confidence fraction in [0, 1]."""
    if not math.isfinite(confidence_fraction):
        return 0.0
    conf = _clamp(confidence_fraction, 0.0, 1.0)
    if conf >= cfg.lidar_healthy_conf:
        return 1.0
    if conf <= cfg.lidar_dead_conf:
        return 0.0
    return (conf - cfg.lidar_dead_conf) / (
        cfg.lidar_healthy_conf - cfg.lidar_dead_conf
    )


class HealthMonitor:
    """Tracks health for gps, vio, and lidar.

    Call observe() with each new sample. Call check_stale() on every
    filter step so a source that stops reporting is quarantined even
    without a bad sample arriving.
    """

    def __init__(self, cfg: HealthConfig | None = None):
        self.cfg = cfg or HealthConfig()
        self.sources: dict[str, SourceHealth] = {
            s: SourceHealth(source=s) for s in SOURCES
        }
        self._stale_s = {
            "gps": self.cfg.gps_stale_s,
            "vio": self.cfg.vio_stale_s,
            "lidar": self.cfg.lidar_stale_s,
        }
        self.events: list[dict] = []

    def _quarantine(self, h: SourceHealth, t_s: float, cause: str) -> None:
        if h.state != HealthState.QUARANTINED:
            h.state = HealthState.QUARANTINED
            h.quarantined_at_s = t_s
            h.n_quarantines += 1
            self.events.append({"t_s": float(t_s), "source": h.source,
                                "event": "quarantine", "cause": cause})
        h.healthy_run_start_s = None
        h.variance_multiplier = math.inf

    def set_hold(self, source: str, t_s: float, cause: str) -> None:
        """Quarantine source and keep it quarantined until clear_hold,
        whatever it self-reports."""
        h = self.sources[source]
        h.hold_cause = cause
        self._quarantine(h, t_s, cause)

    def clear_hold(self, source: str, t_s: float) -> None:
        """Lift a hold. The source stays quarantined until normal
        sustained reintegration."""
        h = self.sources[source]
        h.hold_cause = None
        h.healthy_run_start_s = None

    def variance_multiplier_for(self, score: float) -> float:
        """Covariance inflation from a health score.

        Healthy (score 1.0) gives 1.0. Degraded scores inflate as
        1/score^2, capped at max_variance_multiplier. A dead score
        returns infinity, which the filter treats as exclusion.
        """
        if score <= self.cfg.dead_score:
            return math.inf
        return min(1.0 / (score * score), self.cfg.max_variance_multiplier)

    def observe(self, source: str, t_s: float, score: float) -> SourceHealth:
        """Record one scored sample for a source at time t_s."""
        h = self.sources[source]
        h.score = _clamp(score, 0.0, 1.0)
        h.last_seen_s = t_s

        if h.hold_cause is not None:
            # External hold: self-reports cannot lift it.
            self._quarantine(h, t_s, h.hold_cause)
            return h

        if h.score <= self.cfg.dead_score:
            # Dead sample: quarantine immediately, reset healthy run.
            self._quarantine(h, t_s, "self_report")
            return h

        if h.state == HealthState.QUARANTINED:
            # Reintegration needs sustained good evidence, not one sample.
            if h.score >= self.cfg.healthy_score:
                if h.healthy_run_start_s is None:
                    h.healthy_run_start_s = t_s
                sustained = t_s - h.healthy_run_start_s
                if sustained >= self.cfg.reintegration_time_s:
                    if h.quarantined_at_s is not None:
                        h.quarantined_duration_s += t_s - h.quarantined_at_s
                    h.quarantined_at_s = None
                    h.healthy_run_start_s = None
                    h.state = (
                        HealthState.HEALTHY
                        if h.score >= self.cfg.healthy_score
                        else HealthState.DEGRADED
                    )
                    h.variance_multiplier = self.variance_multiplier_for(h.score)
                    self.events.append({"t_s": float(t_s), "source": source,
                                        "event": "reintegrate",
                                        "cause": "sustained_healthy"})
                else:
                    h.variance_multiplier = math.inf
            else:
                h.healthy_run_start_s = None
                h.variance_multiplier = math.inf
            return h

        # Not quarantined: state follows the current score.
        h.state = (
            HealthState.HEALTHY
            if h.score >= self.cfg.healthy_score
            else HealthState.DEGRADED
        )
        h.variance_multiplier = self.variance_multiplier_for(h.score)
        return h

    def observe_gps(self, t_s: float, accuracy_m: float) -> SourceHealth:
        return self.observe("gps", t_s, gps_score(accuracy_m, self.cfg))

    def observe_vio(
        self, t_s: float, tracking_state: str, feature_count: int
    ) -> SourceHealth:
        return self.observe(
            "vio", t_s, vio_score(tracking_state, feature_count, self.cfg)
        )

    def observe_lidar(self, t_s: float, confidence_fraction: float) -> SourceHealth:
        return self.observe(
            "lidar", t_s, lidar_score(confidence_fraction, self.cfg)
        )

    def check_stale(self, t_s: float) -> None:
        """Quarantine any source that has not reported within its window."""
        for source, h in self.sources.items():
            if h.last_seen_s is None:
                continue
            if h.state == HealthState.QUARANTINED:
                continue
            if t_s - h.last_seen_s > self._stale_s[source]:
                h.score = 0.0
                self._quarantine(h, t_s, "stale")

    def summary(self) -> dict:
        return {
            s: {
                "state": h.state.value,
                "score": round(h.score, 3),
                "n_quarantines": h.n_quarantines,
                "quarantined_duration_s": round(h.quarantined_duration_s, 2),
            }
            for s, h in self.sources.items()
        }

"""PocketNav: degradation-aware localization integrity layer.

This package is the fusion layer, health monitor, and evaluation harness.
It is NOT a VIO or SLAM system. On the phone, VIO comes from ARKit
(Apple's VIO). On the organizer robot, SLAM comes from the organizer's
stack. PocketNav only decides which sources to trust, how much to trust
them, and how to combine them.

Labels used throughout (PROVED vs COMPUTED vs SYNTHETIC):
- MEASURED: KITTI ground truth poses (real robot trajectory, GPS/IMU).
- SYNTHETIC: GPS, VIO, LiDAR, and loop-closure streams synthesized from
  ground truth with the noise models stated in datasets.py and README.md.
- COMPUTED: all metrics (ATE, RPE) computed from the above.
- PROVED: nothing in this package is a proved claim. No theorem here.

Phone accuracy caveats (stated wherever they matter):
- iPhone LiDAR range is about 5 m. It cannot see field-scale structure.
- Phone GPS is 0.5-1.8 m in open sky and far worse than RTK.
- Phone accuracy does not transfer to a robot. Numbers measured on a
  phone demo are phone numbers, not robot numbers.
"""

from pocketnav.health import HealthConfig, HealthMonitor, HealthState, SourceHealth
from pocketnav.fusion import ComplementaryFilter, FilterConfig
from pocketnav.degradation import DegradationWindow, inject_degradation
from pocketnav.metrics import ate_metrics, rpe_metrics
from pocketnav.navigation import (
    Hotspot,
    HotspotList,
    Navigator,
    load_hotspot_list,
    load_hotspots_with_fallback,
    load_map3d_hotspots,
    order_route,
    write_spray_events,
)
from pocketnav.datasets import (
    SensorStreams,
    SynthesisConfig,
    load_kitti_poses,
    synthesize_sensors,
    synthetic_trajectory,
)

__all__ = [
    "HealthConfig",
    "HealthMonitor",
    "HealthState",
    "SourceHealth",
    "ComplementaryFilter",
    "FilterConfig",
    "DegradationWindow",
    "inject_degradation",
    "ate_metrics",
    "rpe_metrics",
    "Hotspot",
    "HotspotList",
    "Navigator",
    "load_hotspot_list",
    "load_hotspots_with_fallback",
    "load_map3d_hotspots",
    "order_route",
    "write_spray_events",
    "SensorStreams",
    "SynthesisConfig",
    "load_kitti_poses",
    "synthesize_sensors",
    "synthetic_trajectory",
]

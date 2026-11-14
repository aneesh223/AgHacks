"""Shared SYNTHETIC record builders for the controller tests."""

from controller.state_machine import Inputs, SonarReading, Stamped

RUN_ID = "brain-test-run"


def pose(seq, t_mono, tracking="normal", pos=(0.0, 0.0, 0.0), run_id=RUN_ID):
    return {
        "t": 1700000000.0 + t_mono, "t_mono": t_mono, "seq": seq,
        "type": "pose", "run_id": run_id,
        "pos": list(pos), "quat": [0.0, 0.0, 0.0, 1.0],
        "euler": [0.0, 0.0, 0.0], "tracking_state": tracking,
        "tracking_reason": None,
        "depth_health": {"fraction_med_high": 0.9, "fraction_high": 0.8,
                         "valid": True, "width": 256, "height": 192},
        "traj_len_m": 0.0,
    }


def health(seq, t_mono, recommendation="go", quarantined=(), sigma=0.5,
           run_id=RUN_ID):
    src = {"state": "ok", "score": 1.0, "detail": "SYNTHETIC"}
    rec = {
        "t": 1700000000.0 + t_mono, "t_mono": t_mono, "seq": seq,
        "type": "health", "run_id": run_id,
        "gps": dict(src), "vio": dict(src), "lidar": dict(src),
        "quarantined": list(quarantined), "simulated_dead": [],
        "sigma_m": sigma, "recommendation": recommendation,
    }
    for q in quarantined:
        rec[q] = {"state": "quarantined", "score": 0.0, "detail": "SYNTHETIC"}
    return rec


def bearing(deg, conf, t):
    return {"type": "bearing", "bearing_deg": deg, "confidence": conf, "t": t}


def gate(decision, t, err95=3.0, target_id="T01"):
    return {"type": "gate", "t": t, "target_id": target_id,
            "decision": decision, "reason": "SYNTHETIC", "err95_m": err95}


def fresh_inputs(now, trigger=False, sonar_cm=None, bearing_rec=None,
                 gate_rec=None, reply="HOLD"):
    """Every core input received at `now`."""
    return Inputs(
        pose=Stamped(pose(1, 1.0), now),
        health=Stamped(health(1, 1.0), now),
        mega_rx=now,
        mega_reply=Stamped(reply, now) if reply is not None else None,
        audio_rx=now,
        trigger=trigger,
        sonar=(Stamped(SonarReading(sonar_cm, sonar_cm is not None), now)
               if sonar_cm is not False else None),
        bearing=Stamped(bearing_rec, now) if bearing_rec else None,
        gate=Stamped(gate_rec, now) if gate_rec else None,
    )

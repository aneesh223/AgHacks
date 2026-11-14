#!/usr/bin/env python3
"""Regenerate examples/sample_hotspots.json from KITTI 00 ground truth.

Sample hotspots sit exactly on the KITTI 00 path at t = 60, 150, 240,
330, 420 s so the navigation replay test can reach them. Priorities
increase along the path (1, 2, 2, 3, 3) so route order matches path
order; the two priority-2 and two priority-3 pairs exercise greedy
nearest-neighbor ordering within equal priority.

Radius is 15 m, much larger than a real treatment radius (the contract
example uses 1.5-2 m), because the KITTI stand-in is a car moving near
8 m/s: it crosses a 1.5 m radius in under half a second, so the 2 s
dwell could never complete. A farm robot near 1 m/s dwells naturally
in a 1.5 m radius. The real radius comes from the map module; the
sample radius is a stand-in artifact and is labeled as such.

Every evidence string says SAMPLE. Sample data is never presented as
measured hotspots.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from pocketnav.datasets import find_kitti_poses, load_kitti_poses
from pocketnav.navigation import SAMPLE_FRAME_ORIGIN

# (hotspot_id, time_s, priority)
PICKS = [
    ("hs-001", 60.0, 1),
    ("hs-002", 150.0, 2),
    ("hs-003", 240.0, 2),
    ("hs-004", 330.0, 3),
    ("hs-005", 420.0, 3),
]
RADIUS_M = 15.0


def main() -> int:
    poses_dir = find_kitti_poses(HERE / "data")
    times, pos = load_kitti_poses(poses_dir / "00.txt")
    hotspots = []
    for hid, t_s, priority in PICKS:
        idx = int(round(t_s * 10.0))
        p = pos[idx]
        hotspots.append(
            {
                "hotspot_id": hid,
                "position": {
                    "x": round(float(p[0]), 3),
                    "y": round(float(p[1]), 3),
                    "z": round(float(p[2]), 3),
                },
                "priority": priority,
                "radius_m": RADIUS_M,
                "source": "sample",
                "evidence": (
                    "SAMPLE ONLY: synthetic hotspot placed on the KITTI 00 "
                    f"ground truth path at t={t_s:.0f} s for navigation "
                    "testing; no pest evidence, not a measured hotspot"
                ),
            }
        )
    doc = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "frame": "local",
        "frame_origin": SAMPLE_FRAME_ORIGIN,
        "hotspots": hotspots,
    }
    out = HERE / "examples" / "sample_hotspots.json"
    out.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out} with {len(hotspots)} sample hotspots")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# AgHacks

AgHack, Nov 13–15, 2026, Track 3, Challenge 1: localization under sensor degradation.

**Team:** Aneesh Jonnala (Technical Lead), Aritro Bhattacharjee (Domain Lead), Aarush Laddha, Ansh Codavalli

> Our robot treats only the trees that need it, and when a sensor dies it knows whether it can still find them.

**Read [`TRUTH.md`](TRUTH.md) first.** It is the team's shared source of truth for decisions, rules, deadlines, and results.

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Data (in `data/`, gitignored, never committed)

[CitrusFarm](https://registry.opendata.aws/citrus-farm/) (CC BY-SA 4.0) is stored as ROS1 bags and read with `rosbags`, so no ROS install is needed.

```bash
ONLY_SMALL=1 bash scripts/download_citrusfarm_nav.sh   # wheel odometry and RTK ground truth, all 7 sequences (~250 MB)
bash scripts/download_citrusfarm_nav.sh 06 02          # full navigation bags for chosen sequences
```

| File | Contents |
| --- | --- |
| `base_*.bag` | IMU `/microstrain/imu/data`, raw RTK `/piksi/navsatfix_best_fix`, LiDAR `/velodyne_points` |
| `odom_*.bag` | wheel odometry `/jackal_velocity_controller/odom` |
| `gt.csv` / `gt.bag` | RTK reference trajectory `timestamp,tx,ty,tz,qx,qy,qz,qw` |

Navigation subset sizes: 06 2.3 GB, 02 3.3 GB, 05 6.0 GB, 04 6.0 GB, 07 7.9 GB, 01 9.6 GB, 03 12.6 GB.
Split by sequence: tune on 01, and report only on held-out sequences.

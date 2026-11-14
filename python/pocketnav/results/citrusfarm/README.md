# CitrusFarm eval results (sequence 01_13B_Jackal)

COMPUTED on MEASURED CitrusFarm ground truth (RTK, centimetre level
per Teng et al. 2023) and MEASURED Jackal wheel-odometry increments,
with SYNTHETIC GPS noise, loop closures, and LiDAR confidence. Full
provenance, labels, and download notes are in
`../../../DATASETS.md` and in
`../../../datasets/citrusfarm/organizer_csv/conversion_summary.json`.

## Files

- `ate_table.md`, `ate_table.csv`, `metrics.json`: the as-is eval
  from `run.py --organizer-dir` (module default filter config,
  vio_step_sigma_m 0.01 m). NOTE: these files label the sequence
  "organizer" and the sensors "MEASURED (organizer logs)" because
  run.py hardcodes those strings for the organizer swap path. The
  true provenance is mixed MEASURED/SYNTHETIC as documented in
  DATASETS.md; the sequence is CitrusFarm 01_13B_Jackal, 12869
  poses, 1286.7 s, 1534.0 m path.
- `sensitivity.md`, `sensitivity.json`: the same eval re-run with
  vio_step_sigma_m resized to 0.05 m and 0.15 m (see below).

## Headline (ATE RMSE, metres, n = 12869)

| config | baseline q | baseline n | vio_dropout q | vio_dropout n |
|---|---|---|---|---|
| as-is (0.01 m) | 17.260 | 18.314 | 16.544 | 17.881 |
| s05 (0.05 m) | 7.074 | 8.763 | 6.841 | 8.602 |
| s15 (0.15 m) | 3.053 | 3.711 | 2.996 | 3.641 |

q = quarantine (PocketNav), n = naive. Full per-scenario tables are
in sensitivity.md and ate_table.md.

## Reading the numbers honestly

- The as-is filter is mis-tuned for wheel odometry, not broken. Its
  VIO step sigma (0.01 m) assumes visual odometry, but the MEASURED
  Jackal odometry carries per-step errors near 0.15 m (std), an 11
  percent scale bias, and yaw drift that ends 212.0 m from truth
  after 1534 m. With the noise model that small, the 1 Hz GPS gain
  stays near 0.001 and the estimate follows dead-reckoned odometry.
- Resizing the sigma to the measured error (s15) drops baseline ATE
  from 17.3 m to 3.1 m. The architecture works when its noise model
  matches reality.
- Quarantine wins in 17 of 18 config-by-scenario cells. The one
  exception is s15 gps_multipath at minus 0.027 m, a 2.7 cm
  difference, effectively a tie.
- At s15, vio_dropout beats baseline for quarantine (2.996 m vs
  3.053 m): during the blackout the filter coasts on GPS alone, and
  1 Hz phone-grade GPS is more accurate than the drifting odometry.
- Do not quote these metres as phone metres or as organizer-data
  metres. This is one CitrusFarm sequence with a real farm robot
  moving near 1.2 m/s. The organizer logs replace this stand-in
  when they arrive.

# CitrusFarm sensitivity: vio_step_sigma_m

COMPUTED on MEASURED CitrusFarm seq 01 ground truth and MEASURED wheel-odometry increments, with SYNTHETIC GPS noise, loop closures, and LiDAR confidence (see DATASETS.md). n = 12869 poses per run, 1286.7 s.

The as-is column reproduces run.py with the module default vio_step_sigma_m of 0.01 m. The s05 and s15 columns resize the VIO step sigma to 0.05 m and 0.15 m, matching the MEASURED per-step odometry error (std about 0.15 m on x, 0.11 m on y).

| scenario | as-is q | as-is n | s05 q | s05 n | s15 q | s15 n |
|---|---|---|---|---|---|---|
| baseline | 17.260 | 18.314 | 7.074 | 8.763 | 3.053 | 3.711 |
| combined | 17.039 | 18.115 | 7.326 | 8.776 | 3.840 | 4.082 |
| gps_denial | 17.307 | 18.341 | 7.575 | 9.135 | 4.230 | 4.714 |
| gps_multipath | 17.307 | 18.328 | 7.575 | 8.878 | 4.230 | 4.203 |
| lidar_dropout | 17.176 | 18.314 | 7.035 | 8.763 | 3.062 | 3.711 |
| vio_dropout | 16.544 | 17.881 | 6.841 | 8.602 | 2.996 | 3.641 |

q = quarantine (PocketNav), n = naive. All values ATE RMSE in metres. Improvement and RPE are in sensitivity.json and the as-is ate_table files.

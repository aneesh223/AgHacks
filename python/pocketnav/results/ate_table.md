# PocketNav ATE table: quarantine vs naive

Ground truth MEASURED (KITTI). Sensors SYNTHETIC. Metrics COMPUTED.
One run is one whole sequence; splits are grouped by sequence.

| sequence | scenario | ATE RMSE quarantine (m) | ATE RMSE naive (m) | improvement (m) | ATE max quarantine (m) | ATE max naive (m) | RPE RMSE quarantine (m) | RPE RMSE naive (m) | n (ATE) | n (RPE) |
|---|---|---|---|---|---|---|---|---|---|---|
| kitti_00 | baseline | 1.239 | 1.358 | 0.120 | 2.463 | 2.814 | 0.185 | 0.210 | 4541 | 4531 |
| kitti_00 | combined | 35.772 | 42.050 | 6.278 | 207.766 | 183.613 | 9.832 | 5.651 | 4541 | 4531 |
| kitti_00 | gps_denial | 1.321 | 1.413 | 0.092 | 2.463 | 2.814 | 0.206 | 0.227 | 4541 | 4531 |
| kitti_00 | gps_multipath | 1.321 | 1.523 | 0.202 | 2.463 | 3.465 | 0.206 | 0.253 | 4541 | 4531 |
| kitti_00 | lidar_dropout | 1.153 | 1.375 | 0.222 | 2.463 | 2.814 | 0.246 | 0.217 | 4541 | 4531 |
| kitti_00 | vio_dropout | 2.584 | 49.273 | 46.690 | 13.010 | 186.033 | 1.075 | 5.745 | 4541 | 4531 |
| kitti_05 | baseline | 1.142 | 1.266 | 0.124 | 1.848 | 1.927 | 0.178 | 0.203 | 2761 | 2751 |
| kitti_05 | combined | 59.212 | 72.948 | 13.736 | 277.453 | 235.156 | 16.324 | 8.884 | 2761 | 2751 |
| kitti_05 | gps_denial | 1.280 | 1.360 | 0.080 | 2.567 | 2.562 | 0.219 | 0.234 | 2761 | 2751 |
| kitti_05 | gps_multipath | 1.280 | 1.395 | 0.115 | 2.567 | 3.306 | 0.219 | 0.248 | 2761 | 2751 |
| kitti_05 | lidar_dropout | 0.988 | 1.283 | 0.295 | 1.774 | 2.192 | 0.260 | 0.212 | 2761 | 2751 |
| kitti_05 | vio_dropout | 3.271 | 57.980 | 54.709 | 13.270 | 168.571 | 1.404 | 6.725 | 2761 | 2751 |

Improvement = naive ATE RMSE minus quarantine ATE RMSE; positive means quarantine helped. RPE delta is 10 steps (1.0 s at 10 Hz).

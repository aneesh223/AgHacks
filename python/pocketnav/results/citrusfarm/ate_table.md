# PocketNav ATE table: quarantine vs naive

Ground truth MEASURED (KITTI). Sensors SYNTHETIC. Metrics COMPUTED.
One run is one whole sequence; splits are grouped by sequence.

| sequence | scenario | ATE RMSE quarantine (m) | ATE RMSE naive (m) | improvement (m) | ATE max quarantine (m) | ATE max naive (m) | RPE RMSE quarantine (m) | RPE RMSE naive (m) | n (ATE) | n (RPE) |
|---|---|---|---|---|---|---|---|---|---|---|
| organizer | baseline | 17.260 | 18.314 | 1.054 | 41.575 | 45.986 | 2.722 | 3.132 | 12869 | 12859 |
| organizer | combined | 17.039 | 18.115 | 1.075 | 41.575 | 45.986 | 2.698 | 3.077 | 12869 | 12859 |
| organizer | gps_denial | 17.307 | 18.341 | 1.035 | 41.575 | 45.986 | 2.757 | 3.155 | 12869 | 12859 |
| organizer | gps_multipath | 17.307 | 18.328 | 1.021 | 41.575 | 45.986 | 2.757 | 3.136 | 12869 | 12859 |
| organizer | lidar_dropout | 17.176 | 18.314 | 1.138 | 41.575 | 45.986 | 2.713 | 3.132 | 12869 | 12859 |
| organizer | vio_dropout | 16.544 | 17.881 | 1.336 | 41.575 | 45.986 | 2.724 | 3.068 | 12869 | 12859 |

Improvement = naive ATE RMSE minus quarantine ATE RMSE; positive means quarantine helped. RPE delta is 10 steps (1.0 s at 10 Hz).

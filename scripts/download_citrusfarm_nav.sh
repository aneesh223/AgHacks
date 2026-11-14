#!/usr/bin/env bash
# CitrusFarm navigation files (base = IMU + raw RTK GPS + LiDAR, odom = wheel odometry, gt = RTK reference).
# Usage: bash scripts/download_citrusfarm_nav.sh [SEQ_PREFIX ...]   e.g.  06 02   (default: 02-07)
#        ONLY_SMALL=1 bash scripts/download_citrusfarm_nav.sh       odom + gt only for all sequences (~250 MB)
set -euo pipefail
ROOT="data/citrusfarm"
BASE="https://ucr-robotics.s3.us-west-2.amazonaws.com/citrus-farm-dataset"
SEQS=("$@"); [[ ${#SEQS[@]} -eq 0 ]] && SEQS=(02 03 04 05 06 07)
FILES=(
"01_13B_Jackal/odom_2023-07-18-14-26-48.bag|49623375|01_13B_Jackal/odom_2023-07-18-14-26-48.bag"
"01_13B_Jackal/gt.bag|9948753|ground_truth/01_13B_Jackal/gt.bag"
"01_13B_Jackal/gt.csv|1194199|ground_truth/01_13B_Jackal/gt.csv"
"02_13B_Jackal/base_2023-07-18-14-51-21_0.bag|3528586240|02_13B_Jackal/base_2023-07-18-14-51-21_0.bag"
"02_13B_Jackal/odom_2023-07-18-14-51-21.bag|17150629|02_13B_Jackal/odom_2023-07-18-14-51-21.bag"
"02_13B_Jackal/gt.bag|3445209|ground_truth/02_13B_Jackal/gt.bag"
"02_13B_Jackal/gt.csv|411627|ground_truth/02_13B_Jackal/gt.csv"
"03_13B_Jackal/base_2023-07-16-19-17-20_0.bag|4248066076|03_13B_Jackal/base_2023-07-16-19-17-20_0.bag"
"03_13B_Jackal/base_2023-07-16-19-26-21_1.bag|4248072492|03_13B_Jackal/base_2023-07-16-19-26-21_1.bag"
"03_13B_Jackal/base_2023-07-16-19-35-22_2.bag|4248068845|03_13B_Jackal/base_2023-07-16-19-35-22_2.bag"
"03_13B_Jackal/base_2023-07-16-19-44-22_3.bag|670151061|03_13B_Jackal/base_2023-07-16-19-44-22_3.bag"
"03_13B_Jackal/odom_2023-07-16-19-17-20.bag|65867348|03_13B_Jackal/odom_2023-07-16-19-17-20.bag"
"03_13B_Jackal/gt.bag|13199753|ground_truth/03_13B_Jackal/gt.bag"
"03_13B_Jackal/gt.csv|1585247|ground_truth/03_13B_Jackal/gt.csv"
"04_13D_Jackal/base_2023-07-18-14-25-34_0.bag|4247590276|04_13D_Jackal/base_2023-07-18-14-25-34_0.bag"
"04_13D_Jackal/base_2023-07-18-14-34-05_1.bag|2140921265|04_13D_Jackal/base_2023-07-18-14-34-05_1.bag"
"04_13D_Jackal/odom_2023-07-18-14-25-34.bag|29666708|04_13D_Jackal/odom_2023-07-18-14-25-34.bag"
"04_13D_Jackal/gt.bag|5952553|ground_truth/04_13D_Jackal/gt.bag"
"04_13D_Jackal/gt.csv|726777|ground_truth/04_13D_Jackal/gt.csv"
"05_13D_Jackal/base_2023-07-16-17-05-13_0.bag|4247569339|05_13D_Jackal/base_2023-07-16-17-05-13_0.bag"
"05_13D_Jackal/base_2023-07-16-17-13-40_1.bag|2106095083|05_13D_Jackal/base_2023-07-16-17-13-40_1.bag"
"05_13D_Jackal/odom_2023-07-16-17-05-13.bag|29288698|05_13D_Jackal/odom_2023-07-16-17-05-13.bag"
"05_13D_Jackal/gt.bag|5874581|ground_truth/05_13D_Jackal/gt.bag"
"05_13D_Jackal/gt.csv|717162|ground_truth/05_13D_Jackal/gt.csv"
"06_14B_Jackal/base_2023-07-18-14-29-35_0.bag|2486606484|06_14B_Jackal/base_2023-07-18-14-29-35_0.bag"
"06_14B_Jackal/odom_2023-07-18-14-29-35.bag|11668821|06_14B_Jackal/odom_2023-07-18-14-29-35.bag"
"06_14B_Jackal/gt.bag|2346213|ground_truth/06_14B_Jackal/gt.bag"
"06_14B_Jackal/gt.csv|285205|ground_truth/06_14B_Jackal/gt.csv"
"07_14B_Jackal/base_2023-07-16-18-31-20_0.bag|4247820862|07_14B_Jackal/base_2023-07-16-18-31-20_0.bag"
"07_14B_Jackal/base_2023-07-16-18-39-54_1.bag|4171006106|07_14B_Jackal/base_2023-07-16-18-39-54_1.bag"
"07_14B_Jackal/odom_2023-07-16-18-31-20.bag|39109252|07_14B_Jackal/odom_2023-07-16-18-31-20.bag"
"07_14B_Jackal/gt.bag|7840533|ground_truth/07_14B_Jackal/gt.bag"
"07_14B_Jackal/gt.csv|953302|ground_truth/07_14B_Jackal/gt.csv"
)
get() { local dest="$1" exp="$2" url="$3"; mkdir -p "$(dirname "$dest")"
  if [[ -f "$dest" && "$(wc -c <"$dest" | tr -d ' ')" == "$exp" ]]; then echo "skip $dest"; return; fi
  echo "get  $dest ($((exp/1048576)) MB)"; curl -fsSL --retry 5 --retry-delay 2 -C - -o "$dest" "$url"
  [[ "$(wc -c <"$dest" | tr -d ' ')" == "$exp" ]] || { echo "SIZE MISMATCH $dest" >&2; return 1; }; }
for e in "${FILES[@]}"; do IFS='|' read -r rel exp path <<<"$e"
  if [[ "${ONLY_SMALL:-0}" == 1 ]]; then [[ "$rel" == */base_* ]] && continue
  else ok=0; for s in "${SEQS[@]}"; do [[ "$rel" == "$s"_* ]] && ok=1; done; [[ $ok == 1 ]] || continue; fi
  get "$ROOT/$rel" "$exp" "$BASE/$path"; done
echo "DONE ($ROOT)"

# AgHacks

AgHack, Nov 13-15, 2026. Track 3: Automation, Robotics & Intelligent Machines.

**Team:** Aneesh Jonnala, Aritro Bhattacharjee, Aarush Laddha, Ansh Codavalli

> Build software on an existing machine that turns a detection into one operator decision with a number.

## Directions

- **A. Spray-decision auditor**
- **B. Uptime copilot** (likely pick)
- **C. Row-follow guardian**
- **D. Exception inbox**
- **E. Scout-to-work-order**

## Layout

```
src/uptime/   features.py, train.py, replay.py   (direction B)
src/vision/   detect.py, cam.py                  (directions A, C, E)
app/          dashboard.py                       (Streamlit)
scripts/      check_stack.py                     (environment sanity check)
models/       trained weights (binary weights are gitignored)
data/         datasets (gitignored)
```

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/check_stack.py
```

### Datasets (go in `data/`, gitignored)

- UCI Hydraulic: `data/uci_hydraulic` (https://archive.ics.uci.edu/static/public/447/condition+monitoring+of+hydraulic+systems.zip)
- CRDLD v3.0: `data/crdld` (`gdown --folder https://drive.google.com/drive/folders/1QrL0-bGUCSY1T2mACdZKVKDcCV8zIeDj -O data/crdld`)
- Sesame (Kaggle): needs a Kaggle API token at `~/.kaggle/kaggle.json`. Download it by hand.

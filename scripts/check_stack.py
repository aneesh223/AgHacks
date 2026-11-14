import sys, numpy as np, pandas as pd, torch, cv2
from pathlib import Path
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import train_test_split
from ultralytics import YOLO

print("python", sys.version.split()[0], "| torch", torch.__version__,
      "| mps" if torch.backends.mps.is_available() else "| cuda" if torch.cuda.is_available() else "| cpu")

# B: hydraulic fault model
D = Path("data/uci_hydraulic")
S = ["PS1","PS2","PS3","PS4","PS5","PS6","EPS1","FS1","FS2","TS1","TS2","TS3","TS4","VS1","CE","CP","SE"]
cols = {}
for s in S:
    a = np.loadtxt(D / f"{s}.txt")
    for f, v in [("mean", a.mean(1)), ("std", a.std(1)), ("min", a.min(1)), ("max", a.max(1)),
                 ("slope", a[:, -10:].mean(1) - a[:, :10].mean(1))]:
        cols[f"{s}_{f}"] = v
X = pd.DataFrame(cols)
X.to_pickle("data/uci_features.pkl")
y = pd.read_csv(D / "profile.txt", sep="\t", header=None,
                names=["cooler", "valve", "pump", "accumulator", "stable"])
for t in ["cooler", "valve", "pump", "accumulator"]:
    Xtr, Xte, ytr, yte = train_test_split(X, y[t], test_size=0.2, random_state=0, stratify=y[t])
    acc = HistGradientBoostingClassifier(max_iter=300).fit(Xtr, ytr).score(Xte, yte)
    print(f"B {t:12s} acc={acc:.3f}")

# A/E: YOLO on one sesame image
img = next(Path("data/sesame").rglob("*.jp*g"))
r = YOLO("yolo11n.pt")(str(img), verbose=False)[0]
print("YOLO ok on", img.name, "boxes:", len(r.boxes))

# Camera: find the phone
for i in range(4):
    cap = cv2.VideoCapture(i)
    ok, frame = cap.read()
    cap.release()
    print(f"cam {i}:", frame.shape if ok else "none")

print("STACK OK")

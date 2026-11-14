# How the sonar range feeds the PocketNav integrity layer

BiteCount Auto, Automation Challenge 1. The sonar is one more
sensing source for a robot that must keep its position when a
source degrades. This file states what is wired now, what is a
stretch, and what the sonar can never do. No em dashes in this
file, by team rule.

Labels: PROVED means measured on cited public data, a cited paper,
a supplier page, a product label, or our own run on ground truth.
COMPUTED means derived from PROVED inputs by code in this repo.
DESIGN means the team's stated operating choice. SYNTHETIC means
generated data, never a measurement. UNTESTED ON HARDWARE means
the code has not run on the real Mega yet.

## What the sonar is

One forward-facing HC-SR04 on the cart, pinging at 10 Hz (DESIGN).
Each reading is a single range along the sensor axis: the distance
to the nearest echoing surface in front of the cart, 2 cm to 400 cm
(PROVED, HC-SR04 datasheet), inside a 15 degree cone (PROVED,
datasheet). It has no bearing. It cannot tell left from right. It
cannot tell a wall from a person from a plant row. It is a
one-dimensional sensor, and the fusion must treat it as one.

## What is implemented now

Logging, display, and an API. Nothing more, and the demo says so.

1. The Mega prints one JSON line per reading over USB Serial
   (`mega_sonar.ino`): `t_ms`, `distance_cm`, `valid`, plus a
   1 Hz heartbeat.
2. The bridge (`bridge.py`) logs every reading to `sonar.jsonl`,
   serves the latest reading and a short history at
   `GET /api/sonar` (port 8002, DESIGN), and prints a live
   console readout.
3. The dashboard can show the live range next to the pose. The
   range is displayed as a measurement with its timestamp and
   its valid flag, never as a position.

No fusion code reads the sonar yet. No slide may claim it does.

## The stretch: sonar as an integrity-layer source

The PocketNav integrity layer (`python/pocketnav/python`) already
has the machinery this needs: per-source health scores,
quarantine, reintegration, and covariance inflation
(`pocketnav/health.py`, `pocketnav/fusion.py`). The sonar enters
that machinery in three steps, in order. Each step is a separate
Saturday job with its own test; do not skip to step 3.

### Step 1: health monitoring only

Give the sonar a health score like every other source, and log it.
No fusion change.

- Healthy: valid readings arriving at 8 Hz or above, no gap
  longer than 0.5 s (DESIGN thresholds, to be confirmed by the
  Saturday tape test).
- Degraded: valid rate below 8 Hz, or intermittent timeouts.
- Quarantined: no valid reading for more than 1.0 s, or valid
  rate below 2 Hz sustained for 2.0 s (DESIGN, mirrors the LiDAR
  staleness rule of 1 s in the PocketNav health monitor).
- Reintegration: healthy samples spanning 2.0 s, the same rule
  as every other source.

The deliverable is a health time series in the log, not a better
pose. It proves the sonar is a first-class source with a known
failure signature before anything trusts it.

### Step 2: VIO corroborator

This mirrors the LiDAR role in PocketNav v1: LiDAR produces no
pose, it corroborates VIO. The sonar does the same, in one
dimension.

When the cart drives toward a known flat surface (the demo course
back wall, surveyed by tape measure), the sonar range should fall
at the same rate the VIO says the cart advances. If the two
disagree beyond a threshold (DESIGN: 0.5 m over a 2 s window, to
be confirmed by the Saturday moving-cart test), the VIO step
covariance is inflated, exactly as low LiDAR confidence inflates
it today, up to the same 25x cap. The filter then leans more on
absolute fixes. The sonar never corrects the pose directly; it
votes on whether VIO is trustworthy.

This step needs one surveyed landmark and one heading. The wall
position comes from the tape measure, the heading from the Phone 3
compass or the VIO heading. Both are stated in the log.

### Step 3: one-dimensional range fix

With a known landmark position in the ENU frame and a known robot
heading, one sonar range becomes a scalar position constraint
along the heading axis: the robot sits on a circle of radius equal
to the range, centered on the landmark, and the heading picks the
point on the circle. Implemented as a scalar Kalman update on the
position projected onto the heading direction, with a measurement
sigma taken from the TEST.md calibration (measured, not assumed).

This is the only step where the sonar moves the pose, and it is
the riskiest, because it trusts the landmark survey, the heading,
and the echo all at once. It lands only if steps 1 and 2 pass
their Saturday tests and the tape-measure calibration shows a
stable sigma. If any of those fail, the sonar stays a corroborator
and the pitch says so. A corroborator is still a real contribution:
it is one more independent vote in a system whose whole point is
surviving a dead sensor.

## What the sonar can never do

- It cannot replace LiDAR. LiDAR returns a depth image; the sonar
  returns one number. A single beam cannot map a row or see a
  person to the side.
- It cannot give bearing. A range with no angle is a circle, not
  a point. Any position use needs a heading from another source.
- It cannot see soft or angled surfaces. Cloth, foliage, and foam
  absorb the 40 kHz ping; surfaces tilted past about 15 degrees
  from perpendicular reflect the echo away. The sensor reports
  invalid, not a wrong number, and the health monitor must treat
  invalid as "no data", never as "far away".
- It cannot range past 4 m (PROVED, datasheet) or closer than
  2 cm. An out-of-range reading is invalid, not zero.
- It cannot fix the combined-failure case. When GPS, VIO, and
  LiDAR are all dead at once, one forward range does not restore
  a pose. It constrains one axis at best, and only against a
  known landmark.

## API shape the fusion will consume

The bridge serves the same JSON the Mega prints, plus server
metadata. A future PocketNav observer module
(`pocketnav/sonar.py`, not written yet) polls at 1 Hz (DESIGN)
and feeds the health monitor; the 10 Hz stream stays in
`sonar.jsonl` for offline analysis.

`GET http://<macbook-ip>:8002/api/sonar`:

```json
{
  "latest": {
    "type": "sonar",
    "t_ms": 123450,
    "distance_cm": 132.5,
    "valid": true,
    "source": "mega",
    "received_at": "2026-11-14T15:30:00.123456+00:00"
  },
  "history": [],
  "last_heartbeat": {"type": "heartbeat", "t_ms": 123000,
                     "uptime_s": 123, "readings": 1230,
                     "valid_readings": 1211},
  "stats": {
    "total_readings": 1230,
    "valid_readings": 1211,
    "valid_fraction": 0.985,
    "uptime_s": 123.4,
    "rate_hz": 9.97,
    "source": "mega",
    "port": "/dev/tty.usbmodem1101",
    "started_at": "2026-11-14T15:28:00.000000+00:00"
  }
}
```

Field rules the fusion depends on: `distance_cm` is null when
`valid` is false, never zero and never a stale value. `t_ms` is
Mega uptime, not wall clock; the bridge `received_at` is the wall
clock the fusion uses for staleness. A missing heartbeat for more
than 2 s means the link is down, even if the HTTP server still
answers.

## The story line

The robot navigates by sound in two bands. It hears pests in the
audible band and ranges the world in the ultrasonic band. One
sense tells it where to go; the other tells it how far away the
world is. Both run on hardware the farmer already owns, plus a
sensor that costs less than a lunch.

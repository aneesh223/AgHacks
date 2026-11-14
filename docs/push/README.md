# Challenge 1 push

BiteCount Auto additions for the Automation track, Challenge 1:
maintain useful localization when one sensing source becomes
degraded or unavailable. Finals Sun Nov 15, 1pm CT.

Start with `PUSH.md` for the verdicts. The single strongest
addition is UWB ranging between the iPhones.

## Contents

- `PUSH.md`: decisions and verdicts, with the measured numbers.
- `KILL-TEST-DEMO.md`: judge-picks-the-kill demo format.
- `PHONE-SENSORS.md`: full iPhone sensor inventory, including
  haptics and vibration as ground sensing (parallel agent).
- `uwb/`: NearbyInteraction ranging (Swift, UNTESTED ON DEVICE),
  laptop token relay (self-test 7 of 7), Saturday test plan.
- `fusion/`: range update and direction fix for the PocketNav
  filter, constant-velocity sim. 18 tests passing.
- `acoustic/`: BeepBeep two-way ranging sim plus homing sim,
  Swift chirp sketch (UNTESTED ON DEVICE), Saturday test plan.
  10 tests passing.
- `vlm/`: GPT-4o place recognition with mock mode, Saturday eval
  protocol. 11 tests passing.

## Run the tests

```sh
cd python/push
python3 fusion/test_range_fusion.py
python3 acoustic/test_acoustic.py
python3 vlm/test_vlm_place.py
python3 uwb/token_relay.py --selftest
```

46 checks total, all passing as of Fri Nov 13, 2026, 10:06pm CT.

## Saturday order

1. UWB range test (UWB-TEST.md), 45 min. First.
2. Acoustic chirp test (ACOUSTIC-TEST.md), 45 min.
3. VLM eval (VLM-EVAL.md), 20 min, whenever the laptop is idle.
4. Kill-test rehearsal (KILL-TEST-DEMO.md), 3 runs, evening.
5. Full merged schedule in PUSH.md and PHONE-SENSORS.md.

## Rules

- No em dashes in any file.
- PROVED vs COMPUTED vs SYNTHETIC labels on every number.
- Code that has not run on a phone is labeled UNTESTED ON DEVICE.
- A number with no log file does not go on a slide.

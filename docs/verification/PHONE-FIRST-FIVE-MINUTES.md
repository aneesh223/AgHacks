# First five minutes with the phone

For whoever holds the Brain phone (iPhone 17 Pro Max) before the shoot. It
exercises every risky transition once: Run capture, Listen while the capture
records, the result reaching the laptop, the assistant, and a second capture.
The phone side of this was tried twice on Aritro's iPhone 17 Pro Max on Sat
Nov 14 with the build of `main` installed that afternoon (PROVED once each,
`TRUTH.md` top section): two captures launched over USB reached the laptop, the
four tabs showed no clipped text, and tracking held while the phone was moved
by hand. Three things went wrong and shape the rules below: Record ambient
during a capture ended with "Stopped. No audio samples saved." about 1.3 s
after the tap (cause unknown; the app now names the reason), an incoming call
ended a capture although Do Not Disturb was on, and no capture on that phone
has yet been ended with the Stop button. Steps that need a tap (Stop, Listen,
the assistant, the Tools rows) are still UNTESTED on the phone; this script is
how they get tested.

This script does not cover gate G4 (camera height, lanes against the real
markers, covering the camera, the marker reset); that runs on the lawn with the
course (`docs/DEMO-PLAN.md` section 10).

Write down what happened at each step, with the exact text on screen, and add
it to `TRUTH.md` afterwards (what passed is PROVED once for this build).

## Before you start

- Settings, Display and Brightness, Auto-Lock: Never. The app does not keep the
  screen awake, so an untouched phone locks and that ends the capture.
- Airplane Mode on, then Wi-Fi back on. Do Not Disturb is not enough: on Sat
  Nov 14 a call came through it and ended the capture (PROVED once). No
  headphones, AirPods case closed, the phone not paired to the speaker. Do not
  drive it through iPhone Mirroring.
- Unlock the phone and open OpenRover from the Home Screen (a launch from
  another app leaves a "back" mark in the status bar). Keep fingers off the
  side and volume buttons, and keep the camera looking at the scene: lying on a
  table it sees nothing and Run reads STOP (PROVED once).
- Laptop: `(cd apps/ios && python3 receiver.py)` running in a real terminal
  window (on a hotspot add `--advertise-host <laptop address>`), phone paired by
  the QR code. Starting it from `apps/ios` puts the run files in
  `apps/ios/pocketnav-runs`, the folder the pose gap command below and the
  controller's default `--receiver-dir` read.
- Speaker playing the looped cricket clip (`docs/demo/clips/cricket.wav`) under
  1 m (ASSUMED) in front of the phone.
- If you will screen record on the shoot, start the Control Center screen
  recording now (microphone off), so the test matches the shoot.

## The ten steps

1. Sense. Obstacle haptics on. Tap Near. You should feel a buzz. No buzz:
   haptics do not work even before any audio; note it and switch the toggle off.
2. Run. Start capture. Accept camera, location and local network (and Nearby
   Interaction if the second phone is up). Look for "Laptop connected" on the
   phone and, on the laptop, the receiver's record counts rising every 5 s
   (DESIGN). No counts: a pairing problem, not audio.
3. Sense. The lanes move; with the speaker in the center lane you feel the cue.
   Leave it there.
4. Listen. Record ambient. Allow the microphone. Hands off until the counter
   reaches 10 (DESIGN, seconds). Note the clock time of the tap: starting the
   recording can stall the pose stream, and the check for that is the
   pose gap command below, run after the test. If the laptop controller is
   also running, the same stall shows as a HOLD of about 2 s (DESIGN) right
   after the tap. You should feel no vibration during the recording; if you
   do, switch Obstacle haptics off for the shoot.
5. Read the result. Pass: a class, or "No call. Not confident enough.", then
   "Sent to laptop", and the receiver prints a `LISTEN RESULT` line. Note how
   long "Analyzing" took. If you see something else, see the table below.
6. Sense. No "Haptics fault" pill. Feel the cue again within a few seconds.
   Dead or faulted: switch the toggle off and on and tap Near; if still dead,
   shoot with it off.
7. Listen. Record ambient a second time, straight away. Same pass rule. This is
   the repeat with the audio session already in record mode.
8. Stop capture only after "Sent to laptop". Then Listen, Explain with
   assistant, Load model. Pass: "Loaded locally."
9. Explain. Pass: a response card with the result, the "not field validated"
   caveat and a next check. Back.
10. Run. Start capture again, wait for the record counts to rise, Stop capture.
    A failure here means ARKit did not come back after the assistant: relaunch
    between takes.

Pose gap check, on the laptop after the test (the receiver alone never prints
HOLD). It prints the largest gap between pose records in the run file; a gap
over 0.5 s (DESIGN, the controller's pose staleness limit) would make the
controller HOLD:

```bash
python3 -c "
import json,sys
t=[r['t_mono'] for r in map(json.loads,open(sys.argv[1])) if r.get('type')=='pose']
print('pose records: %d' % len(t))
print('largest gap between pose records: %.2f s' % max(b-a for a,b in zip(t,t[1:])) if len(t)>1 else 'not enough pose records')
" apps/ios/pocketnav-runs/<run_id>.jsonl
```

Feel the back of the phone at the end. The app has no thermal handling, so heat
shows up only as ARKit interruptions or slow generation.

## What a failure means

| On screen | Meaning | Do this |
|---|---|---|
| "Stopped: (reason). No audio samples saved. Tap Record again." or "Saved, INVALID: route_changed" | The recorder was stopped before or during the recording; the line now names why (route changed, the app lost focus, a call or another app took the microphone). Seen once on the phone during a capture, cause not yet known | Write down the reason shown. Tap Record ambient again once. Twice in a row: use the safe order below |
| "Saved, INVALID: app_inactive" | A system prompt or Control Center appeared during the recording | Clear every prompt, then retry |
| "Error: Unsupported input format or sample-rate mismatch" | The input rate differs while the capture runs | Safe order |
| "Error: Built-in microphone and speaker required" | External audio is attached | Disconnect it |
| "Error: ... OSStatus error 561017449" | A call holds the audio session | End the call |
| "Saved, INVALID: input_sample_gap" or "capture_timeout" | Dropped audio buffers under load | Retry without the screen recording |
| "No call. Too quiet." | The microphone delivered silence | Move the speaker closer |
| "No call. Classifier could not run." | The model could not take this recording | Share audio and read `sample_rate_hz` in `capture.json` |
| "Not sent: laptop not connected" | The capture had stopped or the link was down when analysis finished | Check the pill; keep the capture running until "Sent to laptop" |
| "Insufficient available app memory: ..." under Load model | The assistant's memory guard tripped after a capture | Write down the byte counts it prints. Force quit, relaunch, Record ambient with no capture, then Explain |

Safe order, if Listen keeps failing while the capture records: Stop capture,
then Record ambient, then the assistant. The result then does not reach the
laptop (no `listen_result`); use Share audio and AirDrop, and caption it so.

## Rules for the shoot that come out of this

- Auto-Lock Never, Airplane Mode on with Wi-Fi back on, every time.
- Clear every permission prompt before the first take.
- Do Listen with the cart parked: starting the recording can stall the pose
  stream long enough for the laptop to HOLD.
- Obstacle haptics off unless step 6 passed; haptics are not in the shot list.
- Wait for "Sent to laptop" before Stop capture.

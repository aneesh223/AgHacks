# Audio calibration and physical test protocol

Status: nothing in this file has run on hardware. Every range,
accuracy, or latency number for phones or the laptop is UNMEASURED
until a physical run is logged here and in TRUTH.md. Software
results below are SYNTHETIC.

## Three different things called "acoustic ranging"

Keep these separate in every doc, slide, and spoken claim.

1. Two-phone peer ranging (BeepBeep style).
   `python/push/acoustic/acoustic_ranging.py`. Phone A and phone B
   each emit a chirp and record. Each phone counts samples between
   its own beep and the other phone's beep, which arrives DIRECTLY
   through the air. Averaging both intervals cancels the emission
   offset. No wall echo is involved. This is distance between two
   phones, not distance to an obstacle.
2. One-phone echo timing (new, prototype).
   `python/push/acoustic/echo_ranging.py`. One device emits a short
   chirp and records it. The recording holds the direct
   speaker-to-mic sound (bleed) and later a reflection. The delay
   between them, in samples of that one recording, gives a range to
   the dominant reflector ONLY after calibration against tape
   distances. No safety stop, obstacle avoidance, or fusion input
   uses it.
3. HC-SR04 sonar on the Mega.
   `firmware/arduino/mega_sonar/`. A dedicated 40 kHz transducer
   pair with its own timing. Its datasheet range (TRUTH.md) says
   nothing about phone audio, and phone results say nothing about
   it.

## Current state of each piece

| Piece | State |
|---|---|
| `acoustic_ranging.py` two-way sim | SYNTHETIC tests pass. Nov 13 audit fixed: short recordings returning a bogus peak, NaN hiding beeps, invalid chirp bounds, out-of-window geometry crashing, and a louder delayed reflection being picked over the direct arrival (now first arrival; SYNTHETIC at 5 m, n 10: median error -0.005 m with the echo at 1.5x the direct, 0.85 m at 2.0x, 1.71 m at 2.5x, so a much louder echo still wins). |
| `echo_ranging.py` one-device prototype | SYNTHETIC tests pass. Requires calibration metadata before any range. |
| `apps/ios/acoustic/ChirpHoming.swift` | SKETCH, UNTESTED. Standalone file, not in the PocketNav Xcode project, never run on a phone, no WAV export. It mirrors the OLD detect_beeps, so none of the Nov 13 Python fixes are in it. |
| Physical one-phone echo capture | BLOCKED: no app in this repo plays a probe and records uncompressed WAV at the same time on a phone. |
| Physical two-phone ranging | BLOCKED on ChirpHoming being built, signed, and installed (mobile lane). |

## Roles (DESIGN)

- Laptop (Mac): stores raw WAV files, runs the Python analysis.
  The CLI never plays audio and never opens a microphone. A person
  starts every playback and every recording by hand.
- iPhone 16 Pro (brain) and base iPhone 17 (anchor), per TRUTH.md:
  emitters and recorders. For two-phone ranging each phone does
  both. For one-phone echo, one phone does both, the other is idle.
- Tape measure: the only ground truth. Distances are measured from
  a marked reference point on the phone body (write down which:
  bottom edge, speaker grille, or mic hole) to the reflector face.

## Rules for every recording

- Keep the RAW recording. Save uncompressed linear PCM WAV. No AAC,
  M4A, or MP3 in the timing path: lossy encoders can low-pass or
  smear the 18 to 22 kHz band. Never overwrite a raw file with a
  filtered or trimmed copy; derived files get a new name.
- Record the ACTUAL sample rate the file reports, not the requested
  one. Check every file on the laptop:
  `.venv/bin/python -c "import soundfile,sys; print(soundfile.info(sys.argv[1]))" rec.wav`.
  The echo chirp needs 48000 Hz; 44100 Hz is rejected by design.
- Built-in speaker and built-in mic only. No Bluetooth, AirPlay, or
  wired headset in any timing path: those routes add buffering and
  their own processing.
- Write down the route as one string, for example
  `builtin-speaker>builtin-mic`, and use exactly that string in
  `calibrate` and `analyze`. Any route change (headphones plugged
  in, Bluetooth connects, speaker vs receiver switches) INVALIDATES
  the calibration; re-run it. A changed sample rate or chirp also
  invalidates it; `estimate_range` returns `range_m: null` with
  `sample_rate_mismatch`, `route_mismatch`, or `config_mismatch`.
- A SYNTHETIC calibration never ranges a real recording, and the
  reverse (`data_label_mismatch`).
- A calibration file is trusted only if it is a JSON object with
  `valid` exactly `true`, a matching `kind` and `version` when
  present, a positive integer `sample_rate_hz`, a non-empty `route`,
  the assumed speed of sound, at least 3 `ok` references at finite
  positive distances (2 or more distinct), finite residuals within
  0.02 m DESIGN, and a finite `offset_s` that agrees with those
  references. Anything else (unparseable JSON, a list, a hand-edited
  or NaN offset) gives `range_m: null` with `calibration_invalid`.
  The offset is never guessed or repaired.

## Comfort and safety

Near-ultrasound is audible to some people and can be unpleasant;
do not assume adults cannot hear it. Start at the lowest volume that
shows the chirp in the spectrum check. Stop immediately if anyone
present hears it or reports discomfort, and note it. Keep phones
away from ears. Pets may react; keep the session short. The probe
WAV is written at 0.1 full scale (DESIGN) for this reason.

## iOS audio session facts we rely on (and what they do not give)

Apple primary references (supplied links; re-read before changing
iOS code):

- Measurement mode:
  https://developer.apple.com/documentation/avfaudio/avaudiosession/mode-swift.struct/measurement
- inputLatency:
  https://developer.apple.com/documentation/avfaudio/avaudiosession/inputlatency
- outputLatency:
  https://developer.apple.com/documentation/avfaudio/avaudiosession/outputlatency
- AVAudioTime sampleTime:
  https://developer.apple.com/documentation/avfaudio/avaudiotime/sampletime

How we use them: `.measurement` mode is chosen to reduce system
signal processing on the input. It does not guarantee zero latency
and does not synchronize the speaker and mic hardware. The reported
input and output latencies are the system's figures for the route;
they are NOT a physical time of flight, and neither method uses them
as a range term. `sampleTime` places buffers on the recording's own
sample clock, which is the clock both methods count in. The
constant speaker-to-mic and processing offset is FITTED from tape
references instead.

## Protocol A: one-phone echo (after a capture path exists)

1. Write the probe: `(cd python/push && ../../.venv/bin/python acoustic/echo_ranging.py emit --out /private/tmp/echo/probe.wav)`.
   It writes `probe.wav` (10 chirps, 18 to 22 kHz, 5 ms, every
   0.25 s, 0.1 full scale, 48 kHz, 24-bit) and `probe.json` with
   `"played": false`. Copy both to the phone.
2. Spectrum check: play the probe at low volume while recording
   in an open space (no reflector within 3 m if possible). The
   direct chirp must be visible and NOT clipped; if `analyze`
   reports `clipped`, lower the volume.
3. Blanks: with no reflector inside the 3 m window, record 3 times.
   `analyze` should say `no_echo`. Any echo found is a false echo;
   log it.
4. References: a flat board (or wall) facing the phone at several
   tape distances, for example 0.5, 1.0, 1.5, 2.0 m, at least 3
   recordings covering at least 2 distances; more is better. Each
   file is one session; name it `ref_<distance>m_<n>.wav`.
5. Calibrate (route string exactly as written down):
   `(cd python/push && ../../.venv/bin/python acoustic/echo_ranging.py calibrate --route 'builtin-speaker>builtin-mic' --ref /private/tmp/echo/ref_0.5m_1.wav:0.5 --ref /private/tmp/echo/ref_1.0m_1.wav:1.0 --ref /private/tmp/echo/ref_2.0m_1.wav:2.0 --out /private/tmp/echo/cal.json)`.
   Always quote the route argument in the shell, as above, since an
   unquoted `>` is a redirect that writes a file named after the rest
   of the route. Exit 1 with a reason means no valid calibration (a
   failed reference, fewer than 3 references, one distance only, a
   residual over 0.02 m DESIGN, an empty route, or a tape distance
   that is not a finite number above 0 m: `invalid_distance:<i>`).
   A `--ref` without a parseable distance also exits 1.
6. Test at NEW tape distances not used in calibration (for example
   0.75, 1.25, 1.75 m), 3 or more recordings each:
   `(cd python/push && ../../.venv/bin/python acoustic/echo_ranging.py analyze --wav /private/tmp/echo/test_1.25m_1.wav --route 'builtin-speaker>builtin-mic' --calibration /private/tmp/echo/cal.json --json-out /private/tmp/echo/test_1.25m_1.json)`.
   Log every result, including nulls and their reasons. Report the
   error at each distance with n, never a single best run, and keep
   calibration and test distances separate (grouped by session).
7. Repeat on a second day or in a second room before quoting any
   number; a calibration is valid only for its device, route, rate,
   and chirp.

Known limits: echoes closer than about 0.26 m (1.5 ms guard, DESIGN)
are not searched; beyond 3.0 m is out of window; two similar
reflectors give `ambiguous`; the phone body, table, and floor all
reflect, so the strongest reflector may not be the one you meant.

## Protocol B: two-phone peer ranging (after ChirpHoming is built)

Follows `apps/ios/acoustic/ACOUSTIC-TEST.md`, with these additions:
each phone keeps its raw WAV of each exchange, both phones' actual
sample rates are logged, the emission offset is at least 0.10 s
(DESIGN), and runs at 1, 3, and 5 m tape distances include a
blank (one phone silent) to log false detections. The ChirpHoming
detector does not have the Nov 13 fixes; run the saved WAVs through
the Python detector as the reference until it does.

## Synthetic dry run (runnable now, proves only the plumbing)

```bash
mkdir -p /private/tmp/echo-synth
(cd python/push && ../../.venv/bin/python acoustic/echo_ranging.py emit --out /private/tmp/echo-synth/probe.wav)
(cd python/push && for d in 0.5 1.0 2.0; do ../../.venv/bin/python acoustic/echo_ranging.py synth --distance $d --seed 1 --out /private/tmp/echo-synth/ref_$d.wav; done)
(cd python/push && ../../.venv/bin/python acoustic/echo_ranging.py calibrate --route 'builtin-speaker>builtin-mic' --ref /private/tmp/echo-synth/ref_0.5.wav:0.5 --ref /private/tmp/echo-synth/ref_1.0.wav:1.0 --ref /private/tmp/echo-synth/ref_2.0.wav:2.0 --out /private/tmp/echo-synth/cal.json)
(cd python/push && ../../.venv/bin/python acoustic/echo_ranging.py synth --distance 1.5 --seed 9 --out /private/tmp/echo-synth/test.wav)
(cd python/push && ../../.venv/bin/python acoustic/echo_ranging.py analyze --wav /private/tmp/echo-synth/test.wav --route 'builtin-speaker>builtin-mic' --calibration /private/tmp/echo-synth/cal.json)
```

The result carries `"data_label": "SYNTHETIC"`. It is not a
measurement of any device.

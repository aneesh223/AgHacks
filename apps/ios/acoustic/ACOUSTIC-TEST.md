# Acoustic ranging on-device test

Timebox: 45 minutes Saturday. Two phones, one laptop, one tape
measure. The Python simulation (acoustic_ranging.py) is verified:
median ranging error 4 to 7 mm at 1 to 8 m, zero misses at 10 dB
SNR, offset cancellation confirmed, multipath survives (all
SYNTHETIC). This test is what turns the simulation into a
measurement. Until it runs, the acoustic numbers are simulation
numbers and the pitch must say so.

Pass criteria:
- Spectrum: the 19 to 21 kHz chirp is visible at least 20 dB above
  the noise floor in the recording.
- Ranging: median error under 0.5 m at 5 m, 10 exchanges.
- Homing: the cart phone arrives within 1 m of the beacon in 2 of
  3 trials from 10 m.
- Interference: the jar impulse counter's rate does not change
  while chirping (the bands do not overlap: jar 1.5 to 6 kHz,
  chirp 19 to 21 kHz).

## Step 1: spectrum check (5 min)

One phone emits the chirp; the other records 2 seconds. On the
laptop, FFT the recording and look at the 19 to 21 kHz band.
Expected: a clear chirp ridge 20 dB or more above the noise floor.

If the chirp is weak or absent: the speaker may roll off above
18 kHz, or the recording may be low-pass filtered. Check the
audio session mode is .measurement (voice processing deletes
high frequencies). If the speaker cannot emit 21 kHz at useful
level, drop the chirp top to 19 kHz and re-run the simulation
with the new band before changing the code.

If the chirp is audible to the team: 19 to 21 kHz is above adult
hearing for most people, but some young adults hear 19 kHz. Note
it; it is not a failure.

## Step 2: tape-measure ranging (15 min)

Two phones on the floor at 1, 3, and 5 m. At each distance, run
10 two-way exchanges (laptop tells A to emit, B 100 ms later).
Record each exchange's range estimate and compute the median
error and the miss rate.

Expected from the sim: sub-centimetre median error. Expect the
real number to be worse: speaker and mic group delay, room
echoes, and clock drift all add error. If the median error at
5 m is under 0.5 m, the acoustic range is a usable fusion input.
If it is over 1 m, acoustic ranging is a demo curiosity, not a
localization source, and the pitch says so.

Watch for a constant offset (all ranges off by the same amount).
A constant offset is speaker-to-mic latency in the emitting
phone, and it cancels in the two-way average only if both phones
have the same latency. If the offset is large, measure it once
(phone A emits and records itself, the self-delay is the
latency) and subtract it in the laptop code.

## Step 3: multipath indoors vs outdoors (10 min)

Repeat the 5 m test in a hallway (hard walls, strong echoes) and
outdoors on the quad. The sim says one wall echo at 0.3 amplitude
does not break detection. The real test says whether the hallway
does. Record the median error and miss rate in each environment.
If the hallway fails and the quad passes, the acoustic demo runs
outdoors or in the open demo area, not in a corridor.

## Step 4: homing trial (10 min)

Beacon phone on a table. Cart phone 10 m away, on the push-cart.
Run the homing controller (laptop computes range rate, the
pusher steers by the laptop's left/right cue). Three trials.
Pass: arrives within 1 m of the beacon in 2 of 3 trials.

The sim says 10 of 10 success, mean 30 s, path 1.2x the straight
line (SYNTHETIC, no obstacles, perfect heading control). The
real trial has a human pusher and real steering lag, so expect
slower and less clean. If homing fails twice, cut it from the
demo and keep ranging only.

## Step 5: interference check (5 min)

Run the jar impulse counter on the listening phone while the
other phone chirps every 2 seconds. Compare the impulse rate
with chirping on and off. Expected: no change, because the jar
bandpass is 1.5 to 6 kHz and the chirp is 19 to 21 kHz. If the
rate changes, the chirp is leaking into the jar band (speaker
distortion creates harmonics) and the two cannot run at the same
time. Note the result either way.

## Failure modes and fixes

- No chirp in the recording: check the audio session mode is
  .measurement, not .voiceChat or .videoRecording. Check the
  speaker is the bottom speaker (the earpiece is quieter).
- Chirp detected but the interval is wrong: the own beep and the
  peer beep may be swapped (the peer beep arrived first). Check
  the peak ordering in the log; the own beep should be first and
  loudest. If it is not, the ordering rule in finishWindow needs
  the amplitude check.
- Ranges jump by metres: the matched filter is locking onto an
  echo instead of the direct path. Shorten the detection window
  to the first peak above threshold, not the largest peak.
- Everything works at 1 m and fails at 5 m: the chirp is too
  quiet for the distance. Raise the speaker volume to maximum
  and re-run. If it still fails, the acoustic range is 3 m, and
  the pitch says 3 m.
- The phone's own chirp deafens its mic (automatic gain control
  drops the gain after the loud own beep, hiding the quiet peer
  beep): this is the most likely real-world failure. If it
  happens, the fix is to lower the emit volume so the own beep
  is not much louder than the peer beep, or to add a short
  delay before the peer emits (the offset is already 100 ms;
  try 200 ms).

## What the numbers go to

- Median ranging error at 5 m goes on the pitch slide, with n.
- The homing trial result decides whether homing is in the demo.
- The interference result decides whether chirping and listening
  run together or in turns.
- If the spectrum check fails, acoustic ranging is cut for the
  weekend and the pitch does not mention it.

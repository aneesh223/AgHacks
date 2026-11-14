# Jar recording protocol: mealworm feeding audio, Friday night

Purpose: record real infested-jar and control-jar audio on the phone so the
impulse counter can be validated against real insect sounds, not just
synthetic impulses. The synthetic validation proves the detector works on
known signals. These recordings are the real test, and the infested vs
control comparison is the result that goes on stage.

## Shopping list (Friday night)

- Live mealworms, one container, from a pet store. Mealworms are Tenebrio
  molitor larvae, the same species used in the A-SPIDS stored-product
  papers, so the jar is a real stored-grain model, not a toy.
- Rolled oats or wheat bran, one bag. Oats are the standard mealworm
  substrate and the standard A-SPIDS test material.
- Two identical clear glass jars with lids, about 500 ml each. Same jar,
  same grain, same amount, the only difference is the insects.
- One large cardboard box, big enough to hold a jar and the phone.
- Two bath towels or a folded blanket, for lining the box.
- Tape and a marker for labels.

## The quiet box

Line the inside of the cardboard box with towels on all sides. Put the jar
inside, put the phone inside next to the jar, close the box flaps over the
top. The box does two jobs: it blocks room noise (voices, HVAC, footsteps)
and it blocks the phone from hearing the other jar. A towel-lined box is
not a 620 kg acoustic chamber, and we do not claim it is. It is a
reasonable field expedient, and the control jar is what proves it works:
if the control jar counts near zero, the box is doing its job.

## Phone setup (do this once, do not change it between jars)

- Recording app: any app that records uncompressed WAV at 48 kHz with no
  processing. On iPhone, use Voice Memos only if it is set to lossless;
  better, use the jar_live.html page in Safari, which records through the
  same pipeline the demo uses, or a measurement app with a raw mode.
- Microphone mode: Wide Spectrum or measurement mode. NEVER Voice
  Isolation: it gates and suppresses non-voice sounds, which is exactly
  the signal we are counting.
- Sample rate 48 kHz. If the app only offers 44.1 kHz, that is fine, the
  counter resamples, but record the rate in the log.
- Airplane mode ON, Do Not Disturb ON. A notification buzz inside the box
  is a loud false impulse.
- Phone position: lying flat, mic end facing the jar, 5 cm from the jar
  wall. Mark the spot on the box floor with tape so the position is
  identical for both jars.
- Charge the phone or plug it in. Do not let the battery die mid-session.

## Recording sessions

Record in interleaved pairs so that time drift, temperature drift, and
room noise cannot fake a difference between jars:

  Session 1: infested jar, 10 minutes
  Session 2: control jar, 10 minutes
  Session 3: infested jar, 10 minutes
  Session 4: control jar, 10 minutes

Total: 40 minutes of audio, 20 per jar. If time is short, do 5 minute
sessions instead of 10, but keep the interleaving. Never record all of one
jar and then all of the other.

Before each session: tap the jar once with a fingernail, clearly audible,
as a session marker. Say nothing during the session. Do not touch the box.
After each session: listen to the first 10 seconds on headphones to check
the recording is not silent, clipped, or full of hum.

## What goes in each jar

- Infested jar: 200 g oats plus 30 mealworms, counted. Count them, do not
  guess: the count goes in the log and on the slide.
- Control jar: 200 g oats, no insects, same oats from the same bag.
- Both jars: same lid, same fill level, same handling. Shake neither jar
  during a session.

## File naming and log

Name files exactly like this, so the counter and the analysis stay honest:

  jar_infested_01_2026-11-13_2230.wav
  jar_control_01_2026-11-13_2245.wav
  jar_infested_02_2026-11-13_2300.wav
  jar_control_02_2026-11-13_2315.wav

Keep a one-page log, on paper or in a notes app, with one line per session:

  session, jar, start time, duration, mealworm count, grain, phone model,
  phone position (cm from jar), sample rate, mic mode, notes (any noise
  heard, any handling, room temperature if known)

## Running the counter on the recordings

  python3 jar_counter.py count jar_infested_01_*.wav jar_control_01_*.wav \
      jar_infested_02_*.wav jar_control_02_*.wav --json jar_counts.json

The result that matters is the comparison, not either number alone:
infested impulses per minute vs control impulses per minute, same phone,
same box, same night. Report both, with n (number of sessions per jar)
and the per-session numbers, never a single pooled average with the
spread hidden.

## Failure modes, and what to do

- Control jar counts high: the box is leaking room noise, or the phone is
  picking up vibration through the table. Move the box off the table onto
  a folded towel on the floor, and check for a humming fridge or HVAC vent
  nearby. Re-record.
- Infested jar counts near zero: the mealworms may be inactive (cold, or
  freshly disturbed). Wait 20 minutes after handling before recording.
  Mealworms feed more actively at room temperature, 20 to 25 C. Do not
  warm the jar with a lamp, uneven heating changes behavior.
- Clipping (flat-topped waveform): the tap marker was too loud, or the
  phone gain is too high. The tap is only a marker, tap gently. If the
  recording clips on insect sounds alone, move the phone 2 cm further
  from the jar and re-record.
- One loud transient ruins a session (door slam, dropped object): note it
  in the log, keep the session, and report the count with and without the
  5 seconds around the transient. Do not silently delete data.

## Honesty notes for the slide

- The jar is a stored-grain model. Mealworms in oats are a real stored
  product pest scenario. The jar does NOT prove the phone hears pests in
  a field, in soil, or on a plant. Say that on stage.
- The counter counts activity, impulses per minute. It does not identify
  species. Mankin 2000 is the citation, and it goes on the slide.
- The phone hears through air, not through soil. The jar works because
  the insects are in grain inside a jar next to a microphone, not
  because the phone hears underground.
- Report n. Four sessions (two per jar) is a small n, and the slide says
  so. Small n with an honest comparison beats a big claim with no control.

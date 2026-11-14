# Piezo contact mic test protocol

Run the tests in order. Each test has a pass criterion. If a test fails, fix the problem before moving on, do not skip ahead. Record every result in the log at the bottom. Total time: about 70 minutes including the controls.

Recording setup for all tests: iPhone 17 Pro Max, piezo connected through the Apple USB-C to 3.5 mm adapter, Voice Memos for raw recording, plus a free iOS spectrogram app for live visualization if available. Use Wide Spectrum or measurement mode if the app offers a mic mode setting. Do NOT use Voice Isolation mode, it filters non-voice sounds and will distort the signal. Keep the phone on battery power, not plugged into a charger, to avoid mains hum.

## Test 1: Wiring check (5 minutes)

Goal: confirm the piezo signal reaches the phone at all.

1. Plug in the piezo. Open Voice Memos. Start recording.
2. Tap the piezo disc gently with a fingernail, 5 taps, one per second.
3. Stop recording. Play it back and look at the waveform.
4. Pass: 5 clear spikes, one per tap, visibly above the noise floor.
5. Fail: flat line or no visible spikes. Go to the troubleshooting table in build-guide.md. The most likely causes are a TRS plug instead of TRRS, or the signal wire on the wrong contact.

## Test 2: Table tap test (10 minutes)

Goal: confirm the piezo hears vibration through a solid surface, and measure how far the signal travels.

1. Clip the piezo disc flat to a wooden table using the binder clip and foam pad.
2. Tap the table with a fingertip at 10 cm from the disc, 5 taps. Record.
3. Tap at 30 cm, 5 taps. Record.
4. Tap at 1 m, 5 taps. Record.
5. For each distance, note the peak waveform height in the recording (eyeball it as loud, medium, faint, or nothing).
6. Pass: taps clearly visible at 10 cm and 30 cm. Taps at 1 m may be faint or absent, that is fine.
7. This test establishes the baseline sensitivity of your build. If taps at 10 cm are faint, the mounting is bad (air gap) or the tape connection on the ceramic is loose. Fix the mounting before continuing.

## Test 3: Stem tap test (10 minutes)

Goal: prove the plant stem conducts vibration to the sensor. This is the core claim of the module.

1. Mount the piezo on the potted plant stem near the base, using the mounting method in build-guide.md. The disc must sit flat against the stem.
2. Tap the stem with a fingertip at 5 cm above the disc, 5 taps. Record.
3. Tap at 15 cm above the disc, 5 taps. Record.
4. Tap at 30 cm above the disc, 5 taps. Record.
5. Pass: taps clearly visible at 5 cm and 15 cm. Taps at 30 cm may be faint.
6. If taps at 5 cm are faint, the mounting is the problem. Re-mount: clean the stem, press the disc flat, tighten the clip, add the foam pad. Do not proceed until the 5 cm taps are loud.

## Test 4: Scratch test (10 minutes)

Goal: simulate a feeding-like vibration on the plant. A scratch is a scraping vibration, closer to chewing than a tap is.

1. Keep the piezo mounted on the stem.
2. Gently scratch the stem with a fingernail at 10 cm above the disc, 5 short scratches, one per second. Record.
3. Scratch at 5 cm above the disc, 5 scratches. Record.
4. Pass: scratch bursts clearly visible as clusters of impulses on the waveform or spectrogram.
5. This is the closest analog to insect feeding that you can produce on demand. If the scratch test passes, the sensor can hear feeding-scale vibrations on the plant. If it fails, the sensor is not sensitive enough for the mealworm test, and you should try the preamp upgrade or accept that the module only demonstrates taps.

## Test 5: Air-mic control (10 minutes)

Goal: prove the contact channel is doing the work, not the air path. This is the control that makes the result honest.

1. Keep the piezo mounted on the stem. Place a second phone (a teammate's phone) with its built-in mic 10 cm from the stem, recording at the same time. If no second phone is available, do the tests sequentially: first record the stem tap with the piezo, then remove the piezo and record the same tap with the phone's built-in mic held 10 cm from the stem.
2. Tap the stem at 10 cm above the piezo mount point, 5 taps.
3. Compare the two recordings. Measure the peak height of the tap spikes in each.
4. Pass: the piezo recording is at least 10 times stronger (visibly much larger waveform) than the air-mic recording for the same tap. This proves the vibration is traveling through the plant to the contact sensor, and the air mic barely hears it.
5. If the air mic hears the tap just as well, the tap is too loud (you are hearing the air sound of your finger hitting the stem). Tap more gently and repeat. The point is that a gentle vibration conducted through the plant is audible to the contact sensor and nearly inaudible to the air mic.

## Test 6: No-insect control (10 minutes)

Goal: measure the false-positive rate. How many impulses does the sensor report when nothing is feeding?

1. Keep the piezo mounted on the potted plant with no insects. Put the plant inside the quiet box (towel-lined cardboard box) to block room noise and air currents.
2. Record 5 minutes of silence. Do not touch the table. Do not talk near the box.
3. Count the impulses above your detection threshold in the 5-minute recording. Use the same impulse detection method as the jar mode (peak detection in the 1.5 to 6 kHz band, or a simple amplitude threshold if the full pipeline is not ready yet).
4. Pass: fewer than 5 impulses in 5 minutes (under 1 per minute). This is the baseline.
5. If the baseline is high (many impulses with no insects), find the noise source: a vibrating table, a nearby fan, a loose cable, mains hum. Fix it and repeat. A high baseline makes the mealworm test meaningless.

## Test 7: Mealworm-in-soil test, EXPERIMENTAL (15 minutes)

Goal: detect mealworm feeding activity in the soil through the stem. This is the ambitious test. It may fail. A failure is a result, not a disaster.

1. Take the potted plant. Gently add 20 to 30 live mealworms to the soil surface near the base of the stem. They will burrow into the soil within a few minutes. Mealworms are root feeders and will chew on fine roots.
2. Mount the piezo on the stem as close to the soil line as possible, 2 to 5 cm above the soil. Bick's team clipped their sensor "a couple centimeters above the ground" for rootworm detection.
3. Put the plant in the quiet box. Record 10 minutes. Do not touch the table.
4. Count impulses above the same threshold used in Test 6.
5. Pass: the impulse rate is clearly above the Test 6 baseline, at least 3 times higher, sustained over the 10-minute recording.
6. If it passes: this is the best moment in the demo. Record a backup clip immediately, and record a second 10-minute session to confirm it repeats.
7. If it fails: report it honestly. The tap and scratch tests still prove the sensing channel works. The jar mode still proves insect detection. The honest stage line is: "We proved the plant conducts vibration to the phone, and we proved the phone counts feeding in grain. Detecting root feeding through the stem in real time is the next experiment, and here is the sensor that will do it." Do not fake a mealworm result. Do not play a recording of taps and call it feeding.

## Test 8: Jar wall comparison (10 minutes)

Goal: test whether the piezo on the outside of the grain jar hears feeding vibrations through the glass.

1. Clip the piezo to the outside wall of the mealworm grain jar (the jar mode jar). Use tape to hold it flat against the glass.
2. Record 5 minutes with the piezo.
3. Compare the impulse count to the phone-mic jar recording from the same period (the jar mode agent's data).
4. Pass: the piezo count is in the same ballpark as the phone-mic count (within a factor of 2), or higher.
5. This test is optional. It tells you whether the piezo is a better jar sensor than the air mic. If it is, the demo can show both sensors on the same jar, which is a nice comparison moment. If it is not, no loss.

## Results log

Fill this in as you go. Bring this log to the demo rehearsal.

| Test | Date and time | Result (pass or fail) | Numbers | Notes |
|---|---|---|---|---|
| 1. Wiring check | | | | |
| 2. Table tap, 10 cm | | | Peak height: | |
| 2. Table tap, 30 cm | | | Peak height: | |
| 2. Table tap, 1 m | | | Peak height: | |
| 3. Stem tap, 5 cm | | | Peak height: | |
| 3. Stem tap, 15 cm | | | Peak height: | |
| 3. Stem tap, 30 cm | | | Peak height: | |
| 4. Scratch, 10 cm | | | Impulses visible: yes or no | |
| 4. Scratch, 5 cm | | | Impulses visible: yes or no | |
| 5. Air-mic control | | | Piezo to air-mic ratio: | |
| 6. No-insect baseline | | | Impulses per minute: | |
| 7. Mealworm in soil | | | Impulses per minute: | |
| 8. Jar wall piezo | | | Impulses per minute: | |

## What to do with the results

- If Tests 1 to 6 pass: the module works. The demo shows the tap test, the scratch test, and the air-mic control live on stage. These three moments prove the sensing channel.
- If Test 7 passes: add the mealworm-in-soil moment to the demo. This is the headline moment. Record a backup clip.
- If Test 7 fails: the demo still works with Tests 3, 4, and 5. The honest stage line is in Test 7 above.
- If Tests 3 or 4 fail: the mounting or the connection is bad. Fix it. If it still fails after 2 hours total on this module, CUT the module and focus on the jar and wingbeat modes.

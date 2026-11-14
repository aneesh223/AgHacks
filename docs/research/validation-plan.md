# BiteCount validation plan: what to measure, how, and what to report

Precision and Digital Agriculture Hackathon, UIUC, Nov 13 to 15, 2026. Plant Track, Challenge 2.

This plan defines every number the team must report on Sunday, the exact method for producing each number, and the rules that prevent the team from fooling itself. Follow it in order. If a step cannot be completed, report "not measured" for that number. Never invent a number to fill a gap.

No em dashes are used anywhere in this file.

## The five rules

1. Split by recording session, jar, or plant, never by random rows. Random row splits leak. A wingbeat clip from the same recording session as a training clip is not a test clip. A 10-minute window from the same jar as a training window is not a test window. A plant measurement from the same plant as a training measurement is not a test measurement. Grouped splits only.

2. The test set is touched once. Tune thresholds, pick features, and select models on the validation split. When the model is frozen, run it once on the test split and report that number. If the number is bad, report the bad number. Do not re-tune on the test set.

3. Every number carries its n. No accuracy without a sample size. No rate without a time window. No mean without a range. A number without n is not a result, it is a rumor.

4. The control is always on. Every jar experiment runs an identical control jar with no insects, recorded for the same duration, in the same box, at the same time. Every wingbeat test includes a noise class (silence, fan noise, handling noise) so the classifier must reject non-insect sounds, not just pick the closest species.

5. Report the bad numbers. If the forecaster ablation shows pest activity adds nothing, report zero. If the phone jar mode is 30 points behind A-SPIDS, report 30 points. A negative result reported honestly is worth more than a positive result the judges do not believe.

## Module 1: wingbeat classifier

Data: Wingbeats dataset from Kaggle (279,566 samples, 6 species, 0.625 seconds each at 8 kHz). Download Friday night. If the download fails, fall back to the UCR archive MosquitoSound version.

Preprocessing (record every parameter):

- Resample phone recordings (48 kHz) to 8 kHz to match the dataset, or resample the dataset to 16 kHz and train at 16 kHz. Pick one and record it. Do not mix sample rates.
- Feature: log-mel spectrogram. Record the FFT window size, hop length, number of mel bins, and frequency range. Recommended starting point from the literature: 64 mel bins, 25 ms window, 10 ms hop.
- Augmentation, if used: record exactly what was applied (noise injection level, time shift range, SpecAugment parameters). Augmentation tuned on validation only.

Split:

- Group by recording session if session IDs are available. If not available, group by the file ID prefix. If neither is available, split by stratified random sampling and label the split as "random, session grouping not available" on the validation slide. The team must state which split was used.
- Train 70 percent, validation 15 percent, test 15 percent. Stratify by species.

Model:

- Baseline first: a small CNN on log-mel spectrograms, or a fine-tune of a pretrained audio model. Record the architecture, the number of parameters, the pretrained weights used (if any), the optimizer, the learning rate, the batch size, and the number of epochs.
- Train on the training split. Tune on the validation split. Freeze the model. Run once on the test split.

Report:

- Overall accuracy on the test split, with n (number of test clips) and a 95 percent confidence interval (Wilson interval for a proportion).
- Per-class F1 score for all six species, in a table. Report the worst class, not just the average.
- Confusion matrix, 6 by 6, on the test split. Show it on the validation slide or in the appendix.
- Noise rejection: accuracy on a noise-only test set (silence, fan noise, handling noise, human speech). Report the false positive rate: what fraction of noise clips were classified as a mosquito species. Target: under 5 percent. If it is higher, report it.
- On-device inference time: mean and range over at least 100 clips, timed on the iPhone 17 Pro Max. Report in milliseconds per clip.
- Phone re-recording test: play 50 Wingbeats test clips through a speaker, re-record with the phone in the demo room, classify the re-recordings, and report the accuracy drop versus the direct-file accuracy. This number measures the speaker-plus-room-plus-mic domain gap. It is the most honest number in the wingbeat module. If the drop is large (over 10 points), say so on stage and explain why.

Comparison to literature (for the validation slide):

- WbNet 89.9 percent, ResNet-9 95.37 percent, BiLSTM 96.85 percent, all on Wingbeats. MEASURED Nov 13: our number is 73.9 percent ensemble accuracy on HumBugDB (6-class, grouped by recording, n=3,452). Note the dataset differs (HumBugDB acoustic vs Wingbeats opto-acoustic), so the comparison is context, not head-to-head. On stage say "below the published range, because our model is smaller and runs on-device, and because our test split groups by recording."

## Module 2: jar impulse counter

Data: the team's own mealworm jar recordings from Friday night, plus the ASPID dataset from Kaggle (about 37 hours, three species, four materials, including controls). ASPID is the primary external validation set. BugByte (95 recordings, about 23 minutes) is a secondary check only.

Recording protocol (Friday night, record every parameter):

- Jar: glass or plastic, record the volume and the material. Grain: record the type (oats, wheat, rice, corn) and the mass. Mealworms: record the count, the approximate mass, and the source (pet store name). Control jar: identical jar, identical grain, no insects.
- Box: towel-lined cardboard box, record the dimensions and the lining. Phone position: record the distance from the phone microphone to the jar, and whether the phone is inside or outside the box. If the phone is outside the box, record the box opening size.
- Recording: Wide Spectrum mode or AVAudioSession measurement mode. Never Voice Isolation mode. Record the sample rate (48 kHz), the bit depth, and the recording app used.
- Duration: at least 60 minutes per jar, recorded in 10-minute windows, with timestamps. Record the room temperature and a note on ambient noise (quiet room, people talking, HVAC on or off).

Detection algorithm (record every parameter):

- Frequency band: 1565 to 6000 Hz, from the A-SPIDS NSPA optimization. Band-pass filter the audio to this range before counting.
- Impulse detection: threshold on the short-time energy envelope. Record the threshold value and how it was set (fixed value, or adaptive from the control jar noise floor). Recommended: set the threshold from the control jar's noise floor, at mean plus 3 standard deviations of the control envelope, computed on validation data only.
- Burst criterion: count a detection only when at least 6 impulses occur within a 500 ms window (Mankin burst definition: 6 to 200 impulses, trains separated by under 500 ms). Isolated impulses are discarded as noise. Record the burst parameters.
- Output: impulses per minute and bursts per minute, computed per 10-minute window.

Validation:

- Split by jar and by time window: train the threshold on the first 30 minutes of recording, test on the last 30 minutes. Never tune the threshold on the test windows.
- Report: mean impulses per minute and bursts per minute for the infested jar and the control jar, each with the range across 10-minute windows and the number of windows.
- Report: detection accuracy as a binary classification (infested window vs control window) across all 10-minute windows, with n (number of windows), sensitivity (fraction of infested windows correctly detected), and specificity (fraction of control windows correctly classified as clean). Report the false positive rate on control windows explicitly.
- Report: the dose-response check, if time allows. Record jars with 5, 15, and 30 mealworms and test whether the impulse rate increases with count. A dose-response is the strongest evidence the counter measures insects and not noise. If the rate does not increase with count, report that.
- ASPID validation: run the same impulse counter on ASPID recordings of Tenebrio molitor in the same material the team used, and report the detection accuracy on ASPID. Compare to the A-SPIDS published result (99.4 percent at 80 dBA, 100 percent with zero false alarms at over 100 dBA). Report the gap. The gap is a result.

Comparison table (for the validation slide):

- A-SPIDS (piezo array, engineered chamber): 99.4 percent at 80 dBA, 100 percent at over 100 dBA.
- BiteCount phone (air mic, towel box): [X] percent, n = [Q] windows, ambient noise [describe].
- The gap: [G] percentage points. The team's sentence: "The phone is [G] points behind the dedicated instrument, and it costs nothing."

## Module 3: stem clip (stretch goal, 2-hour time box)

If the stem clip is built, it must pass this validation before it appears in the demo:

- Connect the piezo disc to the phone through a USB-C audio interface or TRRS adapter. Record the interface used and whether a preamplifier was needed.
- Clip the disc to a potted plant stem. Tap the stem at a known distance from the disc and confirm the tap is visible in the recording. Record the tap distance and the signal amplitude.
- Record 10 minutes of baseline (no insects, no tapping) and 10 minutes with the plant stem gently vibrated (finger tap on the pot, not on the disc). Confirm the sensor responds to vibration through the plant and not only to direct contact with the disc.
- If mealworms are placed in the soil of the potted plant, record 30 minutes and check for impulse activity above baseline. This is exploratory. Do not report a detection claim from one 30-minute recording.

Success criterion: the sensor produces a visible, repeatable signal from stem vibration, with a signal-to-noise ratio the team can state. If this criterion is not met within the 2-hour time box, cut the module. Do not show the stem clip on stage if it produced no data.

## Module 4: greenhouse performance forecaster (Plant 2 core)

Data: organizer-provided greenhouse data (climate, control, weather, plant measurements, RGB-D). Explore Friday night at 9 pm when hacking begins. Record the number of samples, the number of greenhouses or benches, the time range, the target variable (yield, growth rate, or whatever the organizers provide), and the missing data rate.

Model:

- Baseline first: gradient boosting (XGBoost or LightGBM) on climate and control features only. This is the climate-only baseline. Record the features used, the hyperparameters, and the training time.
- Second model: climate plus plant measurements plus RGB-D traits. Record what the RGB-D traits are and how they were extracted.
- Third model (the BiteCount addition): climate plus plant measurements plus RGB-D plus pest activity. The pest activity feature comes from the organizer data if it contains pest records, or from the team's own acoustic monitoring if the organizers provided pest labels, or from a simulated pest activity variable clearly labeled as simulated. If no pest data exists in the organizer set, the team must say so and must not invent a pest feature. A simulated pest feature is allowed only if it is labeled "simulated, for pipeline demonstration" on every slide where it appears.

Split:

- Group by greenhouse, bench, or plant, never by random rows. If the data is a time series, split by time (train on earlier weeks, test on later weeks). Record the split rule.

Report:

- Held-out MAPE (mean absolute percentage error) on incremental yield or the target variable, for each of the three models, with n (number of held-out samples) and a 95 percent confidence interval (bootstrap).
- The ablation table: climate-only MAPE, climate plus plant plus RGB-D MAPE, climate plus plant plus RGB-D plus pest MAPE. The delta between the second and third models is the measured value of the acoustic layer. If the delta is zero or negative, report zero or negative. A zero ablation is a publishable result: it means the acoustic layer does not improve the forecast on this data.
- Feature importance: top 10 features by importance, with the pest activity feature's rank stated. If pest activity ranks last, say so.
- Runtime: training time and inference time per prediction, recorded.

Do not report: cumulative R2 near 1.0 as accuracy. Report incremental-yield MAPE on a held-out split. Cumulative yield is autocorrelated and inflates R2.

## Module 5: decision card and dollar math

The decision card outputs: spray this zone, skip that zone, release biocontrol here, scout this zone first. The dollar figure on the card is computed, not measured. The computation must be shown:

- Spray cost per acre (or per bench) for the greenhouse's crop: [source, published figure or organizer data].
- Savings rate applied: [X] percent fewer sprays, from the published IPM literature (lettuce 25 to 40 percent, Florida vegetables 95 dollars per acre saved).
- Projected saving: spray cost times savings rate, equals [D] dollars per acre.
- Label on the card: "Illustrative projection from published IPM savings data. Not a measured result from this deployment."

The team must not present the projected saving as a measured saving. The judge will ask "did you measure that?" and the answer is "No. It is a projection from published data, and the slide says so."

## Sunday morning validation run (checklist)

Run in this order, starting at 8 am Sunday. Record every number in the honesty slide numbers table.

1. Freeze all models. No more training after 8 am.
2. Run the wingbeat classifier once on the held-out test set. Record accuracy, per-class F1, confusion matrix, noise rejection rate, and inference time.
3. Run the phone re-recording test: 50 Wingbeats clips through the speaker, re-recorded, classified. Record the accuracy drop.
4. Run the jar counter on the held-out time windows. Record infested rate, control rate, detection accuracy, sensitivity, specificity, false positive rate.
5. Run the jar counter on ASPID Tenebrio molitor recordings. Record the detection accuracy and the gap to A-SPIDS.
6. Run the forecaster on the held-out organizer split. Record MAPE for all three models, the ablation delta, and feature importance.
7. Measure phone battery: start a continuous recording and inference session, record the time to 20 percent battery. Report the measured hours, not an estimate.
8. Fill in every bracket in the honesty slide numbers table. Any cell that cannot be filled gets "Not measured."
9. Rehearse the demo twice with the final numbers on the slides.
10. Record backup video of every live moment (jar counter, wingbeat classification, stem clip if built). Label each clip with the date, time, and "recorded backup."

## What to do if a number is bad

- Wingbeat accuracy IS below 80 percent (measured 73.9 percent ensemble, Nov 13): report it, and say "below the published 89 to 97 percent range, because our model is smaller and runs on-device, and because our test split groups by recording." Do not re-tune on the test set to push it up.
- If the jar counter's false positive rate on the control jar is above 10 percent: report it, raise the threshold on the validation data, re-run on the test windows once, and report the new number. If it is still above 10 percent, report it and say "the phone air mic in a towel box has a higher false positive rate than the A-SPIDS piezo system, and the control jar is how we detect it."
- If the forecaster ablation is zero or negative: report zero. Say "on this organizer dataset, pest activity did not improve the forecast beyond climate and plant data. That is a real finding. It means the acoustic layer's value is in the decision, not in the forecast." Do not hide a zero ablation. A judge who finds it later will trust nothing else.
- If the stem clip does not work: cut it. Say "the stem clip was cut for time" on stage. Do not show a photo of a piezo disc and imply it produced data.
- If the phone battery dies during the demo: have a charger on stage and a second phone with the same app installed. Pre-recorded backup video covers the rest.

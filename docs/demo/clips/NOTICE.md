# Demo clips

Two short recorded clips for the demo video and for bench tests of the laptop
trigger and the phone's Listen tab. They are recorded playback, never a live
animal: every caption and description says "a recorded clip played from a
speaker". They are the only audio files in git besides the check fixtures;
the training recordings stay out of git (see `python/pest_audio/multiclass/sources.json`
and the fetch scripts for how to get them).

| File | Class | Source | Licence | Length |
|---|---|---|---|---|
| `cricket.wav` | Cricket (first choice) | iNaturalist observation 310379520, https://www.inaturalist.org/observations/310379520 | CC0 1.0, no rights reserved, https://creativecommons.org/publicdomain/zero/1.0/ | 7.3 s (COMPUTED) |
| `cicada.wav` | Cicada (backup) | iNaturalist observation 388337544, (c) Mary, some rights reserved, https://www.inaturalist.org/observations/388337544 | CC BY 4.0, https://creativecommons.org/licenses/by/4.0/ | 9.0 s (COMPUTED) |

Changes made to both: excerpted around the loudest part, resampled to 48 kHz
mono, peak set to 0.5 of full scale (DESIGN), saved as 16 bit PCM.

Credit lines for the video description and end card:

- Cricket recording: iNaturalist observation 310379520, CC0 1.0.
- Cicada recording: (c) Mary, some rights reserved (CC BY), iNaturalist
  observation 388337544, licensed under CC BY 4.0; excerpted and resampled.
  This credit is required whenever the cicada clip is used.

Both recordings are in the classifier's held-out test split, so a correct name
on playback is a demo, not a new measurement.

Bench result (COMPUTED, one indoor take each on one Mac, speaker to air to a
USB microphone, scored with the Python reference of the app pipeline, not the
phone): cricket named at 0.992 and cicada at 0.980, 2 of 2 windows each.
Outdoors and on the phone microphone it is UNTESTED.

## Playing them

The clips are short. Loop them so the sound is continuous through the approach
and the 10 s recording:

```bash
python3 tools/demo/loop_clip.py docs/demo/clips/cricket.wav 60 /private/tmp/cricket_60s.wav
afplay /private/tmp/cricket_60s.wav
```

A 60 s request gives 65.5 s for cricket and 63.0 s for cicada (whole repeats,
COMPUTED). `afplay` plays from the laptop, which also hosts the trigger
microphone; for the shoot, AirDrop the looped file to the speaker phone and keep
a copy outside `/private/tmp`, which a reboot empties.

Or put the clip on a phone and set the player to repeat one track.

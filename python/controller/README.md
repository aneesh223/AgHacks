# python/controller: laptop controller (PROPOSED contract, UNTESTED on hardware)

Owner: Aneesh (software). The laptop side of the decision lights and the
sound-seeking loop. Interface: [docs/INTERFACES.md](../../docs/INTERFACES.md)
(PROPOSED, not agreed until the team accepts the PR). Vectors:
[docs/interfaces/serial_vectors.json](../../docs/interfaces/serial_vectors.json).

What it does:

- Owns the Mega serial port (pyserial, `exclusive=True`, 115200 8N1,
  DESIGN). Sends one token per line: `TREAT`, `HOLD`, `STOP`, `PING`.
  `PING` every 250 ms; the decision on change and every 1000 ms (DESIGN).
  After opening or reopening the port it sends nothing until the Mega's
  boot reply or 3 s (DESIGN), and holds the machine in HOLD meanwhile.
  Teleop also sends nothing during this wait; motors must boot halted.
- Reads every Mega line. Decision replies use this package's parser;
  sonar and heartbeat go through `firmware/arduino/bridge.py`
  `handle_line` (imported read-only, guarded) and are logged to
  `--log-dir` as `mega-*.jsonl` (ignored by git).
- Tails the pose receiver's `<run_id>.jsonl` for the Brain phone. Binds
  no socket.
- Reads a bearing feed (no direction finding here) and a mono audio
  trigger (1.5 to 6 kHz band energy, DESIGN).
- State machine SEARCH, TRIGGERED, APPROACH, ARRIVED, HOLD. Anything
  stale, missing, malformed, or non-finite means HOLD. TREAT goes to the
  Mega only in ARRIVED with every input fresh and the gate saying TREAT.
- Legacy approach commands with `--enable-drive` are only printed. Serial
  keyboard drive additionally requires `--teleop`, as proposed below.

Faults: a rejected record clears that input at once (HOLD that tick).
A phone record that arrives late (its `t_mono` lags the laptop clock by
more than the best case seen this run) counts as that much older, so a
backlog goes stale and HOLDs; see docs/INTERFACES.md section 3.
Any component error in a tick (feed, audio, trigger, serial read or
write) is counted, printed once per 5 s (DESIGN), and forces HOLD; the
loop keeps running and a failed serial port is reopened at most once per
1.0 s (DESIGN). A Mega that has sent lines and then goes silent for 2.0 s
(DESIGN, the stale limit) with the port still open gets the same reopen, with
one warning line: a Mega that reset in the middle of a run is otherwise held in
its bootloader by the controller's own `PING` and never runs its sketch again
(docs/INTERFACES.md section 1, Link). The reopen resets the board and the
3 s boot wait keeps the laptop silent. SYNTHETIC tests only
(`tests/test_mega_reset.py`, a model of the stock bootloader); UNTESTED on
hardware. SIGTERM and SIGHUP send HOLD before exit.

Security: the bearing and gate files are unauthenticated input. They
must be owned by you and not writable by group or others (the
controller refuses them otherwise); `target_id` is not checked (DEMO).

Nothing here has run against the real Mega, phone, or microphone; those
results are UNTESTED. Every simulated run is SYNTHETIC. A gate decision
from `--demo-gate` (phone heuristic `sigma_m`) is DEMO, never an eval
number. It carries no position uncertainty information: with
multiplier 1.0 it says TREAT up to sigma_m 2.043 m (COMPUTED), but the
phone recommends `stop` (HOLD here) from 0.50 m (DESIGN), so every
health record that passes gives TREAT unless GPS is quarantined (HOLD)
or two or more sources are (STOP). The frozen evaluation's multiplier
5.15 (DESIGN) would allow TREAT only up to 0.397 m (COMPUTED). See
docs/INTERFACES.md section 2.

## Commands (from the repo root)

Unit tests (no pyserial, no sounddevice, no hardware, no wall clock):

```bash
(cd python/controller && ../../.venv/bin/python -m unittest discover -s tests -v)
```

Contract check against the SYNTHETIC FakeMega (exit 0 on pass):

```bash
.venv/bin/python python/controller/contract_check.py
```

Contract check against the real Mega (UNTESTED until someone watches the
LEDs; needs `.venv/bin/python -m pip install pyserial`, which is already
in requirements.txt; close the Arduino Serial Monitor and bridge.py
first). The current sketch reads no serial input, so expect every host
check to fail until the sketch implements the contract:

```bash
.venv/bin/python python/controller/contract_check.py --port /dev/cu.usbmodem1101
```

SYNTHETIC end to end run on fakes and a FakeClock (finishes at once):

```bash
.venv/bin/python python/controller/run.py --simulate --seconds 20
```

Live run (UNTESTED). Start the pose receiver first; pass the Brain
phone's run id:

```bash
.venv/bin/python python/controller/run.py --port /dev/cu.usbmodem1101 --run-id <brain run id> --bearing-file /path/bearing.jsonl --demo-gate
```

Without `--port` it refuses to run live. Without a bearing feed it can
reach TRIGGERED but never APPROACH. Without a gate feed (`--gate-file` or
`--demo-gate`) it never reaches ARRIVED, so it never sends TREAT.

Before a live run (UNTESTED operator notes):

- A live `run.py` always opens the laptop microphone, so it needs
  `.venv/bin/python -m pip install sounddevice`, which is not in
  `requirements.txt`; without it the live run exits with that hint.
- If macOS denies the terminal microphone permission the input is
  silence, which counts as stale audio: the controller HOLDs forever.
  Grant it in System Settings, Privacy and Security, Microphone.
- Every Start tap on the phone creates a new run id and a new
  `<run_id>.jsonl`; restart the controller with the new `--run-id`.
- `apps/ios/receiver.py` writes to `./pocketnav-runs` relative to where
  it was started. The controller's default `--receiver-dir` is
  `apps/ios/pocketnav-runs`, so start the receiver from `apps/ios` or
  pass `--receiver-dir`.
- Nothing in the repository produces a bearing feed or a `--gate-file`
  yet. A live run reaches ARRIVED only with a hand-written bearing file
  (`--bearing-file`, owned by you and not group or world writable) plus
  `--demo-gate`.

Microphone trigger bench check (UNTESTED; needs
`.venv/bin/python -m pip install sounddevice`, deliberately not in
requirements.txt):

```bash
.venv/bin/python python/controller/try_mic.py --seconds 20
.venv/bin/python python/controller/try_mic.py --synthetic --seconds 5
```

`--device` takes a sounddevice index (`--device 0`) or part of a device
name; list them with `.venv/bin/python -m sounddevice`. Frames captured in
the first 0.25 s after the stream opens are dropped before the trigger sees
them (`--warmup`, DESIGN), because the MacBook Air built-in microphone gave 4
digital zero frames there (COMPUTED, one diagnostic, Sat Nov 14). The summary line reports
how many were dropped and how many reached the trigger. If silent frames
equal frames processed (about 618 in 20 s), macOS is blocking the
microphone: allow the terminal app in System Settings, Privacy and Security,
Microphone, then quit and reopen it.

## PROPOSED classifier confirmation of the trigger (opt in, UNTESTED live)

Why: the band energy trigger also fires on room noise (TRUTH.md, Gate G5), and
without a bearing feed TRIGGERED never ends, so one false trigger ends a take.
`--confirm-classifier` on `run.py` or `try_mic.py` checks each trigger with
the 21 class sound model (`pest-sound-m3`, the committed
`apps/ios/Models/PestSound.mlpackage`) run through the Python reference of the
app pipeline (`python/pest_audio/multiclass/reference.py`). Without the flag
nothing changes: the default `--simulate` serial bytes are pinned by sha256 to
`main` in `tests/test_confirm.py`.

- The trigger still moves SEARCH to TRIGGERED at once; the stop stays immediate.
- The controller collects the next 5.0 s (DESIGN, one model window) of audio
  after the trigger frame and classifies it on a worker thread; the loop only
  polls for the result. Until a result, TRIGGERED cannot move on to APPROACH,
  ARRIVED or TREAT.
- CONFIRMED: the model's own frozen abstain rule names a class on the target
  allowlist. The default is the insect classes the model names: cricket,
  cicada, katydid, grasshopper and flying insect buzz. `--confirm-labels
  cricket,cicada` narrows it; it accepts only labels in `PestSoundLabels.json`
  and never deer or wild boar, and a bad list exits before any port opens.
  The controller stays TRIGGERED and may approach on a bearing.
- A second window, only for `below_threshold`: one more 5.0 s window is
  classified (a `SECOND_WINDOW` line and record); either window naming a
  target confirms. Worst case wait from the trigger is 2 x (5.0 + 2.0) s
  (DESIGN) plus one loop tick.
- NOT CONFIRMED, back to SEARCH: No call for any other reason, any other
  named class (`not_a_target:<label>`, for example human speech, coyote or
  starling), a classifier error, a busy worker, a hole of more than 0.25 s
  (DESIGN) in the window audio, or no result 2.0 s (DESIGN) after the window
  (a result found later, even one that finished during a loop stall, is a
  timeout). With `--teleop` the release only changes the state: the drive
  latch still needs the operator's resume key.
- Hold off after a release: for 10 s (DESIGN) a sound that is still on does
  not retrigger, and a new trigger event counts only after 1.0 s (DESIGN)
  without a persistent above-ratio frame; reported once with a `HOLDOFF`
  line. Cost: a real call that starts during continuous noise, or within
  1.0 s of intermittent noise, waits until the hold off ends (the trigger
  cannot re-arm in continuous noise), so it can be picked up up to 10 s late.
- The hold off only withholds the SEARCH to TRIGGERED input; HOLD and the
  resume checks see the unsuppressed trigger. With `--teleop` it never
  applies while the drive is unlatched, and an accepted resume ends it, so
  the flag never makes the base stop on sound later than without it. Tests
  `TestTeleopStopNeverLater` compare the drive tokens tick by tick with and
  without the flag (the review's staccato sequence and 12 random SYNTHETIC
  audio and key sequences); this is SYNTHETIC, not a motor result.
- `--confirm-labels` accepts only labels whose kind is animal in the labels
  file; the frozen abstain threshold must lie in 0.5 to 0.99 (DESIGN sanity
  bounds), otherwise the labels file is refused before any port opens.
- Stale or silent audio during the window means HOLD as before and cancels
  the window; a late result is ignored. A second trigger during the window
  starts no second classification (counted as `ignored_triggers`).
- One console line and one `classifier_confirm` log record per result (name,
  percent, reason, window length, inference time), labelled UNTESTED live and
  SYNTHETIC in simulation; a count summary on exit. Records and lines are
  written at the end of the tick, after every serial write, so a slow disk
  cannot delay a decision.

```bash
.venv/bin/python -m pip install coremltools==9.0   # optional, macOS only, not in requirements.txt
.venv/bin/python python/controller/try_mic.py --seconds 30 --confirm-classifier
.venv/bin/python python/controller/run.py --port DEVICE --run-id BRAIN_RUN_ID --confirm-classifier
.venv/bin/python python/controller/run.py --simulate --confirm-classifier
.venv/bin/python python/controller/try_mic.py --seconds 30 --confirm-classifier --confirm-labels cricket,cicada
```

Without coremltools or the package, `--confirm-classifier` exits with a
message before any port or microphone is opened; so does a malformed labels
file, which is checked before coremltools is imported. `--simulate` uses a
SYNTHETIC fake classifier that names every window Cricket; it shows the
plumbing, not the model. UNTESTED: the live microphone, outdoors (wind),
and the phone; whether the model confirms a real call through a laptop
microphone is UNMEASURED.

## PROPOSED manual drive bench (UNTESTED on hardware)

`run.py --teleop` (next section) only drives while the whole chain is healthy:
phone pose and health fresh, the microphone alive, the Mega replying, the
machine in SEARCH, and it stops and latches on every sound trigger. That is the
demo behaviour. For the first power on, for wiring checks and as the fallback
when that chain is not healthy, `drive_bench.py` is keys to drive tokens and
nothing else. It needs pyserial only: no phone, no microphone, no state
machine.

```bash
.venv/bin/python python/controller/drive_bench.py --port DEVICE
```

- Keys: `r` arm, then `w` forward, `s` back, `a` left, `d` right, space halt
  (arm again with `r`), `q` quit. Hold a key
  to keep moving: the terminal's key repeat feeds it. With a long repeat delay
  the motion pauses once, about 0.3 s after the key goes down, until the repeat
  starts (ASSUMED 0.45 s delay: 0.30 s run, 0.16 s halt, then continuous); set
  Key Repeat fast and Delay Until Repeat short in the keyboard settings.
- It waits 3.0 s (DESIGN) or for the Mega boot reply before it sends anything;
  keys pressed during that wait do not arm. It never sends `TREAT`, `HOLD`,
  `STOP` or `PING`.
- What stops the base from this side (all DESIGN): space, releasing the key
  (0.3 s), a loop stall over 150 ms (also a laptop that slept), more than 8
  keys in one read (a paste), 10 s armed without a motion key, a Mega restart
  (a boot reply mid run), 1.0 s without any line from the Mega, any keyboard or
  serial fault, `q`, Ctrl-C and the terminal closing. A sound, a stale phone
  feed or a controller HOLD do NOT stop it in this tool.
- When a Mega that has sent lines goes silent for 1.0 s the bench also closes
  and reopens the port and sends nothing for the 3.0 s boot wait (both
  DESIGN). A Mega that reset in the
  middle of a run (reset button, a brownout when the motors start) is otherwise
  held in its bootloader by the tokens the bench keeps sending, `HALT`
  included, and never prints a boot reply; the reopen resets it (ASSUMED stock
  Mega 2560 bootloader; SYNTHETIC tests and one pseudo terminal run, UNTESTED on
  hardware). Arm again with `r` after the boot reply. If the port cannot be
  reopened the run ends as a serial fault. Pressing the reset button while a
  tool is running does not bring the Mega back any sooner than that.
- If the program is killed outright or the laptop dies, nothing here can send
  `HALT`: only the Mega's own 500 ms deadman stops the motors, and it exists
  only if the drive sketch is the one on the board. Check it before the base
  touches the ground (first power on, below).
- Close every other reader of the port first (the Arduino Serial Monitor,
  `firmware/arduino/bridge.py`): a second reader takes part of the Mega's
  lines and the bench then reports missing replies.
- Each status line shows what the keys ask for and what the Mega last
  confirmed (`keys=FWD ... mega=FWD(cmd)`). Every token, `HALT` included, is
  answered by the Mega, so when no matching reply is fresh within 0.5 s
  (DESIGN) it says so and the line reads `mega=no reply`: an old sketch, the
  wrong port or a pulled cable. If the Mega still reports a motion state after
  `HALT` it repeats `THE MEGA STILL REPORTS ... AFTER HALT` every second: use
  the battery switch.
- Exit code 0 after `q` or Ctrl-C, 1 after a keyboard or serial fault, 2 when
  it could not start. The last line says whether the final `HALT` was written.

First power on, in this order, wheels off the ground, a hand on the battery
switch (all UNTESTED on hardware until someone does it and records it):

1. `.venv/bin/python python/controller/contract_check.py --port DEVICE --group drive`
   must pass on the real board: it proves the sketch answers drive tokens and
   has the deadman. It sees replies only, never pins, and it times the deadman
   for `FWD` and `BACK`; the stops from `LEFT` and `RIGHT` are checked at pin
   level by the native check (`firmware/arduino/tests/run_native_checks.sh`,
   no board involved).
2. `drive_bench.py --port DEVICE`: `r`, then each key in turn. Each wheel must
   turn the way the key says; if a side runs backward, flip its invert flag in
   the sketch's config block and upload again. On the MOSFET low side variant
   (`LOWSIDE_MOSFET` true) there is no reverse: `s` (`BACK`) only stops, `a`
   and `d` pivot on one wheel, and the invert flags do nothing.
3. Hold `w` and release: the wheels stop. Hold `w` and press space: they stop
   and stay stopped until `r`.
4. Hold `w` and pull the USB cable: the wheels stop, within about 0.5 s by the
   deadman if the Mega has its own power; if it is fed only by USB the pull
   removes its power instead and this step does not show the deadman (firmware
   README safety note 9). Step 5 shows it on any power arrangement. The bench
   either ends with a serial fault or says the Mega went
   silent, is disarmed and tries to reopen the port; plug the cable back and
   start the bench again if it ended.
5. Hold `w` and, from a second terminal, `kill -9` the bench: the wheels stop
   within about 0.5 s. Only then put the base on the ground.

Evidence: 45 SYNTHETIC tests on a fake clock and FakeMega (21 of 21
deliberately broken versions of the tool fail them, COMPUTED), a Codex CLI
review in four passes (two P1 and six P2, fixed) and an independent adversarial review (no
way found to get a motion token sent wrongly; four P2 fixed), and runs through
a real serial device on one Mac against the Python FakeMega behind a pseudo
terminal: arm, forward, left, right, release halts after 0.3 s, space disarms,
Ctrl-C, SIGTERM, SIGHUP, Ctrl-Z, Ctrl-backslash and a closed terminal all end
with `HALT` (COMPUTED). A real board and real motors are UNTESTED.

## PROPOSED laptop keyboard drive (UNTESTED on hardware)

A motor base is reported in hand. No motor, microphone stop, serial drive,
or physical deadman behavior has been observed. Firmware is another owner's
work and must implement the proposed drive tokens and independent status
reply in [the contract](../../docs/INTERFACES.md). All timings here are DESIGN.
Tests and fake motor states are SYNTHETIC, never physical validation.

From a terminal, with the phone receiver already running (UNTESTED):

```bash
.venv/bin/python python/controller/run.py --teleop --enable-drive --port DEVICE --run-id BRAIN_RUN_ID
```

Keyboard rehearsal on SYNTHETIC devices (paced for human input):

```bash
.venv/bin/python python/controller/run.py --simulate --teleop --enable-drive
```

The teleop rehearsal has a SYNTHETIC sound from 4 s through 6 s, then quiet
background audio. Resume after 7.1 s (DESIGN rehearsal cue): press `r`,
then press a motion key separately. The printed `t=` is simulation time and
can lag the wall clock (about 1.1 s by t=9 in one run, COMPUTED); press `r`
after the printed time passes 7.1 s, and again if it prints `resume refused`. The decision-only simulation is unchanged.

Keys: `w` forward, `s` back, `a` left, `d` right, space halt, `r` resume.
The motion keys send `FWD`, `BACK`, `LEFT`, `RIGHT` and space sends `HALT`;
the key list is printed when teleop starts and in `run.py --help`. `BACK`
follows every rule `FWD` does, and changing direction sends the new token at
once, with no `HALT` in between. Before `BACK` existed `s` was an unmapped key
and halted; it now reverses. Press `r`
once SEARCH is healthy before driving. Motion needs terminal repeat events;
release is inferred after 300 ms without a motion key event. Before the demo,
set macOS System Settings, Keyboard: Key Repeat fastest and Delay Until Repeat
shortest. The initial repeat delay can still exceed the freshness window and
cause residual start stutter (ASSUMED macOS delay 0.375 to 0.45 s); test on the
demo laptop. The freshness window stays 300 ms. A keyboard poll gap over
150 ms (DESIGN) discards a nonempty batch, halts and latches, including any
queued `r`, and prints a rate-limited reason. An empty late poll expires
motion without latching, so a fresh motion key can drive again.
Tokens repeat every 100 ms; firmware
must halt after 500 ms without a valid drive token, boot halted, and halt
on malformed lines. `STOP` retains its gate meaning. Space wins over motion
queued in the same keyboard read and latches until resume.
No drive token is sent without `--teleop`.
The original NO MOTOR BASE warning is retained for legacy `--enable-drive`.

Sound triggers and all non-SEARCH states or component errors halt and latch
out motion. A Mega boot reply in the middle of a run (the board restarted, for
example a brownout when the motors start) does the same and prints `the Mega
restarted` once: a held key does not move the base again until `r`
(SYNTHETIC test `test_mega_reset.py`, UNTESTED on hardware). Resume needs 1.0 s (DESIGN) without above-ratio frames meeting
the trigger's configured persistence, and fresh
inputs, after leaving HOLD. Then `r` abandons the sound target and requests
SEARCH; a motion key in a later keyboard batch can drive. `rw` only resumes
and halts. Refused resumes print a reason at most once per 5.0 s.
Keyboard loss requires a restart. Exit, SIGTERM, SIGHUP, SIGTSTP (Ctrl-Z),
SIGQUIT (Ctrl-backslash), interrupts and errors attempt HALT before
closing serial, except microphone startup failure during the boot wait,
which writes nothing. Unavailable serial cannot deliver HALT; the device deadman
and a person within reach of the base power switch are required. No claim
about a real base stopping is made. POSIX terminal required; non-terminal
stdin is refused. The loop period is capped for teleop (50 ms, DESIGN);
it also wakes at the next drive deadline, or waits one tick after a failed
drive write before retrying. Printed drive tokens are requested
commands, not measured motor state.

Independent contract groups (SYNTHETIC without `--port`; UNTESTED with it):

```bash
.venv/bin/python python/controller/contract_check.py --group drive
.venv/bin/python python/controller/contract_check.py --group drive --port DEVICE   # commands motion: wheels on blocks, a person at the power switch
.venv/bin/python python/controller/contract_check.py --group decision --port DEVICE
```

The drive check sends motion tokens. Keep a person within reach of the
base power switch. A drive-only sketch can pass the drive group even if
it has no decision LEDs or decision replies, but it cannot move through
`run.py --teleop`. Teleop needs the sketch's decision protocol as well as
drive tokens: boot HOLD, command replies, decision watchdog, and ongoing
valid serial input. The laptop needs the Brain phone's fresh pose and healthy
health records through the receiver, plus live non-silent microphone audio
and microphone permission. All must pass the HOLD recovery before healthy
SEARCH and explicit resume allow movement. Bearing and gate feeds are not
needed for keyboard movement in SEARCH; they are needed for the sound approach
and arrival workflow. No extra drive-only runtime mode exists.

Default checks run both groups on fakes, only decision on a real port.
Real drive checks require explicit `--group drive` or `--group all`.
The drive group checks `BACK` like `FWD` (reply, deadman, bad line, `HALT`
wins) and reverses `FWD` to `BACK` and `BACK` to `FWD` with no `HALT` in
between; `back` and `BACKX` must be bad lines.
The first failed drive expectation attempts HALT and stops the group;
remaining checks are reported NOT RUN. The deadman limit is read from
`serial_vectors.json`. The check uses a DESIGN allowance of 25 ms before
the limit and 50 ms after it, timed from the motion send rather than its
reply: no deadman reply before 475 ms, HALT/deadman by 550 ms (DESIGN at the
current 500 ms limit). The late side covers the sketch reading the token up
to one sonar ping with no echo late (30 ms DESIGN timeout) plus reply delay;
a device 12 percent late fails (SYNTHETIC regression). None of this
establishes physical motor behavior.

## DESIGN values

| Value | Setting |
|---|---|
| Audio | 16 kHz mono, 512 sample frames (32 ms) |
| Trigger band | 1.5 to 6 kHz |
| Trigger ratio | band energy at least 4.0 times the rolling median background (last 32 quiet frames) |
| Persistence | 3 consecutive frames (96 ms); 8 background frames before arming; re-arm after 3 quiet frames; SEARCH also accepts a sound that is still on, so it recovers after a fault |
| Silence floor | frame RMS 1e-4 (float scale); silent frames never trigger and count as stale audio for HOLD |
| Bearing confidence | 0.6 minimum to approach or stay arrived |
| Turn deadband | 10 degrees: inside it, drive forward |
| Arrival | sonar valid and at most 50 cm |
| Staleness | pose 0.5 s, health 2.0 s, Mega 2.0 s, audio 1.0 s, bearing 1.0 s, sonar 0.5 s, gate 1.0 s; leave HOLD after 2.0 s all fresh |
| Reply disagreement | 0.5 s |
| Reply freshness while commanding TREAT | 1.5 s |
| Phone and file feed poll bound | 256 KiB and 1000 lines per poll |
| Warning rate limit | one stderr line per fault kind per 5.0 s |
| Phone record cap | 64 KiB |
| JSON nesting | at most 32 arrays or objects deep, checked before parsing (phone, bearing, gate, Mega lines) |

## Layout

- `controller/protocol.py` line grammar and strict Mega parser
- `controller/clock.py` injected clocks
- `controller/state_machine.py` pure step function
- `controller/feeds.py` receiver file tail, bearing and gate feeds
- `controller/serial_link.py` transports, capped reader, bridge integration
- `controller/audio.py` synthetic and mic sources, energy trigger
- `controller/confirm.py` PROPOSED opt in classifier confirmation of a trigger
- `controller/pest_classifier.py` the real classifier (Core ML plus reference.py)
- `controller/gate_adapter.py` DEMO gate from phone sigma
- `controller/fakes.py` FakeMega, SyntheticPhone, SimWorld (SYNTHETIC)
- `controller/contract.py` the shared contract checks
- `controller/runner.py` send schedule and tick loop
- `controller/teleop.py` terminal reader and PROPOSED keyboard drive latch
- `run.py`, `contract_check.py`, `try_mic.py` CLIs

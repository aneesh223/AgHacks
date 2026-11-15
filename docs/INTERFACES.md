# Interfaces: PROPOSED (not agreed; the team accepts it in the PR)

Owner of this draft: Aneesh (software). Hardware side: Aarush and Ansh.
Status: PROPOSED. Nothing here is agreed until the PR that adds it is
accepted. Once accepted, TRUTH.md "Interfaces" points here.

Every number in this file is a DESIGN value unless it says otherwise.
Nothing here has run on the real Mega: the hardware side is UNTESTED
until a person observes the LEDs and the serial lines.

Machine-readable vectors: [interfaces/serial_vectors.json](interfaces/serial_vectors.json).
The laptop controller tests (`python/controller/tests/`) and
`python/controller/contract_check.py` run those vectors against a
SYNTHETIC fake Mega today and against the real Mega with `--port`.

## 1. Laptop and Mega serial

### Link

- USB serial, 115200 baud (DESIGN, matches `mega_sonar.ino`), 8N1, no
  flow control.
- The laptop controller owns the port exclusively (pyserial
  `exclusive=True`). Do not run `firmware/arduino/bridge.py` against the
  same port at the same time.
- Opening the port resets the Mega (DTR). The laptop waits up to 3 s
  (DESIGN) for the boot reply before it sends anything that matters.
- A Mega that resets while the port stays open (reset button, a brownout
  when the motors start) does not come back by itself while the laptop
  keeps writing: the stock Mega 2560 bootloader (arduino:avr 1.8.8,
  `stk500v2`; ASSUMED to be on the Elegoo board) waits about 1 s (source
  comment, UNMEASURED) for a first byte, and once it has one it starts the
  sketch only after 9.0 s without any byte (COMPUTED from the shipped
  bootloader by two reviewers, UNTESTED on hardware). So when the Mega has
  sent lines and then none for 2.0 s (`run.py`, the stale limit) or 1.0 s
  (`drive_bench.py`), both DESIGN, the laptop closes and reopens the port,
  which resets the board, and sends nothing for the boot wait above. It
  repeats that once per boot wait for as long as the Mega stays silent.

### Laptop to Mega: fixed tokens, one per line

No JSON parsing on the Mega. Decision tokens (drive extension below):

| Line | Meaning |
|---|---|
| `TREAT` | Show TREAT. |
| `HOLD` | Show HOLD. |
| `STOP` | Show STOP. |
| `PING` | Keep the link alive. Never changes the state. No reply. |

Rules (DESIGN):

- Uppercase ASCII, exact whole-token match. No spaces, no trimming, no
  prefixes, no lowercase, one token per line.
- Terminator is LF (`\n`). One trailing CR before the LF is tolerated
  (`TREAT\r\n` is valid); two are not.
- Maximum line length is 16 bytes, counting every byte including the
  terminator. A longer line is discarded through the next LF and counts
  as one bad line. An unterminated run of bytes keeps being discarded
  until an LF arrives, so a token glued to garbage is lost with it.
- Anything else (empty line, NUL byte, non-ASCII byte, unknown token,
  JSON) is a bad line: the state does not change and the Mega replies
  with its current state and cause `bad_line`.
- Bad lines do not feed the watchdog.

Laptop send schedule (DESIGN): `PING` every 250 ms; the current
decision on every change and repeated every 1000 ms.

### PROPOSED keyboard drive extension (UNTESTED on hardware)

A motor base is reported in hand; nothing here has run on it. All values
in this subsection are DESIGN. Firmware implementation remains with its
owner. The laptop path and FakeMega checks are SYNTHETIC evidence only.

`FWD`, `BACK`, `LEFT`, `RIGHT`, `HALT` are additional host tokens with the same
ASCII grammar and length cap above. They operate only the motors. Gate
tokens retain their meanings: `STOP` is a gate decision, not motor HALT.
Gate tokens and `PING` neither change motors nor refresh the drive deadman;
drive tokens do not refresh the decision watchdog.

Meaning (DESIGN, UNTESTED on a base): `FWD` both sides forward, `BACK` both
sides reverse, `LEFT` spins in place (left side reverse, right side forward),
`RIGHT` is the mirror, `HALT` stops both sides. `BACK` was added Sat Nov 14
with the same deadman and reply format as the other drive tokens. A motion
token replaces the one before it: `FWD` to `BACK` and `BACK` to `FWD` need no
`HALT` in between, and each accepted token restarts the deadman.

Motors boot off (`HALT`), and the Mega discards every host byte that arrived
before its boot replies, so a line sent to a board that is still starting
cannot move it. No valid drive token for 500 ms halts them.
Any malformed line halts motors while preserving the existing decision
bad-line behavior. Discard an oversize line through LF; halt immediately
when overflow is known. `HALT` takes effect immediately and remains halted
until a subsequent valid motion token. There is no priority over future
commands; the laptop discards queued motion in any key batch containing space.
Space also latches laptop drive until explicit resume. During the Mega boot
wait the laptop sends nothing, including HALT; motors must boot halted.

The laptop repeats its current drive token every 100 ms, sends changes
immediately on the control tick, and treats a motion key as released after
300 ms without another motion-key event. It sends motion only with
`--teleop --enable-drive`, healthy SEARCH (no HOLD reason), and a fresh
operator key. `w` forward, `s` back, `a` left, `d` right, space halt, `r` resume.
Startup and every trigger, non-SEARCH state or component fault latch drive
off. So does a Mega boot reply in the middle of a run (the board restarted):
the laptop sends `HALT` and waits for `r`. Resume requires 1.0 s (DESIGN) without above-ratio frames meeting the
trigger's configured persistence, fresh inputs,
and the controller already out of HOLD. Press `r` to abandon the sound target
and request SEARCH, then send a motion key in a later keyboard batch; `rw`
only resumes and halts. A refusal prints its reason at most once per 5.0 s.
A poll gap over 150 ms (DESIGN) discards a nonempty keyboard batch and
halts/latches, including any buffered resume, with a rate-limited reason.
An empty late poll expires motion without latching. The teleop loop period
is capped at 50 ms (DESIGN); failed drive writes wait one tick before retrying.
A failed keyboard reader stays disabled until
process restart. Set macOS Key Repeat fastest and Delay Until Repeat shortest
on the demo laptop. Residual initial stutter remains possible: repeat delay
is ASSUMED 0.375 to 0.45 s, longer than the unchanged 300 ms freshness window.
SIGTERM, SIGHUP, SIGTSTP (Ctrl-Z), SIGQUIT (Ctrl-backslash), normal exit,
interrupts, errors and reader loss attempt HALT and restore the terminal,
except microphone startup failure during the boot wait writes nothing.
Stdin must be a terminal; keys are read without blocking the loop.

To make the drive contract independently observable, the PROPOSED reply is:

```json
{"type":"drive","t_ms":0,"state":"HALT","cause":"boot"}
{"type":"drive","t_ms":1250,"state":"BACK","cause":"cmd"}
```

Reply at boot, each accepted drive token, a deadman halt, and each malformed
line, with `state` one of the drive tokens and `cause` respectively `boot`,
`cmd`, `deadman`, or `bad_line`. The existing Mega JSON grammar and cap apply.
This is a status report, not evidence that motors physically stopped.
`contract_check.py --group drive --port DEVICE` checks this stream separately
from `--group decision`; a drive-only sketch needs no decision reply to pass
the drive group, but cannot move via `run.py --teleop`. That runtime also
requires the sketch's decision boot HOLD, command replies and watchdog,
ongoing valid serial input, and the laptop's fresh Brain pose/health records
from the receiver plus live non-silent microphone audio and microphone
permission. Those inputs must clear HOLD recovery, then explicit resume in
healthy SEARCH permits motion. Bearing and gate feeds are not required for
keyboard movement in SEARCH, but are required for sound approach and arrival.
There is no drive-only runtime mode. Keep a person within reach of the base
power switch.

The real-port checker defaults to the decision group; motion requires an
explicit drive or all group. On the first failed drive expectation it attempts
HALT, stops, and reports remaining checks NOT RUN. Both FakeMega and the
checker read `drive_limits.deadman_ms` from the shared vectors. The timed
window starts when the motion token is sent (BACK first, then FWD): no deadman
reply before the limit minus 25 ms (DESIGN poll allowance),
HALT/deadman by the limit plus 50 ms (DESIGN). The late side was 25 ms until
Sat Nov 14: the sketch reads a token up to one sonar ping with no echo late
(30 ms DESIGN `pulseIn` timeout) and counts its deadman from that read, so 25 ms
failed 13 of 80 SYNTHETIC host trials of the real sketch (COMPUTED, one Mac).
At the current limit the window is 475 to 550 ms (DESIGN); a 560 ms device
fails (SYNTHETIC, 12 percent late). Serial timing remains UNTESTED on hardware.

The drive group checks `BACK` like `FWD`: its reply from HALT (the valid
vectors are sent in file order and `BACK` follows `HALT`), `BACK` to `FWD` and
`FWD` to `BACK` with no `HALT` in between, the deadman timed from a `BACK`
send, `back` and `BACKX` as bad lines, a bad line while reversing, and `HALT`
straight after `BACK` followed by 600 ms (DESIGN) with no further drive reply.

### Mega state and watchdog (DESIGN)

- Boot state is HOLD.
- Watchdog: no valid line (any of the four tokens) for 1000 ms means the
  Mega goes to HOLD and replies once with cause `watchdog`. The
  watchdog is armed by the first valid line after boot; it trips once
  per silence.
- PING keeps the link alive but never raises the state. After a
  watchdog trip only a fresh `TREAT` re-enters TREAT.
- `HOLD`, `STOP`, and `TREAT` each set the state directly.

### Mega to laptop: one shared stream, a type on every line

Every Mega line is one JSON object with a `"type"` field. Sonar,
heartbeat, and command replies share the USB stream. Lines end with CR
LF (`println`); the laptop also accepts a bare LF. Maximum line length is
160 bytes (DESIGN, the ESP32 line cap), counting the CR LF terminator,
so at most 158 bytes of JSON; the laptop drops a longer line as bad.

Existing lines (unchanged):

```
{"type":"sonar","t_ms":1234,"distance_cm":42.5,"valid":true}
{"type":"sonar","t_ms":1334,"distance_cm":null,"valid":false}
{"type":"heartbeat","t_ms":2000,"uptime_s":2,"readings":20,"valid_readings":19}
```

Sonar at 10 Hz (DESIGN). The heartbeat is at least 1 Hz (DESIGN): the Mega
build sends it at 1 Hz, and the ESP32-CAM build, which sends no sonar, sends it
every 250 ms (DESIGN; owner decision Sat Nov 14, `TRUTH.md`). A valid sonar
reading has a finite non-negative `distance_cm`; `valid:false` has
`null`.

New reply:

```
{"type":"decision","t_ms":N,"state":"TREAT|HOLD|STOP","cause":"boot|cmd|watchdog|bad_line"}
```

| When | state | cause |
|---|---|---|
| Once at boot | HOLD | `boot` |
| Each accepted `TREAT`, `HOLD`, `STOP` (repeats included) | the new state | `cmd` |
| Watchdog trip | HOLD | `watchdog` |
| Rejected line | the current state | `bad_line` |
| `PING` | no reply | |

`t_ms` is `millis()` on the Mega: a non-negative integer, never compared
with laptop time.

The laptop rejects a Mega line that is not a JSON object, has no string
`type`, has an unknown type, a state or cause outside the tables above,
a non-finite number (`NaN`, `Infinity`), duplicate keys, or non-ASCII
bytes. See `mega_to_host_invalid` in the vectors.

### Note for Aarush and Ansh (sketch side)

- The sketch must accept commands while it keeps emitting sonar and
  heartbeat lines. Today it reads no serial input at all.
- `pulseIn` can block for up to 30 ms (the DESIGN 30000 us timeout), so
  commands must be read non-blocking every `loop()`: drain
  `Serial.available()` into a 16 byte buffer, act on LF, and check the
  watchdog against `millis()` every loop, not only between pings.
  Buffer sizing: the link could carry up to 345.6 bytes in 30 ms
  (COMPUTED, 11520 bytes per s at 115200 8N1 times 0.03 s), but that is
  capacity, not load. The DESIGN laptop schedule sends `PING\n` (5 bytes)
  4 times per s plus one decision line (at most 6 bytes) per s: 26 bytes
  per s steady (COMPUTED), so a 30 ms block sees about 0.8 bytes
  (COMPUTED). Even a decision change on every 50 ms controller tick
  (DESIGN tick, not expected in practice) adds 120 bytes per s, about
  4.4 bytes per 30 ms block in total (COMPUTED). The AVR receive buffer
  is 64 bytes (ASSUMED, Arduino core default), which holds about 2.5 s
  of steady laptop traffic (COMPUTED, 64 / 26). So the 30 ms `pulseIn`
  block cannot overflow the buffer under this schedule; input is lost
  only if the loop stalls for seconds or something else floods the port,
  and then the 1000 ms repeats and the watchdog cover a lost line.
- The ESP32 matches `"type":"sonar"` and `"type":"heartbeat"`
  substrings, so decision replies mirrored to Serial1 are ignored there.
  Keep every line under the 160 byte cap either way.
- LEDs show the state: one LED per state, or the team's choice, as long
  as boot shows HOLD before the first command arrives.

### Timed scenarios (in the vectors)

`boot`, `watchdog_trip` (TREAT then silence: HOLD watchdog after
1000 ms, not before 700 ms), `ping_does_not_raise`, `ping_keeps_alive`,
`treat_after_watchdog`, `oversize_then_valid`, `unterminated_garbage`.
A bad line (`?`) is used as a state probe: its reply carries the current
state.

## 2. Gate output

The gate is `python/pocketnav/pocketnav/gate.py`, used read-only.

```
decide_gate(err95, n_quarantined, holds_used, prev_err95, cfg,
            gps_quarantined=False) -> (decision, reason)
```

`decision` is exactly `"TREAT"`, `"HOLD"`, or `"STOP"`; `reason` is a
fixed string such as `"95% error within tolerance"`. `GateConfig()`
defaults: `tolerance_m` 5.0 (DESIGN), `relocalize_wait_s` 10.0 (DESIGN),
`max_holds` 2 (DESIGN). The controller never overrides them.

Final ledger rows (`GateDecision.as_row()`) are TREAT or STOP only (HOLD
is never final) with fields: `target_id`, `target_t_s`, `decision_t_s`,
`decision`, `err95_m`, `true_error_m` (eval only, may be null), `reason`,
`n_holds`, `quarantined_sources`.

Live gate message the controller consumes (one JSON object per line):

```
{"type":"gate","t":1700000000.0,"target_id":"T03","decision":"TREAT","reason":"95% error within tolerance","err95_m":3.1}
```

- `t`: source timestamp (finite number), used only for ordering; a
  non-increasing `t` is rejected. Freshness uses the laptop receive time.
- `decision` in TREAT, HOLD, STOP; `err95_m` finite and non-negative;
  `target_id` and `reason` strings.
- The controller commands TREAT only in ARRIVED with every input fresh
  and the latest gate message saying TREAT. The Mega follows within one
  repeat period (1000 ms, DESIGN) of the command, or its watchdog takes
  it to HOLD; while commanding TREAT the controller also requires a
  decision reply at least every 1.5 s (DESIGN), else HOLD.
- `target_id` is not checked against any target list (DEMO).

Security: gate and bearing files are unauthenticated. Anyone who can
write them steers the controller, so they must be owned by the user
running the controller and not writable by group or others; the
controller refuses a file that is (and any symlink). The phone receiver
file is trusted only as far as `apps/ios/receiver.py` validates it.

A gate decision computed live from the phone's heuristic `sigma_m`
(`python/controller/controller/gate_adapter.py`) is DEMO, never an
eval number. Eval numbers come only from the frozen CitrusFarm replay
recorded in TRUTH.md.

What the DEMO gate decides in practice: it calls `err95_m(sigma_m)`
with multiplier 1.0, so err95 = 2.4477 x sigma_m and TREAT holds up to
sigma_m 2.043 m (COMPUTED, 5.0 / 2.4477). The phone already recommends
`stop` from sigma_m 0.50 m (DESIGN, `HealthMonitor.slowBelowSigmaM`),
and `stop` means HOLD here, so every health record that passes the
state machine gives TREAT. Only GPS quarantined (HOLD) or two or more
sources quarantined (STOP) change the answer: the live DEMO gate
carries no position uncertainty information. For contrast, the frozen
evaluation applies the DESIGN interval multiplier 5.15, under which
TREAT would hold only up to sigma_m 0.397 m (COMPUTED). The multiplier
here is the team's decision and is not changed by the controller.

## 3. Phone feed, bearing feed, audio trigger

### Phone feed

The controller never binds 8765 and binds nothing at all. It tails the
pose receiver's file `<receiver-dir>/<run_id>.jsonl` (written by
`apps/ios/receiver.py`) for the run id it is told is the Brain phone.
There is no role field in the records. Reads are bounded; a record over
64 KiB (DESIGN), one nested deeper than 32 arrays or objects (DESIGN,
checked before parsing so every Python version agrees), or one that
fails to parse counts as missing; the
`run_id` must match; the path is confined to the receiver dir and
symlinks are refused.

Every record: `t` (phone epoch s), `t_mono`, `seq`, `type`, `run_id`.
Phone times are never compared with laptop time directly. Within a run
a non-increasing `seq` or `t_mono` (per record type) marks the feed
invalid until a newer record arrives.

Late data: per record type the controller keeps the running minimum of
receive time minus `t_mono`. A record received later than that by some
lag counts as already lag seconds old, so a Wi-Fi or TCP backlog goes
stale (and HOLDs) once the lag passes the type's staleness threshold in
section 4. Limits: a backlog present at the first record of a run is not
seen, and a phone clock slower than the laptop's adds its drift to the
lag (for example 50 ppm is 0.18 s per hour, ASSUMED rate).

| Record | Rate | Fields the controller reads |
|---|---|---|
| `pose` | 10 Hz (DESIGN) | `pos` [x,y,z], `quat` [x,y,z,w], `euler` [roll,pitch,yaw] rad, all finite; `tracking_state` must be `normal` |
| `health` | 1 Hz (DESIGN) | `gps`, `vio`, `lidar` each `{state ok/degraded/quarantined, score, detail}`; `quarantined` list; `sigma_m` finite; `recommendation` go/slow/stop, `stop` means HOLD |

### Bearing feed

No direction finding runs on the laptop. A bearing source (a phone app,
a microphone pair, or a test script) supplies one JSON object per line:

```
{"type":"bearing","bearing_deg":-23.5,"confidence":0.8,"t":1700000000.0}
```

- `bearing_deg` finite, in [-90, 90]; negative is left, positive is
  right of the cart's forward axis.
- `confidence` finite, in [0, 1]. The controller moves toward a sound,
  and stays ARRIVED, only at confidence 0.6 or more (DESIGN).
- Within 10 degrees of zero (DESIGN deadband) the drive command is
  forward; otherwise it turns toward the bearing sign. These automatic
  approach suggestions require `--enable-drive` and are only printed/logged.
  Explicit `--teleop --enable-drive` sends keyboard drive tokens only in
  healthy SEARCH, as specified in the keyboard drive extension above.
- ARRIVED means a valid sonar reading at or under 50 cm (DESIGN).
- `t` source timestamp, strictly increasing.
- A two-microphone source covers -90 to +90 degrees and cannot tell
  front from back; a bearing of +30 may be a source behind the cart at
  +150.
- Live: `run.py --bearing-file PATH` tails such a file. Tests use a
  scripted feed. Without a fresh bearing the controller stays TRIGGERED
  and never invents a direction.

### Audio trigger

Mono energy trigger (`python/controller/controller/audio.py`), all
values DESIGN: 16 kHz mono, 512 sample frames (32 ms); energy in the
1.5 to 6 kHz insect band (matching `python/push/acoustic`) against a
rolling median background of the last 32 quiet frames; fires when the
band energy is at least 4.0 times the background for 3 consecutive
frames, after 8 background frames. A frame with RMS below 1e-4 is
silent and never triggers, and for the state machine silent frames do
not count as audio input, so a source that delivers only silence goes
stale; a source with no frame for 1.0 s is stale and never triggers. A
microphone frame's receive time is taken in the capture callback, not
when the controller polls it, so frames queued during a loop stall keep
their age. SEARCH moves to TRIGGERED on a trigger event or while the
sound is still on (the latest 3 or more fresh frames all above the
ratio), so after a fault and the 2.0 s HOLD exit a continuous sound is
picked up again without waiting for the event to re-arm after 3 quiet
frames. This changes only how SEARCH is left: TREAT is still commanded
only in ARRIVED with every input fresh. Sources: a SYNTHETIC generator for tests and the
laptop microphone (`try_mic.py`, UNTESTED). PROPOSED opt in
`--confirm-classifier`: each trigger is checked by pest-sound-m3 on the next
5.0 s (DESIGN) of audio (a second window only when below threshold) before
TRIGGERED may approach, only an allowlisted insect class confirms, and it goes
back to SEARCH with a 10 s (DESIGN) hold off (never while teleop is
unlatched) when not confirmed (`python/controller/README.md`; UNTESTED live).

## 4. Staleness

Receive age on the laptop's own monotonic clock (DESIGN):

| Input | Stale after | Required |
|---|---|---|
| Phone pose | 0.5 s | always |
| Phone health | 2.0 s | always |
| Mega, any valid line | 2.0 s | always |
| Audio source, any non-silent frame | 1.0 s | always |
| Bearing | 1.0 s | APPROACH, ARRIVED |
| Sonar reading | 0.5 s | APPROACH, ARRIVED |
| Gate message | 1.0 s | ARRIVED |
| Mega decision reply | 1.5 s | while commanding TREAT |

Also HOLD (DESIGN): a Mega decision reply that disagrees with the last
command for more than 0.5 s, phone `tracking_state` not `normal`, health
`recommendation` `stop`, or any missing, malformed, or non-finite input.
A rejected record counts as missing at once: it clears that input, so
the controller HOLDs on that tick rather than when the last good record
ages out. Rejections apply in file order, so a valid record earlier in
the same read cannot undo a later rejection. A component error on the laptop (feed, audio, serial, trigger)
also forces HOLD for that tick.
Leaving HOLD needs every required input fresh for 2.0 s, then SEARCH.

The sonar row (5 missed readings at 10 Hz) and the decision reply row
are additions by the controller draft; the other rows are as proposed.

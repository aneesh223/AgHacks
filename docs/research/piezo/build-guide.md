# Piezo contact mic build guide

Build time: 30 minutes no-solder, 45 minutes soldered. No em dashes used anywhere in this file.

## How it works, in one paragraph

A piezo disc is a thin brass disc with a ceramic coating. When it bends, it makes a small voltage. When you press it against a plant stem, vibrations in the stem bend the disc, and the disc turns those vibrations into an electrical signal. That signal goes into the phone through the microphone input, and the phone records it like any other sound. The disc does not hear air sound well, it hears solid vibration. That is the whole point: it ignores room noise and hears only what the plant feels.

## Parts list

### Must have (the basic build)

| Part | What to get | Price | Where |
|---|---|---|---|
| Piezo disc, 27 mm | Bare disc, or harvest from a buzzer (see sourcing.md) | About 7 dollars for a 10-pack on Amazon, or 5 to 10 dollars for a buzzer to harvest | Amazon, or Menards/Home Depot |
| Apple USB-C to 3.5 mm headphone jack adapter | Apple official, model MU7E2AM/A. Must be Apple or an adapter explicitly labeled "supports microphone input". Cheap adapters that only do audio output will record silence. | 9 dollars | Best Buy, Target, Walmart |
| TRRS 3.5 mm plug, solder type | 4-pole plug, 3 black bands on the shaft. Must be TRRS, not TRS. A 2-band TRS plug has no mic contact and will record silence. | 3 to 5 dollars for a pack | Amazon, or sacrifice an old pair of wired earbuds with a mic (see the earbud hack below) |
| Two insulated wires, 30 to 50 cm each | Any thin wire. Two different colors helps. Old headphone cable, breadboard jumper wire, or bell wire all work. | 0 to 3 dollars | Around the dorm, or Menards |
| Crocodile clips, small, 2 pack | Mini clips, the smaller the better for gripping the disc rim | About 3 dollars | Menards, Home Depot, Dollar Tree |
| Electrical tape | For insulation and for taping the disc to the stem | About 2 dollars | Any store |
| Small binder clip or spring clamp | Holds the piezo disc flat against the stem. A medium binder clip works. | About 2 dollars | Dollar Tree, Target, Staples |
| Foam pad or rubber pad, small | A 2 cm square of craft foam, a rubber eraser, or a folded piece of mousepad. Goes between the clamp and the disc to press it evenly and damp the resonance. | 0 dollars, scavenge it | Around the dorm |

### Nice to have (the soldered build)

| Part | What to get | Price | Where |
|---|---|---|---|
| Soldering iron, 25 to 40 W | Cheapest pencil iron. Only if nobody on the team already has one. | About 10 dollars | Menards, Home Depot |
| Solder, rosin core | Small spool | About 5 dollars | Menards, Home Depot |
| Heat shrink tubing or extra tape | Insulates the solder joints | About 3 dollars | Menards |

### Upgrade path (only if the direct signal is too weak, see the impedance section)

| Part | What to get | Price | Where |
|---|---|---|---|
| JFET buffer parts: MPF102 or 2N3819 transistor, 9 V battery, battery clip, 3.3 M ohm resistor, 1.5 k ohm resistor, 4.7 uF capacitor | Classic piezo preamp circuit, input impedance about 1 M ohm | About 8 dollars total | Amazon, or ask ECE friends for parts |
| Guitar piezo preamp, battery powered | Any acoustic guitar piezo preamp with 1/4 inch output, plus a 1/4 inch to 3.5 mm adapter | 25 to 60 dollars | Guitar Center Champaign, UNVERIFIED stock, call first |
| Cheap USB audio interface with line input | A USB sound card dongle with a line-in jack gives a 10 k ohm input instead of the 2.2 k ohm mic input | 10 to 30 dollars | Best Buy, Amazon |

Total basic build cost: about 15 to 25 dollars, assuming the phone is already owned. The 3 dollar sensor claim on stage refers to the piezo disc itself, which is honest: the disc is under 1 dollar in a 10-pack. Do not claim the whole build is 3 dollars.

## The wiring, and the one mistake that kills the build

iPhone uses the CTIA TRRS standard (PROVED, multiple sources). The four contacts on a 3.5 mm TRRS plug, from the tip to the base, are:

- Tip: left audio out
- Ring 1: right audio out
- Ring 2: ground
- Sleeve (the long section closest to the cable): microphone in

The wiring is:

- Piezo CENTER contact (the silver ceramic circle) goes to the SLEEVE (mic).
- Piezo RIM contact (the brass outer ring) goes to RING 2 (ground).
- Tip and Ring 1 are left unconnected. We are not sending audio out, only mic in.

The number one failure mode is wiring the piezo to the Tip or Ring 1, which are output channels. That records silence. The number two failure mode is using a TRS plug (2 black bands) instead of TRRS (3 black bands). A TRS plug has no mic contact at all. Count the bands before you build.

### How to identify the contacts on a solder-type TRRS plug

Hold the plug with the tip pointing away from you. The solder terminals inside the plug body are arranged in order from tip to sleeve. If the terminals are not labeled, use a multimeter on continuity mode: touch one probe to a metal section of the plug shaft and the other to each terminal until it beeps. The terminal that beeps against the sleeve (the long base section) is the mic terminal. The terminal that beeps against Ring 2 (the second ring from the tip) is ground. No multimeter? Then wire it by position (terminals are in shaft order) and verify with the tap test in the test protocol. If you get silence, swap the two wires and try again.

### The earbud hack (no TRRS plug to buy)

If you cannot find a solder-type TRRS plug, cut the cable off an old pair of wired earbuds that has an inline mic. Strip the cable end. Inside you will find 3 or 4 thin wires, usually enamel-coated (you need to scrape or burn off the enamel to make contact, a lighter passed quickly over the wire end works, then wipe off the residue). The wire colors are NOT standardized across brands, so you must identify them by testing: connect the piezo wires to two of the earbud wires, plug in, tap the disc, and check for a signal in Voice Memos. Try pairs until the tap test passes. There are only 6 possible pairs with 4 wires, so this takes a few minutes. This is ugly but it works, and it is the fastest path if no TRRS plug is available.

## Step-by-step build, no-solder version (30 minutes)

1. Prepare the piezo disc. Hold it by the edge. The brass side is the rim (ground). The silver ceramic circle in the middle is the center contact (signal). Do not scratch the ceramic. If you harvested the disc from a buzzer, clean off any glue or solder blobs with a fingernail. If the disc came with wires already attached, skip to step 3.
2. Attach the ground wire. Take one wire, strip 1 cm of insulation from the end. Clip a small crocodile clip onto the brass rim of the disc, with the bare wire end trapped under the clip jaw. The clip must bite the brass firmly. Wrap a small piece of electrical tape around the clip and disc edge to stop it sliding off. This is the ground wire.
3. Attach the signal wire. Take the second wire, strip 1 cm. Lay the bare end flat on the silver ceramic center. Press it down with a small square of electrical tape, pressing firmly so the bare wire touches the ceramic over as much area as possible. Then put a second piece of tape over the first for strength. This connection is fragile. Do not pull on the wire. If it keeps coming loose, use a tiny dot of hot glue or super glue to hold the wire to the ceramic (glue on top of the wire, not between the wire and the ceramic).
4. Connect the wires to the TRRS plug. If you have a screw-terminal TRRS plug, loosen the screws, insert the signal wire into the sleeve (mic) terminal and the ground wire into the Ring 2 (ground) terminal, and tighten. If you have a solder-type plug and no iron, you can wrap the bare wire ends tightly around the terminals and tape them, but this is unreliable. Prefer the earbud hack or a screw-terminal plug if you cannot solder.
5. Insulate everything. Wrap electrical tape around every exposed wire and terminal. Nothing bare should touch anything else. A short between the mic and ground wires gives silence.
6. Connect to the phone. Plug the TRRS plug into the Apple USB-C to 3.5 mm adapter, then plug the adapter into the iPhone 17 Pro Max. iOS should switch to the external mic automatically. Open Voice Memos and check that the input has switched: in iOS 26, open Control Center, tap the app button at the top, then tap Input, and confirm the external mic is selected.
7. Tap test. Tap the piezo disc gently with a fingernail while recording in Voice Memos. You should see a clear waveform spike with each tap. If you see a flat line, see the troubleshooting section. If you see spikes, the build works. Go to the test protocol.

## Step-by-step build, soldered version (45 minutes)

Follow the no-solder steps, but replace steps 2, 3, and 4 with soldering:

1. Tin the wires: melt a small amount of solder onto each stripped wire end.
2. Solder the ground wire to the brass rim. Hold the iron on the rim for 2 to 3 seconds, then touch the solder to the joint. The brass takes solder easily. Do not hold the iron on the disc for more than 5 seconds, heat can crack the ceramic.
3. Solder the signal wire to the ceramic center. This is the delicate joint. Use a small amount of solder, work fast (2 to 3 seconds of heat), and let it cool before touching it. The ceramic is fragile. If the solder will not stick to the ceramic, scratch a tiny spot on the ceramic surface very lightly with a pin first to give the solder something to grip.
4. Solder the wires to the TRRS plug terminals: signal to sleeve (mic), ground to Ring 2 (ground).
5. Insulate with heat shrink tubing or tape. Test with the tap test.

## Mounting the disc on a plant stem

1. Choose a stem section that is straight, at least 1 cm thick, and free of leaves for about 5 cm. For the demo plant, the main stem near the base is best, because it is closest to the roots.
2. Clean the stem surface with a dry cloth. Dirt and loose bark break the vibration path.
3. Place the piezo disc flat against the stem, ceramic side toward the stem. The disc must sit FLAT. Any air gap kills the signal, because air is a bad vibration conductor and the disc only hears solid vibration.
4. Put the foam pad on the back of the disc (the brass side facing out).
5. Clip the binder clip over the foam pad and around the stem, so the clip presses the disc firmly and evenly against the stem. The pressure should be firm but not crushing. If the stem is too thick for a binder clip, use a rubber band wrapped several times, or tape.
6. Tape the cable to the stem a few centimeters above the disc, with a small loop of slack between the tape and the disc. This stops cable vibration from reaching the disc and stops the cable pulling the disc off the stem.
7. Do not let the disc touch the soil. Soil contact adds noise and moisture.

## Connecting to the phone, full chain

Piezo disc -> two wires -> TRRS plug (signal to sleeve, ground to Ring 2) -> Apple USB-C to 3.5 mm adapter -> iPhone 17 Pro Max USB-C port -> Voice Memos or the BiteCount app.

The Apple adapter records MONO mic input. That is fine, we have one sensor.

## The impedance problem, honestly explained

A piezo disc is electrically a small capacitor, typically about 15 nF for a 27 mm disc (PROVED, EDN and multiple DIY sources). It puts out a good voltage but almost no current, which means it has very high output impedance, roughly 1 to 5 M ohm. It needs to feed into a high input impedance, about 1 M ohm, or the low frequencies get lost.

The iPhone mic input is a LOW impedance input, about 2.2 k ohm (the plug-in power bias resistor value, standard for phone headset mic inputs). When you connect a 15 nF capacitor to a 2.2 k ohm input, you get a high-pass filter. The cutoff frequency is f = 1 / (2 x pi x R x C).

COMPUTED cutoffs, using typical values:

- Direct to iPhone mic input, 27 mm disc (15 nF, 2.2 k ohm): cutoff about 4.8 kHz. Everything below about 5 kHz is heavily reduced.
- Direct to iPhone mic input, 35 mm disc (25 nF, 2.2 k ohm): cutoff about 2.9 kHz. A bigger disc helps a little.
- Into a 10 k ohm line input (cheap USB audio interface): cutoff about 1.1 kHz.
- Into a 50 k ohm line input: cutoff about 212 Hz. This matches the published EDN figure of a 200 Hz high-pass into a 50 k ohm line input.
- Into a 1 M ohm preamp input (JFET buffer or guitar preamp): cutoff about 11 Hz. Full bandwidth.

What this means in practice:

- The direct connection passes only the top end of the signal, roughly 3 kHz and up. That sounds bad, but for our job it is survivable: feeding impulses are broadband bursts with energy up to 6 kHz and beyond, so their high-frequency content still gets through. Taps and scratches are also broadband. We are counting impulses, not doing hi-fi recording.
- What we LOSE with the direct connection: all low-frequency content below about 3 kHz. That means we cannot use frequency content below 3 kHz for any classification, and the signal will sound thin and tinny to a human listener. For impulse counting, this is acceptable. For species identification by sound, it would be fatal, but we do not claim species ID from this sensor anyway.
- The fix, if the direct signal is too weak: add a preamp. A JFET buffer with a 1 M ohm input restores the full bandwidth. A guitar piezo preamp does the same thing off the shelf. A cheap USB audio interface with a line input is a middle step that gets the cutoff down to about 1 kHz. Try the direct connection first. Only add the preamp if the tap test is weak or the mealworm test shows nothing.

## Plug-in power note

The Apple adapter supplies a small DC bias voltage (about 2 to 3 V) on the mic pin, meant for electret microphones. A piezo disc is a passive capacitor. The DC bias charges it slightly but does not damage it, and the audio signal still passes. You do not need to block the bias. If you are worried, a 1 uF capacitor in series with the signal wire blocks DC while passing audio above about 70 Hz into a 2.2 k ohm load, but this is optional and adds a part you may not have. Skip it unless you see a problem.

## Expected signal quality

- Taps on the stem: loud, clear spikes, easy to see on a waveform or spectrogram. This WILL work. If it does not, the wiring is wrong.
- Scratches on the stem: clear bursts of impulses. This WILL work.
- Mealworms feeding in grain (jar mode, piezo on the jar wall): faint, intermittent impulses. May work, may not. The jar wall is glass, which conducts vibration well, but a single mealworm bite is a tiny event. Test it and report the result honestly either way.
- Mealworms in soil at the base of a potted plant (stem clip): EXPERIMENTAL. Bick's team detected corn rootworm larvae in soil with a similar sensor, but they used a proper preamp, a controlled setup, and months of tuning. Our 3 dollar direct connection may or may not pick up mealworm root feeding. If it works, it is the best moment in the demo. If it does not, the tap and scratch tests still prove the sensing channel, and the jar mode still proves insect detection. Do not fake this result.
- Room noise, voices, music: the piezo barely hears air sound at all. This is a feature, not a bug. It means the sensor is naturally noise-rejecting for air noise. It DOES hear table bumps, footsteps through the floor, and handling noise through the cable, so keep the setup still and tape the cable down.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Complete silence, flat waveform | TRS plug instead of TRRS (2 bands, not 3) | Use a TRRS plug, count the bands |
| Complete silence | Piezo wired to Tip or Ring 1 (output channels) | Rewire: signal to Sleeve, ground to Ring 2 |
| Complete silence | iOS did not switch to external mic | Unplug and replug the adapter, check Control Center Input selection |
| Complete silence | Short between signal and ground wires | Inspect all connections, re-tape |
| Complete silence | Third-party adapter with no mic input | Use the Apple adapter, or an adapter explicitly labeled for mic input |
| Very faint signal | Loose tape connection on the ceramic center | Re-press the wire, add glue, or solder it |
| Very faint signal | Air gap between disc and stem | Re-mount flat, add foam pad, tighten the clip |
| Very faint signal | Impedance high-pass (direct connection) | Expected for low frequencies. Check the tap test, taps should still be loud. If taps are also faint, the problem is the connection, not the impedance |
| Loud hum or buzz | Mains hum pickup, ground loop | Move away from mains-powered equipment, run the phone on battery, keep the cable short |
| Crackling when the cable moves | Cable microphonics, loose connection | Tape the cable to the stem, check all connections |
| Signal dies after a few minutes | Tape connection on the ceramic worked loose | Solder it, or re-tape with fresh tape and a glue dot |

## Safety

- Low voltage only. Never connect the piezo to mains power, a wall outlet, or any mains-powered amplifier input without an isolation transformer. The piezo itself is passive and safe, but a wiring mistake into mains equipment is not.
- A piezo disc can generate a voltage spike if struck hard or dropped. The current is tiny and it will not hurt you, but it can in theory damage a sensitive mic input. Do not smack the disc. Tap it gently.
- Insulate all exposed wires with tape. A short will not hurt anyone but it will kill the signal.
- The mealworms are harmless. Wash hands after handling soil.

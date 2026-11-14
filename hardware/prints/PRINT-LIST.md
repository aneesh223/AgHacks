# PRINT-LIST: BiteCount Auto, 3D prints for Saturday build day

Precision and Digital Agriculture Hackathon, UIUC, Nov 13-15 2026.
Automation track, Challenge 1 (localization) CONFIRMED Fri Nov 13, 10:09pm CT.
Finals Sunday 1pm CT.

Every part here is localization hardware: the mounts and brackets hold the
sensors whose fusion is the entry. A sensor that wobbles or points the wrong
way is a localization failure, not a cosmetic problem. Print quality matters
more than print speed on the two phone mounts and the Mega plate; the rest
can go fast.

Phone fleet CONFIRMED: iPhone 17 + iPhone 16 Pro only, no 17 Pro Max.
The phone mount fits BOTH phones (same 149.6 x 71.5 mm footprint, pocket
covers the 7.95 to 8.25 mm thickness range). Print TWO phone mounts: one
for the 16 Pro brain on the cart, one for the 17 anchor on the tripod.

## Files

All files live in `hardware/prints/`. Each `.scad` file has its own header with
print settings and its time estimate. STLs rendered from these files are in
`hardware/prints/stl/` (rendered with OpenSCAD on the VM, syntax verified).

| File | Part | Qty |
| --- | --- | --- |
| `phone_mount.scad` | Phone mount: cradle + sliding jaw + tilt wedge | 2 |
| `mega_plate.scad` | Mega mounting plate with standoffs | 1 |
| `hcsr04_bracket.scad` | HC-SR04 bracket, cart front | 1 |
| `esp32cam_mount.scad` | ESP32-CAM mount: tray + front frame | 1 |
| `aruco_holders.scad` | ArUco marker holder feet, one pair per run | 3 pairs |
| `gnomon.scad` | Sun-compass gnomon, 200 x 200 mm card base | 1 |

## Priority order (what to print first and why)

1. **Phone mount 1 (16 Pro brain).** Every localization test needs the brain
   phone fixed to the cart. Longest critical-path part, so start it first.
   Localization link: holds the LiDAR and cameras that localize the cart.
2. **Mega plate.** The sensor hub board needs a home before any wiring can
   start. Localization link: holds the Mega that streams sonar ranges.
3. **HC-SR04 bracket.** Small and fast, and the sonar is the safety net under
   camera localization. Localization link: close-range distance sensing.
4. **ESP32-CAM mount.** Small and fast, and the second camera eye is what
   keeps localization going when the phone view degrades. Localization link:
   the backup viewpoint.
5. **ArUco holder pairs 1 and 2.** The markers are the landmarks the robot
   navigates by. Print while the cart is being assembled. Localization link:
   the landmarks themselves.
6. **Phone mount 2 (17 anchor).** Needed for the tripod anchor, but the
   cart can be tested with one phone first. Same file as mount 1.
   Localization link: the fixed anchor viewpoint for UWB ranging.
7. **Gnomon.** Lowest priority as a part, but the longest single print, so it
   goes on its own printer first thing (see the schedule below). It is a
   calibration aid, not a blocker. Localization link: sun-compass heading
   check against the real sun.

## Per-part settings, time, and filament

All parts: PLA, 0.4 mm nozzle, no supports anywhere. Times are ESTIMATES
(see the method note at the bottom). Slicer time is the truth.

| Part | Qty | Layer | Infill | Time each (EST.) | Filament each (EST.) | Time total | Filament total |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Phone mount | 2 | 0.20 mm | 20% | 1 h 30 min | 45 g | 3 h 00 min | 90 g |
| Mega plate | 1 | 0.20 mm | 20% | 35 min | 16 g | 35 min | 16 g |
| HC-SR04 bracket | 1 | 0.20 mm | 20% | 20 min | 6 g | 20 min | 6 g |
| ESP32-CAM mount | 1 | 0.20 mm | 20% | 20 min | 6 g | 20 min | 6 g |
| ArUco holders, per pair | 3 pairs | 0.28 mm | 15% | 45 min | 23 g | 2 h 15 min | 69 g |
| Gnomon | 1 | 0.30 mm | 10% | 2 h 00 min | 63 g | 2 h 00 min | 63 g |
| **TOTAL** | | | | | | **8 h 30 min** | **250 g** |

Bed footprints: phone mount 176 x 158 mm, Mega plate 112 x 64 mm,
HC-SR04 bracket 51 x 40 mm, ESP32-CAM mount 80 x 59 mm, ArUco pair
140 x 70 mm, gnomon 200 x 200 mm. Everything except the gnomon fits a
200 x 200 mm bed. The gnomon needs a 220 mm or larger bed, or scale it to
95% (190 x 190 mm) in the slicer, which is still fine for a sun compass.

## Three-printer schedule (fastest finish)

Total single-printer time is 8 h 30 min. Split across three printers the
whole set finishes in about **3 h 00 min** (makespan set by Printer 2).
Start all three printers at the same time. Longest job first on each
printer, so a failed print is discovered early and can be restarted.

**Printer 1, 2 h 45 min total:**
1. Phone mount 1 (16 Pro brain), 1 h 30 min
2. Mega plate, 35 min
3. HC-SR04 bracket, 20 min
4. ESP32-CAM mount, 20 min

**Printer 2, 3 h 00 min total:**
1. Phone mount 2 (17 anchor), 1 h 30 min
2. ArUco holder pair 1, 45 min
3. ArUco holder pair 2, 45 min

**Printer 3, 2 h 45 min total:**
1. Gnomon, 2 h 00 min (start first: longest single job, lowest priority part)
2. ArUco holder pair 3, 45 min (droppable if time runs short; two markers
   is enough for a demo, three is better)

If a printer goes down: move its remaining jobs to the printer that finishes
first. The small parts (HC-SR04, ESP32-CAM, Mega plate) can squeeze onto any
printer between big jobs. If time gets tight, drop in this order: ArUco pair
3, then the gnomon, then phone mount 2 (the anchor phone can sit on the tripod shelf for a
demo). Never drop phone mount 1 or the Mega plate.

## Hardware to gather (before printing starts)

Gather all of this on Friday night or Saturday morning so assembly never
waits on a screw.

- M3x12 screws x2, M3 nuts x2, M3 washers x2: phone jaw locks (one set per
  mount). The washer must be at least 9 mm across to span the 8 mm jaw slot.
- M3x16 screws x8, M3 nuts x4, M3 washers x4: four screws plus nuts and
  washers for the Mega board to its standoffs (washers under the slotted
  holes), four screws for the ESP32-CAM front frame (these self-tap into
  the 2.8 mm rail holes, no nuts needed).
- M4 bolts or large zip ties x4: Mega plate to the cart (4.5 mm holes).
- Zip ties, small (2.5 mm wide, 100 to 150 mm) x20: phone mounts (4 each),
  HC-SR04 retainer (1), ESP32-CAM and Mega plate extras, spares.
- Zip ties, large (4.8 mm wide, 200 mm or longer) x6: strapping the phone
  wedges and brackets to cart rails.
- 2 mm metal pin, 60 mm long x1 (gnomon): a nail, brass rod, or bicycle
  spoke. A printed post is a fallback only; the metal pin is sturdier.
- 2 mm drill bit: ream the gnomon pin hole if it prints tight.
- Foam tape or double-sided tape: shim for the thinner iPhone 17 in the
  phone pocket, and for seating sensors snug in their brackets.
- ArUco markers printed on paper or card, 20 x 20 cm each, from PocketNav,
  plus tape or glue to mount them on cardboard. Paper print, not a 3D print.
- Tools: screwdriver or hex key to match the screw heads, flush cutters
  for zip ties, ruler or calipers, sandpaper or a small file for slot
  cleanup.

## Pre-print checklist (run on each printer before its first job)

- [ ] Bed level checked (paper test or auto-level run).
- [ ] PLA loaded, enough filament on the spool for the jobs assigned to
      this printer (Printer 1 needs about 73 g, Printer 2 about 91 g,
      Printer 3 about 86 g; check the spool is not nearly empty).
- [ ] Nozzle clean, no partial clog (purge a line and check it is even).
- [ ] Bed clean, adhesion good. Brim ON for the gnomon (200 mm flat plate
      can warp and lift at the corners). Brim optional for the rest.
- [ ] First-layer check: watch the first two layers of the first print on
      each printer before walking away. If the first layer does not stick,
      stop, re-level, and restart; do not let a failed print run for an hour.
- [ ] Bed size confirmed for the gnomon: 220 mm or larger bed, or scale the
      gnomon to 95% in the slicer.
- [ ] Mega hole pattern measured on the physical Elegoo board and compared
      with hole_pitch_x = 90.2 mm and hole_pitch_y = 48.3 mm in
      `mega_plate.scad`. The slots absorb about plus or minus 2 mm along
      the board length; edit the variables if the board disagrees by more.
- [ ] ESP32-CAM lens position checked against the physical board
      (lens 9 mm from the top edge, centered). If it differs, edit
      lens_from_top in `esp32cam_mount.scad` and reprint the frame only.
- [ ] HC-SR04 transducer spacing checked against the physical sensor
      (26 mm center to center, 16 mm diameter cylinders).
- [ ] Supports OFF for all parts. None of these designs need supports.
- [ ] After each print: clear the bed, check the part fits its hardware
      (phone slides in, jaw locks, Mega holes line up, lens window is clear)
      before starting the next job.

## Estimate method

All times and filament weights are ESTIMATES. Method: printed volume from
solid volume times an effective density factor (0.3 to 0.45 for thin-walled
parts at 15 to 20% infill, 0.64 for the thin solid gnomon plate at 10%
infill and 0.3 mm layers), PLA density 1.24 g per cm3, effective deposition
8 mm3 per s, plus 15% for travel and retraction. Real slicer times will
differ by printer and settings; use these numbers for scheduling only.

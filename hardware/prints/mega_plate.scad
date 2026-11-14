// mega_plate.scad
// BiteCount Auto, Precision and Digital Agriculture Hackathon, Nov 13-15 2026.
// Automation track, Challenge 1 (localization) CONFIRMED Fri Nov 13, 10:09pm CT.
// This plate is localization hardware: it holds the Mega sensor hub that
// streams the sonar ranges the localization stack fuses with vision.
//
// WHAT IT IS: a one-piece mounting plate with four raised standoff blocks.
// The Elegoo Mega 2560 R3 sits 8 mm above the plate on the blocks, clear of
// solder joints underneath, and bolts down with M3 screws through slotted
// holes. Three cable routing slots plus a USB notch keep wiring tidy. Four
// 4.5 mm holes bolt or zip-tie the plate to the cart.
//
// SOURCE DIMENSIONS (stated because web sources conflict):
// Board 101.52 x 53.3 mm and mounting holes 3.2 mm diameter for M3 hardware,
// per the official Arduino Mega 2560 Rev3 documentation and tech specs.
// Hole pattern 90.2 x 48.3 mm per the project brief and commonly cited clone
// dimensions. WARNING: genuine Mega boards are known to have one mounting
// hole offset from a true rectangle, and clone boards vary, so the standoff
// holes here are SLOTS (8 mm long along X, 4.6 mm wide) that absorb about
// plus or minus 2 mm of pattern error along the board length. MEASURE the
// physical Elegoo board with a ruler or calipers before printing and edit
// hole_pitch_x and hole_pitch_y at the top if it disagrees. If the pattern is
// badly off, the slots plus M3 washers still cover small errors.
//
// PRINT SETTINGS: PLA, 0.4 mm nozzle, 0.2 mm layer height, 20% infill,
// 3 walls. No supports. Print flat on the plate, standoffs up.
// Bed footprint 112 x 64 mm.
// Hardware: 4x M3x16 screws, 4x M3 nuts, 4x M3 washers (board to standoffs,
// washers under the slotted holes), 4x M4 bolts or 4x zip ties (plate to cart).
//
// ESTIMATE: about 35 min, about 16 g PLA. ESTIMATE method: printed volume
// from solid volume times an effective density factor of 0.45 (4 mm plate,
// shells dominate, plus 20% infill), PLA density 1.24 g per cm3, effective
// deposition 8 mm3 per s, plus 15% for travel and retraction. Slicer time is
// the truth; this number is for scheduling only.

// ---------------- parameters, all mm ----------------
board_l = 101.52;        // Mega 2560 board length (Arduino official spec)
board_w = 53.3;          // Mega 2560 board width (Arduino official spec)
plate_l = 112;           // plate length (board + about 5 mm margin each end)
plate_w = 64;            // plate width (board + about 5 mm margin each side)
plate_t = 4;             // plate thickness
hole_pitch_x = 90.2;     // mounting hole pitch along board length (VERIFY)
hole_pitch_y = 48.3;     // mounting hole pitch across board width (VERIFY)
slot_l = 8;              // standoff slot length along X (absorbs pitch error)
slot_w = 4.6;            // standoff slot width (M3 screw + clearance)
standoff_l = 12;         // standoff block length
standoff_w = 8;          // standoff block width
standoff_h = 8;          // standoff height, board sits 8 mm above the plate

module mega_plate() {
  difference() {
    union() {
      cube([plate_l, plate_w, plate_t]);                        // plate
      for (sx = [-1, 1], sy = [-1, 1])
        translate([plate_l/2 + sx*hole_pitch_x/2 - standoff_l/2,
                   plate_w/2 + sy*hole_pitch_y/2 - standoff_w/2,
                   plate_t])
          cube([standoff_l, standoff_w, standoff_h]);           // standoffs
    }
    // slotted standoff holes, through standoff and plate
    for (sx = [-1, 1], sy = [-1, 1])
      translate([plate_l/2 + sx*hole_pitch_x/2 - slot_l/2,
                 plate_w/2 + sy*hole_pitch_y/2 - slot_w/2,
                 -1])
        cube([slot_l, slot_w, plate_t + standoff_h + 2]);
    // cable routing slots (3): two along the long edges, one on the end
    translate([45, 4, -1]) cube([22, 6, plate_t + 2]);
    translate([45, 54, -1]) cube([22, 6, plate_t + 2]);
    translate([4, 24, -1]) cube([6, 16, plate_t + 2]);
    // USB connector notch at the +X end
    translate([106, 24, -1]) cube([7, 16, plate_t + 2]);
    // cart mounting holes, 4.5 mm for M4 bolts or zip ties
    for (hx = [28, 84], hy = [6, 58])
      translate([hx, hy, -1]) cylinder(h = plate_t + 2, d = 4.5, $fn = 24);
  }
}

mega_plate();

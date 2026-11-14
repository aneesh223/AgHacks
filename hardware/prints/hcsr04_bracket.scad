// hcsr04_bracket.scad
// BiteCount Auto, Precision and Digital Agriculture Hackathon, Nov 13-15 2026.
// Automation track, Challenge 1 (localization) CONFIRMED Fri Nov 13, 10:09pm CT.
// This bracket is localization hardware: it holds the sonar ranger that gives
// the cart close-range obstacle distance, the safety net under the camera
// localization. It mounts on the cart front, sensor facing forward.
//
// WHAT IT IS: a one-piece friction-fit cup. The HC-SR04 slides in from the
// open back, its two transducer cylinders poke through the two round windows
// in the front plate, and one zip tie across the back holds it in. No screws
// into the sensor board, so nothing depends on the board hole positions.
// Mounts to the cart front with two 4.5 mm bolt holes or zip ties through the
// bottom flange. Check the transducer spacing (26 mm center to center) and
// the 17.5 mm window size against the physical sensor before printing.
//
// PRINT SETTINGS: PLA, 0.4 mm nozzle, 0.2 mm layer height, 20% infill,
// 3 walls. No supports. Print flat on the front plate, cup walls up.
// Bed footprint 51 x 40 mm.
// Hardware: 1x small zip tie (sensor retainer), 2x M4 bolts or 2x zip ties
// for the flange.
//
// ESTIMATE: about 20 min, about 6 g PLA. ESTIMATE method: printed volume from
// solid volume times an effective density factor of 0.4 (thin walls plus 20%
// infill), PLA density 1.24 g per cm3, effective deposition 8 mm3 per s, plus
// 15% for travel and retraction. Slicer time is the truth; this number is
// for scheduling only.

// ---------------- parameters, all mm ----------------
sensor_w = 45;           // HC-SR04 PCB width
sensor_h = 20;           // HC-SR04 PCB height
tx_dia = 16;             // transducer cylinder diameter
tx_spacing = 26;         // transducer center to center distance
window_d = 17.5;         // front window diameter (1.5 mm clearance)
plate_w = 51;            // front plate width (sensor + 3 mm each side)
plate_h = 26;            // front plate height (sensor + 3 mm each side)
plate_t = 3;             // front plate thickness
wall_t = 2.5;            // cup wall thickness
cup_d = 12;              // cup depth (covers the PCB and transducer backs)
flange_d = 14;           // mounting flange depth
flange_t = 4;            // mounting flange thickness

module bracket() {
  difference() {
    union() {
      cube([plate_w, plate_h, plate_t]);                        // front plate
      translate([0, 0, plate_t])
        cube([wall_t, plate_h, cup_d]);                         // left wall
      translate([plate_w - wall_t, 0, plate_t])
        cube([wall_t, plate_h, cup_d]);                         // right wall
      translate([wall_t, 0, plate_t])
        cube([plate_w - 2*wall_t, wall_t, cup_d]);              // bottom wall
      translate([wall_t, plate_h - wall_t, plate_t])
        cube([plate_w - 2*wall_t, wall_t, cup_d]);              // top wall
      // friction ribs, 0.5 mm proud, grip the board edges
      translate([plate_w/2 - 10, wall_t, plate_t])
        cube([20, 0.5, cup_d]);
      translate([plate_w/2 - 10, plate_h - wall_t - 0.5, plate_t])
        cube([20, 0.5, cup_d]);
      translate([0, -flange_d, 0])
        cube([plate_w, flange_d, flange_t]);                    // flange
    }
    // transducer windows
    for (sx = [-tx_spacing/2, tx_spacing/2])
      translate([plate_w/2 + sx, plate_h/2, -1])
        cylinder(h = plate_t + 2, d = window_d, $fn = 48);
    // zip tie slots in the side walls, near the open back
    translate([-1, plate_h/2 - 3, plate_t + cup_d - 4])
      cube([wall_t + 2, 6, 3]);
    translate([plate_w - wall_t - 1, plate_h/2 - 3, plate_t + cup_d - 4])
      cube([wall_t + 2, 6, 3]);
    // flange bolt holes and center tie slot
    translate([10, -7, -1]) cylinder(h = flange_t + 2, d = 4.5, $fn = 24);
    translate([plate_w - 10, -7, -1])
      cylinder(h = flange_t + 2, d = 4.5, $fn = 24);
    translate([plate_w/2 - 5, -9, -1]) cube([10, 4, flange_t + 2]);
  }
}

bracket();

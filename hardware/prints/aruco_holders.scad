// aruco_holders.scad
// BiteCount Auto, Precision and Digital Agriculture Hackathon, Nov 13-15 2026.
// Automation track, Challenge 1 (localization) CONFIRMED Fri Nov 13, 10:09pm CT.
// These holders are localization hardware: they stand the 20 cm ArUco markers
// upright so the cart camera can see them. The markers are the landmarks the
// localization stack navigates by, so a marker face-down on the ground is a
// landmark the robot cannot use.
//
// WHAT IT IS: a slotted foot. The bottom edge of a 20 x 20 cm printed marker
// (paper glued or taped to card) drops into the 4 mm channel between the two
// rails, and a 45 degree back gusset braces it upright. Two feet per marker,
// spaced about 120 mm apart along the marker bottom edge, gussets facing away
// from the camera so nothing blocks the marker face. This file renders ONE
// PAIR (two feet). Print one pair per marker; baseline is 3 pairs (3 markers).
// If the marker is flimsy paper, tape it to cardboard first. If the channel
// is loose for thin card, add a strip of tape inside the channel.
//
// PRINT SETTINGS: PLA, 0.4 mm nozzle, 0.28 mm layer height, 15% infill,
// 2 walls. No supports; the gusset is 45 degrees and self-supporting.
// Print flat on the base. Bed footprint 140 x 70 mm per pair.
// Hardware: none. Tape or glue for mounting markers to card.
//
// ESTIMATE: about 45 min, about 23 g PLA per pair. ESTIMATE method: printed
// volume from solid volume times an effective density factor of 0.3 (thin
// parts plus 15% infill), PLA density 1.24 g per cm3, effective deposition
// 8 mm3 per s, plus 15% for travel and retraction. Slicer time is the truth;
// this number is for scheduling only.

// ---------------- parameters, all mm ----------------
slot_w = 4;              // channel width, fits card up to about 3 mm thick
foot_l = 60;             // foot length along the marker bottom edge
foot_d = 70;             // foot depth, front to back
foot_t = 5;              // base thickness
rail_w = 8;              // channel rail width
rail_h = 8;              // channel rail height above the base
gusset_t = 8;            // back gusset thickness
gusset_run = 25;         // gusset base run (45 degrees, run equals rise)
gusset_rise = 25;        // gusset height above the base

module foot() {
  union() {
    cube([foot_l, foot_d, foot_t]);                             // base
    translate([0, 20, foot_t])
      cube([foot_l, rail_w, rail_h]);                           // front rail
    translate([0, 32, foot_t])
      cube([foot_l, rail_w, rail_h]);                           // back rail
    // back gusset: right triangle, vertical face against the back rail at
    // y = 40, sloping down at 45 degrees to the back edge of the base.
    translate([(foot_l - gusset_t)/2, 40, foot_t])
      rotate([90, 0, 0]) rotate([0, 90, 0])
        linear_extrude(height = gusset_t)
          polygon(points = [[0, 0], [gusset_run, 0], [0, gusset_rise]]);
  }
}

// One pair: two feet side by side.
foot();
translate([foot_l + 10, 0, 0]) foot();

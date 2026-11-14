// gnomon.scad
// BiteCount Auto, Precision and Digital Agriculture Hackathon, Nov 13-15 2026.
// Automation track, Challenge 1 (localization) CONFIRMED Fri Nov 13, 10:09pm CT.
// This gnomon is localization hardware: a sun compass for a ground-truth
// heading check, so the team can sanity-check the localization stack against
// the real sun instead of trusting it blind.
//
// WHAT IT IS: a flat 200 x 200 mm card base, 2 mm thick, with a center hole
// that accepts a 2 mm metal pin and a printed collar that holds the pin
// vertical. USE A METAL PIN: a 2 mm nail, brass rod, or bicycle spoke cut to
// 60 mm, pushed through the collar. A printed post this thin is fragile and
// bends; the metal pin is sturdier and straighter. A 60 mm pin leaves about
// 49 mm standing above the base, the 5 cm shadow stick. Crosshair grooves
// mark the center lines and a raised triangle marks north. Corner holes take
// pegs or zip ties to pin the card down outdoors.
//
// BED SIZE WARNING: this base is 200 x 200 mm, which exactly fills a
// 200 x 200 mm bed with no room for a skirt or brim. It needs a 220 mm or
// larger bed, or scale it to 95% (190 x 190 mm) in the slicer, which is still
// fine for a sun compass. Do not scale the pin hole: at 95% the 2.2 mm hole
// becomes 2.1 mm, still fine for a 2 mm pin, but check it before printing.
//
// PRINT SETTINGS: PLA, 0.4 mm nozzle, 0.3 mm layer height, 10% infill,
// 2 walls. No supports. Print flat. Use a brim: a 200 mm flat plate can warp
// and lift at the corners. Bed 60 C, nozzle 200 to 210 C, keep the part
// cooling fan low for the first layers.
// Hardware: 1x 2 mm metal pin, 60 mm long (nail, brass rod, or spoke).
// A 2 mm drill bit to ream the hole if it prints tight.
//
// ESTIMATE: about 2 h 00 min, about 63 g PLA. ESTIMATE method: printed volume
// from solid volume times an effective density factor of 0.64 (2 mm plate at
// 0.3 mm layers, top and bottom shells dominate, plus 10% infill), PLA
// density 1.24 g per cm3, effective deposition 8 mm3 per s, plus 15% for
// travel and retraction. Slicer time is the truth; this number is for
// scheduling only.

// ---------------- parameters, all mm ----------------
base = 200;              // card base size, square
base_t = 2;              // card base thickness
pin_d = 2;               // metal pin diameter
hole_d = 2.2;            // center hole diameter (0.1 mm clearance each side)
collar_d = 12;           // collar diameter around the hole
collar_h = 8;            // collar height above the base
include_spare_post = false;  // set true to also render a printed spare post
                             // (needs a 220 mm bed or a separate print)

module gnomon() {
  difference() {
    union() {
      cube([base, base, base_t]);                               // card base
      translate([base/2, base/2, base_t])
        cylinder(h = collar_h, d = collar_d, $fn = 32);        // collar
      // north marker triangle, raised 1.5 mm at the north edge
      translate([0, 0, base_t]) linear_extrude(height = 1.5)
        polygon(points = [[base/2 - 6, base - 12],
                          [base/2 + 6, base - 12],
                          [base/2, base - 3]]);
    }
    // pin hole through collar and base
    translate([base/2, base/2, -1])
      cylinder(h = base_t + collar_h + 2, d = hole_d, $fn = 24);
    // crosshair grooves, 1.2 mm wide, 1 mm deep
    translate([0, base/2 - 0.6, base_t - 1]) cube([base, 1.2, 1.2]);
    translate([base/2 - 0.6, 0, base_t - 1]) cube([1.2, base, 1.2]);
    // corner peg holes, 5 mm
    for (cx = [10, base - 10], cy = [10, base - 10])
      translate([cx, cy, -1])
        cylinder(h = base_t + 2, d = 5, $fn = 24);
  }
}

// Spare printed post, 50 mm long, tapered, printed lying flat. Only a
// fallback: the metal pin is sturdier. Glue the thick end into the hole.
module spare_post() {
  translate([0, 0, 1.5]) rotate([0, 90, 0])
    cylinder(h = 50, d1 = 3, d2 = 1.5, $fn = 16);
}

gnomon();
if (include_spare_post) {
  translate([0, 210, 0]) spare_post();
}

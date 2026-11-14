// phone_mount.scad
// BiteCount Auto, Precision and Digital Agriculture Hackathon, Nov 13-15 2026.
// Automation track, Challenge 1 (localization) CONFIRMED Fri Nov 13, 10:09pm CT.
// This mount is localization hardware: it holds the phone whose cameras and
// LiDAR feed the localization stack, so a wobbly phone means a lost robot.
//
// WHAT IT IS: cradle + sliding top jaw + 15 degree tilt wedge, three flat
// pieces in one file. The phone slides in from the top, rear cameras and LiDAR
// facing forward (away from the cart), screen facing the operator. The screen
// window in the back plate keeps the screen visible and touchable.
// The jaw slides in a center slot and locks with one M3 screw + washer + nut.
// The wedge straps to a cart rail with zip ties and has a 6.5 mm hole for a
// 1/4-20 tripod bolt, so the same mount works on the cart and on a tripod.
//
// FITS BOTH TEAM PHONES: iPhone 16 Pro (149.6 x 71.5 x 8.25 mm) and base
// iPhone 17 (149.6 x 71.5 x 7.95 mm). Same length and width; the pocket depth
// covers the 7.95 to 8.25 mm thickness range. PRINT TWO: one for the 16 Pro
// brain on the cart, one for the 17 anchor on the tripod. For the thinner
// iPhone 17, add one strip of foam tape inside the pocket if it rattles.
//
// PRINT SETTINGS: PLA, 0.4 mm nozzle, 0.2 mm layer height, 20% infill,
// 3 walls. No supports. Print flat as laid out (cradle on its back, jaw flat,
// wedge on its base). Brim optional; use one if the wedge corners lift.
// Bed footprint 176 x 158 mm, fits a 200 x 200 mm bed.
// Hardware per mount: 1x M3x12 screw, 1x M3 nut, 1x M3 washer (jaw lock),
// 4x zip ties (2 to bind cradle to wedge, 2 to strap wedge to rail).
//
// ESTIMATE: about 1 h 30 min, about 45 g PLA per mount. ESTIMATE method:
// printed volume from solid volume times an effective density factor of 0.35
// (thin walls plus 20% infill), PLA density 1.24 g per cm3, effective
// deposition 8 mm3 per s, plus 15% for travel and retraction. Slicer time is
// the truth; this number is for scheduling only.

// ---------------- parameters, all mm ----------------
phone_w = 71.5;          // iPhone 16 Pro and base iPhone 17 width
phone_h = 149.6;         // iPhone 16 Pro and base iPhone 17 length
phone_t_max = 8.25;      // iPhone 16 Pro thickness (thicker phone)
phone_t_min = 7.95;      // base iPhone 17 thickness (thinner phone)
clearance = 0.7;         // pocket clearance each side
wall = 4;                // back plate and side wall thickness
back_t = 4;              // back plate thickness
cradle_w = phone_w + 2*clearance + 2*wall;   // 80.9
cradle_h = 132;          // back plate height; jaw covers the rest
pocket_depth = phone_t_max + clearance;      // 8.95
rail_w = 6;              // side rail width
lip_t = 3;               // front lip thickness
lip_overlap = 6;         // how far the front lips reach over the phone face
bottom_lip_h = 5;        // bottom shelf height (phone rests at y = 5)
bottom_lip_d = 12;       // bottom shelf depth from the back plate face
slot_w = 8;              // jaw slot width in the back plate
slot_y0 = 98;            // jaw slot bottom edge
slot_h = 34;             // jaw slot height (slot runs y 98 to 132)
tilt_deg = 15;           // wedge tilt, camera faces forward and slightly down

jaw_bar_h = 18;          // jaw crossbar height
jaw_bar_t = 4;           // jaw crossbar thickness
jaw_lip_h = 5;           // jaw top lip height (hooks over the phone top edge)
jaw_lip_d = 10;          // jaw top lip depth
tongue_w = 7;            // jaw tongue width (slides in the 8 mm slot)
tongue_l = 42;           // jaw tongue length
tongue_t = 3.5;          // jaw tongue thickness (plate is 4 mm)
nut_r = 3.2;             // hex hole radius for an M3 nut (5.5 mm across flats)
nut_y = -33;             // nut center, measured down from the crossbar bottom

wedge_w = 84;            // wedge width across the cart rail
wedge_d = 60;            // wedge depth, front to back
wedge_h = wedge_d * tan(tilt_deg);   // 16.1, back edge height

// ---------------- cradle ----------------
module cradle() {
  difference() {
    union() {
      cube([cradle_w, cradle_h, back_t]);                       // back plate
      cube([rail_w, cradle_h, back_t + pocket_depth]);          // left rail
      translate([cradle_w - rail_w, 0, 0])
        cube([rail_w, cradle_h, back_t + pocket_depth]);        // right rail
      translate([0, 0, back_t + pocket_depth])
        cube([rail_w + lip_overlap, cradle_h, lip_t]);          // left front lip
      translate([cradle_w - rail_w - lip_overlap, 0, back_t + pocket_depth])
        cube([rail_w + lip_overlap, cradle_h, lip_t]);          // right front lip
      translate([0, 0, back_t])
        cube([cradle_w, bottom_lip_h, bottom_lip_d]);           // bottom shelf
    }
    // screen window (keeps the screen visible, saves filament)
    translate([(cradle_w - 60)/2, 12, -1]) cube([60, 82, back_t + 2]);
    // jaw slot
    translate([(cradle_w - slot_w)/2, slot_y0, -1])
      cube([slot_w, slot_h, back_t + 2]);
    // zip tie slots, bottom pair and top pair
    translate([14, 3, -1]) cube([10, 4, back_t + 2]);
    translate([cradle_w - 24, 3, -1]) cube([10, 4, back_t + 2]);
    translate([14, 100, -1]) cube([10, 4, back_t + 2]);
    translate([cradle_w - 24, 100, -1]) cube([10, 4, back_t + 2]);
    // USB-C cable notch in the bottom shelf
    translate([(cradle_w - 16)/2, -1, back_t - 1])
      cube([16, bottom_lip_h + 2, bottom_lip_d + 1]);
  }
}

// ---------------- sliding jaw ----------------
// Printed flat, back on the bed. Local origin is the bottom edge of the
// crossbar; the tongue extends in -Y and slides down into the cradle slot.
module jaw() {
  difference() {
    union() {
      cube([cradle_w, jaw_bar_h, jaw_bar_t]);                   // crossbar
      translate([0, 0, jaw_bar_t])
        cube([cradle_w, jaw_lip_h, jaw_lip_d]);                 // top lip shelf
      translate([(cradle_w - tongue_w)/2, -tongue_l, 0])
        cube([tongue_w, tongue_l, tongue_t]);                   // tongue
    }
    // hex hole for the M3 nut, through the tongue. Screw comes from behind
    // the cradle, through the slot, into this nut; a 9 mm M3 washer spans
    // the 8 mm slot and the friction locks the jaw.
    translate([cradle_w/2, nut_y, -1])
      cylinder(h = tongue_t + 2, r = nut_r, $fn = 6);
  }
}

// ---------------- tilt wedge ----------------
// Triangular prism, low edge at x = 0, high edge at x = wedge_d. The cradle
// back sits on the sloped face, bottom edge against the stop ridge.
module wedge() {
  difference() {
    union() {
      rotate([90, 0, 0]) translate([0, 0, -wedge_w])
        linear_extrude(height = wedge_w)
          polygon(points = [[0, 0], [wedge_d, 0], [wedge_d, wedge_h]]);
      cube([3, wedge_w, 3]);                                    // stop ridge
    }
    // zip tie slots, vertical through the wedge
    for (sx = [13, 47], sy = [10, 74])
      translate([sx - 5, sy - 2, -1]) cube([10, 4, wedge_h + 2]);
    // tripod bolt hole, 6.5 mm for a 1/4-20 bolt (anchor phone on tripod)
    translate([30, wedge_w/2, -1])
      cylinder(h = wedge_h + 2, d = 6.5, $fn = 32);
  }
}

// ---------------- layout on the bed ----------------
cradle();
translate([95, 0, 0]) wedge();
translate([95, 140, 0]) jaw();

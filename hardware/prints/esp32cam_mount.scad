// esp32cam_mount.scad
// BiteCount Auto, Precision and Digital Agriculture Hackathon, Nov 13-15 2026.
// Automation track, Challenge 1 (localization) CONFIRMED Fri Nov 13, 10:09pm CT.
// This mount is localization hardware: it holds the ESP32-CAM second camera
// eye, the extra viewpoint that keeps localization going when the phone view
// degrades. It mounts on the cart with a clear forward view.
//
// WHAT IT IS: two flat pieces, a tray and a snap-on front frame held by four
// M3 screws. The board slides into the tray from the top and rests on side
// ledges with 6 mm of clearance underneath for pin headers. The front frame
// has a 12 mm circular window for the OV2640 lens: no plastic over the lens,
// the lens barrel pokes slightly through the window. Vent slots in the back
// plate and the frame let air over the board, which gets warm on Wi-Fi.
// VERIFY the lens position (lens_from_top = 9 mm, centered) against the
// physical AI-Thinker style board before printing; clones vary. If the lens
// sits elsewhere, change lens_from_top and lens_cx and reprint the frame only.
//
// PRINT SETTINGS: PLA, 0.4 mm nozzle, 0.2 mm layer height, 20% infill,
// 3 walls. No supports. Print both pieces flat as laid out, tray on its back,
// frame flat. Bed footprint 80 x 59 mm.
// Hardware: 4x M3x16 screws (self-tap into the 2.8 mm rail holes, no nuts),
// 2x M4 bolts or 2x zip ties for the flange.
//
// ESTIMATE: about 20 min, about 6 g PLA for both pieces. ESTIMATE method:
// printed volume from solid volume times an effective density factor of 0.4
// (thin walls plus 20% infill), PLA density 1.24 g per cm3, effective
// deposition 8 mm3 per s, plus 15% for travel and retraction. Slicer time is
// the truth; this number is for scheduling only.

// ---------------- parameters, all mm ----------------
board_w = 27;            // ESP32-CAM board width
board_l = 40.5;          // ESP32-CAM board length
tray_w = 35;             // tray width (board + rails + clearance)
tray_l = 47;             // tray length (board + bottom lip + margin)
back_t = 3;              // tray back plate thickness
rail_w = 3;              // side rail width
rail_h = 8;              // side rail height above the back plate
ledge_w = 2;             // board support ledge width
ledge_h = 6;             // ledge height, leaves 6 mm pin clearance below board
lip_t = 2;               // front lip thickness
lip_overlap = 2.5;       // how far the front lips reach over the board edges
frame_t = 2.5;           // front frame thickness
lens_from_top = 9;       // lens center distance from the board top edge
lens_cx = 0;             // lens center offset from board center (0 = centered)
lens_window_d = 12;      // lens window diameter (barrel is about 10 mm)
flange_d = 12;           // mounting flange depth

// ---------------- tray ----------------
module tray() {
  difference() {
    union() {
      cube([tray_w, tray_l, back_t]);                           // back plate
      translate([0, 0, back_t])
        cube([rail_w, tray_l, rail_h]);                         // left rail
      translate([tray_w - rail_w, 0, back_t])
        cube([rail_w, tray_l, rail_h]);                         // right rail
      translate([rail_w, 0, back_t])
        cube([ledge_w, tray_l, ledge_h]);                       // left ledge
      translate([tray_w - rail_w - ledge_w, 0, back_t])
        cube([ledge_w, tray_l, ledge_h]);                       // right ledge
      translate([0, 0, back_t + rail_h])
        cube([rail_w + lip_overlap, tray_l, lip_t]);            // left front lip
      translate([tray_w - rail_w - lip_overlap, 0, back_t + rail_h])
        cube([rail_w + lip_overlap, tray_l, lip_t]);            // right front lip
      translate([0, 0, back_t])
        cube([tray_w, 4, rail_h]);                              // bottom lip
      translate([0, -flange_d, 0])
        cube([tray_w, flange_d, back_t]);                       // flange
    }
    // vent slots in the back plate, 2 columns x 3 rows
    for (vx = [8, 25], vy = [10, 22, 34])
      translate([vx, vy, -1]) cube([2, 10, back_t + 2]);
    // screw holes through lips and rails, 2.8 mm for M3 self-tapping
    for (sx = [1.5, tray_w - 1.5], sy = [6, 41])
      translate([sx, sy, back_t])
        cylinder(h = rail_h + lip_t + 1, d = 2.8, $fn = 16);
    // flange bolt holes and center tie slot
    translate([7, -6, -1]) cylinder(h = back_t + 2, d = 4.5, $fn = 24);
    translate([tray_w - 7, -6, -1])
      cylinder(h = back_t + 2, d = 4.5, $fn = 24);
    translate([tray_w/2 - 5, -8, -1]) cube([10, 4, back_t + 2]);
  }
}

// ---------------- front frame ----------------
module frame() {
  difference() {
    cube([tray_w, tray_l, frame_t]);
    // lens window, clear circular opening, no plastic over the lens
    translate([tray_w/2 + lens_cx, tray_l - lens_from_top, -1])
      cylinder(h = frame_t + 2, d = lens_window_d, $fn = 48);
    // vent slots, 2 columns x 2 rows
    for (vx = [8, 25], vy = [8, 22])
      translate([vx, vy, -1]) cube([2, 12, frame_t + 2]);
    // screw holes, 3.4 mm clearance for M3
    for (sx = [1.5, tray_w - 1.5], sy = [6, 41])
      translate([sx, sy, -1])
        cylinder(h = frame_t + 2, d = 3.4, $fn = 16);
  }
}

// ---------------- layout on the bed ----------------
tray();
translate([45, 0, 0]) frame();

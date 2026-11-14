# MARKERS.md: checkpoint markers

How to generate, print, place, and verify the PocketNav checkpoint
markers, and what the ArUco stretch goal is.

## What these markers are

Six printed square markers, one per checkpoint, detected by the iOS
app with ARKit image anchors (`ARReferenceImage`). Each marker is a
distinctive high-contrast pattern: a black border ring, a
pseudo-random inner grid, and a big digit (1-6) in the middle. ARKit
matches what the camera sees against the reference images bundled in
the app and reports an `ARImageAnchor` with the checkpoint id and
pose. No decoder runs on the phone.

**These default markers are NOT true ArUco codes.** They carry no
encoded ID bits and nothing decodes them. The checkpoint identity
comes from which reference image matched: `marker-1.png` is
`checkpoint-1`. That is a deliberate design choice, not a shortcut:
image anchors need no extra dependency, they work this weekend, and
they identify each checkpoint exactly as the demo needs.

## Generate

Stdlib only, no install, deterministic (the same command always
produces the same markers, so re-printing is safe):

```sh
python3 generate_markers.py
python3 generate_markers.py --outdir ./markers --count 6
```

Output in `markers/`:

- `marker-1.png` through `marker-6.png`, 1600x1600 px each.
- `markers.html`, the print sheet (one marker per page at 20 cm).
- `markers.json`, manifest with file, checkpoint id, physical width.

Already generated in this folder: the six PNGs, the HTML sheet, and
the manifest are committed alongside this file. Regenerate only if
you change the count or the size.

### Optional: true ArUco markers

If you want real ArUco codes (for the stretch goal below, or because
a judge asks), generate them on the laptop with OpenCV. This touches
only the laptop; OpenCV is never part of the iOS app.

```sh
pip install opencv-python
python3 generate_markers.py --aruco
```

This writes real `DICT_4X4_50` markers (ids 0-5) to the same
`marker-1.png` through `marker-6.png` filenames. The app detects
them exactly the same way, as image anchors. After regenerating,
rebuild the app so the new PNGs are in the bundle.

## Print

1. Open `markers/markers.html` in a browser.
2. Print at **100 percent scale**. Turn OFF "fit to page" / "shrink
   to fit". This is the step everyone gets wrong.
3. Check the black scale bar on the sheet with a ruler: it must
   measure exactly 20 cm. If it does not, fix the print scale and
   reprint. The app expects a 0.20 m physical width
   (`ARSessionManager.markerPhysicalWidthM`); a wrong print size
   shifts every checkpoint pose.
4. Use matte paper if available. Glossy paper glares under stage
   lights and kills detection.
5. Print two sets: one for the course, one spare in case a marker
   gets torn or taped over.

## Place

- Tape markers flat on the floor or on low stands along the course,
  facing the cart path. A marker on the floor works if the phone
  looks down at it; a marker on a small vertical stand works if the
  phone looks ahead. Pick one orientation and keep it consistent.
- Space checkpoints along the course so the cart passes one every
  few meters, including one near the start (an early anchor resets
  the drift term) and one near the end (the return error is the
  headline drift number).
- Keep markers out of direct glare and out of deep shadow. Even,
  bright light is what ARKit wants.
- Do not place two markers where both are in view at once at similar
  size: ARKit handles it, but the demo is cleaner with one
  checkpoint crossing at a time.
- Measure the course with a tape measure (rows 0.75 m apart like
  corn rows). The ATE ground truth is only as good as the tape job.

## Add to the app

The six PNGs are already referenced in `PocketNav.xcodeproj` and
copied into the app bundle at build time. If you regenerate them
(after `--aruco`, or a new count), just rebuild: Xcode picks up the
changed files. If you add markers by hand instead, drag them into
the project and tick the app target; files not in the target are not
in the bundle, and the app starts with the status message "Running
without markers" if none are found.

## Verify detection

1. Run the app on the phone, tap Start run.
2. Point the camera at marker 1 from about 1 m, straight on, in
   good light. `checkpoint-1` should appear in the run stats
   ("seen 1x") within a second, and the receiver should print a
   checkpoint line.
3. Repeat for all six markers. If one never fires, check glare,
   distance (stay under 2 m), and that the printed size is 20 cm.
4. Walk the cart past a marker at cart speed. Detection while
   moving is the real test; a marker that only fires when the phone
   is still is a marker to reprint or relight.

## Stretch goal: true ArUco ID decoding

If time remains after the core demo works, the team can decode real
ArUco IDs on the phone instead of matching image anchors. The honest
options, in order of effort:

1. **OpenCV via Swift Package Manager** (`opencv2` XCFramework):
   `cv::aruco::ArucoDetector` on frames pulled from the AR session.
   Heavy integration for a weekend, and the known reason this was
   not the default.
2. **Vision framework**: Vision detects QR codes and barcodes, not
   ArUco markers, so it does not solve this directly. Do not promise
   a Vision ArUco path to a judge.

Fallback, always available: image anchors. They already identify
each checkpoint, they need no dependency, and they are what the demo
runs on. The stretch goal adds ID decoding robustness, not a new
capability the demo depends on.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| No marker ever detected | PNGs not in the bundle | Check the app status message; check the target tick in Xcode; rebuild |
| Detection only very close | Printed too small | Reprint at 100 percent, check the 20 cm bar |
| Detection flickers | Glare or low light | Matte paper, re-angle the marker, add light |
| Wrong checkpoint id fires | Markers swapped on the course | Check the digit on each marker against its course position |
| Detection works still, fails moving | Motion blur at cart speed | Slow the cart, add light (shorter exposure), keep the phone rigid |

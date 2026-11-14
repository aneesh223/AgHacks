#!/usr/bin/env python3
"""Generate the PocketNav printable checkpoint markers.

Default mode is stdlib only (no pip install): it draws 6 distinctive
high-contrast ArUco-style fiducial markers as PNG files and a printable
HTML contact sheet. The iOS app detects these with ARKit image anchors
(ARReferenceImage), which works with any distinctive image, so these
markers need no decoder and no OpenCV anywhere in the pipeline.

These default markers are NOT true ArUco codes: they carry no encoded
ID bits, and nothing decodes them. The checkpoint identity comes from
which reference image ARKit matched (marker-1.png is checkpoint-1).
True ArUco ID decoding (Vision framework or OpenCV) is a stretch goal;
image anchors are the fallback and the default.

Optional true-ArUco mode (--aruco) uses opencv-python on the laptop
ONLY, to generate real DICT_4X4_50 markers. The app still detects them
as image anchors, exactly the same way. OpenCV is never part of the
iOS app.

Usage:
    python3 generate_markers.py
    python3 generate_markers.py --outdir ./markers --count 6
    python3 generate_markers.py --aruco        # needs: pip install opencv-python

Output in <outdir>:
    marker-1.png ... marker-6.png   1600x1600 px each (stdlib mode)
    markers.html                    print sheet, each marker at 20 cm
    markers.json                    manifest: file, id, physical width

Print: open markers.html in a browser, print at 100 percent scale
(no "fit to page"), and check the 20 cm scale bar with a ruler. The
app expects a 0.20 m physical width (ARSessionManager
markerPhysicalWidthM). Matte paper, taped flat, no glare.
"""

import argparse
import json
import os
import random
import struct
import sys
import zlib

# 3x5 pixel font for the checkpoint digit in the middle of each marker.
# Each digit is 5 rows of 3 bits; 1 is black. Digits are asymmetric
# under rotation, which also gives ARKit an orientation cue.
DIGITS_3X5 = {
    "0": ["111", "101", "101", "101", "111"],
    "1": ["010", "110", "010", "010", "111"],
    "2": ["111", "001", "111", "100", "111"],
    "3": ["111", "001", "111", "001", "111"],
    "4": ["101", "101", "111", "001", "001"],
    "5": ["111", "100", "111", "001", "111"],
    "6": ["111", "100", "111", "101", "111"],
    "7": ["111", "001", "010", "010", "010"],
    "8": ["111", "101", "111", "101", "111"],
    "9": ["111", "101", "111", "001", "111"],
}

GRID = 12          # marker grid is 12x12 cells including the border ring
QUIET_CELLS = 2    # white quiet zone around the marker, in cells


# -- minimal grayscale PNG writer (stdlib only) --

def _png_chunk(kind, data):
    chunk = struct.pack(">I", len(data)) + kind + data
    chunk += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return chunk


def write_png_gray(path, rows):
    """Write rows (list of bytes-like rows, 0 black, 255 white) as an
    8-bit grayscale PNG."""
    height = len(rows)
    width = len(rows[0])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    raw = b"".join(b"\x00" + bytes(row) for row in rows)  # filter 0 per row
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(raw, level=9))
        + _png_chunk(b"IEND", b"")
    )
    with open(path, "wb") as fh:
        fh.write(png)


# -- marker pattern --

def _rotated(grid):
    n = len(grid)
    return [[grid[n - 1 - c][r] for c in range(n)] for r in range(n)]


def _is_asymmetric(grid):
    """True if the grid differs from its 90, 180, and 270 degree
    rotations, so the marker has a detectable orientation."""
    r = grid
    for _ in range(3):
        r = _rotated(r)
        if r == grid:
            return False
    return True


def make_pattern(checkpoint_id):
    """Build the 12x12 cell grid for one checkpoint. Deterministic:
    the same id always yields the same marker, so re-printing is safe.
    1 is black, 0 is white."""
    inner = GRID - 2  # 10x10 inside the border ring
    for attempt in range(100):
        rng = random.Random(1000 + checkpoint_id * 17 + attempt)
        grid = [[0] * GRID for _ in range(GRID)]
        # Black border ring.
        for i in range(GRID):
            grid[0][i] = grid[GRID - 1][i] = 1
            grid[i][0] = grid[i][GRID - 1] = 1
        # Pseudo-random inner cells.
        blacks = 0
        for r in range(1, GRID - 1):
            for c in range(1, GRID - 1):
                bit = rng.getrandbits(1)
                grid[r][c] = bit
                blacks += bit
        # Keep the black fraction in a sane band for contrast.
        frac = blacks / (inner * inner)
        if not (0.35 <= frac <= 0.65):
            continue
        # Center digit block: 5 wide x 7 tall white block with the
        # 3x5 digit in black, centered. Rows 3..9, cols 4..8.
        for r in range(3, 10):
            for c in range(4, 9):
                grid[r][c] = 0
        digit = DIGITS_3X5[str(checkpoint_id % 10)]
        for dr, row in enumerate(digit):
            for dc, ch in enumerate(row):
                grid[4 + dr][5 + dc] = int(ch)
        if _is_asymmetric(grid):
            return grid
    raise RuntimeError("could not generate an asymmetric pattern")


def render_png(grid, cell_px):
    """Expand a cell grid to grayscale pixel rows with a quiet zone."""
    total_cells = GRID + 2 * QUIET_CELLS
    size = total_cells * cell_px
    rows = []
    for py in range(size):
        gr = py // cell_px - QUIET_CELLS
        row = bytearray()
        for px in range(size):
            gc = px // cell_px - QUIET_CELLS
            if 0 <= gr < GRID and 0 <= gc < GRID:
                row.append(0 if grid[gr][gc] else 255)
            else:
                row.append(255)  # quiet zone is white
        rows.append(bytes(row))
    return rows


# -- HTML print sheet --

HTML_TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>PocketNav checkpoint markers</title>
<style>
  @page {{ size: letter; margin: 1cm; }}
  body {{ font-family: sans-serif; }}
  .page {{ page-break-after: always; text-align: center; }}
  .marker {{ width: {size_cm}cm; height: {size_cm}cm; margin: 0 auto; }}
  .marker img {{ width: 100%; height: 100%; image-rendering: pixelated; }}
  .label {{ font-size: 20pt; font-weight: bold; margin-top: 0.4cm; }}
  .note {{ font-size: 10pt; color: #444; }}
  .scalebar {{ width: {size_cm}cm; height: 0.5cm; background: #000;
               margin: 0.5cm auto 0.1cm auto; }}
  .scalelabel {{ font-size: 10pt; }}
</style></head>
<body>
<p class="note">Print at 100 percent scale (turn OFF "fit to page"). Check the
black bar below with a ruler: it must measure exactly {size_cm} cm. Matte
paper, taped flat, no glare. Markers are detected by ARKit image anchors;
they are ArUco-style fiducials, not decoded ArUco codes.</p>
{pages}
</body></html>
"""

PAGE_TEMPLATE = """<div class="page">
<div class="marker"><img src="{file}" alt="checkpoint {cid}"></div>
<div class="label">CHECKPOINT {cid}</div>
<div class="scalebar"></div>
<div class="scalelabel">This bar must measure {size_cm} cm. If it does not, fix the print scale.</div>
</div>
"""


def write_html(outdir, count, size_cm):
    pages = "".join(
        PAGE_TEMPLATE.format(file="marker-%d.png" % i, cid=i, size_cm=size_cm)
        for i in range(1, count + 1)
    )
    path = os.path.join(outdir, "markers.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(HTML_TEMPLATE.format(size_cm=size_cm, pages=pages))
    return path


def write_manifest(outdir, count, size_cm, mode):
    manifest = [
        {
            "checkpoint_id": "checkpoint-%d" % i,
            "file": "marker-%d.png" % i,
            "physical_width_m": size_cm / 100.0,
            "mode": mode,
        }
        for i in range(1, count + 1)
    ]
    path = os.path.join(outdir, "markers.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
    return path


# -- generation modes --

def generate_stdlib(outdir, count, size_cm, cell_px):
    os.makedirs(outdir, exist_ok=True)
    for i in range(1, count + 1):
        grid = make_pattern(i)
        rows = render_png(grid, cell_px)
        path = os.path.join(outdir, "marker-%d.png" % i)
        write_png_gray(path, rows)
        print("wrote %s (%dx%d px)" % (path, len(rows[0]), len(rows)))
    html = write_html(outdir, count, size_cm)
    manifest = write_manifest(outdir, count, size_cm, "image-anchor-fiducial")
    print("wrote %s" % html)
    print("wrote %s" % manifest)


def generate_aruco(outdir, count, size_cm):
    """True ArUco markers via opencv-python, laptop only. The app still
    detects them as image anchors; no ArUco decoding runs on the phone."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        print("ERROR: --aruco needs opencv-python on this laptop.", file=sys.stderr)
        print("Install it with:  pip install opencv-python", file=sys.stderr)
        print("Or run without --aruco: the stdlib markers work the same way", file=sys.stderr)
        print("with ARKit image anchors, and need no install at all.", file=sys.stderr)
        return 1
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    os.makedirs(outdir, exist_ok=True)
    for i in range(count):
        size_px = 1200
        if hasattr(cv2.aruco, "generateImageMarker"):
            img = cv2.aruco.generateImageMarker(dictionary, i, size_px, borderBits=1)
        else:  # opencv < 4.7
            img = np.zeros((size_px, size_px), dtype=np.uint8)
            cv2.aruco.drawMarker(dictionary, i, size_px, img, 1)
        # White quiet zone around the marker (25 percent of the size).
        border = size_px // 4
        img = cv2.copyMakeBorder(img, border, border, border, border,
                                 cv2.BORDER_CONSTANT, value=255)
        path = os.path.join(outdir, "marker-%d.png" % (i + 1))
        cv2.imwrite(path, img)
        print("wrote %s (true ArUco id %d, DICT_4X4_50)" % (path, i))
    html = write_html(outdir, count, size_cm)
    manifest = write_manifest(outdir, count, size_cm, "aruco-dict-4x4-50")
    print("wrote %s" % html)
    print("wrote %s" % manifest)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Generate PocketNav printable checkpoint markers.")
    parser.add_argument("--outdir", default="./markers",
                        help="output directory (default ./markers)")
    parser.add_argument("--count", type=int, default=6,
                        help="number of markers (default 6, ids 1..6)")
    parser.add_argument("--size-cm", type=int, default=20,
                        help="printed marker size in cm (default 20)")
    parser.add_argument("--cell-px", type=int, default=100,
                        help="pixels per cell, stdlib mode only (default 100)")
    parser.add_argument("--aruco", action="store_true",
                        help="generate true ArUco markers (needs opencv-python)")
    args = parser.parse_args(argv)
    if args.count < 1 or args.count > 9:
        print("ERROR: --count must be 1..9 (single digit in the marker).", file=sys.stderr)
        return 1
    if args.aruco:
        rc = generate_aruco(args.outdir, args.count, args.size_cm)
    else:
        generate_stdlib(args.outdir, args.count, args.size_cm, args.cell_px)
        rc = 0
    if rc == 0:
        print()
        print("Next steps:")
        print("1. Open %s in a browser and print at 100 percent scale." % os.path.join(args.outdir, "markers.html"))
        print("2. Check the 20 cm scale bar with a ruler.")
        print("3. Add marker-1.png .. marker-%d.png to the Xcode project" % args.count)
        print("   (drag into the PocketNav group, tick the app target).")
        print("4. Tape the markers flat along the course, facing the cart path.")
    return rc


if __name__ == "__main__":
    sys.exit(main())

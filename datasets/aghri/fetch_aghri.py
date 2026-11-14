#!/usr/bin/env python3
"""Range-fetch selected files from AGHRI part ZIPs on Figshare.

The AGHRI dataset is 10 ZIP parts totalling about 74 GB. Each part is
5 to 11 GB. Downloading whole parts for two annotation JSON files
would waste hours and disk, so this script fetches only what the
PocketGuard eval needs, using HTTP Range requests:

  1. Resolve the Figshare ndownloader URL to its presigned S3 URL
     (302 redirect, 10 s expiry, so every fetch re-resolves).
  2. Fetch the ZIP tail, parse the End of Central Directory (and the
     ZIP64 records, since every part is over 4 GB).
  3. Fetch the central directory, find the target entries.
  4. Range-fetch each target's compressed data and decompress it.

Targets (the only files the tracker eval needs):
  part 7 (file 71212678, 8,341,703,765 B):
    in_vine_1push_3pick_1carry_diff_st_ly_11_06_2024_3_label/
      annotations/lidar_ann.json
  part 6 (file 71209999, 10,602,283,348 B):
    in_straw_3push_diff_mv_11_07_2024_1_label/
      annotations/lidar_ann.json

No login is needed: the Figshare record is public (CC BY 4.0) and the
ndownloader links work without authentication.

Usage:
  python3 fetch_aghri.py
Writes the two JSON files into annotations/ and a manifest JSON
recording byte ranges, sizes, and SHA-256 hashes.
"""

from __future__ import annotations

import hashlib
import json
import struct
import urllib.request
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "annotations"

NDOWNLOADER = "https://ndownloader.figshare.com/files/{}"

# file id, total size in bytes (from the Figshare API record),
# target path inside the ZIP, output name
TARGETS = [
    (
        71212678,
        8341703765,
        "dataset_part7/in_vine_1push_3pick_1carry_diff_st_ly_11_06_2024_3_label"
        "/annotations/lidar_ann.json",
        "in_vine_1push_3pick_1carry_diff_st_ly_11_06_2024_3_lidar_ann.json",
    ),
    (
        71209999,
        10602283348,
        "dataset_part6/in_straw_3push_diff_mv_11_07_2024_1_label"
        "/annotations/lidar_ann.json",
        "in_straw_3push_diff_mv_11_07_2024_1_lidar_ann.json",
    ),
]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def resolve_presigned(file_id: int) -> str:
    """HEAD the ndownloader URL and return the S3 presigned Location."""
    req = urllib.request.Request(
        NDOWNLOADER.format(file_id), method="HEAD"
    )
    opener = urllib.request.build_opener(NoRedirect)
    try:
        opener.open(req, timeout=30)
    except urllib.error.HTTPError as exc:
        if exc.code in (301, 302, 303, 307, 308):
            loc = exc.headers.get("Location")
            if loc:
                return loc
        raise
    raise RuntimeError(f"no redirect for file {file_id}")


def fetch_range(url: str, start: int, end: int) -> bytes:
    """GET bytes [start, end) from url with a Range header."""
    req = urllib.request.Request(
        url, headers={"Range": f"bytes={start}-{end - 1}"}
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        if resp.status != 206:
            raise RuntimeError(f"Range request got HTTP {resp.status}")
        return resp.read()


def fetch_range_fresh(file_id: int, start: int, end: int,
                      attempts: int = 3) -> bytes:
    """Range-fetch with a freshly resolved presigned URL (10 s expiry)."""
    last: Exception | None = None
    for _ in range(attempts):
        try:
            url = resolve_presigned(file_id)
            data = fetch_range(url, start, end)
            if len(data) != end - start:
                raise RuntimeError(
                    f"short read: got {len(data)} of {end - start} bytes"
                )
            return data
        except Exception as exc:  # noqa: BLE001 - retry then report
            last = exc
    raise RuntimeError(f"range fetch failed after {attempts} attempts: {last}")


def parse_central_directory(data: bytes) -> dict[str, dict]:
    """Parse raw central-directory bytes into {filename: entry}."""
    entries: dict[str, dict] = {}
    off = 0
    while off + 46 <= len(data):
        sig = data[off:off + 4]
        if sig != b"PK\x01\x02":
            break
        (ver_made, ver_need, flags, method, _mtime, _mdate, _crc,
         comp_size, uncomp_size, name_len, extra_len, comment_len,
         _disk, _int_attr, _ext_attr, local_off) = struct.unpack(
            "<HHHHHHIIIHHHHHII", data[off + 4:off + 46]
        )
        name = data[off + 46:off + 46 + name_len].decode("utf-8")
        extra = data[off + 46 + name_len:off + 46 + name_len + extra_len]
        # ZIP64 extra field (tag 0x0001) overrides 0xFFFFFFFF values.
        if comp_size == 0xFFFFFFFF or uncomp_size == 0xFFFFFFFF \
                or local_off == 0xFFFFFFFF:
            eoff = 0
            while eoff + 4 <= len(extra):
                tag, size = struct.unpack("<HH", extra[eoff:eoff + 4])
                body = extra[eoff + 4:eoff + 4 + size]
                if tag == 0x0001:
                    vals = struct.unpack(
                        "<" + "Q" * (len(body) // 8), body
                    )
                    vi = 0
                    if uncomp_size == 0xFFFFFFFF:
                        uncomp_size = vals[vi]; vi += 1
                    if comp_size == 0xFFFFFFFF:
                        comp_size = vals[vi]; vi += 1
                    if local_off == 0xFFFFFFFF:
                        local_off = vals[vi]; vi += 1
                    break
                eoff += 4 + size
        entries[name] = {
            "method": method,
            "comp_size": comp_size,
            "uncomp_size": uncomp_size,
            "local_off": local_off,
            "flags": flags,
        }
        off += 46 + name_len + extra_len + comment_len
    return entries


def get_central_directory(file_id: int, total_size: int) -> dict[str, dict]:
    """Fetch and parse the central directory of one part ZIP."""
    tail_len = 256 * 1024
    tail = fetch_range_fresh(file_id, total_size - tail_len, total_size)
    eocd_pos = tail.rfind(b"PK\x05\x06")
    if eocd_pos < 0:
        raise RuntimeError("EOCD signature not found in ZIP tail")
    eocd = tail[eocd_pos:eocd_pos + 22]
    (_disk, _cd_disk, _n_disk, _n_total, cd_size, cd_off,
     _comment_len) = struct.unpack("<HHHHIIH", eocd[4:22])
    if cd_size == 0xFFFFFFFF or cd_off == 0xFFFFFFFF:
        # ZIP64 EOCD locator sits 20 bytes before the EOCD.
        loc = tail[eocd_pos - 20:eocd_pos]
        if loc[:4] != b"PK\x06\x07":
            raise RuntimeError("ZIP64 EOCD locator not found")
        (zip64_eocd_off,) = struct.unpack("<Q", loc[8:16])
        z64 = fetch_range_fresh(file_id, zip64_eocd_off,
                                zip64_eocd_off + 56)
        if z64[:4] != b"PK\x06\x06":
            raise RuntimeError("ZIP64 EOCD signature not found")
        # ZIP64 EOCD layout after the signature: record size (8),
        # version made by (2), version needed (2), disk (4),
        # CD start disk (4), entries on disk (8), total entries (8),
        # CD size (8), CD offset (8).
        (_rec_size, _ver_made, _ver_need, _disk2, _cd_disk2,
         _n_disk2, _n_total2, cd_size, cd_off) = struct.unpack(
            "<QHHIIQQQQ", z64[4:56]
        )
    print(f"  central directory: {cd_size} bytes at offset {cd_off}")
    cd_bytes = fetch_range_fresh(file_id, cd_off, cd_off + cd_size)
    return parse_central_directory(cd_bytes)


def fetch_entry(file_id: int, entry: dict) -> bytes:
    """Range-fetch one entry's compressed data and decompress it."""
    local_off = entry["local_off"]
    comp_size = entry["comp_size"]
    header = fetch_range_fresh(file_id, local_off, local_off + 30)
    if header[:4] != b"PK\x03\x04":
        raise RuntimeError("local file header signature not found")
    name_len, extra_len = struct.unpack("<HH", header[26:30])
    data_start = local_off + 30 + name_len + extra_len
    comp = fetch_range_fresh(file_id, data_start, data_start + comp_size)
    if entry["method"] == 0:
        raw = comp
    elif entry["method"] == 8:
        raw = zlib.decompress(comp, -15)
    else:
        raise RuntimeError(f"unsupported compression method {entry['method']}")
    if len(raw) != entry["uncomp_size"]:
        raise RuntimeError(
            f"size mismatch: got {len(raw)}, expected {entry['uncomp_size']}"
        )
    return raw


def main() -> None:
    OUT.mkdir(exist_ok=True)
    manifest: dict[str, dict] = {}
    for file_id, total_size, zip_path, out_name in TARGETS:
        print(f"part file {file_id} ({total_size} bytes)")
        entries = get_central_directory(file_id, total_size)
        print(f"  {len(entries)} entries in central directory")
        seq_prefix = zip_path.split("/annotations/")[0] + "/"
        seq_files = [n for n in entries if n.startswith(seq_prefix)]
        print(f"  {len(seq_files)} files under {seq_prefix}")
        if zip_path not in entries:
            raise RuntimeError(f"target not in archive: {zip_path}")
        raw = fetch_entry(file_id, entries[zip_path])
        out_path = OUT / out_name
        out_path.write_bytes(raw)
        sha = hashlib.sha256(raw).hexdigest()
        print(f"  wrote {out_path} ({len(raw)} bytes, sha256 {sha[:16]}...)")
        manifest[out_name] = {
            "figshare_file_id": file_id,
            "zip_path": zip_path,
            "bytes": len(raw),
            "sha256": sha,
            "sequence_files_in_part": len(seq_files),
        }
    (HERE / "fetch_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print("wrote fetch_manifest.json")


if __name__ == "__main__":
    main()

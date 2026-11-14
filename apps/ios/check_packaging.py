#!/usr/bin/env python3
"""Check a built iOS app bundle. Does not sign, install or launch anything."""
import argparse
import os
from pathlib import Path
import plistlib

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("app", type=Path, help="built .app directory")
args = parser.parse_args()
with (args.app / "Info.plist").open("rb") as source:
    info = plistlib.load(source)
for key in ("CFBundleIdentifier", "CFBundleExecutable", "CFBundleName",
            "CFBundlePackageType", "CFBundleShortVersionString", "CFBundleVersion"):
    value = info.get(key)
    if not isinstance(value, str) or not value.strip() or "$" in value:
        raise SystemExit(f"FAIL packaging: missing or unresolved {key}")
if info["CFBundlePackageType"] != "APPL":
    raise SystemExit("FAIL packaging: bundle is not an APPL")
executable = info["CFBundleExecutable"]
if Path(executable).name != executable or executable in (".", ".."):
    raise SystemExit("FAIL packaging: executable must name a file inside the app")
binary = args.app / executable
if not binary.is_file() or binary.stat().st_size == 0 or not os.access(binary, os.X_OK):
    raise SystemExit("FAIL packaging: declared executable is missing, empty or not executable")
print(f"COMPUTED packaging PASS: {info['CFBundleIdentifier']}, executable {executable}, "
      f"version {info['CFBundleShortVersionString']} build {info['CFBundleVersion']}")

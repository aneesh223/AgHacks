#!/usr/bin/env python3
"""The ESP32-CAM access point password must not live in the repo.

Checks, all on the host, no board:
  1. No tracked text file contains the password that was committed
     before this check existed. It is matched by SHA-256 so this file
     does not repeat it.
  2. The sketch takes its password from wifi_config.h and holds no
     string literal for it.
  3. wifi_secrets.h is ignored by git and is not tracked; the example
     file is tracked and ships an empty password.
  4. wifi_config.h refuses to compile without wifi_secrets.h, refuses
     a password shorter than 8 characters (the WPA2 minimum, PROVED,
     IEEE 802.11i passphrase length 8 to 63), and compiles with a
     valid one.

Run from anywhere: python firmware/esp32cam/test_wifi_secret.py
Exit 0 means every check passed. A pass says nothing about a board.
"""
import hashlib
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SKETCH_DIR = HERE / "esp32cam"
SKETCH = SKETCH_DIR / "esp32cam.ino"
CONFIG = SKETCH_DIR / "wifi_config.h"
EXAMPLE = SKETCH_DIR / "wifi_secrets.example.h"
SECRETS_REL = "firmware/esp32cam/esp32cam/wifi_secrets.h"

# SHA-256 of the 13 character password that was in the sketch and six
# documents until this check landed. It stays in git history, so it is
# public and must never be used on a board again.
RETIRED_SHA256 = "8bff9462ba5eebdcf0dbb019e876c06d71fac92147a0bd5821823dab5992d062"
RETIRED_LEN = 13
TOKEN = re.compile(r"[A-Za-z0-9-]{%d,}" % RETIRED_LEN)
MIN_PASS_LEN = 8

failures = []


def check(name, ok, detail=""):
    print("%s %s%s" % ("PASS" if ok else "FAIL", name, (": " + detail) if detail and not ok else ""))
    if not ok:
        failures.append(name)


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def tracked_files():
    out = git("ls-files", "-z").stdout
    return [f for f in out.split("\0") if f]


def retired_password_hits():
    hits = []
    seen = {}
    for rel in tracked_files():
        path = ROOT / rel
        try:
            data = path.read_bytes()
        except OSError:
            continue
        if b"\0" in data[:8192]:
            continue
        text = data.decode("utf-8", errors="ignore")
        for run in set(TOKEN.findall(text)):
            # Every window of the retired length inside a longer run.
            for i in range(len(run) - RETIRED_LEN + 1):
                piece = run[i:i + RETIRED_LEN]
                if piece not in seen:
                    seen[piece] = hashlib.sha256(piece.encode()).hexdigest() == RETIRED_SHA256
                if seen[piece]:
                    hits.append(rel)
                    break
            else:
                continue
            break
    return sorted(set(hits))


def compile_config(secrets_text):
    """Compile a one line translation unit that includes wifi_config.h.

    secrets_text None means no wifi_secrets.h next to it.
    """
    cxx = shutil.which("c++") or shutil.which("g++")
    if cxx is None:
        return None, "no C++ compiler on PATH"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        shutil.copy(CONFIG, tmp / "wifi_config.h")
        if secrets_text is not None:
            (tmp / "wifi_secrets.h").write_text(secrets_text)
        (tmp / "tu.cpp").write_text('#include "wifi_config.h"\nint main() { return AP_PASS[0] == 0; }\n')
        proc = subprocess.run([cxx, "-std=c++11", "-fsyntax-only", "tu.cpp"],
                              cwd=tmp, capture_output=True, text=True)
        return proc.returncode == 0, proc.stderr


def main():
    hits = retired_password_hits()
    check("no tracked file holds the retired password", not hits, ", ".join(hits))

    sketch = SKETCH.read_text()
    check("sketch includes wifi_config.h", '#include "wifi_config.h"' in sketch)
    literal = re.search(r"AP_PASS\s*=\s*\"", sketch)
    check("sketch holds no password literal", literal is None)

    check("wifi_config.h exists", CONFIG.is_file())
    check("example secrets file exists", EXAMPLE.is_file())
    if EXAMPLE.is_file():
        m = re.search(r"#define\s+WIFI_AP_PASS\s+\"([^\"]*)\"", EXAMPLE.read_text())
        check("example ships an empty password", m is not None and m.group(1) == "")

    ignored = git("check-ignore", "-q", SECRETS_REL).returncode == 0
    check("wifi_secrets.h is ignored by git", ignored)
    check("wifi_secrets.h is not tracked", SECRETS_REL not in tracked_files())

    if CONFIG.is_file():
        ok, err = compile_config(None)
        if ok is None:
            check("C++ compiler available", False, err)
        else:
            check("refuses to compile without wifi_secrets.h", ok is False and "wifi_secrets" in err)
            ok, err = compile_config('#define WIFI_AP_PASS ""\n')
            check("refuses an empty password", ok is False and "WIFI_AP_PASS" in err)
            ok, err = compile_config('#define WIFI_AP_PASS "%s"\n' % ("x" * (MIN_PASS_LEN - 1)))
            check("refuses a 7 character password", ok is False)
            ok, err = compile_config('#define WIFI_AP_PASS "%s"\n' % ("x" * 64))
            check("refuses a 64 character password", ok is False)
            ok, err = compile_config('#define WIFI_AP_PASS "%s"\n' % ("x" * MIN_PASS_LEN))
            check("accepts an 8 character password", ok is True, err)

    print("%d failed" % len(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

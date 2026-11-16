#!/usr/bin/env python3
"""The ESP32-CAM access point password must not live in the repo.

Checks, all on the host, no board:
  1. No tracked file, text or binary, contains the password that was
     committed before this check existed. It is matched by SHA-256 so
     this file does not repeat it. The match is on the exact bytes: a
     re-encoded copy (other case, base64, a line wrap) is not caught.
  2. The sketch takes its password from wifi_config.h, passes it to
     softAP by name, and holds no string literal for it. Only the
     example file defines WIFI_AP_PASS.
  3. wifi_secrets.h, backups of it and compiled sketches are ignored
     by git and none is tracked; the example file is tracked and
     ships an empty password.
  4. wifi_config.h refuses to compile without wifi_secrets.h, refuses
     a password outside 8 to 63 characters (PROVED, WPA2 passphrase
     length, IEEE 802.11i), and compiles with a valid one.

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

# SHA-256 of the password that was in the sketch and in six documents
# (COMPUTED, both counted on main at 99c9650) until this check landed.
# It is 13 characters long (COMPUTED). It stays in git history, so it
# is public and must never be used on a board again.
RETIRED_SHA256 = "8bff9462ba5eebdcf0dbb019e876c06d71fac92147a0bd5821823dab5992d062"
RETIRED_LEN = 13
TOKEN = re.compile(rb"[A-Za-z0-9-]{%d,}" % RETIRED_LEN)
MIN_PASS_LEN = 8   # PROVED, WPA2 passphrase minimum
MAX_PASS_LEN = 63  # PROVED, WPA2 passphrase maximum

failures = []


def check(name, ok, detail=""):
    print("%s %s%s" % ("PASS" if ok else "FAIL", name, (": " + detail) if detail and not ok else ""))
    if not ok:
        failures.append(name)


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def tracked_files():
    proc = git("ls-files", "-z")
    files = [f for f in proc.stdout.split("\0") if f]
    if proc.returncode != 0 or not files:
        # Without the file list every scan below would pass on nothing.
        print("FAIL git ls-files returned no tracked files: %s" % proc.stderr.strip())
        sys.exit(1)
    return files


def retired_password_hits():
    """Tracked files holding the retired password, scanned as raw bytes."""
    hits = []
    seen = {}
    for rel in tracked_files():
        try:
            data = (ROOT / rel).read_bytes()
        except OSError:
            continue
        found = False
        for run in set(TOKEN.findall(data)):
            # Every window of the retired length inside a longer run.
            for i in range(len(run) - RETIRED_LEN + 1):
                piece = run[i:i + RETIRED_LEN]
                if piece not in seen:
                    seen[piece] = hashlib.sha256(piece).hexdigest() == RETIRED_SHA256
                if seen[piece]:
                    found = True
                    break
            if found:
                break
        if found:
            hits.append(rel)
    return sorted(hits)


def code_lines(text):
    """Source lines with // comments and blank lines removed."""
    out = []
    for line in text.splitlines():
        line = line.split("//", 1)[0].strip()
        if line:
            out.append(line)
    return out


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

    files = tracked_files()
    sketch = code_lines(SKETCH.read_text())
    check("sketch includes wifi_config.h", '#include "wifi_config.h"' in sketch)
    check("sketch passes AP_PASS to softAP by name",
          any("softAP(AP_SSID, AP_PASS," in line for line in sketch))
    # softAP's second argument must be the name, never a literal.
    literal_call = [l for l in sketch if re.search(r"softAP\s*\([^,]*,\s*\"", l)]
    redefined = [l for l in sketch if re.search(r"\bAP_PASS\w*\b[^;]*=\s*\"|#\s*define\s+(WIFI_)?AP_PASS\b", l)]
    check("sketch holds no password literal", not literal_call and not redefined,
          "; ".join(literal_call + redefined))

    check("wifi_config.h exists", CONFIG.is_file())
    if CONFIG.is_file():
        config = code_lines(CONFIG.read_text())
        check("wifi_config.h takes AP_PASS from WIFI_AP_PASS only",
              "static const char* AP_PASS = WIFI_AP_PASS;" in config
              and not any(re.search(r"AP_PASS\s*=\s*\"", l) for l in config))
    check("example secrets file exists", EXAMPLE.is_file())
    if EXAMPLE.is_file():
        defs = re.findall(r"^\s*#\s*define\s+WIFI_AP_PASS\b(.*)$", EXAMPLE.read_text(), re.M)
        check("example ships one empty password", len(defs) == 1 and defs[0].strip() == '""')

    # Only the example may define the macro in a tracked file.
    definers = []
    for rel in files:
        if not rel.startswith("firmware/") or rel.endswith(".py"):
            continue
        try:
            text = (ROOT / rel).read_text(errors="ignore")
        except OSError:
            continue
        if re.search(r"^\s*#\s*define\s+WIFI_AP_PASS\b", text, re.M):
            definers.append(rel)
    check("only the example file defines WIFI_AP_PASS",
          definers == ["firmware/esp32cam/esp32cam/wifi_secrets.example.h"], ", ".join(definers))

    for rel in (SECRETS_REL, SECRETS_REL + ".bak",
                "firmware/esp32cam/esp32cam/esp32cam.ino.bin",
                "firmware/esp32cam/esp32cam/build/esp32cam.ino.elf"):
        check("git ignores %s" % rel.rsplit("/", 1)[1],
              git("check-ignore", "-q", "--no-index", rel).returncode == 0)
    check("the example file is not ignored",
          git("check-ignore", "-q", "--no-index",
              "firmware/esp32cam/esp32cam/wifi_secrets.example.h").returncode == 1)
    stray = [f for f in files
             if (f.rsplit("/", 1)[-1].startswith("wifi_secrets") and not f.endswith("wifi_secrets.example.h"))
             or (f.startswith("firmware/esp32cam/") and f.endswith((".bin", ".elf")))]
    check("no secrets file or compiled sketch is tracked", not stray, ", ".join(stray))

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
            ok, err = compile_config('#define WIFI_AP_PASS "%s"\n' % ("x" * (MAX_PASS_LEN + 1)))
            check("refuses a 64 character password", ok is False)
            ok, err = compile_config('#define WIFI_AP_PASS "abc\\0defghij"\n')
            check("refuses a short password padded past a NUL", ok is False)
            ok, err = compile_config('static const char* p = "xxxxxxxxxx";\n#define WIFI_AP_PASS p\n')
            check("refuses a password that is not a literal", ok is False)
            ok, err = compile_config('#define WIFI_AP_PASS "%s"\n' % ("x" * MIN_PASS_LEN))
            check("accepts an 8 character password", ok is True, err)
            ok, err = compile_config('#define WIFI_AP_PASS "%s"\n' % ("x" * MAX_PASS_LEN))
            check("accepts a 63 character password", ok is True, err)

    print("%d failed" % len(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

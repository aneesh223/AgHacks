#!/usr/bin/env python3
"""Turn a one file Arduino sketch into C++ when arduino-cli is not installed.

    python3 firmware/arduino/tests/ino_prototypes.py SKETCH_DIR > sketch.cpp

An .ino file may call a function before it is defined; the Arduino build
adds the missing prototypes. build_host_mega.sh uses arduino-cli for that
when it is installed and this script when it is not (the Linux CI runner).
The output has the same shape as `arduino-cli compile --preprocess`:
`#include <Arduino.h>`, the sketch, and one prototype per function placed
just before the first function, with #line markers.
test_host_mega.py checks that both tools give the same text for
mega_sonar and host_api_probe.

Limits: one .ino file per sketch; a function is only seen when its whole
signature is on one line that starts in column 0 and ends with `{`; no
default arguments, no templates. A sketch outside these limits needs
arduino-cli.
"""

import glob
import os
import re
import sys

# return type, name, (parameters), then the opening brace
FUNCTION = re.compile(r"^([A-Za-z_][^;={}()]*[ \t*&])([A-Za-z_]\w*)[ \t]*\(([^;{}]*)\)[ \t]*\{[ \t]*(//.*)?$")
NOT_A_FUNCTION = ("if", "for", "while", "switch")


def convert(path):
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    protos = []  # (1 based line number, prototype)
    for n, line in enumerate(lines, 1):
        m = FUNCTION.match(line)
        if m and m.group(2) not in NOT_A_FUNCTION:
            protos.append((n, "%s%s(%s);" % m.group(1, 2, 3)))
    if not protos:
        raise SystemExit("error: no function found in %s" % path)
    first = protos[0][0]
    mark = '#line %d "' + path.replace("\\", "\\\\").replace('"', '\\"') + '"'
    out = ["#include <Arduino.h>", mark % 1] + lines[:first - 1]
    for n, proto in protos:
        out += [mark % n, proto]
    out += [mark % first] + lines[first - 1:]
    return "\n".join(out) + "\n"


def main(argv):
    if len(argv) != 2:
        raise SystemExit("usage: ino_prototypes.py SKETCH_DIR")
    sketch = os.path.abspath(argv[1])
    inos = sorted(glob.glob(os.path.join(sketch, "*.ino")))
    if len(inos) != 1:
        raise SystemExit("error: %s needs exactly one .ino file, found %d" % (sketch, len(inos)))
    sys.stdout.write(convert(inos[0]))


if __name__ == "__main__":
    main(sys.argv)

"""Stdlib pairing URL and byte-mode QR encoder.

DESIGN: QR Model 2, level M, versions 1 through 6, all 8 masks;
GF(256) primitive polynomial 0x11D, format BCH polynomial 0x537.
DESIGN: contract host limit 253 characters, port range 1 through 65535;
renderers include a 4-module quiet zone, PNG default scale 8.
These are specification constants, not physical scanning evidence.
"""

import ipaddress
from itertools import groupby
import re
import struct
import zlib


def pairing_url(host, port) -> str:
    """Return only the fixed host and port query items, or raise ValueError."""
    if not isinstance(host, str) or not re.fullmatch(r"[A-Za-z0-9.-]{1,253}", host):
        raise ValueError("host must be an IPv4 address or an ASCII hostname")
    # Same rules as the phone's parser (RoverLogic PairingLink), pinned by
    # pairing-checks/contract-fixtures.json: no empty label except one
    # trailing dot, and a host of only digits and dots is a dotted quad.
    labels = host.split(".")
    if len(labels) > 1 and labels[-1] == "":
        labels.pop()
    if "" in labels:
        raise ValueError("host has an empty label")
    if re.fullmatch(r"[0-9.]+", host):
        try:
            ipaddress.IPv4Address(host)
        except ipaddress.AddressValueError as exc:
            raise ValueError("invalid IPv4 address") from exc
    if (isinstance(port, bool) or not isinstance(port, (int, str))
            or re.fullmatch(r"[0-9]+", str(port)) is None):
        raise ValueError("port must be decimal digits")
    port = int(port)
    if not 1 <= port <= 65535:
        raise ValueError("port outside DESIGN range 1 through 65535")
    return "openrover://pair?host=%s&port=%d" % (host, port)


def _multiply(a, b):
    product = 0
    for _ in range(8):
        if b & 1:
            product ^= a
        b >>= 1
        a <<= 1
        if a & 0x100:
            a ^= 0x11D
    return product


def _remainder(data, degree):
    generator = [1]
    root = 1
    for _ in range(degree):
        expanded = [0] * (len(generator) + 1)
        for i, coefficient in enumerate(generator):
            expanded[i] ^= coefficient
            expanded[i + 1] ^= _multiply(coefficient, root)
        generator = expanded
        root = _multiply(root, 2)
    remainder = list(data) + [0] * degree
    for i in range(len(data)):
        factor = remainder[i]
        for j, coefficient in enumerate(generator):
            remainder[i + j] ^= _multiply(factor, coefficient)
    return remainder[-degree:]


def _format(matrix, mask):
    size = len(matrix)
    # DESIGN M error-correction bits are zero; mask occupies the low bits.
    remainder = mask << 10
    for bit in range(14, 9, -1):
        if remainder >> bit & 1:
            remainder ^= 0x537 << (bit - 10)
    bits = ((mask << 10) | remainder) ^ 0x5412
    first = ([(8, y) for y in range(6)] + [(8, 7), (8, 8), (7, 8)]
             + [(x, 8) for x in range(5, -1, -1)])
    second = ([(size - 1 - i, 8) for i in range(8)]
              + [(8, y) for y in range(size - 7, size)])
    for positions in (first, second):
        for i, (x, y) in enumerate(positions):
            matrix[y][x] = bool(bits >> i & 1)
    matrix[size - 8][8] = True


def _penalty(matrix):
    """DESIGN QR penalties: runs, blocks, finder-like ratios, dark balance."""
    size = len(matrix)
    score = 0
    for line in matrix + list(map(list, zip(*matrix))):
        runs = [(colour, len(list(group))) for colour, group in groupby(line)]
        score += sum(length - 2 for _, length in runs if length >= 5)
        # Count the light border at either end when recognizing finder ratios.
        if runs[0][0]:
            runs.insert(0, (False, size))
        else:
            runs[0] = (False, runs[0][1] + size)
        if runs[-1][0]:
            runs.append((False, size))
        else:
            runs[-1] = (False, runs[-1][1] + size)
        for i in range(1, len(runs) - 5):
            colour, unit = runs[i]
            if colour and [n for _, n in runs[i:i + 5]] == [unit, unit, 3 * unit, unit, unit]:
                before, after = runs[i - 1][1], runs[i + 5][1]
                score += 40 * ((before >= 4 * unit and after >= unit)
                               + (after >= 4 * unit and before >= unit))
    for y in range(size - 1):
        for x in range(size - 1):
            if matrix[y][x] == matrix[y][x + 1] == matrix[y + 1][x] == matrix[y + 1][x + 1]:
                score += 3
    dark = sum(map(sum, matrix))
    score += abs(20 * dark - 10 * size * size) // (size * size) * 10
    return score


def qr_matrix(data: bytes) -> list[list[bool]]:
    """Encode bytes at level M, choosing the smallest supported version."""
    # DESIGN table: data codewords, equal-sized blocks, ECC codewords per block.
    # ponytail: only versions through 6-M; extend the table and block split
    # for larger symbols (later versions can have unequal block lengths).
    layouts = ((16, 1, 10), (28, 1, 16), (44, 1, 26),
               (64, 2, 18), (86, 2, 24), (108, 4, 16))
    for version, (capacity, count, degree) in enumerate(layouts, 1):
        if len(data) * 8 + 12 <= capacity * 8:
            break
    else:
        raise ValueError("data exceeds DESIGN version 6-M capacity")
    bits = "0100" + format(len(data), "08b") + "".join(format(b, "08b") for b in data)
    bits += "0" * min(4, capacity * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    words = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    words += [0xEC if i % 2 == 0 else 0x11 for i in range(capacity - len(words))]
    block_size = capacity // count
    blocks = [words[i:i + block_size] for i in range(0, capacity, block_size)]
    checks = [_remainder(block, degree) for block in blocks]
    interleaved = [word for column in zip(*blocks) for word in column]
    interleaved += [word for column in zip(*checks) for word in column]
    payload = [bool(word >> bit & 1) for word in interleaved for bit in range(7, -1, -1)]

    size = 17 + 4 * version
    matrix = [[None] * size for _ in range(size)]
    for i in range(8, size - 8):
        matrix[6][i] = matrix[i][6] = i % 2 == 0
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < size and 0 <= y < size:
                    matrix[y][x] = max(abs(dx), abs(dy)) not in (2, 4)
    if version > 1:
        centre = size - 7
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                matrix[centre + dy][centre + dx] = max(abs(dx), abs(dy)) != 1
    _format(matrix, 0)
    functions = [[cell is not None for cell in row] for row in matrix]
    index = 0
    right = size - 1
    upwards = True
    while right > 0:
        if right == 6:
            right -= 1
        for y in (range(size - 1, -1, -1) if upwards else range(size)):
            for x in (right, right - 1):
                if not functions[y][x]:
                    matrix[y][x] = payload[index] if index < len(payload) else False
                    index += 1
        right -= 2
        upwards = not upwards

    masks = (lambda x, y: (x + y) % 2 == 0,
             lambda x, y: y % 2 == 0,
             lambda x, y: x % 3 == 0,
             lambda x, y: (x + y) % 3 == 0,
             lambda x, y: (y // 2 + x // 3) % 2 == 0,
             lambda x, y: x * y % 2 + x * y % 3 == 0,
             lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
             lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0)
    candidates = []
    for mask, predicate in enumerate(masks):
        candidate = [[cell ^ (not functions[y][x] and predicate(x, y))
                      for x, cell in enumerate(row)] for y, row in enumerate(matrix)]
        _format(candidate, mask)
        candidates.append(candidate)
    return min(candidates, key=_penalty)


def _bordered(matrix):
    width = len(matrix) + 8
    return ([[False] * width for _ in range(4)]
            + [[False] * 4 + list(row) + [False] * 4 for row in matrix]
            + [[False] * width for _ in range(4)])


def render_terminal(matrix) -> str:
    """Black-on-white half blocks, with the quiet zone inside the colours."""
    rows = _bordered(matrix)
    if len(rows) % 2:
        rows.append([False] * len(rows[0]))
    return "\n".join("\x1b[30;47m" + "".join(" \u2584\u2580\u2588"[2 * top + bottom]
                    for top, bottom in zip(rows[i], rows[i + 1])) + "\x1b[0m"
                    for i in range(0, len(rows), 2))


def write_png(matrix, path, scale=8):
    """Write an opaque grayscale PNG with a quiet zone, without image libraries."""
    if isinstance(scale, bool) or not isinstance(scale, int) or scale < 1:
        raise ValueError("scale must be a positive integer")
    rows = _bordered(matrix)
    size = len(rows) * scale
    pixels = b"".join((b"\0" + bytes(0 if cell else 255 for cell in row for _ in range(scale)))
                      * scale for row in rows)

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 0, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")
    with open(path, "wb") as output:
        output.write(png)

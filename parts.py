"""Takes out of a picture what is no text, by the connected parts of it. Pure Python, to go into Linda."""
import re

CONTRAST = 48
DOTTED = re.compile(rb"(?:\x01{1,2}\x00{1,2}){8,}\x01{0,2}")
DOTTED_DOWN = re.compile(rb"(?:\x01{1,2}\x00{1,2}){5,}\x01{0,2}")
RUN = re.compile(rb"\x01+")


def maskOf(rows, plain):
    data = b"".join(rows)
    total = 0
    for c in range(3):
        table = bytes(abs(v - plain[c]) >= CONTRAST for v in range(256))
        total |= int.from_bytes(data[c::4].translate(table), "big")
    return bytearray(total.to_bytes(len(data) // 4, "big"))


def components(mask, width, height):
    parent, runs, before = [], [], []
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for y in range(height):
        now = []
        k = 0
        for r in RUN.finditer(mask, y * width, (y + 1) * width):
            a, b = r.start() - y * width, r.end() - y * width
            i = len(parent); parent.append(i); runs.append((y, a, b)); now.append((a, b, i))
            while k < len(before) and before[k][1] < a: k += 1
            j = k
            while j < len(before) and before[j][0] <= b:
                one, other = find(before[j][2]), find(i)
                if one != other: parent[max(one, other)] = min(one, other)
                j += 1
        before = now
    found = {}
    for i, run in enumerate(runs):
        found.setdefault(find(i), []).append(run)
    return list(found.values())


def withoutOther(rows, plain, dotted=True, frames=True, icons=True, underlines=True):
    width, height = len(rows[0]) // 4, len(rows)
    mask = maskOf(rows, plain)
    gone = []  # (y, a, b)
    if dotted:
        ends = set()
        for y in range(height):
            for m in DOTTED.finditer(mask, y * width, (y + 1) * width):
                a, b = m.start() - y * width, m.end() - y * width
                gone.append((y, a, b)); ends.update(x for e in (a, b) for x in range(max(0, e - 4), min(width, e + 4)))
        for x in ends:
            column = bytes(mask[x::width])
            for m in DOTTED_DOWN.finditer(column):
                gone += [(y, x, x + 1) for y in range(m.start(), m.end())]
        for y, a, b in gone:
            mask[y * width + a : y * width + b] = bytes(b - a)
    parts = []
    for runs in components(mask, width, height):
        x0, x1 = min(r[1] for r in runs), max(r[2] for r in runs); y0, y1 = runs[0][0], runs[-1][0] + 1
        parts.append((x0, y0, x1, y1, sum(b - a for _y, a, b in runs), runs))
    for x0, y0, x1, y1, size, runs in parts:
        w, h = x1 - x0, y1 - y0
        drop = False
        if frames and w >= 32 and h <= 3: drop = True
        elif frames and w >= 24 and h >= 12:
            edge = 0
            for y, a, b in runs:
                if y < y0 + 2 or y >= y1 - 2: edge += b - a
                else: edge += max(0, min(b, x0 + 2) - a) + max(0, b - max(a, x1 - 2))
            drop = edge >= 0.7 * size
        elif icons and w >= 10 and h >= 10 and len(runs) <= 1.1 * h and size >= 0.6 * w * h: drop = True
        elif underlines and h <= 2 and 5 <= w < 32:
            drop = any(p[3] - p[1] >= 5 and y0 - 5 <= p[3] <= y0 and min(x1, p[2]) - max(x0, p[0]) >= w / 2 for p in parts)
        if drop: gone += runs
    out = [bytearray(r) for r in rows]
    for y, a, b in gone:
        a, b = max(0, a - 1), min(width, b + 1)
        for yy in (y - 1, y, y + 1):
            if 0 <= yy < height:
                # round it too, where it is smoothed, but not what is of another part
                for x in range(a, b):
                    if yy == y and a < x < b - 1 or not mask[yy * width + x]: out[yy][x * 4 : x * 4 + 4] = plain
    return [bytes(r) for r in out]

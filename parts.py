"""Takes out of a picture what is no text, by the connected parts of it. Pure Python, to go into Linda."""
import re
from collections import Counter

CONTRAST = 48
CORNER = 8
DOTTED = re.compile(rb"(?<!\x01)(\x01{1,2}\x00{1,2})\1{7,}(?:\x01{1,2}(?!\x01))?")
DOTTED_DOWN = re.compile(rb"(?<!\x01)(\x01{1,2}\x00{1,2})\1{4,}(?:\x01{1,2}(?!\x01))?")
RUN = re.compile(rb"\x01+")
WHY = []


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


def isFrame(part, parts):
    """Thin and along all four of its edges, with something in it or as long as a field."""
    x0, y0, x1, y1, size, runs = part
    w, h = x1 - x0, y1 - y0
    top = bottom = edge = 0
    lefts, rights = set(), set()
    for y, a, b in runs:
        if y < y0 + 2 or y >= y1 - 2:
            edge += b - a
            if y == y0: top += b - a
            if y == y1 - 1: bottom += b - a
        else:
            edge += max(0, min(b, x0 + 2) - a) + max(0, b - max(a, x1 - 2))
        if a < x0 + 2: lefts.add(y)
        if b > x1 - 2: rights.add(y)
    isClosed = edge >= 0.7 * size and min(top, bottom) >= 0.4 * w and min(len(lefts), len(rights)) >= 0.4 * h
    # Half of a raised or sunken one, whose other half is too light to matter.
    isHalf = edge >= 0.95 * size and max(top, bottom) >= 0.8 * w and max(len(lefts), len(rights)) >= 0.8 * h
    if not isClosed and not isHalf: return False
    return w >= 2.5 * h or any(x0 < p[0] and y0 < p[1] and p[2] < x1 and p[3] < y1 for p in parts)


def hullArea(runs):
    """The area of the smallest convex shape round a part."""
    points = sorted({p for y, a, b in runs for p in ((a, y), (a, y + 1), (b, y), (b, y + 1))})
    def half(points):
        line = []
        for p in points:
            while len(line) > 1 and (line[-1][0] - line[-2][0]) * (p[1] - line[-2][1]) <= (line[-1][1] - line[-2][1]) * (p[0] - line[-2][0]): line.pop()
            line.append(p)
        return line[:-1]
    hull = half(points) + half(points[::-1])
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(hull, hull[1:] + hull[:1]))) / 2


def isIcon(part, rows):
    """A small solid shape, or one of many colours. Letters are neither: their middle has one colour."""
    x0, y0, x1, y1, size, runs = part
    w, h = x1 - x0, y1 - y0
    if not (14 <= w <= 64 and 14 <= h <= 64 and w <= 1.6 * h and h <= 1.6 * w) or size < 0.45 * w * h: return False
    area = hullArea(runs)
    if size >= 0.92 * area and len(runs) <= 1.1 * h: return True
    if size < 0.7 * area: return False
    of = {}
    for y, a, b in runs: of.setdefault(y, []).append((a, b))
    inner = Counter()
    for y, a, b in runs:
        for x in range(a + 1, b - 1):
            if all(any(c <= x < d for c, d in of.get(yy, ())) for yy in (y - 1, y + 1)):
                p = rows[y][x * 4 : x * 4 + 3]; inner[p[0] >> 4, p[1] >> 4, p[2] >> 4] += 1
    count = sum(inner.values())
    WHY.append(("inner", count, round(inner.most_common(1)[0][1] / max(1, count), 2) if inner else 0, (x0, y0)))
    return count >= 12 and inner.most_common(1)[0][1] <= 0.35 * count


def isUnderline(part, parts):
    x0, y0, x1, y1, size, runs = part
    w, h = x1 - x0, y1 - y0
    if h > 2 or not 5 <= w < 40 or len(runs) != h: return False
    return any(p[3] - p[1] >= 7 and y0 - 3 <= p[3] < y0 and p[0] >= x0 - 2 and p[2] <= x1 + 2 and p[2] - p[0] >= w / 2 for p in parts)


def withoutOther(rows, plain):
    width, height = len(rows[0]) // 4, len(rows)
    mask = maskOf(rows, plain)
    gone = []  # (y, a, b)
    ends = set()
    for y in range(height):
        for m in DOTTED.finditer(mask, y * width, (y + 1) * width):
            a, b = m.start() - y * width, m.end() - y * width
            around = sum(mask[m.start() + d : m.end() + d].count(1) for d in (-width, width) if 0 <= y * width + d < len(mask))
            if around * 4 > b - a: continue  # a row of letters
            gone.append((y, a, b)); ends.update(x for e in (a, b) for x in range(max(0, e - 4), min(width, e + 4)))
    for x in ends:
        for m in DOTTED_DOWN.finditer(bytes(mask[x::width])):
            gone += [(y, x, x + 1) for y in range(m.start(), m.end())]
    if gone: WHY.append(("dotted", 0, 0, gone[0]))
    for y, a, b in gone:
        mask[y * width + a : y * width + b] = bytes(b - a)
    parts = []
    for runs in components(mask, width, height):
        x0, x1 = min(r[1] for r in runs), max(r[2] for r in runs); y0, y1 = runs[0][0], runs[-1][0] + 1
        parts.append((x0, y0, x1, y1, sum(b - a for _y, a, b in runs), runs))
    for part in parts:
        x0, y0, x1, y1, size, runs = part
        w, h = x1 - x0, y1 - y0
        why = None
        if h <= 3 and w >= 80: why = "line"
        elif w >= 24 and h >= 12 and isFrame(part, parts):
            WHY.append(("frame", w, h, (x0, y0)))
            # Only the frame itself: a letter may touch a line in it.
            for y, a, b in runs:
                if y < y0 + 2 or y >= y1 - 2: gone.append((y, a, b)); continue
                reach = CORNER if y < y0 + CORNER or y >= y1 - CORNER else 2
                if a < x0 + reach: gone.append((y, a, min(b, x0 + reach)))
                if b > x1 - reach: gone.append((y, max(a, x1 - reach), b))
        elif w >= 8 and h >= 8 and len(runs) >= 0.4 * w * h: why = "halftone"  # as the bar of a scroll bar
        elif isIcon(part, rows): why = "icon"
        elif isUnderline(part, parts): why = "underline"
        if why: gone += runs; WHY.append((why, w, h, (x0, y0)))
    if not gone: return rows
    for y, a, b in gone:
        mask[y * width + a : y * width + b] = bytes(b - a)
    out = [bytearray(r) for r in rows]
    for y, a, b in gone:
        a, b = max(0, a - 1), min(width, b + 1)
        for yy in (y - 1, y, y + 1):
            if 0 <= yy < height:
                # round it too, where it is smoothed, but not what is of another part
                for x in range(a, b):
                    if not mask[yy * width + x]: out[yy][x * 4 : x * 4 + 4] = plain
    return [bytes(r) for r in out]

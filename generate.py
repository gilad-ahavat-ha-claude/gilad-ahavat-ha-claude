#!/usr/bin/env python3
"""Draws the animated 3D block pictures for the profile README.

Run: python3 generate.py   (standard library only, writes to assets/)

World axes: x goes right and away from you, y comes toward you, z goes up.
So things are painted in this order: big x first, then small y, then small z.
"""
import math
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
EASE = "cubic-bezier(.35,0,.2,1)"

CORAL, AMBER, TEAL = "#ee6c4d", "#f4a83d", "#2a9d8f"
INDIGO, PLUM, SKY = "#5a67d8", "#b5487f", "#3d9bd9"

# Floor and idle blocks: (top, front, side, edge line)
THEMES = {
    "light": {
        "floor": ("#f1f3f8", "#d5dae6", "#c3cad9", "#d3d9e5"),
        "idle": ("#dfe4ee", "#bcc4d5", "#a5aec3", "#a9b2c6"),
        "paper": ("#ffffff", "#e9edf5", "#c5ccdb", "#b7c0d2"),
        "dark": ("#59627a", "#414960", "#343b50", "#2f3548"),
        "title": "#1f2433",
        "text": "#59617a",
    },
    "dark": {
        "floor": ("#262e3d", "#1c2330", "#161c27", "#354055"),
        "idle": ("#4a566d", "#38425a", "#2b3448", "#5a6780"),
        "paper": ("#e3e8f2", "#c3cbdb", "#8f9ab0", "#7f8aa2"),
        "dark": ("#6b7690", "#4d576f", "#3b4459", "#7e8aa6"),
        "title": "#eef1f8",
        "text": "#9ba5ba",
    },
}

LETTERS = {
    "G": [".XXX", "X...", "X...", "X.XX", "X..X", ".XXX"],
    "I": ["XXX", ".X.", ".X.", ".X.", ".X.", "XXX"],
    "L": ["X...", "X...", "X...", "X...", "X...", "XXXX"],
    "A": [".XX.", "X..X", "X..X", "XXXX", "X..X", "X..X"],
    "D": ["XXX.", "X..X", "X..X", "X..X", "X..X", "XXX."],
    "V": ["X...X", "X...X", "XX.XX", ".X.X.", ".XXX.", "..X.."],
    "N": ["X...X", "XX..X", "XXX.X", "X.XXX", "X..XX", "X...X"],
    " ": [".."],
    "<": ["...XX", "..XX.", ".XX..", "XX...", ".XX..", "..XX.", "...XX"],
    "/": ["...XX", "...XX", "..XX.", "..XX.", ".XX..", ".XX..", "XX..."],
    ">": ["XX...", ".XX..", "..XX.", "...XX", "..XX.", ".XX..", "XX..."],
}


def mix(a, b, t):
    pairs = [(int(a[i:i + 2], 16), int(b[i:i + 2], 16)) for i in (1, 3, 5)]
    return "#" + "".join("%02x" % round(p + (q - p) * t) for p, q in pairs)


def shades(color):
    """(top, front, side, edge line) from one color; ready tuples pass through."""
    if isinstance(color, tuple):
        return color
    return (mix(color, "#ffffff", 0.3), color,
            mix(color, "#1c1b3a", 0.27), mix(color, "#1c1b3a", 0.2))


def num(v):
    return ("%.1f" % (v + 0.0)).replace("-0.0", "0.0").replace(".0", "")


class Scene:
    def __init__(self, width, height, yaw, unit, origin, loop, label, start=0):
        # start: the second of the loop that shows first when the picture opens
        self.start = start
        self.size, self.origin, self.loop, self.label = (width, height), origin, loop, label
        a, tilt = math.radians(yaw), math.radians(30)
        self.ax = (unit * math.cos(a), -unit * math.sin(a) * math.sin(tilt))
        self.ay = (unit * math.sin(a), unit * math.cos(a) * math.sin(tilt))
        self.az = -unit * math.cos(tilt)
        self.paints, self.moves = {}, {}
        self.defs, self.body = [], []

    def add(self, *parts):
        self.body.extend(parts)

    def shift(self, x, y, z):
        return (x * self.ax[0] + y * self.ay[0],
                x * self.ax[1] + y * self.ay[1] + z * self.az)

    def path(self, points, close="Z"):
        out = []
        for p in points:
            sx, sy = self.shift(*p)
            out.append(num(sx + self.origin[0]) + " " + num(sy + self.origin[1]))
        return "M" + "L".join(out) + close

    def paint(self, d, fill, line):
        cls = self.paints.setdefault((fill, line), "c%d" % len(self.paints))
        return '<path class="%s" d="%s"/>' % (cls, d)

    def box(self, x, y, z, w, d, h, color, seams=False):
        """One block with its three visible faces. seams=True draws 1x1 tiles on top."""
        top, front, side, line = shades(color)
        X, Y, Z = x + w, y + d, z + h
        out = (self.paint(self.path([(x, y, z), (x, Y, z), (x, Y, Z), (x, y, Z)]), side, line)
               + self.paint(self.path([(x, Y, z), (X, Y, z), (X, Y, Z), (x, Y, Z)]), front, line)
               + self.paint(self.path([(x, y, Z), (X, y, Z), (X, Y, Z), (x, Y, Z)]), top, line))
        if seams:
            lines = [[(x + i, y, Z), (x + i, Y, Z), (x + i, Y, z)] for i in range(1, int(w))]
            lines += [[(X, y + i, Z), (x, y + i, Z), (x, y + i, z)] for i in range(1, int(d))]
            if lines:
                out += self.paint("".join(self.path(p, "") for p in lines), "none", line)
        return out

    def move(self, content, frames, rest=((0, 0, 0), 1), delay=0, ease=EASE):
        """Animate a group. frames: (seconds, (dx, dy, dz), opacity).
        rest is how it looks when nothing moves (the finished picture)."""
        # No jump at the restart. Belts (linear) are safe because their pattern repeats.
        assert frames[-1][0] == self.loop
        assert frames[0][1:] == frames[-1][1:] or ease == "linear"
        steps = "".join(
            "%s%%{transform:translate(%spx,%spx);opacity:%s}"
            % (("%.2f" % (100 * t / self.loop)).rstrip("0").rstrip("."),
               num(self.shift(*at)[0]), num(self.shift(*at)[1]), num(alpha))
            for t, at, alpha in frames)
        cls = self.moves.setdefault((steps, ease), "m%d" % len(self.moves))
        style = []
        if any(rest[0]):
            style.append("transform:translate(%spx,%spx)" % tuple(map(num, self.shift(*rest[0]))))
        if rest[1] != 1:
            style.append("opacity:%s" % num(rest[1]))
        if delay or self.start:
            # Negative, so each part is already in its loop when the picture opens.
            style.append("animation-delay:%ss" % ("%.2f" % (delay - self.loop - self.start)))
        attr = ' style="%s"' % ";".join(style) if style else ""
        return '<g class="%s"%s>%s</g>' % (cls, attr, content)

    def glow(self, content, windows, rest=1, delay=0):
        """Fade a colored copy in and out. windows: (on start, on, off start, off)."""
        here = (0, 0, 0)
        frames = [(0, here, 0)]
        for a, b, c, d in windows:
            frames += [(a, here, 0), (b, here, 1), (c, here, 1), (d, here, 0)]
        return self.move(content, frames + [(self.loop, here, 0)], (here, rest), delay)

    def clip(self, name, points, content):
        self.defs.append('<clipPath id="%s"><path d="%s"/></clipPath>' % (name, self.path(points)))
        return '<g clip-path="url(#%s)">%s</g>' % (name, content)

    def svg(self):
        css = ["path{stroke-width:.8;stroke-linejoin:round}"]
        css += [".%s{fill:%s;stroke:%s}" % (c, f, s) for (f, s), c in self.paints.items()]
        for (steps, ease), c in self.moves.items():
            css.append("@keyframes %s{%s}" % (c, steps))
            css.append(".%s{animation:%s %ss %s infinite}" % (c, c, self.loop, ease))
        css.append("@media (prefers-reduced-motion:reduce){g{animation:none!important}}")
        w, h = self.size
        return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" role="img">'
                "<title>%s</title><style>%s</style><defs>%s</defs>%s</svg>\n"
                % (w, h, self.label, "\n".join(css), "".join(self.defs), "\n".join(self.body)))


def word_cubes(word):
    """(column, level, letter number) for each cube of a word, and the word's width."""
    cubes, col = [], 0
    for n, ch in enumerate(word):
        rows = LETTERS[ch]
        for r, row in enumerate(rows):
            cubes += [(col + c, len(rows) - 1 - r, n) for c, v in enumerate(row) if v == "X"]
        col += len(rows[0]) + 1
    return cubes, col - 1


def hero(t):
    name, code = "GILAD LAVIAN", "</>"
    name_cubes, name_w = word_cubes(name)
    code_cubes, code_w = word_cubes(code)
    cols, rows, thick, row = name_w + 6, 11, 0.5, 5
    s = Scene(1200, 520, 25, 17.9, (48, 398), 17,
              "Gilad Lavian. Full-stack + AI agents.", start=8.6)
    s.add('<g font-family="%s"><text x="56" y="84" font-size="54" font-weight="750" '
          'letter-spacing="-1" fill="%s">Full-stack + AI agents</text>' % (FONT, t["title"]),
          '<text x="58" y="124" font-size="23" fill="%s">I build web apps end to end, '
          "and AI agents that help build them.</text></g>" % t["text"])

    def floor(x, y, w, d):
        return s.box(x, y, -thick, w, d, thick, t["floor"], True)

    def wave(y, d, height, late):
        # Blocks are taller than the floor; the extra part hides under the rows in front.
        for x in range(cols - 3, 1, -1):
            deep = height + 0.2
            block = s.box(x, y, -deep, 1, d, deep, t["floor"], True)
            tint = s.box(x, y, -deep, 1, d, deep, mix(TEAL, INDIGO, x / cols), True)
            wait = x * 0.04 + late
            block += s.glow(tint, [(0.6, 1.2, 1.7, 2.8)], 0, wait)
            ups = [(0, 0), (0.6, 0), (1.2, 1), (1.75, 0.15), (2.3, 0.6), (2.9, 0), (17, 0)]
            s.add(s.move(block, [(at, (0, 0, up * height), 1) for at, up in ups], delay=wait))

    def word(cubes, left, color, times, rest_alpha):
        # Cubes start inside the floor tile, color it, then stack up out of it.
        for x, z, n in sorted(cubes, key=lambda c: (-c[0], c[1])):
            down, up = (0, 0, -(z + 1)), (0, 0, 0)
            a, b, c, d = times
            frames = [(0, down, 0), (a, down, 0), (a + 0.2, down, 1), (b, up, 1), (c, up, 1),
                      (d, down, 1), (d + 0.2, down, 0), (17, down, 0)]
            s.add(s.move(s.box(left + x, row, z, 1, 1, 1, color(n)), frames,
                         (up, rest_alpha), (left + x) * 0.02))

    s.add(floor(0, 0, cols, 1), floor(cols - 2, 1, 2, rows - 3))
    wave(1, 2, 1.0, 0)
    wave(3, 3, 2.2, 0.08)
    word(name_cubes, 3, lambda n: mix(CORAL, AMBER, n / (len(name) - 1)), (4.3, 5.3, 11.6, 12.2), 1)
    word(code_cubes, (cols - code_w) // 2, lambda n: TEAL if n == 1 else INDIGO,
         (13.0, 14.0, 15.4, 15.9), 0)
    wave(6, 3, 1.0, 0.16)
    s.add(floor(0, 1, 2, rows - 3), floor(0, rows - 2, cols, 2))
    return s


def card(unit, origin, loop, label, start=0):
    return Scene(600, 320, 45, unit, origin, loop, label, start)


def react(t):
    s = card(23, (186, 246), 7, "Blocks slide together into a browser window.", start=3)
    s.add(s.box(-1, -1, -0.4, 11, 5, 0.4, t["floor"], True))

    def part(n, content):
        # Parts arrive in paint order, each from the front, so none passes behind another.
        start, away, home = 0.3 + n * 0.32, (0, 3.2, 0), (0, 0, 0)
        return s.move(content, [(0, away, 0), (start, away, 0), (start + 0.7, home, 1),
                                (5.9, home, 1), (6.5, away, 0), (7, away, 0)])

    s.add(part(0, s.box(0, 0, 0, 9, 0.7, 6.2, t["paper"])))
    y, d = 0.7, 0.45
    for n, (x, color) in enumerate([(7, TEAL), (4.9, AMBER), (2.8, CORAL)]):
        s.add(part(n + 1, s.box(x, y, 0.4, 1.7, d, 1.7, color)))
    s.add(part(4, s.box(2.8, y, 2.5, 5.9, d, 2.1, SKY)))
    s.add(part(5, s.box(0.3, y, 0.4, 2.1, d, 4.2, INDIGO)))
    dots = "".join(s.box(x, y + d, 5.35, 0.4, 0.12, 0.4, c)
                   for x, c in [(1.8, TEAL), (1.1, AMBER), (0.4, CORAL)])
    s.add(part(6, s.box(0, y, 5, 9, d, 1.2, t["dark"]) + dots))
    return s


def nestjs(t):
    s = card(21, (211, 245), 7, "A pulse goes through three layers and back.")
    thick, step = 0.9, 3.2
    s.add(s.box(0, 0, -0.4, 6, 6, 0.4, t["floor"], True))
    # The pulse is one cube per gap, painted under the layer above it.
    # So it hides inside a layer and comes out on the other side.
    up, here = (0, 0, step - thick), (0, 0, 0)
    pulses = [
        [(0, up, 0), (1.75, up, 0), (1.8, up, 1), (2.5, here, 1), (2.7, here, 0),
         (3.1, here, 0), (3.3, here, 1), (4.0, up, 1), (4.05, up, 0), (7, up, 0)],
        [(0, up, 0), (0.75, up, 0), (0.8, up, 1), (1.5, here, 1), (1.7, here, 0),
         (4.2, here, 0), (4.4, here, 1), (5.1, up, 1), (5.15, up, 0), (7, up, 0)],
        [(0, (0, 0, 1), 1), (0.5, here, 1), (0.7, here, 0), (5.3, here, 0), (5.5, here, 1),
         (6.1, (0, 0, 1), 1), (7, (0, 0, 1), 1)],
    ]
    lit = [[(2.5, 2.7, 3.2, 4.2)],
           [(1.5, 1.7, 2.1, 2.9), (3.9, 4.2, 4.6, 5.4)],
           [(0.5, 0.7, 1.1, 1.9), (5.0, 5.3, 6.0, 6.8)]]
    for i, color in enumerate((INDIGO, PLUM, CORAL)):
        z = 0.5 + i * step
        s.add(s.box(0.5, 0.5, z, 5, 5, thick, t["idle"]),
              s.glow(s.box(0.5, 0.5, z, 5, 5, thick, color), lit[i]),
              s.move(s.box(1.2, 3.8, z + thick, 1, 1, thick, AMBER), pulses[i], (here, int(i == 2))))
    return s


def mongodb(t):
    s = card(27, (166, 186), 7.5, "Tiles drop into a stack, then one lifts out.")
    s.add(s.box(-1, -1, -0.4, 7, 11, 0.4, t["floor"], True))
    high, home, above = 0.7, (0, 0, 0), (0, 0, 4)
    for i, color in enumerate((TEAL, mix(TEAL, SKY, 0.5), AMBER, SKY, INDIGO)):
        tile = s.box(0, 0, i * high, 5, 4, high, color)
        # The tiles over number 2 make room, then it slides out to the front.
        out = home if i < 2 else (0, 5.2, 0.5) if i == 2 else (0, 0, 1.4)
        if i == 2:
            tile += "".join(s.box(0.6, 0.55 + k * 1.05, 3 * high, w, 0.7, 0.1, t["paper"])
                            for k, w in enumerate((3.8, 2.6, 3.2)))
        ready, start = (0, 0, out[2]), 0.2 + i * 0.3
        s.add(s.move(tile, [
            (0, above, 0), (start, above, 0), (start + 0.6, home, 1), (2.4, home, 1),
            (2.9, ready, 1), (3.6, out, 1), (5.4, out, 1), (6.0, ready, 1), (6.4, home, 1),
            (7.0, above, 0), (7.5, above, 0)], (out, 1)))
    return s


def redis(t):
    s = card(26, (118, 78), 6, "Cubes ride a belt into a worker, one by one.")
    length, back, front, gap, count = 17, 6.5, 9.5, 2.4, 4
    ride, every = gap * count, s.loop / count
    s.add(s.box(-1, -0.5, -1.1, 4, length + 1, 0.4, t["floor"], True))

    def belt(name, y0, y1):
        lines = "".join(s.path([(0, k * 0.6, 0), (2, k * 0.6, 0)], "")
                        for k in range(int(y0 / 0.6) - 16, int(y1 / 0.6) + 1))
        treads = s.move(s.paint(lines, "none", shades(t["dark"])[3]),
                        [(0, (0, 0, 0), 1), (6, (0, ride, 0), 1)], ease="linear")
        s.add(s.box(0, y0, -0.7, 2, y1 - y0, 0.7, t["dark"]),
              s.clip(name, [(0, y0, 0), (2, y0, 0), (2, y1, 0), (0, y1, 0)], treads))

    def cubes(y, color, times):
        out = ""
        for i in range(count):
            now = i * every
            alpha = 1 if times[1] <= now <= times[2] else 0
            fades = zip((0,) + times + (6,), (0, 0, 1, 1, 0, 0))
            out += s.move(s.box(0.5, y, 0, 1, 1, 1, color),
                          [(q, (0, ride * q / 6, 0), a) for q, a in fades],
                          ((0, ride * now / 6, 0), alpha), 6 - now, "linear")
        return out

    belt("back", 0, front)
    s.add(cubes(0.1, CORAL, (0.05, 0.35, 4.9, 5.0)))
    s.add(s.box(-0.5, back, -0.7, 3, front - back, 3.2, INDIGO))
    lamp = (0.5, back + 1, 2.5, 1, 1, 0.5)
    s.add(s.box(*lamp, t["idle"]))
    s.add(s.glow(s.box(*lamp, AMBER), [(0.1 + k, 0.3 + k, 0.8 + k, 1.2 + k)
                                       for k in (0, 1.5, 3, 4.5)]))
    x0, x1, z1, end = 0.35, 1.65, 1.2, length + 2
    s.add(s.paint(s.path([(x0, front, 0), (x1, front, 0), (x1, front, z1), (x0, front, z1)]),
                  "#23264d", "#23264d"))
    belt("front", front, length)
    # Finished cubes show only through the door and in front of it.
    s.add(s.clip("door", [(x0, front, 0), (x0, end, 0), (x1, end, 0), (x1, end, z1),
                          (x1, front, z1), (x0, front, z1)],
                 cubes(back + 1.5, TEAL, (0.05, 0.1, 4.4, 4.8))))
    return s


def agents(t):
    s = card(27, (300, 194), 8, "A cube goes between three platforms; each lights up.")
    icons = {
        "plan": ["XXXXX", ".....", "XXXX.", ".....", "XXXXX"],
        "build": ["XX.XX", "XX.XX", ".....", "XX.XX", "XX.XX"],
        "check": [".....", "X....", "X....", "XXXXX", "....."],  # a tick, seen from this angle
    }
    spots = [(-4.2, -4.2), (1.9, -1.9), (4.2, 4.2)]
    looks = [("plan", INDIGO, 0.9), ("build", CORAL, 3.0), ("check", TEAL, 5.1)]
    for n in (1, 0, 2):
        (cx, cy), (icon, color, on) = spots[n], looks[n]

        def platform(base, ink):
            out = s.box(cx - 2, cy - 2, 0, 4, 4, 0.7, base)
            for r, line in enumerate(icons[icon]):
                for c in range(4, -1, -1):
                    if line[c] == "X":
                        out += s.box(cx - 1.5 + c * 0.6, cy - 1.5 + r * 0.6, 0.7,
                                     0.6, 0.6, 0.15, ink)
            return out

        s.add(s.box(cx - 2.5, cy - 2.5, -0.4, 5, 5, 0.4, t["floor"], True),
              platform(t["idle"], t["idle"]),
              s.glow(platform(color, t["paper"]), [(on, on + 0.25, 7.2, 7.7)]))

    # The cube waits over a platform, touches it, then flies to the next one.
    wait, frames = 1.6, []
    for n, start in enumerate((0, 2.1, 4.2)):
        (ax, ay), (bx, by) = spots[n], spots[(n + 1) % 3]
        frames += [(start + dt, (ax, ay, z), 1)
                   for dt, z in ((0, wait), (0.6, wait), (0.9, 0.2), (1.2, wait))]
        if n == 2:
            frames.append((6.9, (ax, ay, wait), 1))
        leave = frames[-1][0]
        land = 8 if n == 2 else start + 2.1
        for k in range(1, 8):
            u = k / 8
            e = u * u * (3 - 2 * u)
            frames.append((leave + (land - leave) * u,
                           (ax + (bx - ax) * e, ay + (by - ay) * e,
                            wait + 1.6 * math.sin(math.pi * e)), 1))
    frames.append((8, (*spots[0], wait), 1))
    s.add(s.move(s.box(-0.6, -0.6, 0.85, 1.2, 1.2, 1.2, AMBER), frames,
                 ((*spots[2], wait), 1), ease="linear"))
    return s


def mcp(t):
    s = card(20, (300, 166), 8, "A center block connects to four tool blocks in turn.")
    s.add(s.box(-8.5, -8.5, -0.4, 17, 17, 0.4, t["floor"], True))
    here, hop = (0, 0, 0), (0, 0, 0.8)

    def tool(dx, dy, color, start):
        links = [(1.45 + k * 0.75) for k in range(5)]
        if dx > 0 or dy < 0:
            links.reverse()  # far ones first
        link = ""
        for far in links:
            begin = start + (far - 1.45) * 0.2
            x, y = dx * (far + 0.3) - 0.3, dy * (far + 0.3) - 0.3
            link += s.move(s.box(x, y, 0, 0.6, 0.6, 0.35, color), [
                (0, hop, 0), (begin, hop, 0), (begin + 0.3, here, 1), (7.1, here, 1),
                (7.6, here, 0), (7.65, hop, 0), (8, hop, 0)])
        block = (dx * 6.5 - 1.2, dy * 6.5 - 1.2, 0, 2.4, 2.4, 1.5)
        on = start + 0.8
        body = s.box(*block, t["idle"]) + s.glow(s.box(*block, color),
                                                 [(on, on + 0.25, 7.1, 7.6)])
        body = s.move(body, [(0, here, 1), (on, here, 1), (on + 0.25, hop, 1),
                             (on + 0.6, here, 1), (8, here, 1)])
        return [body, link] if dx > 0 or dy < 0 else [link, body]

    s.add(*tool(1, 0, TEAL, 0.4), *tool(0, -1, AMBER, 4.6))
    s.add(s.box(-1.4, -1.4, 0, 2.8, 2.8, 1.7, INDIGO),
          s.box(-0.8, -0.8, 1.7, 1.6, 1.6, 0.4, t["paper"]))
    s.add(*tool(-1, 0, PLUM, 3.2), *tool(0, 1, CORAL, 1.8))
    return s


if __name__ == "__main__":
    ASSETS.mkdir(exist_ok=True)
    for scene in (hero, react, nestjs, mongodb, redis, agents, mcp):
        for theme, colors in THEMES.items():
            out = ASSETS / ("%s-%s.svg" % (scene.__name__, theme))
            out.write_text(scene(colors).svg(), encoding="utf-8")
            print(out.name, out.stat().st_size)

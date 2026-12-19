"""A friendly robot trying to bake bread — drawn with a pure-stdlib rasterizer.

No Pillow, no data files: this module renders the scene itself into a
supersampled framebuffer (SS=2 -> 2048x2048), box-downscales to 1024x1024,
and encodes a PNG with only zlib/struct/binascii from the standard library.

The composition mirrors draw.py (the Pillow provenance renderer): warm
cream->peach gradient, arched pale-blue window, pendant lamp, wooden
counter, flour sacks, a round cream robot in a teal dome head with crooked
chef hat gripping a tall lopsided sourdough loaf, and a cat peeking over a
sack. Deterministic (fixed seed), no network, no external files.
"""
import binascii
import math
import os
import random
import struct
import zlib

W = 1024          # final image size
SS = 2            # supersampling factor
S = W * SS        # supersampled canvas size


class Raster:
    __slots__ = ("fb",)

    def __init__(self):
        self.fb = bytearray(S * S * 3)

    # ---- low-level fill ----
    def fill_row(self, y, x0, x1, color):
        if y < 0 or y >= S:
            return
        x0 = x0 if x0 > 0 else 0
        x1 = x1 if x1 < S else S - 1
        if x1 < x0:
            return
        r, g, b = color
        fb = self.fb
        i = y * S * 3 + x0 * 3
        for _ in range(x0, x1 + 1):
            fb[i] = r
            fb[i + 1] = g
            fb[i + 2] = b
            i += 3

    # ---- primitives (all coordinates in 1024-space) ----
    def fill_rect(self, x0, y0, x1, y1, color):
        sx0 = int(x0 * SS)
        sx1 = int(x1 * SS)
        sy0 = int(y0 * SS)
        sy1 = int(y1 * SS)
        for y in range(sy0, sy1 + 1):
            self.fill_row(y, sx0, sx1, color)

    def fill_circle(self, cx, cy, r, color):
        self.fill_ellipse(cx, cy, r, r, color)

    def fill_ellipse(self, cx, cy, rx, ry, color, ylo=None, yhi=None):
        cxs = cx * SS
        cys = cy * SS
        rxs = rx * SS
        rys = ry * SS
        y0 = int(cys - rys)
        y1 = int(cys + rys)
        if ylo is not None:
            y0 = int(ylo * SS)
        if yhi is not None:
            y1 = int(yhi * SS)
        for y in range(y0, y1 + 1):
            dy = y - cys
            f = 1.0 - (dy * dy) / (rys * rys)
            if f < 0:
                continue
            hw = rxs * math.sqrt(f)
            self.fill_row(y, int(cxs - hw), int(cxs + hw), color)

    def rounded_rect(self, x0, y0, x1, y1, r, color):
        self.fill_rect(x0 + r, y0, x1 - r, y1, color)
        self.fill_rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.fill_circle(cx, cy, r, color)

    def fill_polygon(self, pts, color):
        sp = [(x * SS, y * SS) for (x, y) in pts]
        n = len(sp)
        ys = [p[1] for p in sp]
        y0 = int(min(ys))
        y1 = int(max(ys))
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = sp[i]
                x2, y2 = sp[(i + 1) % n]
                if (y1p <= y < y2) or (y2 <= y < y1p):
                    xs.append(x1 + (y - y1p) * (x2 - x1) / (y2 - y1p))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.fill_row(y, int(xs[k]), int(xs[k + 1]), color)

    def thick_line(self, p0, p1, width, color):
        x0, y0 = p0
        x1, y1 = p1
        dx = x1 - x0
        dy = y1 - y0
        length = math.hypot(dx, dy)
        if length < 1e-6:
            self.fill_circle(x0, y0, width / 2.0, color)
            return
        px = -dy / length * (width / 2.0)
        py = dx / length * (width / 2.0)
        self.fill_polygon([(x0 + px, y0 + py), (x1 + px, y1 + py),
                           (x1 - px, y1 - py), (x0 - px, y0 - py)], color)

    def polyline(self, pts, width, color):
        for i in range(len(pts) - 1):
            self.thick_line(pts[i], pts[i + 1], width, color)

    def stroke_ellipse(self, cx, cy, rx, ry, width, color):
        cxs = cx * SS
        cys = cy * SS
        rxs = rx * SS
        rys = ry * SS
        w = width * SS
        y0 = int(cys - rys - w)
        y1 = int(cys + rys + w)
        for y in range(y0, y1 + 1):
            dy = y - cys
            f = 1.0 - (dy * dy) / (rys * rys)
            if f < 0:
                continue
            hw = rxs * math.sqrt(f)
            self.fill_row(y, int(cxs - hw - w), int(cxs - hw), color)
            self.fill_row(y, int(cxs + hw), int(cxs + hw + w), color)

    def blend_ellipse(self, cx, cy, rx, ry, color, alpha):
        cxs = cx * SS
        cys = cy * SS
        rxs = rx * SS
        rys = ry * SS
        inv = 1.0 - alpha
        r, g, b = color
        fb = self.fb
        y0 = int(cys - rys)
        y1 = int(cys + rys)
        for y in range(y0, y1 + 1):
            if y < 0 or y >= S:
                continue
            dy = y - cys
            f = 1.0 - (dy * dy) / (rys * rys)
            if f < 0:
                continue
            hw = rxs * math.sqrt(f)
            xa = int(cxs - hw)
            xb = int(cxs + hw)
            if xa < 0:
                xa = 0
            if xb >= S:
                xb = S - 1
            base = y * S * 3
            for x in range(xa, xb + 1):
                i = base + x * 3
                fb[i] = int(fb[i] * inv + r * alpha)
                fb[i + 1] = int(fb[i + 1] * inv + g * alpha)
                fb[i + 2] = int(fb[i + 2] * inv + b * alpha)

    # ---- box downscale SS x SS -> 1 ----
    def downscale(self):
        fb = self.fb
        rows = []
        for y in range(W):
            row = bytearray(W * 3)
            r0 = y * 2 * S * 3
            r1 = r0 + S * 3
            for x in range(W):
                c0 = x * 6
                o = x * 3
                for c in range(3):
                    row[o + c] = (fb[r0 + c0 + c] + fb[r0 + c0 + 3 + c]
                                  + fb[r1 + c0 + c] + fb[r1 + c0 + 3 + c]) >> 2
            rows.append(row)
        return rows


# ---- small geometry helpers ----
def _rot(x, y, cx, cy, ang_deg):
    a = math.radians(ang_deg)
    dx = x - cx
    dy = y - cy
    return (cx + dx * math.cos(a) - dy * math.sin(a),
            cy + dx * math.sin(a) + dy * math.cos(a))


def _quad(p0, p1, p2, n=36):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
        pts.append((x, y))
    return pts


def _arc(r, cx, cy, rx, ry, a0, a1, width, color, n=24):
    pts = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    r.polyline(pts, width, color)


def _star(r, cx, cy, rad, color, w=4):
    r.thick_line((cx - rad, cy), (cx + rad, cy), w, color)
    r.thick_line((cx, cy - rad), (cx, cy + rad), w, color)


def draw_scene(r):
    rng = random.Random(7)

    # ---- palette ----
    outline = (60, 50, 42)
    teal = (91, 168, 160)
    teal_dark = (71, 145, 137)
    teal_light = (127, 194, 187)
    body_fill = (253, 245, 233)
    body_shade = (240, 225, 200)
    apron = (232, 176, 137)
    apron_dark = (220, 160, 114)
    crust = (201, 134, 62)
    crust_dark = (168, 99, 42)
    crust_hi = (228, 169, 92)
    belly = (232, 180, 104)

    # ---- background gradient cream -> peach ----
    top = (255, 244, 224)
    bot = (247, 198, 159)
    for y in range(S):
        t = y / (S - 1)
        r.fill_row(y, 0, S - 1,
                   tuple(round(top[i] + (bot[i] - top[i]) * t) for i in range(3)))

    # ---- window arch top-left ----
    wx, wy, ww, wh = 190, 160, 150, 230
    frame = (208, 192, 168)
    pane_blue = (176, 216, 232)
    pane_light = (214, 240, 250)
    r.blend_ellipse(wx, wy + 15, 110, 145, (176, 216, 232), 90 / 255.0)
    r.rounded_rect(wx - ww // 2, wy - wh // 2, wx + ww // 2, wy + wh // 2,
                   ww // 2, frame)
    r.rounded_rect(wx - ww // 2 + 12, wy - wh // 2 + 12, wx + ww // 2 - 12,
                   wy + wh // 2 - 12, ww // 2 - 12, pane_blue)
    r.thick_line((wx, wy - wh // 2 + 12), (wx, wy + wh // 2 - 12), 8, frame)
    r.thick_line((wx - ww // 2 + 12, wy + 20), (wx + ww // 2 - 12, wy + 20),
                 8, frame)
    r.fill_rect(wx - ww // 2 + 20, wy - wh // 2 + 20, wx - 8, wy + 12, pane_light)
    r.fill_rect(wx + 8, wy - wh // 2 + 20, wx + ww // 2 - 20, wy + 12, pane_light)

    # ---- pendant lamp top-right ----
    lx = 840
    r.thick_line((lx, 0), (lx, 70), 4, (90, 70, 50))
    r.fill_ellipse(lx, 100, 30, 30, (120, 90, 60), ylo=100)
    r.blend_ellipse(lx, 130, 70, 70, (255, 217, 138), 120 / 255.0)
    r.fill_ellipse(lx, 122, 22, 22, (255, 217, 138))

    # ---- counter ----
    r.fill_rect(0, 798, 1024, 820, (226, 168, 118))
    r.fill_rect(0, 820, 1024, 1024, (201, 138, 91))
    r.fill_rect(0, 820, 1024, 836, (169, 107, 66))
    for i in range(0, 1024, 40):
        r.thick_line((i, 848), (i, 1024), 2, (180, 120, 74))

    # ---- flour sacks / jars at edges ----
    r.rounded_rect(60, 690, 165, 820, 20, (214, 176, 140))
    r.rounded_rect(870, 700, 965, 820, 20, (214, 176, 140))
    r.rounded_rect(40, 720, 90, 820, 12, (224, 200, 172))

    # ---- drop shadow under robot ----
    r.fill_ellipse(520, 815, 170, 9, (170, 110, 70))

    # ---- robot feet (left foot raised) ----
    r.rounded_rect(452, 782, 505, 818, 16, (90, 100, 96))
    r.rounded_rect(519, 794, 572, 818, 16, (90, 100, 96))

    # ---- robot body ----
    r.fill_ellipse(512, 659, 182, 147, body_shade)
    r.fill_ellipse(514, 663, 162, 137, body_fill)

    # ---- apron with shoulder straps ----
    r.thick_line((436, 560), (436, 516), 14, apron_dark)
    r.thick_line((588, 560), (588, 516), 14, apron_dark)
    r.fill_polygon([(412, 566), (612, 566), (648, 770), (376, 770)], apron)
    r.rounded_rect(462, 636, 562, 722, 14, apron_dark)
    for _ in range(20):
        r.fill_circle(rng.uniform(400, 630), rng.uniform(570, 762),
                      rng.uniform(4, 13), (255, 255, 255))

    # ---- head dome (teal) ----
    r.fill_ellipse(512, 470, 110, 110, teal)
    r.fill_ellipse(489, 429, 51, 41, teal_light)
    r.stroke_ellipse(512, 470, 110, 110, 3, teal_dark)

    # ---- chef hat (puffy, tilted -8deg) ----
    p0 = _rot(452, 336, 516, 330, -8)
    p1 = _rot(580, 336, 516, 330, -8)
    r.thick_line(p0, p1, 72, (255, 255, 255))
    r.fill_circle(p0[0], p0[1], 36, (255, 255, 255))
    r.fill_circle(p1[0], p1[1], 36, (255, 255, 255))
    for ccx in (458, 490, 524, 558):
        c = _rot(ccx, 290, 516, 330, -8)
        r.fill_circle(c[0], c[1], 34, (255, 255, 255))
    ct = _rot(516.5, 305, 516, 330, -8)
    r.fill_ellipse(ct[0], ct[1], 68.5, 35, (255, 255, 255))

    # ---- face ----
    for ex, ey in ((478, 458), (546, 458)):
        r.fill_ellipse(ex, ey, 30, 34, (255, 255, 255))
        r.fill_ellipse(ex, ey, 26, 30, (47, 42, 36))
        r.fill_ellipse(ex - 8, ey - 16, 10, 8, (255, 255, 255))
        r.fill_ellipse(ex + 14, ey + 13, 6, 5, (140, 160, 170))
    r.fill_circle(448, 492, 24, (245, 165, 160))
    r.fill_circle(576, 492, 24, (245, 165, 160))
    _arc(r, 512, 507, 20, 15, 20, 160, 6, outline)
    r.thick_line((535, 372), (545, 400), 6, teal_dark)
    r.fill_ellipse(548, 355, 15, 15, (255, 217, 138))
    # flour dust on head + cheeks
    for _ in range(10):
        r.fill_circle(rng.uniform(420, 590), rng.uniform(360, 410),
                      rng.uniform(3, 7), (255, 255, 255))
    for (ccx, ccy) in ((448, 492), (576, 492)):
        for _ in range(3):
            r.fill_circle(ccx + rng.uniform(-16, 16), ccy + rng.uniform(-14, 14),
                          rng.uniform(2, 4), (255, 255, 255))

    # ---- teal arms raised in front ----
    r.thick_line((400, 566), (372, 318), 34, teal)
    r.thick_line((624, 566), (660, 312), 34, teal)
    r.thick_line((400, 566), (372, 318), 8, teal_dark)
    r.thick_line((624, 566), (660, 312), 8, teal_dark)

    # ---- tall plump lopsided sourdough loaf ----
    loaf = [(350, 316), (352, 262), (376, 190), (432, 138), (512, 126),
            (586, 156), (644, 196), (692, 248), (704, 290), (652, 316),
            (556, 326), (444, 326), (350, 316)]
    r.fill_polygon(loaf, crust)
    r.fill_ellipse(530, 283, 130, 39, belly)
    r.fill_ellipse(460, 173, 40, 23, crust_hi)
    for (a, b, c) in (((390, 192), (470, 138), (556, 174)),
                      ((362, 226), (480, 168), (600, 204)),
                      ((348, 262), (495, 212), (642, 242))):
        r.polyline(_quad(a, b, c, 36), 8, crust_dark)
    r.fill_ellipse(410, 212, 26, 26, crust)
    r.stroke_ellipse(410, 212, 26, 26, 5, crust_dark)
    r.fill_ellipse(410, 212, 16, 16, crust_hi)
    r.polyline(loaf + [loaf[0]], 5, crust_dark)
    r.thick_line((512, 126), (512, 64), 4, (90, 70, 50))
    r.fill_polygon([(512, 64), (512, 92), (554, 78)], (230, 80, 70))

    # ---- mitten hands gripping the loaf ----
    for (hx, hy) in ((370, 312), (662, 306)):
        r.fill_ellipse(hx, hy, 22, 22, teal)
        r.stroke_ellipse(hx, hy, 22, 22, 4, teal_dark)
        for _ in range(5):
            r.fill_circle(hx + rng.uniform(-14, 14), hy + rng.uniform(-14, 14),
                          rng.uniform(3, 6), (255, 255, 255))

    # ---- flour cloud puff ----
    for _ in range(9):
        r.fill_circle(660 + rng.uniform(-26, 26), 330 + rng.uniform(-20, 20),
                      rng.uniform(6, 14), (255, 255, 255))

    # ---- sparkles ----
    for (sx, sy) in ((380, 120), (690, 140), (720, 220), (330, 240), (450, 90)):
        _star(r, sx, sy, 10, (255, 233, 168))

    # ---- strain lines + sweat drop ----
    r.thick_line((618, 396), (632, 410), 4, outline)
    r.thick_line((628, 388), (640, 400), 4, outline)
    r.fill_ellipse(606, 415, 10, 13, (191, 228, 236))
    r.fill_polygon([(596, 406), (616, 406), (606, 392)], (191, 228, 236))

    # ---- flour footprints on counter top ----
    for _ in range(6):
        x = 390 + rng.uniform(-70, 140)
        y = 802 + rng.uniform(-2, 8)
        r.fill_ellipse(x + 13, y + 4.5, 13, 4.5, (250, 246, 238))

    # ---- cat peeking over the right sack ----
    cat = (90, 70, 56)
    r.fill_ellipse(918, 686, 30, 30, cat)
    r.fill_polygon([(894, 662), (884, 628), (912, 652)], cat)
    r.fill_polygon([(942, 662), (952, 628), (924, 652)], cat)
    r.fill_ellipse(906, 682, 4, 4, (255, 214, 170))
    r.fill_ellipse(930, 682, 4, 4, (255, 214, 170))
    r.fill_polygon([(914, 688), (922, 688), (918, 694)], (230, 150, 140))


def _png_chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF))


def encode_png(rows):
    h = len(rows)
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", W, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    return (sig + _png_chunk(b"IHDR", ihdr)
            + _png_chunk(b"IDAT", zlib.compress(raw, 9))
            + _png_chunk(b"IEND", b""))


def main():
    r = Raster()
    draw_scene(r)
    rows = r.downscale()
    data = encode_png(rows)

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    path = os.path.join(out_dir, "entry.png")
    try:
        os.makedirs(out_dir, exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        print(f"wrote {path} ({len(data)} bytes)")
        return
    except Exception as e:  # noqa: BLE001
        print(f"target {path} failed ({e}); falling back to output/")

    out_dir = "output"
    path = os.path.join(out_dir, "entry.png")
    os.makedirs(out_dir, exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    print(f"wrote {path} ({len(data)} bytes)")


if __name__ == "__main__":
    main()

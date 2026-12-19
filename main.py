"""A friendly robot trying to bake bread — drawn programmatically with Pillow.

Renders at 4x supersampling (4096x4096) then downscales to 1024x1024 LANCZOS.
Writes /output/entry.png (falls back to local output/entry.png).
Deterministic (fixed seed), no network, no external files.

Fix round: tall plump lopsided loaf, teal arms in front gripping the loaf,
round cream body with a smaller strapped apron, footprints moved to the
counter top, a proper pale-blue arched window, and a clearer cat.
"""
import os
import random

from PIL import Image, ImageDraw, ImageFilter

SS = 4          # supersampling factor
W = 1024        # final size
S = W * SS      # supersampled canvas size


def P(x, y):
    """Scale a 1024-space coordinate to the supersampled canvas."""
    return (int(x * SS), int(y * SS))


def R(x0, y0, x1, y1):
    """Scaled box."""
    return (int(x0 * SS), int(y0 * SS), int(x1 * SS), int(y1 * SS))


def blob(d, cx, cy, r, color):
    """Soft radial blob (cheeks, glows, flour patches)."""
    d.ellipse(R(cx - r, cy - r, cx + r, cy + r), fill=color)


def star(d, cx, cy, r, color, w=4):
    """Four-point sparkle."""
    d.line([P(cx - r, cy), P(cx + r, cy)], fill=color, width=w * SS)
    d.line([P(cx, cy - r), P(cx, cy + r)], fill=color, width=w * SS)


def bezier(d, p0, p1, p2, color, width, n=36):
    """Draw a quadratic Bezier curve (used for curved scoring slashes)."""
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
        pts.append(P(x, y))
    d.line(pts, fill=color, width=width * SS, joint="curve")


def main():
    rng = random.Random(7)
    img = Image.new("RGB", (S, S), "#FFF4E0")
    d = ImageDraw.Draw(img)

    # ---- Palette ----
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

    # ---- Background gradient cream -> peach ----
    top = (255, 244, 224)
    bot = (247, 198, 159)
    for y in range(S):
        t = y / (S - 1)
        d.line([(0, y), (S, y)],
               fill=tuple(round(top[i] + (bot[i] - top[i]) * t) for i in range(3)))

    # ---- Window arch top-left (proper arched window, pale-blue panes) ----
    wx, wy, ww, wh = 190, 160, 150, 230
    frame = (208, 192, 168)
    pane_blue = (176, 216, 232)
    pane_light = (214, 240, 250)
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse(R(wx - 110, wy - 130, wx + 110, wy + 160), fill=(176, 216, 232, 90))
    glow = glow.filter(ImageFilter.GaussianBlur(40 * SS))
    img.paste(glow, (0, 0), glow)
    d = ImageDraw.Draw(img)
    # frame (arch = rounded top)
    d.rounded_rectangle(R(wx - ww // 2, wy - wh // 2, wx + ww // 2, wy + wh // 2),
                        radius=ww // 2 * SS, fill=frame)
    # pale-blue panes
    d.rounded_rectangle(R(wx - ww // 2 + 12, wy - wh // 2 + 12, wx + ww // 2 - 12, wy + wh // 2 - 12),
                        radius=(ww // 2 - 12) * SS, fill=pane_blue)
    # cross frame
    d.line([P(wx, wy - wh // 2 + 12), P(wx, wy + wh // 2 - 12)], fill=frame, width=8 * SS)
    d.line([P(wx - ww // 2 + 12, wy + 20), P(wx + ww // 2 - 12, wy + 20)], fill=frame, width=8 * SS)
    # soft light glints
    d.rectangle(R(wx - ww // 2 + 20, wy - wh // 2 + 20, wx - 8, wy + 12), fill=pane_light)
    d.rectangle(R(wx + 8, wy - wh // 2 + 20, wx + ww // 2 - 20, wy + 12), fill=pane_light)

    # ---- Pendant lamp top-right ----
    lx = 840
    d.line([P(lx, 0), P(lx, 70)], fill=(90, 70, 50), width=4 * SS)
    d.pieslice(R(lx - 30, 70, lx + 30, 130), 180, 360, fill=(120, 90, 60))
    lamp_glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    lg = ImageDraw.Draw(lamp_glow)
    lg.ellipse(R(lx - 70, 60, lx + 70, 200), fill=(255, 217, 138, 120))
    lamp_glow = lamp_glow.filter(ImageFilter.GaussianBlur(40 * SS))
    img.paste(lamp_glow, (0, 0), lamp_glow)
    d = ImageDraw.Draw(img)
    d.ellipse(R(lx - 22, 100, lx + 22, 144), fill=(255, 217, 138))

    # ---- Counter (top surface + front face) ----
    d.rectangle(R(0, 798, 1024, 820), fill=(226, 168, 118))   # counter top surface
    d.rectangle(R(0, 820, 1024, 1024), fill=(201, 138, 91))   # front face
    d.rectangle(R(0, 820, 1024, 836), fill=(169, 107, 66))    # front top edge
    for i in range(0, 1024, 40):
        d.line([P(i, 848), P(i, 1024)], fill=(180, 120, 74), width=2 * SS)

    # ---- Low-contrast sacks / jars at edges ----
    d.rounded_rectangle(R(60, 690, 165, 820), radius=20 * SS, fill=(214, 176, 140))
    d.rounded_rectangle(R(870, 700, 965, 820), radius=20 * SS, fill=(214, 176, 140))
    d.rounded_rectangle(R(40, 720, 90, 820), radius=12 * SS, fill=(224, 200, 172))

    # ---- Round drop shadow under robot on counter top ----
    d.ellipse(R(350, 806, 690, 824), fill=(170, 110, 70))

    # ---- Robot: feet (left foot tapping = raised) ----
    d.rounded_rectangle(R(452, 782, 505, 818), radius=16 * SS, fill=(90, 100, 96))
    d.rounded_rectangle(R(519, 794, 572, 818), radius=16 * SS, fill=(90, 100, 96))

    # ---- Robot: round cream belly/body ----
    d.ellipse(R(330, 512, 694, 806), fill=body_shade)
    d.ellipse(R(352, 526, 676, 800), fill=body_fill)

    # ---- Robot: smaller apron with shoulder straps ----
    d.line([P(436, 560), P(436, 516)], fill=apron_dark, width=14 * SS)
    d.line([P(588, 560), P(588, 516)], fill=apron_dark, width=14 * SS)
    d.polygon([P(412, 566), P(612, 566), P(648, 770), P(376, 770)], fill=apron)
    d.rounded_rectangle(R(462, 636, 562, 722), radius=14 * SS, fill=apron_dark)
    for _ in range(20):
        x = rng.uniform(400, 630)
        y = rng.uniform(570, 762)
        blob(d, x, y, rng.uniform(4, 13), (255, 255, 255))

    # ---- Robot: head dome (teal) + chef hat ----
    d.ellipse(R(402, 360, 622, 580), fill=teal)
    d.ellipse(R(438, 388, 540, 470), fill=teal_light)          # highlight crescent (clear of eyes)
    d.ellipse(R(402, 360, 622, 580), outline=teal_dark, width=3 * SS)

    hat = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hat)
    hd.rounded_rectangle(R(452, 300, 580, 372), radius=14 * SS, fill=(255, 255, 255, 255))
    for cx in (458, 490, 524, 558):
        hd.ellipse(R(cx - 34, 250, cx + 34, 330), fill=(255, 255, 255, 255))
    hd.ellipse(R(448, 270, 585, 340), fill=(255, 255, 255, 255))
    hat = hat.rotate(-8, resample=Image.BICUBIC, center=P(516, 330))
    img.paste(hat, (0, 0), hat)
    d = ImageDraw.Draw(img)

    # ---- Robot: face (eyes up toward loaf, cheeks, smile, antenna) ----
    for ex, ey in ((478, 458), (546, 458)):
        d.ellipse(R(ex - 30, ey - 34, ex + 30, ey + 34), fill=(255, 255, 255))
        d.ellipse(R(ex - 26, ey - 30, ex + 26, ey + 30), fill=(47, 42, 36))
        d.ellipse(R(ex - 18, ey - 24, ex + 2, ey - 8), fill=(255, 255, 255))
        d.ellipse(R(ex + 8, ey + 8, ex + 20, ey + 18), fill=(140, 160, 170))
    blob(d, 448, 492, 24, (245, 165, 160))
    blob(d, 576, 492, 24, (245, 165, 160))
    d.arc(R(492, 492, 532, 522), 20, 160, fill=outline, width=6 * SS)
    d.line([P(535, 372), P(545, 400)], fill=teal_dark, width=6 * SS)
    d.ellipse(R(533, 340, 563, 370), fill=(255, 217, 138))
    # flour dust on head + cheeks
    for _ in range(10):
        blob(d, rng.uniform(420, 590), rng.uniform(360, 410), rng.uniform(3, 7), (255, 255, 255))
    for (cx, cy) in ((448, 492), (576, 492)):
        for _ in range(3):
            blob(d, cx + rng.uniform(-16, 16), cy + rng.uniform(-14, 14),
                 rng.uniform(2, 4), (255, 255, 255))

    # ---- Robot: teal arms raised diagonally IN FRONT ----
    d.line([P(400, 566), P(372, 318)], fill=teal, width=34 * SS)
    d.line([P(624, 566), P(660, 312)], fill=teal, width=34 * SS)
    d.line([P(400, 566), P(372, 318)], fill=teal_dark, width=8 * SS)
    d.line([P(624, 566), P(660, 312)], fill=teal_dark, width=8 * SS)

    # ---- Loaf: tall plump lopsided sourdough (the joke) ----
    loaf = [
        (350, 316), (352, 262), (376, 190), (432, 138), (512, 126),
        (586, 156), (644, 196), (692, 248), (704, 290), (652, 316),
        (556, 326), (444, 326), (350, 316),
    ]
    d.polygon([P(x, y) for (x, y) in loaf], fill=crust)
    # lighter belly band along the underside
    d.ellipse(R(400, 244, 660, 322), fill=belly)
    # crust highlight on the high left dome
    d.ellipse(R(420, 150, 500, 196), fill=crust_hi)
    # 3 curved scoring slashes following the dome
    bezier(d, (390, 192), (470, 138), (556, 174), crust_dark, 8)
    bezier(d, (362, 226), (480, 168), (600, 204), crust_dark, 8)
    bezier(d, (348, 262), (495, 212), (642, 242), crust_dark, 8)
    # one bubble bulge on the high (left) side
    d.ellipse(R(384, 186, 436, 238), fill=crust)
    d.ellipse(R(384, 186, 436, 238), outline=crust_dark, width=5 * SS)
    d.ellipse(R(394, 196, 426, 228), fill=crust_hi)
    # clean crust silhouette
    d.line([P(x, y) for (x, y) in loaf], fill=crust_dark, width=5 * SS, joint="curve")
    # tiny flag on top
    d.line([P(512, 126), P(512, 64)], fill=(90, 70, 50), width=4 * SS)
    d.polygon([P(512, 64), P(512, 92), P(554, 78)], fill=(230, 80, 70))

    # ---- Mitten hands gripping the loaf's lower sides (in front) ----
    for (hx, hy) in ((370, 312), (662, 306)):
        d.ellipse(R(hx - 22, hy - 22, hx + 22, hy + 22), fill=teal)
        d.ellipse(R(hx - 22, hy - 22, hx + 22, hy + 22), outline=teal_dark, width=4 * SS)
        for _ in range(5):
            blob(d, hx + rng.uniform(-14, 14), hy + rng.uniform(-14, 14),
                 rng.uniform(3, 6), (255, 255, 255))

    # ---- Flour cloud puff near right hand ----
    for _ in range(9):
        blob(d, 660 + rng.uniform(-26, 26), 330 + rng.uniform(-20, 20),
             rng.uniform(6, 14), (255, 255, 255))

    # ---- Sparkles around loaf ----
    for (sx, sy) in ((380, 120), (690, 140), (720, 220), (330, 240), (450, 90)):
        star(d, sx, sy, 10, (255, 233, 168))

    # ---- Strain lines + sweat drop (comedy under loaf weight) ----
    d.line([P(618, 396), P(632, 410)], fill=outline, width=4 * SS)
    d.line([P(628, 388), P(640, 400)], fill=outline, width=4 * SS)
    d.ellipse(R(596, 402, 616, 428), fill=(191, 228, 236))
    d.polygon([P(596, 406), P(616, 406), P(606, 392)], fill=(191, 228, 236))

    # ---- Flour footprints on the counter TOP surface (thin perspective ellipses) ----
    for _ in range(6):
        x = 390 + rng.uniform(-70, 140)
        y = 802 + rng.uniform(-2, 8)
        d.ellipse(R(x, y, x + 26, y + 9), fill=(250, 246, 238))

    # ---- Cat: clear head peeking over the right flour sack ----
    cat = (90, 70, 56)
    d.ellipse(R(888, 656, 948, 716), fill=cat)
    d.polygon([P(894, 662), P(884, 628), P(912, 652)], fill=cat)   # left ear
    d.polygon([P(942, 662), P(952, 628), P(924, 652)], fill=cat)   # right ear
    d.ellipse(R(902, 678, 910, 686), fill=(255, 214, 170))         # eyes
    d.ellipse(R(926, 678, 934, 686), fill=(255, 214, 170))
    d.polygon([P(914, 688), P(922, 688), P(918, 694)], fill=(230, 150, 140))  # nose

    # ---- Downscale ----
    out = img.resize((W, W), Image.LANCZOS)

    # ---- Write ----
    for path in ("/output/entry.png", "output/entry.png"):
        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            out.save(path, "PNG", optimize=True)
            print(f"wrote {path} ({os.path.getsize(path)} bytes)")
            return
        except Exception as e:  # noqa: BLE001
            print(f"fallback: {path} failed ({e})")


if __name__ == "__main__":
    main()

"""The Tapewormz face print (0.4.0): the flat artwork that is laid on the 3D box by tools/render_pedal.py.

    python tools/face_paint.py            writes tools/chassis/face.png (the texture)

Our own design, not a copy of any product: the freak-lab stompbox of the earlier skins as a mustard-bronze enamel box
under a cream and chocolate screen print.
- the Greasy.wtf mark in a banner at the top, the TAPEWORMZ wordmark with little pink worms hanging off the letters;
- eight knobs in three rows (pink caps: ABUSE / FACE / AGE, cream: the rest, brown: LEVEL), a printed scale round every
  knob and the name under it (a standing knob hides what is behind it, never what is under it); FACE is a 6-step rotary;
- a picture window with the worm in its cassette, a lamp and the ENGAGE footswitch with its BYPASS / GNAW caption.
Everything is drawn from code with fixed seeds. Nothing is traced or copied. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 5                                                # texture pixels per face unit
FONT_ARCHIVO = os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf")
FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

MUSTARD = (222, 158, 60)                             # the enamel (the 3D box uses the same colour)
CREAM = (250, 240, 214)
CHOC = (62, 36, 22)                                  # the print
WORM = (244, 138, 160)
WORM_DK = (150, 60, 78)
BEIGE = (236, 224, 196)
INK = (28, 16, 10)


def value_noise(w, h, cell, rng, sx=1.0):
    cw = max(1, int(cell * sx))
    small = rng.random((h // cell + 3, w // cw + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cw, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cw, cell, cw + w, cell + h)), np.float32) / 255.0


def font(path, size):
    return ImageFont.truetype(path, int(round(size * K)))


def P(pts):
    return [(x * K, y * K) for x, y in pts]


class Canvas:
    def __init__(self, base):
        self.im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def refresh(self):
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def text(self, xy, s, size, fill=CREAM, path=FONT_ARCHIVO, track=0.0, anchor="mm"):
        """Tracked text centred (or left / right anchored) on xy, in face units."""
        f = font(path, size)
        ws = [self.d.textlength(ch, font=f) for ch in s]
        total = sum(ws) + track * K * (len(s) - 1)
        x = xy[0] * K - (total / 2 if anchor[0] == "m" else (total if anchor[0] == "r" else 0))
        for ch, w_ in zip(s, ws):
            self.d.text((x, xy[1] * K), ch, font=f, fill=tuple(fill) + (255,), anchor="l" + anchor[1])
            x += w_ + track * K
        return total / K

    def line(self, pts, w=1.0, fill=CREAM, alpha=255):
        self.d.line(P(pts), fill=tuple(fill) + (alpha,), width=max(1, int(round(w * K))), joint="curve")

    def disc(self, cx, cy, r, fill, alpha=255):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], fill=tuple(fill) + (alpha,))

    def ring(self, cx, cy, r, w, fill, alpha=255):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], outline=tuple(fill) + (alpha,),
                       width=max(1, int(round(w * K))))

    def rrect(self, box, r, fill=None, outline=None, w=1.0, alpha=255):
        self.d.rounded_rectangle([v * K for v in box], radius=r * K, fill=None if fill is None else tuple(fill) + (alpha,),
                                 outline=None if outline is None else tuple(outline) + (alpha,), width=max(1, int(round(w * K))))

    def paste_mask(self, mask, xy, fill, alpha=255):
        layer = Image.new("RGBA", mask.size, tuple(fill) + (255,))
        layer.putalpha(mask.point(lambda v: v * alpha // 255))
        self.im.alpha_composite(layer, (int(round(xy[0])), int(round(xy[1]))))
        self.refresh()


# ----------------------------------------------------------------------------------------------------------------
# The ground: enamel with a faint orange peel
# ----------------------------------------------------------------------------------------------------------------
def ground():
    w, h = G.FW * K, G.FH * K
    rng = np.random.default_rng(3)
    peel = (value_noise(w, h, 3, rng) - 0.5) * 0.030 + (value_noise(w, h, 40 * K // 5 * 5 // 5, rng) - 0.5) * 0.05
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    lum = 1.0 + peel - 0.05 * v
    return np.array(MUSTARD, np.float32)[None, None, :] * lum[..., None]


# ----------------------------------------------------------------------------------------------------------------
# Parts of the print
# ----------------------------------------------------------------------------------------------------------------
def banner(c):
    mw = 84
    m = gc_mark.mask(int(mw * K))
    c.paste_mask(m, ((G.FW / 2 - mw / 2) * K, (33 - m.height / K / 2) * K), CREAM)
    for side in (-1, 1):
        x0 = G.FW / 2 + side * 54
        x1 = G.FW / 2 + side * 128
        c.line([(x0, 33), (x1, 33)], w=0.7, fill=CREAM, alpha=210)
        c.disc(x1, 33, 1.8, CREAM, 230)
        c.line([(x0, 29), (x0 + side * 10, 29)], w=0.5, fill=CREAM, alpha=140)
        c.line([(x0, 37), (x0 + side * 10, 37)], w=0.5, fill=CREAM, alpha=140)


def pinstripe(c):
    c.rrect([19, 19, G.FW - 19, G.FH - 19], 15, outline=CREAM, w=0.9, alpha=230)


def hang_worm(c, x, y0, ln, r=2.6):
    """A little worm dangling from a letter: a wavy chain of discs, darker bands, a tapered tail, a head with two dots."""
    n = max(3, int(ln / (r * 1.25)))
    for i in range(n, -1, -1):
        t = i / n
        rr = r * (1.0 - 0.45 * t)
        cx = x + math.sin(i * 0.9) * 1.1
        cy = y0 + i * r * 1.25
        c.disc(cx, cy, rr + 0.5, CHOC)
        c.disc(cx, cy, rr, WORM if i % 2 == 0 else (226, 112, 138))
    hx, hy = x, y0 + n * r * 1.25 + r * 1.1
    c.disc(hx, hy, r * 0.8 + 0.5, CHOC)
    c.disc(hx, hy, r * 0.8, WORM)
    c.disc(hx - 0.8, hy + 0.1, 0.55, (255, 255, 255))
    c.disc(hx + 0.8, hy + 0.1, 0.55, (255, 255, 255))


def wordmark(c):
    word = "TAPEWORMZ"
    f = font(FONT_ARCHIVO, 37)
    ws = [c.d.textlength(ch, font=f) for ch in word]
    track = 1.4 * K
    total = sum(ws) + track * (len(word) - 1)
    x = G.FW * K / 2 - total / 2
    y = G.WORD_BASE * K
    sh = Image.new("RGBA", c.im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    xx = x
    pos = []
    for ch, w_ in zip(word, ws):
        pos.append((xx, w_))
        sd.text((xx + 2.0 * K, y + 2.4 * K), ch, font=f, fill=(40, 20, 8, 150), anchor="ls", stroke_width=int(1.5 * K))
        xx += w_ + track
    c.im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(K * 1.0)))
    c.refresh()
    for (px_, w_), ch in zip(pos, word):
        c.d.text((px_, y), ch, font=f, fill=CHOC + (255,), anchor="ls", stroke_width=int(1.9 * K))
    for (px_, w_), ch in zip(pos, word):
        c.d.text((px_, y), ch, font=f, fill=CREAM + (255,), anchor="ls")
    rng = np.random.default_rng(11)
    base = G.WORD_BASE
    for i, (px_, w_) in enumerate(pos):
        if i % 2 == 0:
            hang_worm(c, (px_ + w_ * (0.3 + 0.4 * rng.random())) / K, base + 1.5, 4 + 9 * rng.random())
    c.text((G.FW / 2, G.WORD_BASE + 21), "PARASITIC  TAPE  WRECK", 11, CHOC, track=3.0, path=FONT_SEMI)


def scale_ticks(c, u, v, ink, kind):
    r0 = G.KNOB_R + 6.0
    n = {"dots": 9, "six": 6}.get(kind, 11)
    for i in range(n):
        a = math.radians(-150 + 300 * i / (n - 1))
        end = i in (0, n - 1)
        x, y = u + r0 * math.sin(a), v - r0 * math.cos(a)
        if kind in ("dots", "six"):
            c.disc(x, y, 1.9 if kind == "six" else (1.5 if end else 1.15), ink, 235)
        else:
            rr = r0 + (4.4 if end else 2.6 if i == n // 2 else 1.6)
            c.line([(x, y), (u + rr * math.sin(a), v - rr * math.cos(a))], w=1.05 if end else 0.8, fill=ink, alpha=235)


SCALES = {"Abuse": ("ABUSE", "ticks"), "Speed": ("SPEED", "ticks"), "Face": ("FACE", "six"), "Age": ("AGE", "dots"),
          "Saturate": ("SATURATE", "ticks"), "Collar": ("COLLAR", "dots"), "Mix": ("MIX", "ticks"), "Level": ("LEVEL", "ticks")}


def knob_scales(c):
    for name, (u, v) in G.KNOBS.items():
        label, kind = SCALES[name]
        scale_ticks(c, u, v, CHOC, kind)
        c.text((u, v + 42), label, 12.5 if len(label) < 8 else 11, CHOC, path=FONT_ARCHIVO, track=1.2)


def plaque(c):
    u, v = G.PLAQUE
    c.rrect([u - 36, v - 26, u + 36, v + 20], 6, fill=CHOC)
    c.rrect([u - 33, v - 23, u + 33, v + 17], 4, outline=CREAM, w=0.6, alpha=210)
    c.text((u, v - 11), "GC-35", 13, CREAM, track=1.6)
    c.line([(u - 26, v + 1), (u + 26, v + 1)], w=0.5, fill=CREAM, alpha=150)
    c.text((u, v + 9), "CRATE-DUG FILTH", 5.2, CREAM, path=FONT_SEMI, track=0.9)


def reel(c, cx, cy, r, ang):
    c.disc(cx, cy, r, CREAM)
    c.ring(cx, cy, r, 0.9, CHOC)
    c.disc(cx, cy, r * 0.55, CHOC)
    for k in range(6):
        a = ang + k * math.pi / 3
        c.line([(cx + math.cos(a) * r * 0.28, cy + math.sin(a) * r * 0.28), (cx + math.cos(a) * r * 0.62, cy + math.sin(a) * r * 0.62)], w=1.7, fill=CREAM)
    c.disc(cx, cy, r * 0.20, CREAM)


def picture(c):
    x0, y0, x1, y1 = G.WINDOW
    c.rrect([x0, y0, x1, y1], 9, fill=(250, 226, 170))
    mask = Image.new("L", c.im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], radius=9 * K, fill=255)
    dots = Image.new("RGBA", c.im.size, (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots)
    for yy in np.arange(y0 + 3, y1, 5.0):
        for xx in np.arange(x0 + 3 + (int((yy - y0) / 5) % 2) * 2.5, x1, 5.0):
            dd.ellipse([(xx - 0.9) * K, (yy - 0.9) * K, (xx + 0.9) * K, (yy + 0.9) * K], fill=(222, 158, 60, 255))
    dots.putalpha(ImageChops.multiply(dots.getchannel("A"), mask))
    c.im.alpha_composite(dots)
    c.refresh()
    # the cassette on the left
    cx0, cy0, cx1, cy1 = x0 + 14, y0 + 9, x0 + 158, y1 - 9
    c.rrect([cx0, cy0, cx1, cy1], 5, fill=CHOC)
    c.rrect([cx0 + 3, cy0 + 3, cx1 - 3, cy1 - 3], 3, outline=BEIGE, w=0.6, alpha=200)
    c.rrect([cx0 + 34, cy0 + 4, cx1 - 34, cy0 + 14], 2, fill=BEIGE)
    c.text(((cx0 + cx1) / 2, cy0 + 9), "SIDE W", 6.5, CHOC, path=FONT_ARCHIVO, track=1.2)
    ry = (cy0 + cy1) / 2 + 6
    c.rrect([cx0 + 24, ry - 11, cx1 - 24, ry + 11], 11, fill=(24, 12, 6))
    reel(c, cx0 + 42, ry, 9.5, 0.3)
    reel(c, cx1 - 42, ry, 9.5, 0.9)
    # the tape, a brown ribbon, wound round the left reel and trailing out to the right in loops
    pts = [(cx1 - 30 + 0.0, cy1 - 1)]
    for i in range(40):
        t = i / 39
        pts.append((cx1 - 30 + t * (x1 - cx1 + 10), cy1 + 3 - 8 * math.sin(t * 9.0) * (0.3 + 0.7 * t) - 6 * t))
    c.line(pts, w=2.4, fill=(40, 22, 12))
    c.line([(px, py - 0.6) for px, py in pts], w=0.7, fill=(110, 76, 52), alpha=200)
    # the worm: a coiled body round the left reel, then it crawls over the cassette to the right, head up
    path = []
    for i in range(26):
        a = -2.2 + i * 0.30
        rr = 15.5 - i * 0.12
        path.append((cx0 + 42 + math.cos(a) * rr, ry + math.sin(a) * rr * 0.9))
    for i in range(1, 22):
        t = i / 21
        path.append((cx0 + 42 + 15 + t * 128, ry - 9 + 11 * math.sin(t * 5.2) - 9 * t))
    n = len(path)
    for i in range(n):
        t = i / (n - 1)
        r = 3.1 + 1.2 * math.sin(math.pi * min(1.0, t * 1.15)) if t < 0.93 else 4.3
        px, py = path[i]
        c.disc(px, py, r + 0.55, CHOC)
    for i in range(n):
        t = i / (n - 1)
        r = 3.1 + 1.2 * math.sin(math.pi * min(1.0, t * 1.15)) if t < 0.93 else 4.3
        px, py = path[i]
        c.disc(px, py, r, WORM if (i // 2) % 2 == 0 else (226, 112, 138))
        c.disc(px - r * 0.3, py - r * 0.35, r * 0.28, (255, 214, 224), 190)
    hx, hy = path[-1]
    c.disc(hx - 1.6, hy - 1.3, 1.5, (255, 255, 255))
    c.disc(hx + 1.7, hy - 1.3, 1.5, (255, 255, 255))
    c.disc(hx - 1.5, hy - 1.1, 0.7, INK)
    c.disc(hx + 1.8, hy - 1.1, 0.7, INK)
    c.d.arc([(hx - 2.2) * K, (hy - 0.5) * K, (hx + 2.2) * K, (hy + 2.6) * K], 20, 160, fill=INK + (255,), width=int(0.6 * K))
    c.rrect([x0, y0, x1, y1], 9, outline=CHOC, w=2.6)
    c.rrect([x0 - 3.5, y0 - 3.5, x1 + 3.5, y1 + 3.5], 12, outline=CREAM, w=0.7, alpha=200)


def footswitch_marks(c):
    u, v = G.FS
    c.ring(u, v, 40, 0.9, CHOC, 200)
    lu, lv = G.LED
    c.disc(lu, lv, G.LED_R + 2.6, (24, 10, 8), 255)
    c.ring(lu, lv, G.LED_R + 2.6, 0.7, CREAM, 230)
    c.text((lu - 30, lv), "BYPASS", 9.5, CHOC, track=1.4, anchor="rm", path=FONT_ARCHIVO)
    c.text((lu + 30, lv), "GNAW", 9.5, CHOC, track=1.4, anchor="lm", path=FONT_ARCHIVO)
    c.text((u - 52, v), "ENGAGE", 11, CHOC, track=1.8, anchor="rm", path=FONT_ARCHIVO)
    c.text((u + 52, v), "TAP TO", 8, CHOC, track=1.4, anchor="lm", path=FONT_SEMI)
    c.text((u + 52, v + 10), "INFEST", 8, CHOC, track=1.4, anchor="lm", path=FONT_SEMI)


def paint():
    c = Canvas(ground())
    picture(c)
    wordmark(c)
    knob_scales(c)
    plaque(c)
    footswitch_marks(c)
    pinstripe(c)
    c.rrect([108, 15, G.FW - 108, 24], 0, fill=MUSTARD)       # the stripe stops for the mark
    banner(c)
    return c.im.convert("RGB")


if __name__ == "__main__":
    out_dir = os.path.join(HERE, "chassis")
    os.makedirs(out_dir, exist_ok=True)
    im = paint()
    im.save(os.path.join(out_dir, "face.png"), optimize=True)
    print("face_paint: %dx%d -> %s" % (im.width, im.height, os.path.join(out_dir, "face.png")))

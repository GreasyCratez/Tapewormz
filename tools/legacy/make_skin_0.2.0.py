#!/usr/bin/env python3
"""Writes the touch-screen skin of Tapewormz for standalone MPC, and offline previews of every page.

    python tools/make_skin.py <build/params.json> <skins dir> [--preview <dir>]

Two pages (function keys F1 / F2):
    TAPE   the machine: graphite cards, bone print, red as the one accent, smooth black knobs with a red arc.
           Left to right: Abuse / Speed / Age / Saturate, then Collar / Mix / Level, then the six FACE buttons.
           Each group is one Q-Link bank, read top to bottom (columns, the house direction).
    BENT   the circuit-bent board (tools/bent_board.py, the family's shared file, from tools/bent_spec.py): two
           Q-Link columns of four.
Everything is drawn here with Pillow (fonts in tools/fonts, OFL), so skins/ is generated and git-ignored.
tools/build_all.py writes <build/params.json> (the host simulator's parameter dump) before it runs this script.
"""

import argparse
import json
import math
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SDK = os.path.abspath(os.environ.get("MPC_SDK") or os.path.join(PROJ, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(SDK, "tools"))   # gen_ui (bent_board.tui_page builds its widgets with it)

import bent_board  # noqa: E402  the BENT page: the family's shared board
import bent_spec   # noqa: E402  what is on Tapewormz's board (and its two-column layout)

FONT = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

BG = "ff141518"                 # behind the pages
GRAPHITE = (20, 21, 24)
CARD = (31, 32, 36)
CARD_LINE = (56, 57, 62)
BONE = (238, 236, 230)
BONE_DIM = (160, 158, 152)
RED = (226, 38, 43)
VALUE = "ffeeece6"
KNOB = 74
FRAMES = 101
MARGIN = 4


# --------------------------------------------------------------------------------------------
# JSON writing (the MPC reads keys in order; some objects carry two "version" keys)
# --------------------------------------------------------------------------------------------

class Pairs(list):
    """An object written from (key, value) pairs, so a key can appear twice."""


def emit(obj, indent=0):
    pad, pad2 = " " * indent, " " * (indent + 1)
    if isinstance(obj, Pairs) or type(obj).__name__ == "Obj":   # gen_ui.Obj (from bent_board): ordered pairs
        items = list(obj)
    elif isinstance(obj, dict):
        items = list(obj.items())
    elif isinstance(obj, (list, tuple)):
        if not obj:
            return "[]"
        return "[\n" + ",\n".join(pad2 + emit(v, indent + 1) for v in obj) + "\n" + pad + "]"
    elif isinstance(obj, bool):
        return "true" if obj else "false"
    elif isinstance(obj, (int, float)):
        return repr(obj)
    else:
        return json.dumps(obj, ensure_ascii=False)
    if not items:
        return "{}"
    return "{\n" + ",\n".join(pad2 + json.dumps(k) + ": " + emit(v, indent + 1) for k, v in items) + "\n" + pad + "}"


def rect_str(r):
    return " ".join("%g" % v for v in r)


def bounds(r, focus="No", invalid="Show", when="Always"):
    return {"version": 1, "acceptsHWFocus": focus, "showWhenDataModelInvalid": invalid,
            "whenVisible": when, "boundsType": "Absolute", "bounds": rect_str(r)}


def entry(name, kind, data, r, remap=(), **kw):
    return {"version": 2,
            "componentData": {"version": 1, "name": name, "type": kind, "data": data},
            "handle remapping": {"version": 1, "map": [{"key": k, "value": v} for k, v in remap]},
            "bounds": bounds(r, **kw)}


def component(actions, children, colour="00000000"):
    side = {"version": 1, "colour": colour, "image": ""}
    return {"version": 2, "actions": actions,
            "backgroundData": {"version": 1, "focussed": dict(side), "unfocussed": dict(side)},
            "ignoreMousePresses": False, "disableCoarseDataWheel": False, "componentsData": children}


def action(on, handler, extra=""):
    return {"version": 1, "onAction": on, "handler": handler, "handleName": "Data", "additionalData": extra}


def focus_ring(w, h):
    return entry("focus", "Focus", {"version": 1, "backgroundColour": "14ffffff", "outlineColour": "ffffffff",
                                    "backgroundInset": 2.0, "outlineThickness": 1.5}, (0, 0, w, h), when="WhenFocussed")


def value_label(height):
    return {"version": 1,
            "textStyle": {"version": 1, "font": {"version": 1, "name": "Titillium Web", "style": "SemiBold", "height": float(height)},
                          "colour": VALUE, "justification": "horizontallyCentred verticallyCentred", "case": "Original"},
            "type": "Value", "handleName": "Data"}


def button(on, off, handle="Data", button_id=1, group=1):
    return {"version": 2, "onImage": on, "offImage": off, "buttonId": button_id, "numButtonsInGroup": group,
            "handleName": handle, "gestureBehaviour": "Instant"}


def overlay(kind, data_pairs, colour=BG):
    lost = {"version": 1, "onAction": "Focus Lost", "handler": "Focus Lost", "handleName": "Focus Lost", "additionalData": ""}
    data = Pairs([("version", data_pairs[0]), ("version", 1), ("actions", [lost])] + data_pairs[1:])
    comp = component([], [entry("overlay", kind, data, (0, 0, 1280, 800))], colour)
    comp["ignoreMousePresses"] = True
    return comp


def touch_actions(overlay_name):
    return [action("Mouse Down", "Q-Link"), action("Double Click", "Show Overlay", overlay_name),
            action("Enter Pressed", "Show Overlay", overlay_name)]


# --------------------------------------------------------------------------------------------
# Drawing (Pillow, supersampled)
# --------------------------------------------------------------------------------------------

SS = 4


def font(size, medium=False):
    return ImageFont.truetype(FONT_MED if medium else FONT, size)


def tracked(d, xy, text, fnt, fill, track=2.0, anchor="lm"):
    """Text with letter spacing. anchor: l/m/r horizontally, vertically middle."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x, y = xy
    x -= {"l": 0.0, "m": total / 2, "r": total}[anchor[0]]
    for ch, w in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill, anchor="lm")
        x += w + track


def knob_strip():
    """KNOB x KNOB film strip, FRAMES frames: smooth black knob, a bone pointer, a red arc up to the value."""
    big = KNOB * SS
    cx = cy = big / 2
    R = big / 2 - 3 * SS
    body_r = R - 8 * SS
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    bd = ImageDraw.Draw(base)
    bd.arc([cx - R, cy - R, cx + R, cy + R], 135, 405, fill=(62, 63, 68, 255), width=int(4 * SS))
    for k in range(int(body_r), 0, -2):                      # soft radial shading, light from the top left
        t = 1.0 - k / body_r
        c = int(22 + 34 * t)
        ox, oy = -t * 5 * SS, -t * 6 * SS
        bd.ellipse([cx - k + ox * 0.0, cy - k + oy * 0.0, cx + k + ox * 0.0, cy + k + oy * 0.0], fill=(c, c + 1, c + 4, 255))
    bd.ellipse([cx - body_r, cy - body_r, cx + body_r, cy + body_r], outline=(88, 89, 96, 255), width=int(1.4 * SS))
    strip = Image.new("RGBA", (KNOB, KNOB * FRAMES), (0, 0, 0, 0))
    for f in range(FRAMES):
        v = f / (FRAMES - 1)
        im = base.copy()
        d = ImageDraw.Draw(im)
        if v > 0.004:
            d.arc([cx - R, cy - R, cx + R, cy + R], 135, 135 + 270 * v, fill=RED + (255,), width=int(4 * SS))
        a = math.radians(135 + 270 * v)
        d.line([(cx + math.cos(a) * body_r * 0.3, cy + math.sin(a) * body_r * 0.3),
                (cx + math.cos(a) * body_r * 0.86, cy + math.sin(a) * body_r * 0.86)], fill=BONE + (255,), width=int(3.2 * SS))
        strip.paste(im.resize((KNOB, KNOB), Image.LANCZOS), (0, f * KNOB))
    return strip


def face_button(text, num, on, w=340, h=62):
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fill = RED if on else (36, 37, 41)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=10 * SS, fill=fill + (255,),
                        outline=(255, 120, 120, 255) if on else CARD_LINE + (255,), width=int(1.5 * SS))
    tracked(d, (32 * SS, h * SS / 2), str(num), font(24 * SS, True), (255, 214, 212) if on else (110, 109, 104), 0)
    tracked(d, (70 * SS, h * SS / 2 + 1), text, font(30 * SS), (255, 250, 246) if on else BONE, 4 * SS)
    return im.resize((w, h), Image.LANCZOS)


def draw_motif(d, cx, cy, s=1.0):
    """The mascot, small and simple: a reel with a worm wound round it (drawn on a SS-scaled ImageDraw)."""
    def P(x, y):
        return ((cx + x * s) * SS, (cy + y * s) * SS)
    r = 17 * s * SS
    c = P(0, 0)
    d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], outline=BONE + (255,), width=int(2 * SS))
    for k in range(3):
        a = math.radians(90 + k * 120)
        d.line([c, (c[0] + math.cos(a) * r * 0.9, c[1] + math.sin(a) * r * 0.9)], fill=BONE + (255,), width=int(1.6 * SS))
    d.ellipse([c[0] - 3 * SS, c[1] - 3 * SS, c[0] + 3 * SS, c[1] + 3 * SS], fill=BONE + (255,))
    pts = []
    for k in range(0, 40):
        a = math.radians(-30 + k * 11)
        rr = 23 - k * 0.12
        pts.append(P(math.cos(a) * rr, math.sin(a) * rr))
    tail = [P(21, -8), P(30, -16), P(38, -14), P(44, -20)]
    d.line(pts, fill=RED + (255,), width=int(5.5 * s * SS), joint="curve")
    d.line(tail, fill=RED + (255,), width=int(5 * s * SS), joint="curve")
    hx, hy = P(46, -22)
    d.ellipse([hx - 6 * s * SS, hy - 5.5 * s * SS, hx + 6 * s * SS, hy + 5.5 * s * SS], fill=RED + (255,))
    d.ellipse([hx + 1 * SS, hy - 3 * s * SS, hx + 4 * SS, hy], fill=(20, 21, 24, 255))


def header(im):
    lay = Image.new("RGBA", (1280 * SS, 76 * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    draw_motif(d, 52, 40, 1.15)
    tracked(d, (96 * SS, 38 * SS), "TAPEWORMZ", font(44 * SS), BONE, 6 * SS)
    tracked(d, (1250 * SS, 44 * SS), "CRATE-DUG FILTH • MADE FOR MPC", font(17 * SS, True), BONE_DIM, 3 * SS, "rm")
    d.rectangle([24 * SS, 68 * SS, 1256 * SS, 70 * SS], fill=RED + (255,))
    lay = lay.resize((1280, 76), Image.LANCZOS)
    im.alpha_composite(lay, (0, 0))


# --------------------------------------------------------------------------------------------
# Skin model
# --------------------------------------------------------------------------------------------

class Skin:
    def __init__(self, params):
        self.params = params["params"]
        self.index = {p["name"]: p["index"] for p in self.params}
        self.defs = {}
        self.images = {}

    def p(self, name):
        return self.params[self.index[name]]

    def define(self, name, build):
        if name not in self.defs:
            self.defs[name] = build()
        return name

    def definitions(self):
        defs = [{"key": k, "value": v} for k, v in self.defs.items()]
        defs.append({"key": "knob overlay", "value": overlay("KnobOverlay", [
            2, ("overlayType", "Knob With Header"), ("scaleType", "Linear"), ("polarityType", "Unipolar"),
            ("showMinusSign", True), ("handleName", "Data")])})
        defs.append({"key": "knob overlay bipolar", "value": overlay("KnobOverlay", [
            2, ("overlayType", "Knob With Header"), ("scaleType", "Linear"), ("polarityType", "Bipolar"),
            ("showMinusSign", True), ("handleName", "Data")])})
        return defs


CELL_W, CELL_H, GAP = 200, 120, 6
NAME_H, VAL_H = 18, 22


class Page:
    def __init__(self, skin, bg_name):
        self.skin = skin
        self.bg_name = bg_name
        self.bg = Image.new("RGBA", (1280, 628), GRAPHITE + (255,))
        header(self.bg)
        self.entries = [entry("background", "Image", {"version": 2, "imageType": "Regular", "colour": "0", "image": bg_name},
                              (0, 0, 1280, 628))]
        self.mock = []
        self.cells = {}

    def card(self, x, y, w, h):
        lay = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        ImageDraw.Draw(lay).rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=14 * SS, fill=CARD + (255,),
                                              outline=CARD_LINE + (255,), width=int(1.5 * SS))
        self.bg.alpha_composite(lay.resize((w, h), Image.LANCZOS), (x, y))

    def label(self, text, cx, cy, size=18, fill=BONE_DIM, track=2.5):
        d = ImageDraw.Draw(self.bg)
        tracked(d, (cx, cy), text, font(size), fill, track, "mm")

    def knob(self, name, label, x, y):
        """A cell at (x, y): printed name on top, the knob, the live value under it."""
        par = self.skin.p(name)
        w, h = CELL_W, CELL_H
        bipolar = False
        variant = "bipolar" if bipolar else "knob"
        kx = (w - KNOB) / 2
        ky = NAME_H + 2
        vy = ky + KNOB + 2

        def build():
            knob = {"version": 2, "knobType": "FilmStrip", "filmStrip": "knob_tw.png", "numFrames": FRAMES, "invert": False, "handleName": "Data"}
            return component(touch_actions("knob overlay"),
                             [focus_ring(w, h), entry("knob", "Knob", knob, (kx, ky, KNOB, KNOB)),
                              entry("value", "Label", value_label(21), (20, vy, w - 40, VAL_H))])

        cname = self.skin.define("knob_%dx%d" % (w, h), build)
        self.entries.append(entry(name, cname, {"version": 1, "handleName": "Data"}, (x, y, w, h),
                                  [("Data", "Parameter %d" % self.skin.index[name])], focus="Yes", invalid="Hide"))
        self.cells[name] = [x, y, w, h]
        self.label(label, x + w / 2, y + NAME_H / 2 + 1, 19)
        self.mock.append(dict(sprite="knob_tw.png", frames=FRAMES, frame=round(par["default"] * (FRAMES - 1)),
                              r=[x + kx, y + ky, KNOB, KNOB], size=KNOB))
        self.mock.append(dict(text=par["display"], r=[x + 20, y + vy, w - 40, VAL_H]))

    def faces(self, name, names, x, y, w=340, h=62, gap=8):
        par = self.skin.p(name)
        assert len(names) == len(par["choices"]), name
        handle = "Parameter %d" % self.skin.index[name]
        cur = round(par["default"] * (len(names) - 1))
        rects = []
        for i, text in enumerate(names):
            on, off = "face_%d_on.png" % i, "face_%d_off.png" % i
            self.skin.images[on] = face_button(text.upper(), i + 1, True, w, h)
            self.skin.images[off] = face_button(text.upper(), i + 1, False, w, h)
            r = [x, y + i * (h + gap), w, h]
            rects.append(r)
            self.entries.append(entry("%s %d" % (name, i), "Button", button(on, off, handle, i, len(names)), r))
            self.mock.append(dict(sprite=on if i == cur else off, r=r))
        self.cells[name] = [x, y, w, len(names) * (h + gap) - gap]

    def group_rect(self, names):
        rects = [self.cells[n] for n in names if n]
        x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        x1, y1 = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
        return [x0 - MARGIN, y0 - MARGIN, x1 - x0 + 2 * MARGIN, y1 - y0 + 2 * MARGIN]


def rotary_strip(n, size=76):
    """A stepped rotary: n frames of a black pedal knob whose bone pointer sits on position i (270 degree sweep)."""
    big = size * SS
    c = big / 2
    r = c - 3 * SS
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    bd = ImageDraw.Draw(base)
    for k in range(int(r), 0, -2):
        t = 1.0 - k / r
        v = int(22 + 34 * t)
        bd.ellipse([c - k, c - k, c + k, c + k], fill=(v, v + 1, v + 4, 255))
    bd.ellipse([c - r, c - r, c + r, c + r], outline=(92, 93, 100, 255), width=int(1.6 * SS))
    bd.ellipse([c - r * 0.55, c - r * 0.55, c + r * 0.55, c + r * 0.55], outline=(60, 61, 66, 255), width=int(1.2 * SS))
    strip = Image.new("RGBA", (size, size * n), (0, 0, 0, 0))
    for i in range(n):
        im = base.copy()
        d = ImageDraw.Draw(im)
        a = math.radians(135 + 270 * i / (n - 1))
        d.line([(c + math.cos(a) * r * 0.2, c + math.sin(a) * r * 0.2), (c + math.cos(a) * r * 0.92, c + math.sin(a) * r * 0.92)],
               fill=RED + (255,), width=int(5 * SS))
        strip.paste(im.resize((size, size), Image.LANCZOS), (0, i * size))
    return strip


FOOT = (100, 104)


def footswitch(on):
    """The stomp: an LED on top (red when engaged), a chrome footswitch under it."""
    w, h = FOOT
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = w * SS / 2
    ly = 22 * SS
    if on:
        for k in range(5, 0, -1):
            d.ellipse([cx - (6 + k * 3) * SS, ly - (6 + k * 3) * SS, cx + (6 + k * 3) * SS, ly + (6 + k * 3) * SS], fill=(226, 38, 43, 14 * k))
    d.ellipse([cx - 6 * SS, ly - 6 * SS, cx + 6 * SS, ly + 6 * SS], fill=(240, 60, 64, 255) if on else (70, 24, 26, 255),
              outline=(120, 120, 126, 255), width=int(1.5 * SS))
    sy = 72 * SS
    R = 32 * SS
    d.ellipse([cx - R - 4 * SS, sy - R - 4 * SS, cx + R + 4 * SS, sy + R + 4 * SS], fill=(14, 14, 16, 255), outline=(72, 73, 80, 255), width=int(1.5 * SS))
    for k in range(int(R), 0, -2):
        t = 1.0 - k / R
        v = int(120 + 100 * t) if not on else int(104 + 90 * t)
        d.ellipse([cx - k, sy - k, cx + k, sy + k], fill=(v, v, v + 6, 255))
    d.ellipse([cx - R * 0.5, sy - R * 0.5, cx + R * 0.5, sy + R * 0.5], outline=(70, 70, 76, 255), width=int(2 * SS))
    return im.resize((w, h), Image.LANCZOS)


def enclosure(im, x0, y0, w, h):
    """The upright die-cast box: shadow, shaded graphite, bevel, corner screws, jacks on the top edge, name and motif."""
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 6, y0 + 10, x0 + w + 6, y0 + h + 10], radius=34, fill=(0, 0, 0, 150))
    from PIL import ImageFilter
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
    box = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    bd = ImageDraw.Draw(box)
    for y in range(h * SS):
        t = y / (h * SS)
        v = int(46 - 16 * t)
        bd.line([(0, y), (w * SS, y)], fill=(v, v + 1, v + 5, 255))
    mask = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=34 * SS, fill=255)
    box.putalpha(mask)
    ov = Image.new("RGBA", box.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=34 * SS, outline=(86, 87, 94, 255), width=int(2.5 * SS))
    od.rounded_rectangle([8 * SS, 8 * SS, w * SS - 8 * SS, h * SS - 8 * SS], radius=28 * SS, outline=(20, 21, 24, 255), width=int(1.5 * SS))
    box = Image.alpha_composite(box, ov)
    for sx, sy in ((26, 26), (w - 26, 26), (26, h - 26), (w - 26, h - 26)):    # corner screws
        d = ImageDraw.Draw(box)
        d.ellipse([(sx - 8) * SS, (sy - 8) * SS, (sx + 8) * SS, (sy + 8) * SS], fill=(110, 111, 118, 255), outline=(30, 30, 34, 255), width=int(1.4 * SS))
        d.line([((sx - 5) * SS, (sy - 3) * SS), ((sx + 5) * SS, (sy + 3) * SS)], fill=(40, 40, 44, 255), width=int(2 * SS))
    im.alpha_composite(box.resize((w, h), Image.LANCZOS), (x0, y0))
    # jacks on the top edge: IN (left), 9V (centre), OUT (right)
    lay = Image.new("RGBA", (im.width * SS, 40 * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for jx, label in ((x0 + 70, "IN"), (x0 + w / 2, "9V DC"), (x0 + w - 70, "OUT")):
        r = 10 if label != "9V DC" else 7
        d.rounded_rectangle([(jx - 14) * SS, 2 * SS, (jx + 14) * SS, (y0 + 6) * SS], radius=5 * SS, fill=(24, 25, 28, 255), outline=(90, 91, 98, 255), width=int(1.5 * SS))
        d.ellipse([(jx - r) * SS, (y0 - 4 - r) * SS, (jx + r) * SS, (y0 - 4 + r) * SS], fill=(150, 151, 158, 255), outline=(60, 60, 66, 255), width=int(1.5 * SS))
        d.ellipse([(jx - r * 0.45) * SS, (y0 - 4 - r * 0.45) * SS, (jx + r * 0.45) * SS, (y0 - 4 + r * 0.45) * SS], fill=(14, 14, 16, 255))
    im.alpha_composite(lay.resize((im.width, 40), Image.LANCZOS), (0, 0))
    d2 = ImageDraw.Draw(im)
    for jx, label in ((x0 + 70, "IN"), (x0 + w / 2, "9V"), (x0 + w - 70, "OUT")):
        tracked(d2, (jx, y0 + 22), label, font(13, True), BONE_DIM, 2, "mm")
    lay = Image.new("RGBA", (w * SS, 90 * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    draw_motif(d, 62, 40, 1.2)
    tracked(d, (104 * SS, 36 * SS), "TAPEWORMZ", font(42 * SS), BONE, 5 * SS)
    tracked(d, (w / 2 * SS, 66 * SS), "CRATE-DUG FILTH \u2022 MADE FOR MPC", font(14 * SS, True), BONE_DIM, 2.4 * SS, "mm")
    im.alpha_composite(lay.resize((w, 90), Image.LANCZOS), (x0, y0 + 30))


class PedalPage(Page):
    def __init__(self, skin, bg_name):
        self.skin = skin
        self.bg_name = bg_name
        self.bg = Image.new("RGBA", (1280, 628), (14, 15, 18, 255))
        self.entries = [entry("background", "Image", {"version": 2, "imageType": "Regular", "colour": "0", "image": bg_name},
                              (0, 0, 1280, 628))]
        self.mock = []
        self.cells = {}

    def rotary(self, name, names, x, y, w=210, h=170):
        par = self.skin.p(name)
        n = len(names)
        assert n == len(par["choices"]), name
        size = 76
        kx, ky = (w - size) / 2, 48
        self.skin.images["rotary_tw.png"] = rotary_strip(n, size)
        cur = round(par["default"] * (n - 1))

        def build():
            knob = {"version": 2, "knobType": "FilmStrip", "filmStrip": "rotary_tw.png", "numFrames": n, "invert": False, "handleName": "Data"}
            return component([action("Mouse Down", "Q-Link")], [focus_ring(w, h), entry("knob", "Knob", knob, (kx, ky, size, size))])

        cname = self.skin.define("rotary_%dx%d" % (w, h), build)
        self.entries.append(entry(name, cname, {"version": 1, "handleName": "Data"}, (x, y, w, h),
                                  [("Data", "Parameter %d" % self.skin.index[name])], focus="Yes", invalid="Hide"))
        self.cells[name] = [x, y, w, h]
        cx, cy = x + w / 2, y + ky + size / 2
        PAD = 40
        lay = Image.new("RGBA", ((w + 2 * PAD) * SS, h * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        for i, text in enumerate(names):
            a = math.radians(135 + 270 * i / (n - 1))
            ca, sa = math.cos(a), math.sin(a)
            r1, r2 = size / 2 + 4, size / 2 + 10
            d.line([((PAD + w / 2 + ca * r1) * SS, (ky + size / 2 + sa * r1) * SS), ((PAD + w / 2 + ca * r2) * SS, (ky + size / 2 + sa * r2) * SS)],
                   fill=BONE_DIM + (255,), width=int(2 * SS))
            r3 = size / 2 + 16
            anchor = "mm" if abs(ca) < 0.3 else ("lm" if ca > 0 else "rm")
            px, py = PAD + w / 2 + ca * r3, ky + size / 2 + sa * r3 * (1.0 if sa < 0 else 0.92)
            if sa > 0.6 and abs(ca) < 0.3:
                py += 4
            tracked(d, (px * SS, py * SS), text.upper(), font(15 * SS, True), BONE, 1.0 * SS, anchor)
        self.bg.alpha_composite(lay.resize((w + 2 * PAD, h), Image.LANCZOS), (x - PAD, y))
        self.mock.append(dict(sprite="rotary_tw.png", frames=n, frame=cur, r=[x + kx, y + ky, size, size]))
        self.label("FACE", cx, y + 12, 19)

    def foot(self, name, x, y):
        self.skin.images["foot_on.png"] = footswitch(True)
        self.skin.images["foot_off.png"] = footswitch(False)
        par = self.skin.p(name)
        w, h = FOOT

        def build():
            return component([action("Mouse Down", "Q-Link")],
                             [focus_ring(w, h), entry("button", "Button", button("foot_on.png", "foot_off.png"), (0, 0, w, h))])

        cname = self.skin.define("foot_%dx%d" % (w, h), build)
        self.entries.append(entry(name, cname, {"version": 1, "handleName": "Data"}, (x, y, w, h),
                                  [("Data", "Parameter %d" % self.skin.index[name])], focus="Yes", invalid="Hide"))
        self.cells[name] = [x, y, w, h]
        self.mock.append(dict(sprite="foot_on.png" if par["default"] >= 0.5 else "foot_off.png", r=[x, y, w, h]))
        self.label("ENGAGE", x + w / 2, y + h + 4, 14, BONE_DIM, 2.5)


def tape_page(skin):
    pg = PedalPage(skin, "bg_tape.png")
    px, py, pw, ph = 330, 28, 500, 596
    enclosure(pg.bg, px, py, pw, ph)
    cl, cr = px + 30, px + pw - 30 - CELL_W - 10      # left / right column of the pedal (cell x)
    cr = px + pw - 30 - 210
    top, step = 134, CELL_H
    pg.knob("Abuse", "ABUSE", cl, top)
    pg.knob("Speed", "SPEED", cl, top + step)
    pg.knob("Age", "AGE", cl, top + 2 * step)
    pg.foot("Engage", cl + (CELL_W - FOOT[0]) / 2, top + 3 * step + 4)
    pg.rotary("Face", ["Warble", "Flutter", "Dropout", "Chewed", "Drag", "Possessed"], cr, top)
    pg.knob("Collar", "COLLAR", cr + 5, top + 170)
    pg.knob("Saturate", "SATURATE", cr + 5, top + 170 + step)
    pg.label("COLLAR: LOW = WILD", cr + 105, top + 170 + 2 * step + 12, 13, BONE_DIM, 1.2)
    pg.label("HIGH = STEADY", cr + 105, top + 170 + 2 * step + 30, 13, BONE_DIM, 1.2)
    # the outboard panel: what the pedal would not have on its face
    ox = px + pw + 40
    pg.card(ox - 20, 82, CELL_W + 40, 2 * CELL_H + GAP + 24 + 36)
    pg.label("OUTBOARD", ox + CELL_W / 2, 100, 14, BONE_DIM, 3)
    pg.knob("Mix", "MIX", ox, 118)
    pg.knob("Level", "LEVEL", ox, 118 + step)
    pg.q = [["Abuse", "Speed", "Age", "Engage"], ["Face", "Collar", "Saturate", None], ["Mix", "Level", None, None], []]
    pg.groups = [pg.group_rect(g) for g in pg.q if g]
    return pg


def qlink_map(skin, groups, direction="Column"):
    """groups[g][i] is the i-th control of the g-th bank of four."""
    out = {}
    for g in range(4):
        for i in range(4):
            name = groups[g][i] if g < len(groups) and i < len(groups[g]) else None
            q = (13 + g - 4 * i) if direction == "Column" else (13 - 4 * g + i)
            out[q] = skin.index[name] if name else -1
    return {"Q-Link %d" % q: out[q] for q in range(1, 17)}


def build(params_path):
    with open(params_path, encoding="utf-8") as fh:
        skin = Skin(json.load(fh))
    tape = tape_page(skin)
    tabs = [{"version": 1, "tabName": "PEDAL", "fnKeyIndex": 0, "fnKeySubIndex": 0,
             "componentDefinition": component([], tape.entries, BG),
             "qlinkBoundsData": [rect_str(g) for g in tape.groups]}]
    skin.images["bg_tape.png"] = tape.bg
    skin.images["knob_tw.png"] = knob_strip()

    replacements = []
    for p in skin.params:
        if p["kind"] == "bool":
            replacements.append({"key": "Parameter %d" % p["index"], "value": ["Off", "On"]})
        elif p["kind"] == "choice":
            replacements.append({"key": "Parameter %d" % p["index"], "value": list(p["choices"])})
    tui = {"pageData": {"version": 1,
                        "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": skin.definitions()},
                        "replacementStrings": replacements,
                        "info": {"version": 1, "type": "CompleteDescription"},
                        "tabs": tabs}}
    qlinks = {"version": 4, "info": {"version": 1, "type": "CompleteDescription"},
              "Screen Mode Q-Links": {"version": 4, "map": [
                  {"Tab": 1, "SubTab": 1, "Bank Direction": "Column", "Q-Links": qlink_map(skin, tape.q)}]},
              "Program Mode Q-Links": qlink_map(skin, tape.q)}
    return skin, tui, qlinks, tape


def add_bent(skin, tui, qlinks):
    def H(name):
        return "Parameter %d" % skin.index[name]

    defs, children, rects = bent_board.tui_page(bent_spec.SPEC, H)
    for name, d in defs.items():
        skin.defs.setdefault(name, d)
    background = entry("background", "Image", {"version": 2, "imageType": "Regular", "colour": "0", "image": "bg_bent.png"},
                       (0, 0, 1280, 628))
    page = tui["pageData"]
    page["componentDefinitions"]["localComponentDefinitions"] = skin.definitions()
    page["tabs"].append({"version": 1, "tabName": "BENT", "fnKeyIndex": 1, "fnKeySubIndex": 0,
                         "componentDefinition": component([], [background] + children, BG),
                         "qlinkBoundsData": rects})
    qlinks["Screen Mode Q-Links"]["map"].append(
        {"Tab": 2, "SubTab": 1, "Bank Direction": "Column",
         "Q-Links": qlink_map(skin, bent_spec.qlink_columns(bent_spec.SPEC), "Column")})


def bent_images():
    images = {"bg_bent.png": bent_board.render_page(bent_spec.SPEC)}
    images.update(bent_board.make_assets(bent_spec.SPEC))
    return images


def write_skin(skin, tui, qlinks, bent, out):
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    with open(os.path.join(out, "TUI.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(emit(tui) + "\n")
    with open(os.path.join(out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(emit(qlinks) + "\n")
    for f, im in sorted(skin.images.items()):
        if f in bent:
            sys.exit("make_skin: image %s clashes with the BENT page" % f)
        im.save(os.path.join(out, f), optimize=True)
    for f, im in sorted(bent.items()):
        im.save(os.path.join(out, f), optimize=True)
    tabs = tui["pageData"]["tabs"]
    controls = sum(len(t["componentDefinition"]["componentsData"]) - 1 for t in tabs)
    print("skin: %d controls on %d tabs, %d images -> %s" % (controls, len(tabs), len(skin.images) + len(bent), out))


# --------------------------------------------------------------------------------------------
# Offline previews
# --------------------------------------------------------------------------------------------

def render(page, skin):
    im = page.bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    fnt = font(22)
    for m in page.mock:
        x, y, w, h = m["r"]
        if "sprite" in m:
            sheet = skin.images[m["sprite"]]
            frames = m.get("frames", 1)
            fh = sheet.height // frames
            k = min(max(int(m.get("frame", 0)), 0), frames - 1)
            im.alpha_composite(sheet.crop((0, k * fh, sheet.width, (k + 1) * fh)), (int(round(x)), int(round(y))))
        else:
            d.text((x + w / 2, y + h / 2), m["text"], font=fnt, fill=BONE + (255,), anchor="mm")
    for g in page.groups:
        x, y, w, h = g
        d.rounded_rectangle([x, y, x + w, y + h], radius=8, outline=(255, 162, 26, 255), width=3)
    return im


def render_bent(bent):
    im = bent_board.page_with_widgets(bent["bg_bent.png"], bent_spec.SPEC, bent, bent_spec.DEMO)
    draw = ImageDraw.Draw(im)
    for r in bent_board.qlink_rects():
        x, y, w, h = (float(v) for v in r.split())
        draw.rounded_rectangle([x, y, x + w, y + h], radius=8, outline=(255, 162, 26, 255), width=3)
    return im


def main():
    ap = argparse.ArgumentParser(description="Write the skin of Tapewormz.")
    ap.add_argument("params", help="build/params.json (host_sim dump)")
    ap.add_argument("out", help="skins folder to write (TUI.json, Q-Links.json, images)")
    ap.add_argument("--preview", help="folder for the page previews")
    a = ap.parse_args()
    if not os.path.isfile(a.params):
        sys.exit("make_skin: %s is missing (run python tools/build_all.py)" % a.params)

    skin, tui, qlinks, tape = build(a.params)
    add_bent(skin, tui, qlinks)
    bent = bent_images()
    write_skin(skin, tui, qlinks, bent, a.out)
    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        render(tape, skin).convert("RGB").save(os.path.join(a.preview, "Tapewormz - PEDAL.png"))
        render_bent(bent).convert("RGB").save(os.path.join(a.preview, "Tapewormz - BENT.png"))
        print("previews -> %s" % a.preview)


if __name__ == "__main__":
    main()

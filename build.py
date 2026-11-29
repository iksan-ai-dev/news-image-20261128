#!/usr/bin/env python3
"""
build.py - entry.png: a 1024x1024 world-news page for Saturday 28 November 2026.

Standard library + Pillow only.   python3 build.py [--debug]

One composition: navy masthead, the date, a red standfirst, a UTC tick strip,
a lead row (one wide card + two equal cards), a two-column grid of eleven more
cards, twelve briefs in three columns, and a footer legend flush to the bottom
edge.  Every card carries a flat vector scene that shows the ACTION of its
story, built in at least five depth layers: a stepped gradient sky, two
receding ridge/skyline tints, a ground band with a shadow strip, the subject in
silhouette plus one lit face, and smoke/dust/glow shapes at decreasing opacity
composited on an RGBA layer.
"""

from __future__ import annotations

import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

# --------------------------------------------------------------------------
# canvas, palette, type
# --------------------------------------------------------------------------

W = H = 1024
MARGIN = 24

PAPER = (245, 241, 232)
CARD = (255, 255, 255)
INK = (20, 25, 36)
NAVY = (12, 22, 40)
GREY = (92, 98, 108)
LGREY = (136, 141, 150)
RULE = (206, 199, 184)
RED = (170, 28, 36)
CHIP_BG = (232, 227, 216)

STATUS_COL = {
    "CONFIRMED": (26, 112, 70),
    "OFFICIAL": (28, 70, 142),
    "REPORTED": (172, 92, 20),
    "CLAIM": (160, 28, 38),
    "LIVE": (12, 102, 108),
}

FD = "/usr/share/fonts/truetype/liberation/"
ND = "/usr/share/fonts/opentype/urw-base35/"
SERIF_B = FD + "LiberationSerif-Bold.ttf"
SERIF_I = FD + "LiberationSerif-Italic.ttf"
SANS_R = FD + "LiberationSans-Regular.ttf"
SANS_B = FD + "LiberationSans-Bold.ttf"
NARROW_B = ND + "NimbusSansNarrow-Bold.otf"
NARROW_R = ND + "NimbusSansNarrow-Regular.otf"

_fcache: dict = {}


def F(path: str, size: int):
    key = (path, size)
    if key not in _fcache:
        _fcache[key] = ImageFont.truetype(path, size)
    return _fcache[key]


RUNS: list = []
CARDS: list = []
BODY_OVER: list = []


def T(d, xy, s, font, fill, size, anchor="la", box=None, tag=""):
    bbox = d.textbbox(xy, s, font=font, anchor=anchor)
    d.text(xy, s, font=font, fill=fill, anchor=anchor)
    RUNS.append({"s": s, "bbox": bbox, "size": size, "box": box, "tag": tag})
    return bbox


def wrap(s: str, font, maxw: float) -> list:
    out, cur = [], ""
    for wd in s.split():
        t = (cur + " " + wd).strip()
        if not cur or font.getlength(t) <= maxw:
            cur = t
        else:
            out.append(cur)
            cur = wd
    if cur:
        out.append(cur)
    return out


# --------------------------------------------------------------------------
# vector scene canvas
# --------------------------------------------------------------------------


def _c(t):
    return tuple(max(0, min(255, int(v))) for v in t)


def lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


class Canvas:
    """Flat vector scene: RGB base for sky and ground, RGBA overlay for the rest."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.base = Image.new("RGB", (w, h), (0, 0, 0))
        self.ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self.bd = ImageDraw.Draw(self.base)
        self.d = ImageDraw.Draw(self.ov)

    def P(self, u, v):
        return (u * self.w, v * self.h)

    def ax(self, dx):
        """A length in normalised-y units, expressed in normalised-x units."""
        return dx * (self.h / self.w)

    def sky(self, top, bot, y0=0.0, y1=1.0):
        a, b = int(y0 * self.h), int(y1 * self.h)
        for y in range(a, b):
            t = (y - a) / max(1, (b - a - 1))
            self.bd.line([(0, y), (self.w, y)], fill=_c(lerp(top, bot, t)))

    def poly(self, pts, fill, a=255):
        self.d.polygon([self.P(*p) for p in pts], fill=tuple(fill) + (a,))

    def rect(self, x0, y0, x1, y1, fill, a=255):
        self.d.rectangle(
            [x0 * self.w, y0 * self.h, x1 * self.w, y1 * self.h],
            fill=tuple(fill) + (a,),
        )

    def ell(self, cx, cy, rx, ry, fill, a=255):
        self.d.ellipse(
            [(cx - rx) * self.w, (cy - ry) * self.h, (cx + rx) * self.w, (cy + ry) * self.h],
            fill=tuple(fill) + (a,),
        )

    def line(self, pts, fill, wpx=2, a=255):
        self.d.line([self.P(*p) for p in pts], fill=tuple(fill) + (a,),
                    width=max(1, int(wpx)), joint="curve")

    def arc(self, cx, cy, rx, ry, start, end, fill, wpx=2, a=255):
        self.d.arc([(cx - rx) * self.w, (cy - ry) * self.h,
                    (cx + rx) * self.w, (cy + ry) * self.h],
                   start, end, fill=tuple(fill) + (a,), width=max(1, int(wpx)))

    def glow(self, cx, cy, r, fill, a0, steps=6):
        for k in range(steps, 0, -1):
            f = k / steps
            self.ell(cx, cy, r * f, r * f * 0.9, fill, int(a0 * (1 - f) ** 1.3) + 4)

    def smoke(self, cx, cy, r, fill, a0, n=5, rise=0.9):
        for i in range(n):
            f = i / max(1, n - 1)
            self.ell(cx + (f - 0.5) * r * 0.7, cy - f * r * rise,
                     r * (0.42 + 0.6 * (1 - f * 0.45)),
                     r * (0.30 + 0.45 * (1 - f * 0.45)),
                     fill, int(a0 * (1 - f) ** 1.15) + 5)

    def ground(self, y, col, shadow=(0, 0, 0), sa=110, sh=0.035):
        self.rect(0, y, 1, 1, col)
        self.rect(0, y, 1, y + sh, shadow, sa)

    def finish(self, gamma=0.70):
        """Composite, then lift the whole scene with one tonal curve so every
        scene sits in the same mid-tone register on the page."""
        im = Image.alpha_composite(self.base.convert("RGBA"), self.ov).convert("RGB")
        lut = [min(255, int(round(255.0 * (i / 255.0) ** gamma))) for i in range(256)]
        return im.point(lut * 3)


def figure(c: Canvas, x, y, h, col, pose="stand", a=255, lit=None):
    """A person as a solid silhouette; (x, y) is between the feet, h the height."""
    k = c.h / c.w
    hip = (x, y - 0.42 * h)
    sh = (x, y - 0.80 * h)
    hd = (x, y - 0.91 * h)
    r = 0.075 * h
    lw = max(2, int(h * 0.115 * c.h))

    def X(dx):
        return x + dx * k

    if pose == "run":
        legs = [(hip, (X(-0.11 * h), y - 0.20 * h), (X(-0.23 * h), y - 0.01 * h)),
                (hip, (X(0.10 * h), y - 0.24 * h), (X(0.20 * h), y - 0.05 * h))]
        arms = [(sh, (X(-0.15 * h), y - 0.62 * h), (X(-0.21 * h), y - 0.50 * h)),
                (sh, (X(0.14 * h), y - 0.66 * h), (X(0.22 * h), y - 0.74 * h))]
    elif pose == "raise":
        legs = [(hip, (X(-0.06 * h), y - 0.20 * h), (X(-0.09 * h), y)),
                (hip, (X(0.06 * h), y - 0.20 * h), (X(0.10 * h), y))]
        arms = [(sh, (X(-0.13 * h), y - 0.95 * h), (X(-0.10 * h), y - 1.07 * h)),
                (sh, (X(0.13 * h), y - 0.95 * h), (X(0.16 * h), y - 1.07 * h))]
    elif pose == "point":
        legs = [(hip, (X(-0.06 * h), y - 0.20 * h), (X(-0.10 * h), y)),
                (hip, (X(0.06 * h), y - 0.20 * h), (X(0.09 * h), y))]
        arms = [(sh, (X(0.17 * h), y - 0.78 * h), (X(0.32 * h), y - 0.80 * h)),
                (sh, (X(-0.10 * h), y - 0.60 * h), (X(-0.13 * h), y - 0.46 * h))]
    elif pose == "kneel":
        legs = [(hip, (X(-0.10 * h), y - 0.14 * h), (X(-0.16 * h), y - 0.02 * h)),
                (hip, (X(0.02 * h), y - 0.10 * h), (X(0.14 * h), y - 0.02 * h))]
        arms = [(sh, (X(-0.12 * h), y - 0.58 * h), (X(-0.16 * h), y - 0.44 * h)),
                (sh, (X(0.12 * h), y - 0.58 * h), (X(0.16 * h), y - 0.44 * h))]
    else:
        legs = [(hip, (X(-0.05 * h), y - 0.20 * h), (X(-0.07 * h), y)),
                (hip, (X(0.05 * h), y - 0.20 * h), (X(0.08 * h), y))]
        arms = [(sh, (X(-0.11 * h), y - 0.60 * h), (X(-0.12 * h), y - 0.44 * h)),
                (sh, (X(0.11 * h), y - 0.60 * h), (X(0.13 * h), y - 0.44 * h))]

    for seg in legs:
        c.line(list(seg), col, lw, a)
    c.line([hip, sh], col, int(lw * 1.6), a)
    for seg in arms:
        c.line(list(seg), col, max(2, int(lw * 0.75)), a)
    c.ell(hd[0], hd[1], r * k, r, col, a)
    if lit is not None:
        c.ell(hd[0] + r * k * 0.30, hd[1] - r * 0.22, r * k * 0.42, r * 0.48, lit, 235)


def quadcopter(c: Canvas, x, y, s, col, a=255):
    k = c.h / c.w
    lw = max(1, int(s * 0.42 * c.h))
    c.line([(x - s * k, y - s), (x + s * k, y + s)], col, lw, a)
    c.line([(x - s * k, y + s), (x + s * k, y - s)], col, lw, a)
    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        c.ell(x + dx * s * k, y + dy * s, s * k * 0.62, s * 0.62, col, a)
    c.ell(x, y, s * k * 0.40, s * 0.40, col, a)


def jet(c: Canvas, x, y, s, col, a=255, flip=False):
    k = c.h / c.w
    sg = -1 if flip else 1
    c.poly([(x - sg * s * k, y), (x + sg * s * k, y - s * 0.42),
            (x + sg * s * 0.45 * k, y + s * 0.12), (x + sg * s * k, y + s * 0.42),
            (x - sg * s * k, y + s * 0.22)], col, a)


def windows(c: Canvas, x0, y0, x1, y1, cols, rows, col=(238, 194, 108), a=205, lit=0.55):
    for i in range(cols):
        for j in range(rows):
            if (i * 7 + j * 5) % 10 < lit * 10:
                wx = x0 + (x1 - x0) * (i + 0.25) / cols
                wy = y0 + (y1 - y0) * (j + 0.3) / rows
                c.rect(wx, wy, wx + (x1 - x0) / cols * 0.45, wy + (y1 - y0) / rows * 0.42, col, a)


def rubble(c: Canvas, x, y, w, n=7, col=(70, 62, 54)):
    for i in range(n):
        f = i / max(1, n - 1)
        rx = x + f * w
        s = 0.012 + (i % 3) * 0.006
        c.poly([(rx, y), (rx + s, y - s * 1.3), (rx + s * 1.9, y)], col)


# --------------------------------------------------------------------------
# the fourteen scenes: each shows the action of its story
# --------------------------------------------------------------------------


def sc_kunar(w, h):
    """A school wall with a blast hole punched through it, satchels and shoes on
    the ground, dust, and children running out of it."""
    c = Canvas(w, h)
    c.sky((52, 44, 50), (238, 198, 152))
    c.poly([(0, 0.58), (0.20, 0.53), (0.42, 0.59), (0.64, 0.52), (0.86, 0.58), (1, 0.54),
            (1, 1), (0, 1)], (86, 70, 58))
    c.poly([(0, 0.68), (0.26, 0.64), (0.50, 0.69), (0.76, 0.63), (1, 0.68), (1, 1), (0, 1)],
           (58, 46, 38))

    # the school: a dark wall, roof line, windows, and a hole you can see sky through
    c.poly([(0.34, 0.24), (1.0, 0.20), (1.0, 0.80), (0.34, 0.80)], (58, 48, 42))
    c.poly([(0.34, 0.24), (1.0, 0.20), (1.0, 0.245), (0.34, 0.285)], (32, 26, 22))
    for i in range(3):
        c.rect(0.40 + i * 0.16, 0.34, 0.48 + i * 0.16, 0.43, (24, 20, 18))
    # the hole: sky showing through a jagged break
    c.poly([(0.62, 0.40), (0.70, 0.36), (0.80, 0.42), (0.86, 0.55), (0.84, 0.72),
            (0.74, 0.78), (0.64, 0.68), (0.60, 0.52)], (250, 214, 168))
    c.poly([(0.64, 0.43), (0.70, 0.40), (0.78, 0.45), (0.82, 0.56), (0.79, 0.68),
            (0.72, 0.73), (0.66, 0.62)], (255, 236, 200))
    # broken rebar across the hole
    for i in range(3):
        c.line([(0.63 + i * 0.06, 0.40), (0.66 + i * 0.06, 0.50)], (44, 36, 30), 1)
    # rubble at the foot of the wall
    rubble(c, 0.58, 0.82, 0.34, 10, (40, 33, 28))
    # dust plume
    for px, py, pr, pa in ((0.76, 0.32, 0.11, 90), (0.82, 0.23, 0.13, 70),
                           (0.88, 0.15, 0.13, 50), (0.94, 0.08, 0.11, 30)):
        c.ell(px, py, pr, pr * 0.8, (246, 226, 196), pa)
    # satchels and shoes left behind
    for sx, sc in ((0.16, (150, 96, 62)), (0.24, (86, 108, 138)), (0.31, (188, 128, 66))):
        c.rect(sx, 0.855, sx + 0.055, 0.905, sc)
        c.line([(sx + 0.027, 0.855), (sx + 0.027, 0.822)], (26, 20, 16), 1)
    for sx in (0.09, 0.125, 0.38):
        c.ell(sx, 0.928, 0.022, 0.012, (18, 14, 12))
    # children running out of the dust
    figure(c, 0.08, 0.99, 0.40, (16, 13, 12), "run")
    figure(c, 0.19, 1.00, 0.34, (20, 16, 14), "run")
    figure(c, 0.28, 0.99, 0.29, (16, 13, 12), "run", lit=(226, 180, 140))
    return c.finish(0.82)


def sc_sagaing(w, h):
    """A wedding canopy brought down, bulbs still strung, chairs scattered, smoke,
    and the aircraft that did it overhead."""
    c = Canvas(w, h)
    c.sky((26, 18, 34), (188, 92, 62))
    c.poly([(0, 0.64), (0.20, 0.58), (0.44, 0.64), (0.70, 0.57), (1, 0.63), (1, 1), (0, 1)],
           (44, 32, 34))
    c.poly([(0, 0.72), (0.26, 0.68), (0.52, 0.73), (0.78, 0.67), (1, 0.72), (1, 1), (0, 1)],
           (28, 21, 23))
    c.ground(0.80, (22, 17, 18), (6, 5, 5), 150, 0.03)
    # the aircraft and its trail
    c.line([(0.02, 0.08), (0.30, 0.14)], (250, 226, 200), 2, 120)
    jet(c, 0.34, 0.15, 0.05, (12, 10, 12))
    # canopy: one pole still up, one snapped, the fabric collapsed between them
    c.line([(0.26, 0.80), (0.22, 0.26)], (248, 234, 210), 3)
    c.line([(0.78, 0.80), (0.86, 0.42)], (248, 234, 210), 3)
    c.poly([(0.22, 0.26), (0.40, 0.22), (0.56, 0.38), (0.68, 0.46), (0.86, 0.42),
            (0.82, 0.56), (0.62, 0.60), (0.40, 0.53), (0.24, 0.40)], (252, 240, 220))
    c.poly([(0.40, 0.22), (0.56, 0.38), (0.68, 0.46), (0.86, 0.42), (0.82, 0.56),
            (0.62, 0.60), (0.40, 0.53)], (206, 140, 112), 175)
    # torn strips hanging off the edge
    for i in range(5):
        c.poly([(0.38 + i * 0.055, 0.53), (0.40 + i * 0.055, 0.63), (0.43 + i * 0.055, 0.53)],
               (252, 240, 220), 200)
    # the bulb string, still lit, sagging across the wreck
    for i in range(8):
        bx = 0.24 + i * 0.078
        by = 0.44 + 0.06 * math.sin(i * 0.85)
        c.glow(bx, by, 0.045, (255, 208, 120), 80, 4)
        c.ell(bx, by, 0.009, 0.011, (255, 224, 150), 250)
    # scattered chairs
    for cx, cy, s, tilt in ((0.12, 0.90, 1.0, 0), (0.33, 0.94, 0.9, 1), (0.50, 0.88, 1.0, 0),
                            (0.63, 0.95, 0.8, 1), (0.90, 0.91, 0.9, 0)):
        c.rect(cx, cy, cx + 0.05 * s, cy + 0.013, (236, 220, 196))
        if tilt:
            c.line([(cx + 0.006, cy), (cx - 0.008, cy - 0.05)], (236, 220, 196), 2)
            c.line([(cx + 0.044, cy), (cx + 0.056, cy - 0.05)], (236, 220, 196), 2)
        else:
            c.rect(cx, cy - 0.044 * s, cx + 0.05 * s, cy - 0.033 * s, (236, 220, 196))
    # smoke off the wreck
    c.smoke(0.58, 0.52, 0.15, (60, 48, 48), 130, 5, 0.85)
    figure(c, 0.06, 0.98, 0.27, (12, 10, 11), "run")
    figure(c, 0.96, 0.97, 0.24, (12, 10, 11), "stand", lit=(240, 196, 156))
    return c.finish(0.80)


def sc_riyadh(w, h):
    """A missile trail over a lit skyline and the burst where it was intercepted."""
    c = Canvas(w, h)
    c.sky((10, 16, 40), (64, 74, 118))
    for sx, sy in ((0.08, 0.10), (0.26, 0.06), (0.48, 0.13), (0.66, 0.05), (0.84, 0.15),
                   (0.94, 0.08), (0.16, 0.22), (0.58, 0.24)):
        c.ell(sx, sy, 0.004, 0.006, (232, 238, 250), 170)
    # skyline: two receding tints, both near-black against the sky
    c.poly([(0, 0.50), (0.06, 0.50), (0.06, 0.42), (0.12, 0.42), (0.12, 0.48),
            (0.20, 0.48), (0.20, 0.38), (0.26, 0.38), (0.26, 0.48), (0.34, 0.48),
            (0.34, 0.44), (0.42, 0.44), (0.42, 0.50), (0.52, 0.50), (0.52, 0.36),
            (0.58, 0.36), (0.58, 0.48), (0.66, 0.48), (0.66, 0.42), (0.74, 0.42),
            (0.74, 0.50), (0.84, 0.50), (0.84, 0.38), (0.90, 0.38), (0.90, 0.50),
            (1.0, 0.50), (1.0, 1), (0, 1)], (26, 34, 58))
    c.poly([(0.0, 0.64), (0.10, 0.64), (0.10, 0.54), (0.18, 0.54), (0.18, 0.62),
            (0.30, 0.62), (0.30, 0.48), (0.36, 0.48), (0.36, 0.62), (0.48, 0.62),
            (0.48, 0.56), (0.60, 0.56), (0.60, 0.64), (0.72, 0.64), (0.72, 0.52),
            (0.80, 0.52), (0.80, 0.64), (0.92, 0.64), (0.92, 0.58), (1.0, 0.58),
            (1.0, 1), (0, 1)], (12, 15, 26))
    windows(c, 0.02, 0.54, 0.98, 0.63, 16, 2, (250, 206, 112), 235, 0.5)
    c.ground(0.84, (8, 10, 18), (0, 0, 0), 130, 0.03)
    # the trail, thick and bright, rising to the burst
    c.line([(0.97, 0.92), (0.72, 0.62), (0.54, 0.40)], (250, 240, 220), 3, 170)
    c.line([(0.97, 0.92), (0.84, 0.74)], (255, 250, 236), 4, 230)
    # the interception
    c.glow(0.46, 0.32, 0.22, (255, 216, 150), 165, 8)
    for ang in range(0, 360, 24):
        a = math.radians(ang)
        c.line([(0.46, 0.32), (0.46 + math.cos(a) * 0.13 * c.h / c.w, 0.32 + math.sin(a) * 0.13)],
               (255, 242, 200), 2, 245)
    c.ell(0.46, 0.32, 0.012, 0.018, (255, 254, 240))
    # radar arcs off a battery on the left
    for r in (0.09, 0.15, 0.21):
        c.arc(0.08, 0.92, r * c.h / c.w, r, 195, 345, (130, 226, 200), 1, 120)
    return c.finish(0.86)


def sc_moscow(w, h):
    """Rooftops, quadcopters, a searchlight cone, green ground."""
    c = Canvas(w, h)
    c.sky((10, 16, 32), (56, 74, 92))
    c.rect(0, 0.84, 1, 1, (26, 50, 34))
    c.rect(0, 0.84, 1, 0.875, (12, 26, 18))
    c.poly([(0.0, 0.62), (0.30, 0.62), (0.30, 0.84), (0.0, 0.84)], (18, 24, 32))
    c.poly([(0.34, 0.50), (0.62, 0.50), (0.62, 0.84), (0.34, 0.84)], (12, 17, 24))
    c.poly([(0.66, 0.66), (1.0, 0.66), (1.0, 0.84), (0.66, 0.84)], (22, 28, 36))
    # roof edges catching the searchlight
    c.line([(0.0, 0.62), (0.30, 0.62)], (150, 170, 186), 1)
    c.line([(0.34, 0.50), (0.62, 0.50)], (168, 186, 200), 1)
    c.line([(0.66, 0.66), (1.0, 0.66)], (140, 160, 178), 1)
    windows(c, 0.33, 0.55, 0.64, 0.82, 4, 4, (238, 192, 104), 200, 0.45)
    windows(c, 0.64, 0.70, 0.98, 0.82, 4, 2, (238, 192, 104), 190, 0.4)
    # antennas
    c.line([(0.40, 0.50), (0.40, 0.42)], (10, 14, 18), 1)
    c.line([(0.58, 0.50), (0.58, 0.44)], (10, 14, 18), 1)
    # searchlight cone
    c.poly([(0.06, 0.88), (0.38, 0.02), (0.60, 0.02), (0.26, 0.88)], (232, 244, 214), 62)
    c.poly([(0.09, 0.88), (0.41, 0.06), (0.55, 0.06), (0.23, 0.88)], (246, 252, 232), 46)
    c.poly([(0.12, 0.88), (0.44, 0.10), (0.50, 0.10), (0.20, 0.88)], (252, 255, 242), 34)
    c.ell(0.16, 0.88, 0.016, 0.011, (252, 254, 244), 235)
    # quadcopters
    quadcopter(c, 0.30, 0.26, 0.052, (6, 9, 12))
    quadcopter(c, 0.58, 0.17, 0.042, (6, 9, 12))
    quadcopter(c, 0.76, 0.33, 0.034, (6, 9, 12))
    for gx, gy in ((0.30, 0.26), (0.58, 0.17), (0.76, 0.33)):
        c.ell(gx, gy, 0.006, 0.009, (255, 110, 76), 240)
        c.glow(gx, gy, 0.030, (255, 120, 80), 45, 3)
    figure(c, 0.88, 0.95, 0.22, (6, 9, 12), "point")
    return c.finish()


def sc_taipei(w, h):
    """Taipei 101, a polling booth, a queue of voters, jets overhead."""
    c = Canvas(w, h)
    c.sky((44, 58, 88), (196, 138, 108))
    c.line([(0.02, 0.13), (0.20, 0.17)], (250, 250, 250), 2, 120)
    jet(c, 0.24, 0.18, 0.040, (26, 30, 40))
    jet(c, 0.40, 0.09, 0.030, (26, 30, 40))
    c.poly([(0, 0.62), (0.10, 0.62), (0.10, 0.56), (0.18, 0.56), (0.18, 0.62),
            (0.30, 0.62), (0.30, 0.58), (0.44, 0.58), (0.44, 0.62), (1, 0.62),
            (1, 1), (0, 1)], (52, 62, 78))
    windows(c, 0.02, 0.58, 0.98, 0.62, 14, 1, (240, 198, 120), 180, 0.5)
    # Taipei 101
    for i in range(8):
        y0 = 0.19 + i * 0.050
        wd = 0.070 - i * 0.0035
        c.poly([(0.66 - wd, y0), (0.66 + wd, y0), (0.66 + wd - 0.004, y0 + 0.044),
                (0.66 - wd + 0.004, y0 + 0.044)], (34, 44, 58))
        c.poly([(0.66 + wd - 0.014, y0), (0.66 + wd, y0), (0.66 + wd - 0.004, y0 + 0.044),
                (0.66 + wd - 0.018, y0 + 0.044)], (58, 72, 90))
    c.line([(0.66, 0.19), (0.66, 0.07)], (34, 44, 58), 2)
    c.rect(0.60, 0.62, 0.72, 0.80, (40, 50, 64))
    windows(c, 0.60, 0.64, 0.72, 0.78, 2, 3, (240, 198, 120), 190, 0.6)
    # polling booth
    c.rect(0.06, 0.58, 0.24, 0.80, (238, 232, 220))
    c.rect(0.06, 0.58, 0.24, 0.62, (188, 54, 52))
    c.rect(0.10, 0.66, 0.20, 0.68, (40, 42, 48))
    c.rect(0.12, 0.70, 0.18, 0.72, (40, 42, 48))
    # the queue
    figure(c, 0.30, 0.94, 0.31, (22, 26, 34), "stand")
    figure(c, 0.38, 0.95, 0.29, (28, 32, 40), "stand")
    figure(c, 0.46, 0.94, 0.30, (20, 24, 32), "stand", lit=(226, 190, 156))
    figure(c, 0.54, 0.95, 0.28, (26, 30, 38), "stand")
    c.ground(0.93, (44, 46, 52), (0, 0, 0), 120, 0.02)
    return c.finish()


def sc_itlos(w, h):
    """Court columns on the shore, the sea, an oil rig with a flare."""
    c = Canvas(w, h)
    c.sky((30, 44, 68), (150, 132, 118))
    c.rect(0, 0.64, 1, 1, (18, 44, 62))
    c.rect(0, 0.64, 1, 0.675, (34, 66, 86))
    for i in range(6):
        c.line([(0.02 + i * 0.17, 0.78 + (i % 3) * 0.06), (0.10 + i * 0.17, 0.78 + (i % 3) * 0.06)],
               (110, 156, 174), 1, 130)
    # court: steps, columns, pediment
    c.rect(0.02, 0.74, 0.52, 0.82, (196, 188, 172))
    for i in range(6):
        x = 0.05 + i * 0.075
        c.rect(x, 0.36, x + 0.030, 0.74, (214, 206, 190))
        c.rect(x + 0.030, 0.36, x + 0.038, 0.74, (150, 142, 128))
    c.poly([(0.02, 0.36), (0.27, 0.20), (0.52, 0.36)], (206, 198, 182))
    c.poly([(0.02, 0.36), (0.27, 0.20), (0.52, 0.36), (0.52, 0.39), (0.27, 0.23),
            (0.02, 0.39)], (146, 138, 124))
    c.rect(0.02, 0.32, 0.52, 0.36, (182, 174, 158))
    # oil rig out at sea
    c.rect(0.68, 0.50, 0.96, 0.58, (24, 30, 38))
    c.line([(0.72, 0.58), (0.72, 0.78)], (24, 30, 38), 2)
    c.line([(0.92, 0.58), (0.92, 0.78)], (24, 30, 38), 2)
    c.line([(0.72, 0.58), (0.92, 0.78)], (24, 30, 38), 1)
    c.line([(0.92, 0.58), (0.72, 0.78)], (24, 30, 38), 1)
    c.poly([(0.78, 0.50), (0.82, 0.26), (0.84, 0.26), (0.86, 0.50)], (24, 30, 38))
    c.line([(0.74, 0.38), (0.88, 0.38)], (24, 30, 38), 1)
    c.glow(0.83, 0.24, 0.05, (250, 160, 70), 110, 4)
    c.ell(0.83, 0.24, 0.006, 0.010, (255, 226, 160), 240)
    return c.finish()


def sc_jerusalem(w, h):
    """Knesset facade, two figures shaking hands, the flag."""
    c = Canvas(w, h)
    c.sky((26, 34, 58), (150, 118, 96))
    c.poly([(0, 0.66), (0.3, 0.62), (0.6, 0.66), (1, 0.62), (1, 1), (0, 1)], (46, 40, 34))
    c.rect(0.02, 0.36, 0.62, 0.72, (196, 188, 170))
    c.rect(0.02, 0.36, 0.62, 0.40, (140, 132, 118))
    for i in range(7):
        c.rect(0.05 + i * 0.08, 0.44, 0.09 + i * 0.08, 0.52, (30, 30, 34))
        c.rect(0.052 + i * 0.08, 0.442, 0.088 + i * 0.08, 0.462, (240, 200, 116), 210)
    c.rect(0.26, 0.56, 0.38, 0.72, (120, 112, 100))
    c.rect(0.02, 0.72, 0.62, 0.76, (168, 160, 146))
    # flag
    c.line([(0.86, 0.88), (0.86, 0.26)], (110, 110, 110), 2)
    c.rect(0.862, 0.26, 0.99, 0.36, (246, 246, 244))
    c.rect(0.862, 0.275, 0.99, 0.285, (28, 58, 148))
    c.rect(0.862, 0.335, 0.99, 0.345, (28, 58, 148))
    c.poly([(0.902, 0.295), (0.942, 0.325), (0.902, 0.325)], (28, 58, 148))
    c.poly([(0.942, 0.295), (0.902, 0.325), (0.942, 0.325)], (28, 58, 148))
    # two figures, hands meeting
    figure(c, 0.36, 0.94, 0.36, (18, 20, 26), "point")
    figure(c, 0.54, 0.94, 0.36, (26, 28, 34), "point", lit=(228, 194, 160))
    c.ell(0.45, 0.655, 0.011, 0.015, (228, 194, 160))
    c.ground(0.92, (36, 32, 28), (0, 0, 0), 120, 0.02)
    return c.finish()


def sc_madrid(w, h):
    """Ballot box, a queue, the Spanish flag colours."""
    c = Canvas(w, h)
    c.sky((40, 40, 52), (168, 128, 96))
    c.rect(0, 0.70, 1, 1, (38, 34, 32))
    c.rect(0, 0.70, 1, 0.73, (20, 18, 18))
    # flag banner
    c.line([(0.90, 0.88), (0.90, 0.14)], (100, 96, 90), 2)
    c.rect(0.60, 0.16, 0.90, 0.27, (188, 40, 40))
    c.rect(0.60, 0.27, 0.90, 0.35, (236, 190, 66))
    c.rect(0.60, 0.35, 0.90, 0.46, (188, 40, 40))
    # ballot box, lit from above
    c.glow(0.40, 0.62, 0.22, (250, 226, 170), 55, 5)
    c.rect(0.28, 0.56, 0.52, 0.86, (240, 236, 226))
    c.rect(0.28, 0.56, 0.52, 0.59, (40, 44, 54))
    c.rect(0.37, 0.552, 0.43, 0.582, (16, 18, 22))
    c.poly([(0.37, 0.552), (0.43, 0.552), (0.43, 0.40), (0.37, 0.40)], (252, 250, 244))
    c.line([(0.385, 0.43), (0.415, 0.43)], (110, 110, 110), 1)
    c.line([(0.385, 0.46), (0.415, 0.46)], (110, 110, 110), 1)
    c.line([(0.385, 0.49), (0.415, 0.49)], (110, 110, 110), 1)
    # queue
    figure(c, 0.08, 0.95, 0.32, (22, 22, 26), "stand")
    figure(c, 0.16, 0.96, 0.30, (30, 30, 34), "stand")
    figure(c, 0.24, 0.95, 0.31, (20, 20, 24), "stand", lit=(230, 194, 162))
    return c.finish()


def sc_kampala(w, h):
    """A clinic with lit windows, a nurse, a vial and a syringe."""
    c = Canvas(w, h)
    c.sky((34, 42, 46), (150, 120, 92))
    c.ground(0.74, (44, 38, 32), (0, 0, 0), 120, 0.03)
    c.rect(0.02, 0.32, 0.44, 0.76, (150, 144, 132))
    c.rect(0.02, 0.32, 0.44, 0.36, (96, 92, 84))
    c.rect(0.06, 0.42, 0.16, 0.52, (246, 206, 120), 225)
    c.rect(0.20, 0.42, 0.30, 0.52, (246, 206, 120), 225)
    c.rect(0.34, 0.42, 0.42, 0.52, (246, 206, 120), 225)
    c.rect(0.18, 0.30, 0.28, 0.34, (196, 44, 42))
    c.rect(0.215, 0.28, 0.245, 0.36, (196, 44, 42))
    c.rect(0.06, 0.58, 0.16, 0.76, (60, 62, 66))
    # nurse
    figure(c, 0.50, 0.95, 0.38, (236, 236, 232), "stand")
    c.ell(0.50, 0.60, 0.017, 0.023, (236, 236, 232))
    c.rect(0.487, 0.585, 0.513, 0.594, (52, 112, 164))
    # vial
    c.rect(0.62, 0.50, 0.72, 0.86, (222, 230, 234), 240)
    c.rect(0.62, 0.64, 0.72, 0.86, (70, 168, 158), 230)
    c.rect(0.635, 0.46, 0.705, 0.51, (150, 156, 162))
    c.rect(0.62, 0.50, 0.72, 0.53, (196, 206, 212))
    # syringe crossing it
    c.line([(0.76, 0.92), (0.94, 0.54)], (206, 212, 218), 4)
    c.line([(0.94, 0.54), (0.99, 0.42)], (170, 176, 182), 2)
    c.line([(0.76, 0.92), (0.72, 1.00)], (206, 212, 218), 3)
    c.rect(0.735, 0.88, 0.785, 0.945, (206, 212, 218))
    return c.finish()


def sc_pennsylvania(w, h):
    """Downed pole, dark houses, one lit window, rain."""
    c = Canvas(w, h)
    c.sky((14, 18, 28), (128, 142, 158))
    c.poly([(0, 0.70), (0.12, 0.62), (0.24, 0.70), (0.36, 0.64), (0.5, 0.70),
            (0.62, 0.63), (0.78, 0.70), (1, 0.66), (1, 1), (0, 1)], (22, 26, 34))
    c.poly([(0.06, 0.78), (0.06, 0.56), (0.18, 0.44), (0.30, 0.56), (0.30, 0.78)], (26, 29, 36))
    c.poly([(0.40, 0.78), (0.40, 0.58), (0.52, 0.46), (0.64, 0.58), (0.64, 0.78)], (20, 23, 30))
    c.poly([(0.70, 0.78), (0.70, 0.60), (0.82, 0.50), (0.94, 0.60), (0.94, 0.78)], (26, 29, 36))
    # roof edges catch the sky
    c.line([(0.06, 0.56), (0.18, 0.44), (0.30, 0.56)], (74, 86, 100), 1)
    c.line([(0.40, 0.58), (0.52, 0.46), (0.64, 0.58)], (74, 86, 100), 1)
    # the one lit window, with a lit sill
    c.rect(0.45, 0.62, 0.52, 0.69, (252, 208, 116))
    c.rect(0.45, 0.62, 0.52, 0.635, (255, 232, 170))
    c.glow(0.485, 0.655, 0.11, (250, 200, 110), 85, 6)
    c.rect(0.44, 0.69, 0.53, 0.705, (120, 96, 60))
    # a figure with a torch on the road
    figure(c, 0.74, 0.96, 0.26, (10, 12, 16), "stand")
    c.poly([(0.75, 0.80), (0.90, 0.72), (0.94, 0.86)], (250, 226, 160), 40)
    c.ground(0.78, (12, 14, 18), (0, 0, 0), 150, 0.03)
    # downed pole and sagging wires
    c.line([(0.20, 0.94), (0.64, 0.60)], (14, 14, 16), 3)
    c.line([(0.32, 0.85), (0.38, 0.72)], (14, 14, 16), 1)
    c.line([(0.64, 0.60), (0.88, 0.70), (1.0, 0.66)], (10, 10, 12), 1)
    c.line([(0.20, 0.94), (0.02, 0.80)], (10, 10, 12), 1)
    for i in range(30):
        rx = (i * 0.041) % 1.0
        ry = (i * 0.077) % 0.86
        c.line([(rx, ry), (rx - 0.010, ry + 0.052)], (176, 192, 208), 1, 68)
    return c.finish(0.62)


def sc_cuba(w, h):
    """A listing container ship, boxes in the water, a lifeboat with survivors."""
    c = Canvas(w, h)
    c.sky((44, 56, 78), (196, 168, 142))
    c.rect(0, 0.56, 1, 1, (16, 42, 58))
    c.rect(0, 0.56, 1, 0.60, (30, 62, 80))
    for i in range(6):
        c.line([(0.02 + i * 0.17, 0.72 + (i % 3) * 0.07), (0.10 + i * 0.17, 0.72 + (i % 3) * 0.07)],
               (110, 156, 172), 1, 120)
    # listing hull
    c.poly([(0.14, 0.50), (0.74, 0.42), (0.80, 0.66), (0.20, 0.76)], (128, 32, 30))
    c.poly([(0.14, 0.50), (0.74, 0.42), (0.75, 0.48), (0.16, 0.57)], (78, 18, 18))
    c.rect(0.60, 0.26, 0.72, 0.44, (216, 214, 206))
    c.rect(0.63, 0.18, 0.68, 0.26, (44, 48, 54))
    windows(c, 0.61, 0.30, 0.71, 0.42, 3, 2, (246, 206, 120), 210, 0.6)
    for i in range(4):
        c.rect(0.20 + i * 0.09, 0.40, 0.27 + i * 0.09, 0.47, (40, 92, 118))
    # containers in the water
    c.poly([(0.08, 0.80), (0.20, 0.78), (0.22, 0.87), (0.10, 0.89)], (188, 108, 44))
    c.poly([(0.28, 0.88), (0.40, 0.86), (0.41, 0.95), (0.29, 0.97)], (52, 116, 98))
    c.poly([(0.84, 0.74), (0.96, 0.72), (0.97, 0.81), (0.85, 0.83)], (150, 50, 46))
    # lifeboat with survivors
    c.poly([(0.44, 0.88), (0.66, 0.88), (0.62, 0.97), (0.48, 0.97)], (232, 190, 60))
    figure(c, 0.50, 0.88, 0.15, (14, 16, 20), "raise")
    figure(c, 0.58, 0.88, 0.14, (14, 16, 20), "raise", lit=(226, 188, 156))
    return c.finish()


def sc_peru(w, h):
    """Submerged houses, a water line on the walls, rain."""
    c = Canvas(w, h)
    c.sky((34, 38, 46), (128, 132, 136))
    c.poly([(0, 0.52), (0.3, 0.46), (0.62, 0.52), (1, 0.48), (1, 1), (0, 1)], (62, 62, 62))
    for hx, hy, hw, hh in ((0.02, 0.42, 0.20, 0.36), (0.28, 0.48, 0.22, 0.32),
                           (0.60, 0.40, 0.20, 0.38), (0.84, 0.48, 0.14, 0.30)):
        c.rect(hx, hy, hx + hw, hy + hh, (140, 134, 122))
        c.poly([(hx - 0.02, hy), (hx + hw / 2, hy - 0.08), (hx + hw + 0.02, hy)], (78, 58, 48))
        c.rect(hx + hw * 0.28, hy + hh * 0.32, hx + hw * 0.52, hy + hh * 0.60, (28, 30, 34))
    c.rect(0, 0.72, 1, 1, (44, 72, 84))
    c.rect(0, 0.72, 1, 0.755, (66, 96, 108))
    for i in range(7):
        c.line([(0.02 + i * 0.15, 0.80 + (i % 3) * 0.06), (0.10 + i * 0.15, 0.80 + (i % 3) * 0.06)],
               (140, 172, 182), 1, 130)
    c.line([(0.02, 0.72), (0.22, 0.72)], (24, 40, 46), 1, 220)
    c.line([(0.28, 0.72), (0.50, 0.72)], (24, 40, 46), 1, 220)
    figure(c, 0.68, 0.40, 0.22, (20, 20, 24), "raise", lit=(220, 188, 156))
    for i in range(26):
        rx = (i * 0.045) % 1.0
        ry = (i * 0.083) % 0.70
        c.line([(rx, ry), (rx - 0.012, ry + 0.055)], (196, 206, 212), 1, 55)
    return c.finish()


def sc_brussels(w, h):
    """A round table under one lamp, empty chairs, flags."""
    c = Canvas(w, h)
    c.sky((30, 34, 50), (72, 74, 88))
    c.rect(0, 0.60, 1, 1, (58, 56, 62))
    c.rect(0, 0.60, 1, 0.64, (32, 32, 38))
    for i, col in enumerate(((30, 58, 148), (188, 42, 40), (36, 104, 66))):
        x = 0.08 + i * 0.10
        c.line([(x, 0.62), (x, 0.20)], (96, 94, 90), 1)
        c.rect(x, 0.20, x + 0.068, 0.30, col)
    # lamp and its pool
    c.line([(0.56, 0.00), (0.56, 0.16)], (70, 70, 76), 1)
    c.poly([(0.50, 0.16), (0.62, 0.16), (0.59, 0.22), (0.53, 0.22)], (240, 226, 190))
    c.glow(0.56, 0.28, 0.42, (252, 230, 176), 150, 8)
    # round table
    c.ell(0.56, 0.68, 0.30 * c.h / c.w, 0.10, (232, 224, 206))
    c.ell(0.56, 0.685, 0.30 * c.h / c.w, 0.10, (196, 188, 170), 130)
    c.rect(0.53, 0.72, 0.59, 0.94, (150, 144, 130))
    # empty chairs all round
    for ang in (196, 224, 252, 288, 316, 344):
        a = math.radians(ang)
        cx = 0.56 + math.cos(a) * 0.34 * c.h / c.w
        cy = 0.70 + math.sin(a) * 0.135
        c.rect(cx - 0.018, cy - 0.012, cx + 0.018, cy + 0.014, (22, 20, 20))
        c.rect(cx - 0.018, cy - 0.055, cx + 0.018, cy - 0.030, (22, 20, 20))
    c.rect(0.86, 0.60, 0.92, 0.64, (22, 20, 20))
    c.rect(0.86, 0.50, 0.92, 0.54, (22, 20, 20))
    # papers left on the table
    c.rect(0.46, 0.655, 0.52, 0.672, (246, 244, 236))
    c.rect(0.60, 0.665, 0.65, 0.680, (246, 244, 236))
    return c.finish()


def sc_shanghai(w, h):
    """Station modules against the Earth's limb, with a crew handover at the hatch."""
    c = Canvas(w, h)
    c.sky((3, 5, 12), (9, 13, 24))
    for i in range(34):
        sx = (i * 0.137) % 1.0
        sy = (i * 0.091) % 0.72
        c.ell(sx, sy, 0.0028, 0.004, (226, 230, 240), 80 + (i % 3) * 45)
    c.ell(0.50, 1.66, 0.88, 0.88, (22, 52, 84))
    c.ell(0.50, 1.62, 0.84, 0.84, (34, 74, 108), 120)
    c.arc(0.50, 1.66, 0.88, 0.88, 202, 338, (110, 180, 214), 2, 210)
    c.arc(0.50, 1.66, 0.90, 0.90, 202, 338, (60, 130, 180), 3, 90)
    # station: three modules in a row, solar wings, a docked capsule
    c.rect(0.26, 0.40, 0.44, 0.50, (198, 200, 206))
    c.rect(0.44, 0.37, 0.60, 0.53, (216, 218, 224))
    c.rect(0.60, 0.41, 0.74, 0.49, (198, 200, 206))
    c.rect(0.26, 0.40, 0.44, 0.43, (156, 158, 164))
    c.rect(0.60, 0.41, 0.74, 0.44, (156, 158, 164))
    for i in range(3):
        c.rect(0.29 + i * 0.05, 0.445, 0.315 + i * 0.05, 0.475, (104, 108, 116))
    c.poly([(0.18, 0.35), (0.26, 0.35), (0.26, 0.55), (0.18, 0.55)], (30, 54, 100))
    c.poly([(0.74, 0.35), (0.82, 0.35), (0.82, 0.55), (0.74, 0.55)], (30, 54, 100))
    for i in range(3):
        c.line([(0.18, 0.39 + i * 0.05), (0.26, 0.39 + i * 0.05)], (84, 124, 184), 1)
        c.line([(0.74, 0.39 + i * 0.05), (0.82, 0.39 + i * 0.05)], (84, 124, 184), 1)
    c.line([(0.22, 0.45), (0.26, 0.45)], (140, 144, 152), 1)
    c.line([(0.74, 0.45), (0.78, 0.45)], (140, 144, 152), 1)
    # docked capsule at the left port
    c.poly([(0.10, 0.44), (0.18, 0.42), (0.18, 0.48), (0.10, 0.46)], (176, 178, 184))
    # the handover: two suited figures at the open hatch, one passing a bag
    c.rect(0.455, 0.44, 0.545, 0.52, (40, 44, 52))
    c.ell(0.50, 0.48, 0.010, 0.016, (250, 226, 150), 235)
    c.glow(0.50, 0.48, 0.05, (250, 220, 150), 90, 4)
    figure(c, 0.44, 0.545, 0.13, (238, 238, 234), "point")
    figure(c, 0.56, 0.545, 0.13, (238, 238, 234), "point")
    c.ell(0.44, 0.428, 0.011, 0.016, (250, 250, 246))
    c.ell(0.56, 0.428, 0.011, 0.016, (250, 250, 246))
    c.rect(0.488, 0.468, 0.512, 0.492, (196, 150, 70))
    return c.finish(0.62)


# --------------------------------------------------------------------------
# stories
# --------------------------------------------------------------------------

STORIES = [
    dict(n=1, status="CONFIRMED", topic="SECURITY", region="SOUTH ASIA",
         place="Kunar, Afghanistan", kick_s="AFGHANISTAN \u00b7 KUNAR",
         head="Ten pupils die at a Kunar school",
         stat="10 dead, 110 hurt",
         body="Blast beside the school; the Taliban blame a mining-explosives depot.",
         src="05:30 UTC", scene=sc_kunar),
    dict(n=2, status="REPORTED", topic="CONFLICT", region="SOUTHEAST ASIA",
         place="Sagaing, Myanmar", kick_s="MYANMAR \u00b7 SAGAING",
         head="Air strikes hit a wedding in Sagaing",
         stat="about 20 dead",
         body="A second strike hit a market in the same township.",
         src="07:10 UTC", scene=sc_sagaing),
    dict(n=3, status="CONFIRMED", topic="SECURITY", region="GULF",
         place="Riyadh, Saudi Arabia", kick_s="GULF \u00b7 RIYADH",
         head="Riyadh intercepts Houthi missiles",
         stat="5 operations claimed",
         body="The Houthis say they hit the airport and the Jazan refinery.",
         src="09:20 UTC", scene=sc_riyadh),
    dict(n=4, status="CONFIRMED", topic="CONFLICT", region="RUSSIA",
         place="Moscow", kick_s="RUSSIA \u00b7 MOSCOW",
         head="Russia reports 1,246 drones downed",
         stat="1,246 drones",
         body="Nine killed in Ukraine, seven of them in Nizhyn.",
         src="11:05 UTC", scene=sc_moscow),
    dict(n=5, status="OFFICIAL", topic="ELECTIONS", region="EAST ASIA",
         place="Taipei, Taiwan", kick_s="TAIWAN \u00b7 TAIPEI",
         head="Taipei: the DPP nearly doubles its seats",
         stat="DPP 10 seats",
         body="The KMT's Chiang holds Taipei as the local map shifts.",
         src="13:40 UTC", scene=sc_taipei),
    dict(n=6, status="OFFICIAL", topic="LAW", region="SOUTH AMERICA",
         place="ITLOS, Hamburg", kick_s="HAMBURG \u00b7 ITLOS",
         head="Tribunal rejects Argentina's Falklands bid",
         stat="18-3",
         body="The Hamburg tribunal ruled against the drilling plan.",
         src="14:15 UTC", scene=sc_itlos),
    dict(n=7, status="REPORTED", topic="POLITICS", region="LEVANT",
         place="Jerusalem", kick_s="ISRAEL \u00b7 JERUSALEM",
         head="Netanyahu offers Eisenkot the first turn",
         stat="6 Dec deadline",
         body="The rotation offer runs to a deadline of 6 December.",
         src="15:30 UTC", scene=sc_jerusalem),
    dict(n=8, status="CONFIRMED", topic="ELECTIONS", region="WESTERN EUROPE",
         place="Madrid, Spain", kick_s="SPAIN \u00b7 MADRID",
         head="Spain votes tomorrow; 38.7m eligible",
         stat="38.7m voters",
         body="The campaign closed ahead of Sunday's snap election.",
         src="17:00 UTC", scene=sc_madrid),
    dict(n=9, status="CONFIRMED", topic="HEALTH", region="AFRICA",
         place="Kampala, Uganda", kick_s="UGANDA \u00b7 KAMPALA",
         head="Africa's first mRNA Ebola trial begins",
         stat="first in Africa",
         body="The Bundibugyo strain, with Moderna, at a Kampala site.",
         src="10:25 UTC", scene=sc_kampala),
    dict(n=10, status="REPORTED", topic="CLIMATE", region="NORTH AMERICA",
         place="Pennsylvania, USA", kick_s="USA \u00b7 PENNSYLVANIA",
         head="400,000 still without power after the storm",
         stat="400,000 without power",
         body="A Thanksgiving storm left much of the state dark.",
         src="19:45 UTC", scene=sc_pennsylvania),
    dict(n=11, status="CONFIRMED", topic="TRADE", region="CARIBBEAN",
         place="Off Cuba", kick_s="CUBA \u00b7 CARIBBEAN",
         head="Container ship sinks with 208 boxes",
         stat="208 containers",
         body="One dead, three missing, thirteen rescued from the Halima.",
         src="20:10 UTC", scene=sc_cuba),
    dict(n=12, status="CONFIRMED", topic="CLIMATE", region="SOUTH AMERICA",
         place="Peru and Ecuador", kick_s="PERU \u00b7 ANDES",
         head="El Nino floods displace hundreds",
         stat="hundreds displaced",
         body="Rain linked to El Nino has flooded both countries.",
         src="21:30 UTC", scene=sc_peru),
    dict(n=13, status="OFFICIAL", topic="POLITICS", region="WESTERN EUROPE",
         place="Brussels", kick_s="EU \u00b7 BRUSSELS",
         head="EU leaders fail to agree a 2028-34 budget",
         stat="no deal",
         body="The Ukraine loan is left in limbo after the talks.",
         src="22:40 UTC", scene=sc_brussels),
    dict(n=14, status="CONFIRMED", topic="SPACE", region="EAST ASIA",
         place="Shanghai / Tiangong", kick_s="CHINA \u00b7 TIANGONG",
         head="Shenzhou crews hand over on the station",
         stat="6-month stay ends",
         body="The outgoing crew leaves after a six-month stay in orbit.",
         src="23:15 UTC", scene=sc_shanghai),
]

BRIEFS = [
    "Albanian protesters clash with police in Tirana",
    "Kuwait summons Iran's envoy over a deadly drone",
    "Iran's rial hits a record low near 3m to the dollar",
    "US disables a ship running its Iran blockade",
    "Houthi media: Saudi strike in Sanaa wounds 15",
    "14 migrants found dead off the Canary Islands",
    "Amazon workers strike in more than 20 countries",
    "Sudan's army retakes Maqanza in Blue Nile",
    "Son of the Hamas chief survives an Israeli strike",
    "UEFA probes violence at two Europa League ties",
    "Russia extends jet fuel export ban to March 2027",
    "New Zealand's final count leaves a hung parliament",
]

TICKS = [
    ("05:30", "Kunar school blast"),
    ("09:20", "Riyadh intercepts"),
    ("11:05", "Moscow drone tally"),
    ("17:00", "Madrid campaign closes"),
    ("21:30", "Peru flood toll"),
]

# --------------------------------------------------------------------------
# page
# --------------------------------------------------------------------------

LEAD_W, SIDE_W, GRID_W, GAP = 480, 238, 483, 10
LEAD_TOP, LEAD_H = 146, 148
GRID_TOP = 298
GRID_BOT = 930
WIDE_H = 96
BRIEF_RULE = 936
BRIEF_TOP = 942
FOOTER_Y = 998


def chip(d, x, y, label, bg, fg, hgt=14, pad=4, box=None):
    f = F(NARROW_B, 11)
    wd = f.getlength(label) + pad * 2
    d.rectangle([x, y, x + wd, y + hgt], fill=bg)
    T(d, (x + pad, y + hgt / 2), label, f, fg, 11, anchor="lm", box=box, tag="chip")
    return wd


def draw_card(img, d, x, y, w, h, st, kind):
    frac = {"side": 0.42, "wide": 0.60}.get(kind, 0.45)
    iw = int(round(w * frac))
    scene = st["scene"](iw, h - 2)
    img.paste(scene, (x + 1, y + 1))
    d.rectangle([x, y, x + w, y + h], outline=RULE, width=1)
    d.line([(x + iw, y + 1), (x + iw, y + h - 1)], fill=RULE)

    tx = x + iw + 8
    tw = x + w - 7 - tx
    box = (tx - 1, y + 1, x + w - 2, y + h - 1)
    CARDS.append((x, y, x + w, y + h))

    lead = kind == "lead"
    wide = kind == "wide"
    hsize = 26 if lead else (18 if wide else 16)
    hlead = 29 if lead else (19 if wide else 16)
    bsize = 12
    blead = 12

    # badge
    br = 9 if lead else 8
    by = y + (6 if lead else 3)
    d.ellipse([tx, by, tx + 2 * br, by + 2 * br], fill=NAVY)
    T(d, (tx + br, by + br), str(st["n"]), F(SANS_B, 12 if lead else 11), (255, 255, 255),
      12 if lead else 11, anchor="mm", box=box, tag="badge")

    # status chip, then the topic chip on the same row when it fits
    ch = 16 if lead else 14
    cx = tx + 2 * br + 6
    cy = by
    cx += chip(d, cx, cy, st["status"], STATUS_COL[st["status"]], (255, 255, 255), ch, 4, box) + 4
    tch = F(NARROW_B, 11).getlength(st["topic"]) + 8
    if cx + tch <= x + w - 8:
        chip(d, cx, cy, st["topic"], CHIP_BG, (56, 60, 68), ch, 4, box)
        cy += ch
    else:
        cy += ch + 2
        chip(d, tx, cy, st["topic"], CHIP_BG, (56, 60, 68), ch, 4, box)
        cy += ch

    # kicker
    kf = F(NARROW_B, 11)
    kick = (st["region"] + " \u00b7 " + st["place"]).upper()
    if kf.getlength(kick) > tw:
        kick = st["kick_s"]
    ky = cy + 4
    T(d, (tx, ky), kick, kf, GREY, 11, box=box, tag="kicker")

    # headline
    hf = F(SERIF_B, hsize)
    lines = wrap(st["head"], hf, tw)
    maxl = 3 if (lead or kind == "side") else 2
    lines = lines[:maxl]
    hy = ky + 13
    for ln in lines:
        T(d, (tx, hy), ln, hf, INK, hsize, box=box, tag="head")
        hy += hlead

    # stat, with the source line right-aligned on it
    sy = hy + (2 if lead else 1)
    ssz = 15 if lead else 13
    sf = F(SANS_B, ssz)
    while ssz > 11 and sf.getlength(st["stat"]) > tw:
        ssz -= 1
        sf = F(SANS_B, ssz)
    T(d, (tx, sy), st["stat"], sf, RED, ssz, box=box, tag="stat")
    T(d, (x + w - 7, sy + 2), st["src"], F(SANS_R, 11), LGREY, 11, anchor="ra", box=box, tag="src")

    # body, as many lines as the card has room for
    bf = F(SANS_R, bsize)
    bl = wrap(st["body"], bf, tw)
    byy = sy + ssz + 4
    room = (y + h - 3 - byy) // blead
    fit = max(0, min(2, int(room)))
    if len(bl) > fit:
        BODY_OVER.append((st["n"], len(bl), fit, bl))
    for ln in bl[:fit]:
        T(d, (tx, byy), ln, bf, GREY, bsize, box=box, tag="body")
        byy += blead

    return byy


def build():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # 1. masthead
    d.rectangle([0, 0, W, 24], fill=NAVY)
    T(d, (MARGIN, 12), "THE WORLD IN ONE DAY", F(SANS_B, 12), (255, 255, 255), 12,
      anchor="lm", tag="bar")
    T(d, (W - MARGIN, 12), "14 STORIES \u00b7 11 REGIONS \u00b7 9 FIELDS", F(SANS_B, 11),
      (190, 202, 220), 11, anchor="rm", tag="bar")

    # 2. the date
    T(d, (MARGIN, 22), "Saturday 28 November 2026", F(SERIF_B, 54), INK, 54, tag="date")

    # 2b. the day in numbers, filling the right of the date band
    cells = (("10", "DEAD IN KUNAR"), ("1,246", "DRONES DOWNED"), ("400,000", "STILL DARK"))
    fn, fl = F(SERIF_B, 22), F(NARROW_B, 11)
    widths = [max(fn.getlength(n), fl.getlength(l)) for n, l in cells]
    total = sum(widths) + 2 * 14
    x = W - MARGIN - total
    for (num, lab), wd in zip(cells, widths):
        T(d, (x, 30), num, fn, RED, 22, tag="numbers")
        T(d, (x, 56), lab, fl, GREY, 11, tag="numbers")
        x += wd
        if x < W - MARGIN - 4:
            d.line([(x + 6, 32), (x + 6, 66)], fill=RULE)
            x += 14

    # 3. standfirst
    T(d, (MARGIN, 88),
      "Ten pupils die in Kunar, missiles over Riyadh, 1,246 drones over Russia, Taipei votes.",
      F(SERIF_I, 20), RED, 20, tag="standfirst")

    # 4. UTC tick strip
    d.rectangle([0, 116, W, 140], fill=(236, 232, 221))
    d.line([(0, 116), (W, 116)], fill=RULE)
    d.line([(0, 140), (W, 140)], fill=RULE)
    T(d, (MARGIN, 128), "SATURDAY IN UTC", F(NARROW_B, 12), NAVY, 12, anchor="lm", tag="tick")
    x = MARGIN + F(NARROW_B, 12).getlength("SATURDAY IN UTC") + 14
    for i, (tm, ev) in enumerate(TICKS):
        if i:
            T(d, (x, 128), "\u00b7", F(SANS_B, 12), LGREY, 12, anchor="lm", tag="tick")
            x += 8
        bb = T(d, (x, 128), tm, F(SANS_B, 12), NAVY, 12, anchor="lm", tag="tick")
        x = bb[2] + 4
        bb = T(d, (x, 128), ev, F(SANS_R, 12), RED, 12, anchor="lm", tag="tick")
        x = bb[2] + 10
    T(d, (W - MARGIN, 128), "00:00-23:59 UTC \u00b7 14 events, 12 briefs", F(SANS_R, 11),
      LGREY, 11, anchor="rm", tag="tick")

    # 5. lead row
    draw_card(img, d, MARGIN, LEAD_TOP, LEAD_W, LEAD_H, STORIES[0], "lead")
    draw_card(img, d, MARGIN + LEAD_W + GAP, LEAD_TOP, SIDE_W, LEAD_H, STORIES[1], "side")
    draw_card(img, d, MARGIN + LEAD_W + GAP + SIDE_W + GAP, LEAD_TOP, SIDE_W, LEAD_H,
              STORIES[2], "side")

    # 6. two-column grid
    pair_h = (GRID_BOT - GRID_TOP - 5 * 6 - WIDE_H) // 5
    y = GRID_TOP
    for r in range(5):
        draw_card(img, d, MARGIN, y, GRID_W, pair_h, STORIES[3 + r * 2], "grid")
        draw_card(img, d, MARGIN + GRID_W + GAP, y, GRID_W, pair_h, STORIES[4 + r * 2], "grid")
        y += pair_h + 6
    draw_card(img, d, MARGIN, y, W - 2 * MARGIN, WIDE_H, STORIES[13], "wide")

    # 7. briefs
    rule_y = BRIEF_RULE
    d.line([(MARGIN, rule_y), (W - MARGIN, rule_y)], fill=NAVY, width=2)
    lab = "ALSO TODAY"
    lw = F(NARROW_B, 11).getlength(lab) + 12
    d.rectangle([MARGIN, rule_y - 7, MARGIN + lw, rule_y + 7], fill=PAPER)
    T(d, (MARGIN + 6, rule_y), lab, F(NARROW_B, 11), NAVY, 11, anchor="lm", tag="briefs")
    colw = (W - 2 * MARGIN) // 3
    for i, b in enumerate(BRIEFS):
        col, row = i // 4, i % 4
        bx = MARGIN + col * colw
        byy = BRIEF_TOP + row * 12
        d.rectangle([bx, byy + 3, bx + 3, byy + 6], fill=RED)
        T(d, (bx + 8, byy), b, F(SANS_R, 11), (48, 52, 60), 11,
          box=(bx, byy - 1, bx + colw - 6, byy + 12), tag="briefs")

    # 8. footer legend, flush to the bottom edge
    fy = FOOTER_Y
    d.rectangle([0, fy, W, H], fill=NAVY)
    x = MARGIN
    T(d, (x, fy + 14), "STATUS", F(NARROW_B, 11), (146, 158, 178), 11, anchor="lm", tag="footer")
    x += 46
    for k in ("CONFIRMED", "OFFICIAL", "REPORTED", "CLAIM", "LIVE"):
        d.rectangle([x, fy + 10, x + 7, fy + 17], fill=STATUS_COL[k])
        T(d, (x + 11, fy + 14), k, F(NARROW_B, 11), (230, 234, 240), 11, anchor="lm", tag="footer")
        x += 11 + F(NARROW_B, 11).getlength(k) + 13
    T(d, (W - MARGIN, fy + 14), "All times UTC \u00b7 compiled 28 Nov 2026",
      F(SANS_R, 11), (146, 158, 178), 11, anchor="rm", tag="footer")

    return img


# --------------------------------------------------------------------------
# hard checks
# --------------------------------------------------------------------------


def lum(p):
    return 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2]


def check(img, path):
    ok = True
    print("=" * 68)
    print("HARD CHECKS")
    print("=" * 68)

    def rep(name, passed, detail):
        nonlocal ok
        ok = ok and passed
        print(("[PASS] " if passed else "[FAIL] ") + name + ": " + detail)

    rep("canvas", img.size == (1024, 1024), "%dx%d px" % img.size)

    size = os.path.getsize(path)
    rep("file size", size <= 1048576, "%s bytes of 1,048,576" % format(size, ","))

    px = img.load()
    dead, run, worst, worst_at = [], 0, 0, 0
    for yy in range(H):
        blank = True
        for xx in range(0, W, 2):
            p = px[xx, yy]
            if abs(p[0] - PAPER[0]) > 8 or abs(p[1] - PAPER[1]) > 8 or abs(p[2] - PAPER[2]) > 8:
                blank = False
                break
        if blank:
            run += 1
            if run > worst:
                worst, worst_at = run, yy - run + 1
        else:
            if run > 16:
                dead.append((yy - run, run))
            run = 0
    if run > 16:
        dead.append((H - run, run))
    rep("dead bands", not dead, "longest blank row run %d px at y=%d, bands over 16 px: %d"
        % (worst, worst_at, len(dead)))

    clipped = []
    for r in RUNS:
        b = r["bbox"]
        if r["box"]:
            bx = r["box"]
            if b[0] < bx[0] - 0.5 or b[2] > bx[2] + 0.5 or b[1] < bx[1] - 0.5 or b[3] > bx[3] + 0.5:
                clipped.append(r)
        elif b[0] < MARGIN - 1 or b[2] > W - MARGIN + 1:
            clipped.append(r)
    ell = [r for r in RUNS if r["s"].rstrip().endswith(("\u2026", "..."))]
    rep("text runs", not clipped and not ell, "%d runs, %d clipped, %d ellipsised"
        % (len(RUNS), len(clipped), len(ell)))
    for r in clipped[:6]:
        print("    clipped: %-38r bbox=%s box=%s" % (r["s"][:36], r["bbox"], r["box"]))

    over = []
    for i in range(len(CARDS)):
        for j in range(i + 1, len(CARDS)):
            a, b = CARDS[i], CARDS[j]
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                over.append((i, j))
    rep("card boxes", not over, "%d cards, %d overlaps" % (len(CARDS), len(over)))

    small = img.resize((256, 256), Image.LANCZOS)
    sp = small.load()
    ink = sum(1 for yy in range(256) for xx in range(256) if lum(sp[xx, yy]) < 128) / 65536
    rep("ink coverage", 0.26 <= ink <= 0.36, "%.2f%% (target 26-36%%)" % (ink * 100))

    tiny = img.resize((128, 128), Image.LANCZOS)
    cols = len(set(tiny.getdata()))
    rep("colours @128px", cols > 5500, "%s distinct (target over 5,500)" % format(cols, ","))

    mn = min(r["size"] for r in RUNS)
    rep("smallest font", mn >= 11, "%d px" % mn)

    print("-" * 68)
    print("RESULT:", "ALL PASS" if ok else "FAILURES PRESENT")
    return ok


def main():
    img = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
    img.save(out, optimize=True)
    print("wrote", out)
    if "--debug" in sys.argv:
        check(img, out)


if __name__ == "__main__":
    main()

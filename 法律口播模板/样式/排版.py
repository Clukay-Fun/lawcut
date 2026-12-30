from functools import lru_cache
from math import pi
from pathlib import Path

import numpy as np
import 内容 as 文
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont
from 样式.时间轴 import CAPS

# Full-frame, 1080x1920. Render indexed graphic layers at twice their delivery size.
W, H = 1080, 1920
INK = "#12243A"
RED = "#A42A1D"
FLAME = "#B62616"
DULL = "#44484A"
GOLD = "#FFDA7F"
CREAM = "#FFFDF7"
GDIR = Path.home() / "Library/Fonts"
FONTS = {
    "h": GDIR / "SourceHanSansSC-Heavy.otf",
    "b": GDIR / "SourceHanSansSC-Bold.otf",
    "m": GDIR / "SourceHanSansSC-Medium.otf",
    "r": GDIR / "SourceHanSansSC-Regular.otf",
    "s": GDIR / "SourceHanSerifSC-Heavy.otf",
    "sb": GDIR / "SourceHanSerifSC-Bold.otf",
    "d": "/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf",
    "a": "/System/Library/Fonts/Avenir Next Condensed.ttc",
}


@lru_cache(maxsize=120)
def font(f, sz):
    return ImageFont.truetype(str(FONTS[f]), round(sz * 2))


def clamp(x):
    return max(0, min(1, x))


def pop(t):
    return 1 - (1 - clamp(t)) ** 3


def smooth(t):
    x = clamp(t)
    return x * x * (3 - 2 * x)


def c(col, alpha=1):
    return (*ImageColor.getrgb(col), round(clamp(alpha) * 255))


def p(x):
    return round(2 * x)


def xy(x, y):
    return (p(x), p(y))


def box(x, y, w, h):
    return (p(x), p(y), p(x + w), p(y + h))


def layer(w=1080, h=560):
    return Image.new("RGBA", xy(w, h))


def line(d, pts, col=INK, width=2, al=1):
    d.line([xy(*pt) for pt in pts], width=max(1, p(width)), fill=c(col, al), joint="curve")


def dot(d, x, y, r, col, al=1):
    if al > 0:
        d.ellipse(box(x - r, y - r, r * 2, r * 2), fill=c(col, al))


def width(s, k, sz, sp):
    ft = font(k, sz)
    return sum(ft.getlength(t) * 0.5 for t in s) + (len(s) - 1) * sp


def typography(d, x, y, runs, al=1, stroke=0, stroke_color=INK):
    if al <= 0:
        return 0
    # each item (text, font, point size, color, tracking [, optical offset y])
    # aligns the visual center of the glyphs
    items = []
    left = 0
    top = 999
    bottom = -999
    for r in runs:
        s, k, sz, col, sp = r[:5]
        offset = 0 if len(r) == 5 else r[5]
        f = font(k, sz)
        for ch in s:
            _, t, _, b = f.getbbox(ch, anchor="ls")
            items.append((left, offset, f, ch, col))
            top = min(top, t * 0.5 + offset)
            bottom = max(bottom, b * 0.5 + offset)
            left += f.getlength(ch) * 0.5 + sp
    left -= sp
    for a, off, f, ch, col in items:
        d.text(
            xy(x - left / 2 + a, y + off - (top + bottom) / 2),
            ch,
            font=f,
            anchor="ls",
            fill=c(col, al),
            stroke_width=p(stroke),
            stroke_fill=c(stroke_color, al),
        )
    return left


def typ(d, x, y, s, k, sz, col=INK, sp=0, al=1):
    return typography(d, x, y, [(s, k, sz, col, sp)], al)


def eyebrow(d, x, y, s, al=1, size=38, sp=4, ext=80):
    w = typ(d, x, y, s, "b", size, RED, sp, al)
    for m in (-1, 1):
        a = x + m * (w / 2 + 22)
        line(d, [(a, y), (a + ext * m, y)], RED, 2.1, 0.78 * al)


def swash(d, left, y, w, progress=1, col=FLAME, al=1):
    # A tapered, double-pass proofreader's underline.
    prog = clamp(progress)
    if prog < 0.01:
        return
    for k in range(2):
        x = left + k * w * 0.06
        n = max(0, round((prog * 1.12 - k * 0.17) * 120))
        if not n:
            continue
        ts = np.arange(min(n + 1, 121)) / 120
        u = x + ts * w * (1 - 0.085 * k)
        v = y + 9 * k - 10 * np.sin(ts * 2.24) + 3 * ts + 0.84 * np.sin(ts * 10 + k)
        r = np.maximum(0.24, (np.sin((ts**0.58) * np.pi) * 4.9 + 0.5) * (1 - 0.61 * k))
        pts = [xy(a, b) for a, b in zip(u, v + r)] + [xy(a, b) for a, b in zip(u[::-1], (v - r)[::-1])]
        d.polygon(pts, fill=c(col, al * (1 - 0.27 * k)))


def finish(im):
    return im.resize((im.width // 2, im.height // 2), Image.Resampling.LANCZOS)


@lru_cache(maxsize=36)
def subtitle(i):
    s = CAPS[i][2]
    text = s.replace("*", "")
    size = getattr(文, "字幕字号", {}).get(text, 67 if len(text) >= 10 else 69)
    track = 1
    runs = []
    for j, part in enumerate(s.split("*")):
        if not part:
            continue
        col = GOLD if j % 2 else CREAM
        if part.endswith("？"):
            if part[:-1]:
                runs.append((part[:-1], "h", size, col, track))
            runs.append(("?", "h", size * 1.04, col, 0))
        else:
            runs.append((part, "h", size, col, track))
    w = sum(width(*r[:3], r[4]) for r in runs)
    if w >= 930:
        scale = 915 / w
        runs = [(text, key, size * scale, col, track * scale) for text, key, size, col, track in runs]
    im = layer(1080, 200)
    d = ImageDraw.Draw(im)
    typography(d, 540, 98, runs, stroke=4.3, stroke_color="#10151F")
    shadow = layer(1080, 200)
    dark = Image.new("RGBA", shadow.size, "#0B101B")
    dark.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(12)).point(lambda a: a * 0.93))
    shadow.alpha_composite(dark, (0, 10))
    shadow.alpha_composite(im)
    return finish(shadow)


def headline(t):
    im = layer()
    d = ImageDraw.Draw(im)
    # question in two weights of type
    first = 1
    typ(d, 540, 190, 文.开场首行, "s", 87, INK, 3, first)
    k = pop((t - 0.075) / 0.32)
    typography(
        d,
        552,
        329 + 22 * (1 - k),
        [
            (文.开场次行[0], "s", 104, INK, 1),
            (文.开场次行[1], "s", 104, RED, 1),
            (文.开场次行[2], "s", 109, RED, 0),
        ],
        k,
    )
    swash(d, 598, 406, 282, pop((t - 0.38) / 0.36))
    return finish(im)


def case_title(t):
    im = layer()
    d = ImageDraw.Draw(im)
    a = pop(t / 0.25) * (1 - smooth((t - 3.96) / 0.26))
    eyebrow(d, 540, 201 + 13 * (1 - a), 文.案例来源, a, 37, 4, 86)
    q = pop((t - 0.055) / 0.3) * (1 - smooth((t - 4.0) / 0.22))
    typ(d, 540, 330 + 21 * (1 - q), 文.案名, "s", 84, INK, 2, q)
    return finish(im)


def origin(t):
    im = layer()
    d = ImageDraw.Draw(im)
    k = pop(t / 0.28) * (1 - smooth((t - 2.37) / 0.32))
    eyebrow(d, 540, 195 + 13 * (1 - k), 文.资金来源, k, 42, 6, 69)
    f = pop((t - 0.06) / 0.29) * (1 - smooth((t - 2.39) / 0.30))
    typography(
        d,
        540,
        334 + 17 * (1 - f),
        [
            (文.来源金额[0], "s", 79, INK, 1),
            (" " + 文.来源金额[1], "d", 151, RED, -1, 4),
            (" " + 文.来源金额[2], "s", 81, RED, 2),
        ],
        f,
    )
    return finish(im)


def person(d, x, y, s, col, al, tie=True):
    def path(p, w=6.5, color=col):
        line(d, [(x + a * s, y + b * s) for a, b in p], color, w * s, al)

    r = 35 * s
    d.ellipse(box(x - r, y - 69 * s, 2 * r, 2 * r), outline=c(col, al), width=p(7 * s))

    def curve(a, b, c0, d0):
        return [
            (
                a[0] * (1 - t) ** 3
                + 3 * b[0] * t * (1 - t) ** 2
                + 3 * c0[0] * t**2 * (1 - t)
                + d0[0] * t**3,
                a[1] * (1 - t) ** 3
                + 3 * b[1] * t * (1 - t) ** 2
                + 3 * c0[1] * t**2 * (1 - t)
                + d0[1] * t**3,
            )
            for t in np.linspace(0, 1, 32)
        ]

    path(
        curve((-67, 59), (-66, 21), (-52, 25), (-22, 10))
        + [(0, 36), (22, 10)]
        + curve((22, 10), (52, 25), (66, 21), (67, 59))
    )
    if tie:
        path([(0, 37), (0, 65)], 8, RED)
    path([(-68, 60), (-40, 60)], 6)
    path([(40, 60), (68, 60)], 6)


def live(d, x, y, s, al):
    # Broadcast microphone
    def P(z):
        return [(x + u * s, y + v * s) for u, v in z]

    d.rounded_rectangle(
        box(x - 28 * s, y - 69 * s, 56 * s, 91 * s), p(28 * s), outline=c(INK, al), width=p(7 * s)
    )
    for m in [-1, 1]:
        for j in range(3):
            line(d, P([(m * 25, -38 + j * 15), (m * 13, -38 + j * 15)]), INK, 5 * s, al)
        for j in range(2):
            r = 50 + 18 * j
            line(
                d,
                P([(m * r * np.cos(th), -26 + r * np.sin(th)) for th in np.linspace(-0.43, 0.23, 30)]),
                RED,
                6 * s,
                al,
            )
    line(
        d,
        P(
            [(-47, -3)]
            + [(47 * np.cos(th), -3 + 47 * np.sin(th)) for th in np.linspace(pi, 0, 64)]
            + [(47, -3)]
        ),
        INK,
        7 * s,
        al,
    )
    line(d, P([(0, 44), (0, 64)]), INK, 7 * s, al)
    line(d, P([(-26, 64), (26, 64)]), INK, 7 * s, al)


def arrow(d, y, direction, col, progress, al):
    if progress <= 0:
        return
    x = 540 - 211 * direction
    x2 = x + direction * 422 * progress
    line(d, [(x, y), (x2, y)], col, 5, al)
    dot(d, x, y, 5.6, col, al)
    head = clamp(progress * 4)
    line(
        d,
        [
            (x2 - direction * 22 * head, y - 15 * head),
            (x2, y),
            (x2 - direction * 22 * head, y + 15 * head),
        ],
        col,
        5.3,
        al,
    )


def flow(t):
    im = layer()
    d = ImageDraw.Draw(im)
    a = pop(t / 0.27)
    b = pop((t - 0.075) / 0.28)
    person(d, 193, 242 + 19 * (1 - a), 1.03, INK, a)
    live(d, 887, 242 + 19 * (1 - b), 1.03, b)
    typ(d, 193, 372 + 10 * (1 - a), 文.双方[0], "b", 49, INK, 1, a)
    typ(d, 887, 372 + 10 * (1 - b), 文.双方[1], "b", 47, INK, 0, b)
    q = pop((t - 0.52) / 0.35)
    arrow(d, 258, 1, INK, smooth((t - 0.57) / 0.57), q)
    typography(
        d,
        540,
        192 + (1 - q) * 16,
        [
            (文.转出[0] + " ", "b", 44, INK, 0),
            (文.转出[1], "d", 71, INK, 1, 0),
            (" " + 文.转出[2], "b", 44, INK, 0),
        ],
        q,
    )
    v = pop((t - 8.48) / 0.33)
    arrow(d, 318, -1, FLAME, smooth((t - 5.65) / 0.86), pop((t - 5.65) / 0.34))
    bank = pop((t - 5.99) / 0.25)
    second = smooth((t - 6.96) / 0.29)
    out = 1 - smooth((t - 8.26) / 0.22)
    typ(d, 540 - 101 * second, 385 + (1 - bank) * 15, 文.转回方式[0], "b", 43, RED, 0, bank * out)
    show = pop((t - 7.17) / 0.21)
    typ(d, 641, 385 + (1 - show) * 15, 文.转回方式[1], "b", 43, RED, 0, show * out)
    dot(d, 540, 385, 4, RED, show * out)
    typography(
        d,
        540,
        388 - (1 - v) * 15,
        [
            (文.转回[0] + " ", "b", 44, RED, 0),
            (文.转回[1], "d", 71, RED, 1, 0),
            (" " + 文.转回[2], "b", 44, RED, 0),
        ],
        v,
    )
    return finish(im)


def terms(t):
    im = layer()
    d = ImageDraw.Draw(im)
    a = pop(t / 0.26)
    eyebrow(d, 540, 155, 文.刑罚, a, 38, 5, 65)
    if len(文.刑期) > 1:
        line(d, [(540, 230), (540, 230 + 167 * a)], INK, 1.8, a * 0.53)
    for i, (who, y, mo) in enumerate(文.刑期):
        x = 540 if len(文.刑期) == 1 else (322, 758)[i]
        k = pop((t - 0.14 - i * 0.1) / 0.26)
        typ(d, x, 253 + 12 * (1 - k), who, "sb", 52, INK, 3, k)
        v = pop((t - 0.88 - 1.53 * i) / 0.33)
        typography(
            d,
            x,
            355 + 22 * (1 - v),
            [
                (y, "d", 108, RED, 0),
                (文.刑期单位[0], "b", 52, INK, 1),
                (mo, "d", 108, RED, 0),
                (文.刑期单位[1], "b", 52, INK, 1),
            ],
            v,
        )
    return finish(im)


@lru_cache(maxsize=14)
def graphic(name, fr):
    if name == "开场":
        return headline(fr / 30)
    if name == "案情":
        return case_title(fr / 30)
    if name == "来源":
        return origin(fr / 30)
    if name == "资金":
        return flow(fr / 30)
    if name == "判决":
        return terms(fr / 30)


def top(name, fr):
    if name == "开场":
        return graphic(name, min(fr, 24))
    if name == "案情":
        if fr < 127:
            return graphic(name, 12 if 12 <= fr <= 118 else fr)
        return graphic("来源", 13 if 140 <= fr <= 198 else fr - 127)
    if name == "资金":
        return graphic(name, 35 if 35 <= fr <= 169 else min(fr, 266))
    if name == "判决":
        return graphic(name, 38 if 38 <= fr <= 72 else min(fr, 84))

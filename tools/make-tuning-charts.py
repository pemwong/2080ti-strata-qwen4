# -*- coding: utf-8 -*-
"""Tuning-pass charts for 2080ti-strata-qwen4 (2026-12-07 data).
Run with a Python that has Pillow:  python tools/make-tuning-charts.py
Outputs assets/tuning-2026-12-07-tiers.webp and assets/tuning-2026-12-07-mtp.webp
"""
import os
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "assets"))
os.makedirs(OUT, exist_ok=True)

W, H = 880, 460
BG = (24, 26, 32)
FG = (230, 232, 238)
GRID = (58, 62, 74)
C1 = (88, 166, 255)   # 256K
C2 = (255, 166, 88)   # 512K
C3 = (196, 120, 230)  # 1M
GOOD = (86, 196, 126)
BAD = (230, 100, 100)


def font(sz, bold=False):
    for name in (["arialbd.ttf", "arial.ttf"] if bold else ["arial.ttf"]):
        p = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, sz)
            except Exception:
                pass
    return ImageFont.load_default()


F_T = font(21, True)
F_L = font(15)
F_S = font(13)
F_XS = font(12)


def canvas(title, sub=""):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((W // 2, 16), title, font=F_T, fill=FG, anchor="ma")
    if sub:
        d.text((W // 2, 44), sub, font=F_S, fill=(150, 154, 166), anchor="ma")
    return img, d


def yaxis(d, x0, y0, x1, y1, ymax, step):
    v = 0
    while v <= ymax + 1e-9:
        y = y1 - (y1 - y0) * v / ymax
        d.line([(x0, y), (x1, y)], fill=GRID, width=1)
        d.text((x0 - 8, y), f"{v:g}", font=F_XS, fill=(160, 164, 176), anchor="rm")
        v += step
    d.line([(x0, y0), (x0, y1)], fill=FG, width=2)


def legend(d, items, y):
    x = 120
    for label, col in items:
        d.rectangle([x, y - 7, x + 16, y + 7], fill=col)
        d.text((x + 22, y), label, font=F_S, fill=FG, anchor="lm")
        x += 26 + d.textlength(label, font=F_S) + 40


# ---- chart 1: decode by tier and scenario --------------------------------
cats = ["Short Q&A", "Repeat", "236K ctx", "420K ctx", "944K ctx"]
series = [
    ("256K", C1, [118.1, 149.5, 94.1, None, None]),
    ("512K", C2, [111.6, 145.9, 93.7, 85.0, None]),
    ("1M", C3, [84.5, 85.5, None, None, 68.6]),
]
img, d = canvas("Qwen4-35B-A3B on RTX 2080 Ti: decode by context tier",
                "engine 0.1.75.1 · UD-IQ4_XS · int8 KV · MTP on · 2026-12-07")
x0, y0, x1, y1 = 78, 96, W - 36, H - 96
ymax, step = 160, 40
yaxis(d, x0, y0, x1, y1, ymax, step)
group = (x1 - x0) / len(cats)
barw = group * 0.72 / len(series)
for i, cat in enumerate(cats):
    cx = x0 + group * (i + 0.5)
    d.text((cx, y1 + 10), cat, font=F_S, fill=FG, anchor="ma")
    for j, (name, col, vals) in enumerate(series):
        v = vals[i]
        bx = cx - (len(series) * barw) / 2 + j * barw
        if v is None:
            d.text((bx + barw / 2, y1 - 10), "n/a", font=F_XS, fill=(110, 114, 126), anchor="mb")
            continue
        bh = (y1 - y0) * v / ymax
        d.rectangle([bx + 2, y1 - bh, bx + barw - 2, y1], fill=col)
        d.text((bx + barw / 2, y1 - bh - 4), f"{v:g}", font=F_XS, fill=FG, anchor="mb")
legend(d, [(n, c) for n, c, _ in series], H - 52)
d.text((W // 2, H - 22), "tok/s, one cold process per config, engine timings",
       font=F_XS, fill=(130, 134, 146), anchor="ma")
img.save(os.path.join(OUT, "tuning-2026-12-07-tiers.webp"), "WEBP", quality=92)

# ---- chart 2: MTP A/B -----------------------------------------------------
img, d = canvas("MTP on vs off (same 256K config, only --mtp removed)",
                "RTX 2080 Ti · engine 0.1.75.1 · 2026-12-07")
cats2 = ["Short Q&A", "Repeat 1-300", "236K ctx"]
on = [118.1, 149.5, 94.1]
off = [98.4, 99.2, 87.1]
x0, y0, x1, y1 = 78, 110, W - 36, H - 104
yaxis(d, x0, y0, x1, y1, 160, 40)
group = (x1 - x0) / len(cats2)
barw = group * 0.62 / 2
for i, cat in enumerate(cats2):
    cx = x0 + group * (i + 0.5)
    d.text((cx, y1 + 10), cat, font=F_S, fill=FG, anchor="ma")
    for j, (v, col) in enumerate([(on[i], C1), (off[i], BAD)]):
        bx = cx - barw + j * barw
        bh = (y1 - y0) * v / 160
        d.rectangle([bx + 3, y1 - bh, bx + barw - 3, y1], fill=col)
        d.text((bx + barw / 2, y1 - bh - 4), f"{v:g}", font=F_XS, fill=FG, anchor="mb")
    gain = (on[i] / off[i] - 1) * 100
    d.text((cx, y1 + 30), f"+{gain:.0f}%", font=F_S, fill=GOOD, anchor="ma")
legend(d, [("MTP on", C1), ("MTP off", BAD)], H - 46)
d.text((W // 2, H - 18),
       "expert slots: 9,668 (MTP on) vs 10,240 (MTP off, full) — the 928 MiB draft layer is worth it",
       font=F_XS, fill=(130, 134, 146), anchor="ma")
img.save(os.path.join(OUT, "tuning-2026-12-07-mtp.webp"), "WEBP", quality=92)

print("wrote", os.path.join(OUT, "tuning-2026-12-07-tiers.webp"))
print("wrote", os.path.join(OUT, "tuning-2026-12-07-mtp.webp"))

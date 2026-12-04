# -*- coding: utf-8 -*-
"""Generate benchmark charts (PNG) for 2080ti-strata-qwen4 repo. Data source:
F:/Strata/docs/bench-results/2026-12-05-community-... + memory baseline page."""
import os
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(__file__), "..", "assets")
OUT = os.path.abspath(OUT)
os.makedirs(OUT, exist_ok=True)

W, H = 880, 460
BG = (24, 26, 32)
FG = (230, 232, 238)
GRID = (58, 62, 74)
ACCENT = (88, 166, 255)
ACCENT2 = (255, 166, 88)
GOOD = (86, 196, 126)

def font(sz, bold=False):
    for name in (["arialbd.ttf", "arial.ttf"] if bold else ["arial.ttf"]):
        p = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
        if os.path.exists(p):
            try: return ImageFont.truetype(p, sz)
            except Exception: pass
    return ImageFont.load_default()

F_T = font(22, True); F_L = font(16); F_S = font(14)

def canvas(title):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((W//2, 18), title, font=F_T, fill=FG, anchor="ma")
    return img, d

def axes(d, x0, y0, x1, y1, ymax, ytick=5, ylabel=""):
    for i in range(ytick+1):
        y = y1 - (y1-y0)*i/ytick
        d.line([(x0, y), (x1, y)], fill=GRID, width=1)
        d.text((x0-8, y), f"{ymax*i/ytick:g}", font=F_S, fill=FG, anchor="rm")
    d.line([(x0, y0), (x0, y1)], fill=FG, width=2)
    d.line([(x0, y1), (x1, y1)], fill=FG, width=2)
    if ylabel:
        d.text((x0-46, (y0+y1)//2), ylabel, font=F_S, fill=FG, anchor="mm")

def bars(d, x0, y0, x1, y1, vals, labels, colors, ymax, vfmt="{:.0f}"):
    n = len(vals); bw = (x1-x0)/n*0.56
    for i, (v, lb, c) in enumerate(zip(vals, labels, colors)):
        cx = x0 + (x1-x0)*(i+0.5)/n
        h = (y1-y0)*v/ymax
        d.rectangle([cx-bw/2, y1-h, cx+bw/2, y1], fill=c)
        d.text((cx, y1-h-8), vfmt.format(v), font=F_S, fill=FG, anchor="ms")
        d.text((cx, y1+8), lb, font=F_S, fill=FG, anchor="ma")

# ---- 1. throughput: decode vs prefill ----
img, d = canvas("Qwen4-35B-A3B UD-IQ4_XS on RTX 2080 Ti — Throughput (median)")
# left panel: decode
x0, y0, x1, y1 = 90, 80, 400, 380
axes(d, x0, y0, x1, y1, 100, ylabel="tok/s")
bars(d, x0, y0, x1, y1, [77.2, 74.1], ["short chat", "agent session"], [ACCENT, GOOD], 100, "{:.1f}")
d.text(((x0+x1)//2, 55), "Decode", font=F_L, fill=FG, anchor="ma")
# right panel: prefill
x0, x1 = 520, 830
axes(d, x0, y0, x1, y1, 2000, ylabel="tok/s")
bars(d, x0, y0, x1, y1, [1733, 1774, 1755], ["4K", "16K", "32K"], [ACCENT2]*3, 2000)
d.text(((x0+x1)//2, 55), "Prefill (fresh prompts)", font=F_L, fill=FG, anchor="ma")
d.text((W//2, H-24), "Strata 0.2.26 / engine strata-q4-lite 0.1.74 / 256K ctx / thinking off / temp 0", font=F_S, fill=(150,155,165), anchor="ma")
img.save(os.path.join(OUT, "throughput-decode-prefill.webp"), "WEBP", quality=92, method=6)

# ---- 2. long context ----
img, d = canvas("Long context (256K window, effort off)")
prompts = [2980, 23680, 94690, 180580, 252340]
ttft = [1.81, 12.89, 43.32, 59.67, 55.8]
prefill = [1649, 1837, 1730, 1572, 1432]
x0, y0, x1, y1 = 90, 80, 790, 380
axes(d, x0, y0, x1, y1, 70, ytick=7, ylabel="TTFT (s)")
def px(i): return x0 + (x1-x0)*i/(len(prompts)-1)
def py(v, ymax): return y1 - (y1-y0)*v/ymax
# TTFT line (left axis)
pts = [(px(i), py(v, 70)) for i, v in enumerate(ttft)]
d.line(pts, fill=ACCENT2, width=3)
for (x, y), v in zip(pts, ttft):
    d.ellipse([x-4, y-4, x+4, y+4], fill=ACCENT2)
    d.text((x, y-12), f"{v:g}", font=F_S, fill=FG, anchor="ms")
# prefill line scaled to right axis (0-2000 mapped into plot)
pts2 = [(px(i), py(v/2000*70, 70)) for i, v in enumerate(prefill)]
d.line(pts2, fill=ACCENT, width=3)
for (x, y), v in zip(pts2, prefill):
    d.ellipse([x-4, y-4, x+4, y+4], fill=ACCENT)
# right axis labels
for i in range(8):
    y = y1 - (y1-y0)*i/7
    d.text((x1+8, y), f"{2000*i/7:.0f}", font=F_S, fill=ACCENT, anchor="lm")
d.text((x1+52, (y0+y1)//2), "prefill tok/s", font=F_S, fill=ACCENT, anchor="mm")
# x labels
for i, p in enumerate(prompts):
    d.text((px(i), y1+8), f"{p//1000}K", font=F_S, fill=FG, anchor="ma")
d.text(((x0+x1)//2, y1+34), "prompt tokens", font=F_S, fill=(150,155,165), anchor="ma")
# legend
d.rectangle([x0+10, y0+6, x0+26, y0+22], fill=ACCENT2); d.text((x0+32, y0+14), "TTFT", font=F_S, fill=FG, anchor="lm")
d.rectangle([x0+110, y0+6, x0+126, y0+22], fill=ACCENT); d.text((x0+132, y0+14), "prefill", font=F_S, fill=FG, anchor="lm")
d.text((W//2, H-24), "252,340-token prompt passed end-to-end — the 256K window is real, not just on paper", font=F_S, fill=(150,155,165), anchor="ma")
img.save(os.path.join(OUT, "long-context-ttft.webp"), "WEBP", quality=92, method=6)

# ---- 3. KV A/B ----
img, d = canvas("KV cache format A/B — int8 vs q4_0 (verdict: keep int8)")
y0, y1 = 80, 380
# left panel: prefill
x0, x1 = 90, 420
axes(d, x0, y0, x1, y1, 2000, ylabel="tok/s")
gw = (x1-x0)/2
for i, (lb, a, b) in enumerate((("17.4K", 1730, 1221), ("68.7K", 1783, 1299))):
    cx = x0 + gw*(i+0.5)
    for j, (v, c) in enumerate(((a, ACCENT), (b, ACCENT2))):
        bx = cx + (j-0.5)*gw*0.4
        h = (y1-y0)*v/2000
        d.rectangle([bx-gw*0.16, y1-h, bx+gw*0.16, y1], fill=c)
        d.text((bx, y1-h-8), f"{v}", font=F_S, fill=FG, anchor="ms")
    d.text((cx, y1+8), lb, font=F_S, fill=FG, anchor="ma")
d.text(((x0+x1)//2, 55), "Prefill", font=F_L, fill=FG, anchor="ma")
# right panel: decode
x0, x1 = 540, 830
axes(d, x0, y0, x1, y1, 100, ylabel="tok/s")
gw = (x1-x0)/2
for i, (lb, a, b) in enumerate((("17.4K", 80.6, 88.2), ("68.7K", 72.3, 80.0))):
    cx = x0 + gw*(i+0.5)
    for j, (v, c) in enumerate(((a, ACCENT), (b, ACCENT2))):
        bx = cx + (j-0.5)*gw*0.4
        h = (y1-y0)*v/100
        d.rectangle([bx-gw*0.16, y1-h, bx+gw*0.16, y1], fill=c)
        d.text((bx, y1-h-8), f"{v:g}", font=F_S, fill=FG, anchor="ms")
    d.text((cx, y1+8), lb, font=F_S, fill=FG, anchor="ma")
d.text(((x0+x1)//2, 55), "Decode", font=F_L, fill=FG, anchor="ma")
# legend
d.rectangle([390, 30, 406, 46], fill=ACCENT); d.text((412, 38), "int8", font=F_S, fill=FG, anchor="lm")
d.rectangle([470, 30, 486, 46], fill=ACCENT2); d.text((492, 38), "q4_0", font=F_S, fill=FG, anchor="lm")
d.text((W//2, H-44), "q4_0: decode +9% but prefill -29%, TTFT 68.7K: 38.6s → 53.0s (+14s) → not worth it", font=F_S, fill=(150,155,165), anchor="ma")
d.text((W//2, H-24), "same 9,795-expert cache baseline, unique prompts", font=F_S, fill=(150,155,165), anchor="ma")
img.save(os.path.join(OUT, "kv-int8-vs-q4_0.webp"), "WEBP", quality=92, method=6)

# ---- 4. agent session cache ----
img, d = canvas("Agent session — conversation cache reuse per turn (71.3% overall)")
turns = list(range(6))
prompt_tok = [546, 5718, 7251, 10537, 12659, 15630]
reused = [0, 589, 5781, 7306, 10591, 12704]
reuse_pct = [r/p*100 for r, p in zip(reused, prompt_tok)]
x0, y0, x1, y1 = 90, 80, 790, 380
axes(d, x0, y0, x1, y1, 100, ytick=5, ylabel="% reused")
bars(d, x0, y0, x1, y1, reuse_pct, [f"t{t}" for t in turns], [GOOD]*6, 100, "{:.0f}%")
d.text(((x0+x1)//2, y1+34), "turn (system+tools prompt grows ~1500 words/turn)", font=F_S, fill=(150,155,165), anchor="ma")
d.text((W//2, H-24), "decode stayed 70–76 tok/s across turns; first-turn TTFT 0.75 s", font=F_S, fill=(150,155,165), anchor="ma")
img.save(os.path.join(OUT, "agent-session-cache-hit.webp"), "WEBP", quality=92, method=6)

# ---- 5. expert cache variance ----
img, d = canvas("Expert cache varies with desktop load at launch (--expert-cache auto)")
x0, y0, x1, y1 = 90, 80, 790, 380
axes(d, x0, y0, x1, y1, 10000, ytick=5, ylabel="cached experts")
launches = [("launch A\n(busier desktop)", 6579, "10.44 GiB / decode 90.7"),
            ("launch B\n(quiet desktop)", 9795, "15.54 GiB / decode 92.8")]
gw = (x1-x0)/2
for i, (lb, v, note) in enumerate(launches):
    cx = x0 + gw*(i+0.5)
    bw = gw*0.4
    h = (y1-y0)*v/10000
    d.rectangle([cx-bw/2, y1-h, cx+bw/2, y1], fill=ACCENT if i == 0 else GOOD)
    d.text((cx, y1-h-10), f"{v} experts", font=F_S, fill=FG, anchor="ms")
    for k, line in enumerate(lb.split("\n")):
        d.text((cx, y1+10+k*18), line, font=F_S, fill=FG, anchor="ma")
    d.text((cx, y1+52), note, font=F_S, fill=(150,155,165), anchor="ma")
d.text((W//2, H-24), "same config, two launches → 49% more cached experts; record desktop load with every benchmark", font=F_S, fill=(150,155,165), anchor="ma")
img.save(os.path.join(OUT, "expert-cache-variance.webp"), "WEBP", quality=92, method=6)

print("done:", sorted(os.listdir(OUT)))


#!/usr/bin/env python3
"""The Short's picture layers (the mini's ffmpeg has no drawtext), 1080x1920:
   cards.py <build/short>  ->  cards/frame.png      title band + the gameplay window's border, on a dark blurred still
                               cards/cap_<seg>.png  each segment's caption (cut.txt), under the gameplay window
                               cards/end_<i>.png    the end card's text layers (edit.py lays them over a blurred take)
The still behind the frame (cards/still_frame.png) is pulled from a take by build.sh first.
All text stays above y=1650 and inside x 140..940 (YouTube's Shorts buttons sit at the bottom and on the right)."""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

B = sys.argv[1]; C = os.path.join(B, "cards"); os.makedirs(C, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__))
SUP = "/System/Library/Fonts/Supplemental/"
BLACK, MONO = SUP + "Arial Black.ttf", SUP + "Courier New Bold.ttf"
RED, LIGHT, GREY, HAZARD = (206, 32, 32), (226, 226, 222), (160, 160, 156), (240, 190, 40)
VW, VH = 1080, 1920
WIN_Y, WIN = 330, 1080                  # the gameplay window: 1080x1080 at y=330 (to 1410)
CAP_TOP, CAP_BOT = 1440, 1640           # the caption block
CX, MAXW = 540, 790                     # text centre and widest line (540 +- 395: clear of the right 140 px)

def font(path, pt): return ImageFont.truetype(path, pt)

def fit(text, path, pt, maxw=MAXW):
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    while pt > 10 and d.textbbox((0, 0), text, font=font(path, pt))[2] > maxw: pt -= 2
    return pt

def text_on(im, text, path, pt, col, y, glow=None, pill=None, outline=0):
    d = ImageDraw.Draw(im); f = font(path, pt)
    x0, y0, x1, y1 = d.textbbox((0, 0), text, font=f); w, h = x1 - x0, y1 - y0
    x = CX - w / 2 - x0
    if pill:
        d.rounded_rectangle((CX - w / 2 - 34, y - 20, CX + w / 2 + 34, y + h + 20), radius=12, fill=pill)
    if glow:
        g = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(g).text((x, y - y0), text, font=f, fill=glow)
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(16))); d = ImageDraw.Draw(im)
    if outline:
        for dx in range(-outline, outline + 1, 2):
            for dy in range(-outline, outline + 1, 2):
                d.text((x + dx, y - y0 + dy), text, font=f, fill=(0, 0, 0, 255))
    d.text((x, y - y0), text, font=f, fill=col + (255,))
    assert CX - w / 2 >= 140 - 1 and CX + w / 2 <= VW - 140 + 1 and y + h <= 1650, f"text out of the safe area: {text}"
    return y + h

def layer(): return Image.new("RGBA", (VW, VH), (0, 0, 0, 0))

def bg(still, dark):
    im = Image.open(os.path.join(C, still)).convert("RGB")
    s = max(VW / im.width, VH / im.height); im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1))
    l, t = (im.width - VW) // 2, (im.height - VH) // 2
    im = im.crop((l, t, l + VW, t + VH)).filter(ImageFilter.GaussianBlur(14))
    return Image.eval(im, lambda v: int(v * dark)).convert("RGBA")

# the frame: title band on top, a red rule round the gameplay window
fr = bg("still_frame.png", 0.16)
y = text_on(fr, "CHERNOBYL 2", BLACK, fit("CHERNOBYL 2", BLACK, 112), RED, 44, glow=(206, 32, 32, 140))
text_on(fr, "L I Q U I D A T O R", MONO, 46, LIGHT, y + 30)
text_on(fr, "HORROR FPS INSIDE THE PLANT", BLACK, fit("HORROR FPS INSIDE THE PLANT", BLACK, 38), HAZARD, 252)
d = ImageDraw.Draw(fr)
d.rectangle((0, WIN_Y - 4, VW, WIN_Y - 1), fill=RED + (255,)); d.rectangle((0, WIN_Y + WIN, VW, WIN_Y + WIN + 3), fill=RED + (255,))
fr.save(os.path.join(C, "frame.png"))

def caption(seg, text):
    """Largest Arial Black (64 pt down) that wraps to 3 lines or fewer inside the caption block."""
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    for pt in range(66, 40, -2):
        f = font(BLACK, pt); lines = [""]
        for w in text.split():
            t = (lines[-1] + " " + w).strip()
            if d.textbbox((0, 0), t, font=f)[2] > MAXW and lines[-1]: lines.append(w)
            else: lines[-1] = t
        step = int(pt * 1.22)
        if len(lines) <= 3 and len(lines) * step <= CAP_BOT - CAP_TOP: break
    im = layer(); y = CAP_TOP + (CAP_BOT - CAP_TOP - len(lines) * step) // 2
    for ln in lines:
        text_on(im, ln, BLACK, pt, (255, 244, 230), y, outline=4); y += step
    im.save(os.path.join(C, f"cap_{seg}.png"))

for line in open(os.path.join(HERE, "cut.txt")):
    if line.startswith("#") or not line.strip(): continue
    p = [x.strip() for x in line.split("|")]
    if len(p) > 7 and p[7]: caption(p[0], p[7])

# the end card: what is true today (App Store 1.0.3, free; free in the browser)
layers = [
    ("CHERNOBYL 2", BLACK, fit("CHERNOBYL 2", BLACK, 130), RED, 520, (206, 32, 32, 150), None),
    ("L I Q U I D A T O R", MONO, 50, LIGHT, 680, None, None),
    ("FREE ON THE APP STORE", BLACK, fit("FREE ON THE APP STORE", BLACK, 46, MAXW - 70), (255, 255, 255), 880, None, (190, 28, 24, 255)),
    ("iPhone & iPad", MONO, 46, LIGHT, 975, None, None),
    ("or play free in your browser", MONO, fit("or play free in your browser", MONO, 44), (190, 190, 186), 1160, None, None),
    ("chernobyl2.ximg.app", BLACK, fit("chernobyl2.ximg.app", BLACK, 60), LIGHT, 1230, None, None),
]
for i, (t, f, pt, col, y, glow, pill) in enumerate(layers):
    im = layer(); text_on(im, t, f, pt, col, y, glow=glow, pill=pill); im.save(os.path.join(C, f"end_{i}.png"))
print("cards ok")

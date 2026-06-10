#!/usr/bin/env python3
"""Generate docs/pipeline_diagram.png  – run once, commit the PNG."""
from PIL import Image, ImageDraw, ImageFont
import os, sys

# ── canvas ────────────────────────────────────────────────────────────────
W, H = 1800, 540

# ── palette ───────────────────────────────────────────────────────────────
BG          = (242, 245, 250)
IN_FILL     = (224, 237, 255)
IN_LINE     = ( 66, 133, 204)
STAGE_FILL  = ( 28,  96, 182)
STAGE_LINE  = ( 18,  60, 130)
OUT_FILL    = ( 22, 110,  55)
OUT_LINE    = ( 12,  70,  35)
ARROW       = ( 90, 110, 130)
WHITE       = (255, 255, 255)
DARK        = ( 28,  28,  35)
SUB         = (170, 195, 230)   # subtitle inside stage boxes
BADGE_TEXT  = ( 28,  96, 182)

img  = Image.new('RGB', (W, H), BG)
draw = ImageDraw.Draw(img)

# ── fonts ─────────────────────────────────────────────────────────────────
BASE = "C:/Windows/Fonts/"
def F(name, size):
    try:    return ImageFont.truetype(BASE + name, size)
    except: return ImageFont.load_default()

fTitle = F("arialbd.ttf", 22)
fBold  = F("arialbd.ttf", 18)
fBody  = F("arial.ttf",   15)
fSmall = F("arial.ttf",   13)

# ── drawing helpers ────────────────────────────────────────────────────────
R = 10

def rrect(x1, y1, x2, y2, fill, outline, lw=2):
    draw.rounded_rectangle([x1, y1, x2, y2], radius=R,
                            fill=fill, outline=outline, width=lw)

def ctext(cx, cy, text, font, color):
    bb = draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text((cx - tw // 2, cy - th // 2), text, font=font, fill=color)

def arrow_h(x1, y, x2, col=ARROW, lw=2):
    """Horizontal arrow left→right."""
    draw.line([(x1, y), (x2, y)], fill=col, width=lw)
    draw.polygon([(x2, y), (x2-11, y-5), (x2-11, y+5)], fill=col)

def arrow_v_down(x, y1, y2, col=ARROW, lw=2):
    draw.line([(x, y1), (x, y2)], fill=col, width=lw)
    draw.polygon([(x, y2), (x-5, y2-11), (x+5, y2-11)], fill=col)

def arrow_v_up(x, y1, y2, col=ARROW, lw=2):
    """y1 > y2 (going upward)."""
    draw.line([(x, y1), (x, y2)], fill=col, width=lw)
    draw.polygon([(x, y2), (x-5, y2+11), (x+5, y2+11)], fill=col)

def line(pts, col=ARROW, lw=2):
    draw.line(pts, fill=col, width=lw)

def dot(x, y, r=5, col=ARROW):
    draw.ellipse([x-r, y-r, x+r, y+r], fill=col)

def stage(cx, cy, num, label, subtitle, sw=140, sh=68):
    x1, y1, x2, y2 = cx-sw//2, cy-sh//2, cx+sw//2, cy+sh//2
    rrect(x1, y1, x2, y2, STAGE_FILL, STAGE_LINE, 2)
    # badge
    bx, by = x1+8, y1+8
    draw.ellipse([bx, by, bx+20, by+20], fill=WHITE)
    ctext(bx+10, by+10, str(num), fSmall, BADGE_TEXT)
    # label + subtitle
    ctext(cx+4, cy-8, label, fBold,  WHITE)
    ctext(cx+4, cy+13, subtitle, fSmall, SUB)

def inp(cx, cy, label, sw=138, sh=44):
    x1, y1, x2, y2 = cx-sw//2, cy-sh//2, cx+sw//2, cy+sh//2
    rrect(x1, y1, x2, y2, IN_FILL, IN_LINE, 2)
    # file icon  (tiny rectangle with folded corner)
    ix, iy = x1+10, cy-10
    draw.rectangle([ix, iy, ix+14, iy+20], fill=WHITE, outline=IN_LINE, width=1)
    draw.polygon([(ix+9, iy), (ix+14, iy+5), (ix+9, iy+5)], fill=IN_LINE)
    # label
    ctext(cx+9, cy, label, fBody, DARK)

def out_box(cx, cy):
    sw, sh = 110, 62
    x1, y1, x2, y2 = cx-sw//2, cy-sh//2, cx+sw//2, cy+sh//2
    rrect(x1, y1, x2, y2, OUT_FILL, OUT_LINE, 2)
    ctext(cx, cy-9, "MP4", fBold, WHITE)
    ctext(cx, cy+11, "output", fSmall, (160, 220, 160))

# ── layout constants ───────────────────────────────────────────────────────
Y_TOP =  158    # top row  (slide, audio, stages 1-2-3a)
Y_MID =  295    # mid row  (stages 4-5-6, output)
Y_BOT =  432    # bottom   (solution.json, stage 3b)

IX    =   88    # input column x
S1X   =  285    # [1] Transcribe
S2X   =  468    # [2] Align
S3AX  =  651    # [3] Timeline  (top)
S3BX  =  651    # [3] Layout    (bottom, same x)
MX    =  820    # merge junction x
S4X   =  960    # [4] Render
S5X   = 1145    # [5] Audio
S6X   = 1330    # [6] Mux
OX    = 1510    # MP4 output

SW = 140        # stage box half-width used for edge calculations
IW = 138        # input box width

# ── title ─────────────────────────────────────────────────────────────────
ctext(W//2, 34, "Explainer Video Generator – Pipeline", fTitle, DARK)

# ── input boxes ───────────────────────────────────────────────────────────
inp(IX, Y_TOP - 24, "slide.png")
inp(IX, Y_TOP + 24, "audio.mp3")
inp(IX, Y_BOT,      "solution.json", sw=148)

# ── stage boxes ───────────────────────────────────────────────────────────
stage(S1X,  Y_TOP, 1, "Transcribe",  "Whisper")
stage(S2X,  Y_TOP, 2, "Align",       "anchors→time")
stage(S3AX, Y_TOP, 3, "Timeline",    "timed events")
stage(S3BX, Y_BOT, 3, "Layout",      "OCR")
stage(S4X,  Y_MID, 4, "Render",      "frames")
stage(S5X,  Y_MID, 5, "Audio",       "dereverb")
stage(S6X,  Y_MID, 6, "Mux",         "ffmpeg")
out_box(OX, Y_MID)

# ── arrows ────────────────────────────────────────────────────────────────
AW = 2  # arrow line width
JX = IX + IW//2 + 5   # x of merge stub after inputs (≈ 162)

# slide.png & audio.mp3 → vertical brace → [1]
slide_ry = Y_TOP - 24   # right-side y of slide.png box
audio_ry = Y_TOP + 24
brace_x  = IX + IW//2 + 14  # right of input boxes + gap

line([(IX + IW//2, slide_ry), (brace_x, slide_ry)], ARROW, AW)
line([(IX + IW//2, audio_ry), (brace_x, audio_ry)], ARROW, AW)
line([(brace_x, slide_ry), (brace_x, audio_ry)], ARROW, AW)    # vertical bar
arrow_h(brace_x, Y_TOP, S1X - SW//2, ARROW, AW)                 # → [1]

# [1] → [2] → [3a]
arrow_h(S1X + SW//2, Y_TOP, S2X - SW//2, ARROW, AW)
arrow_h(S2X + SW//2, Y_TOP, S3AX - SW//2, ARROW, AW)

# [3a] → elbow → merge junction → [4]
elbow_x = S3AX + SW//2 + 10
line([(S3AX + SW//2, Y_TOP), (elbow_x, Y_TOP)], ARROW, AW)
line([(elbow_x, Y_TOP), (elbow_x, Y_MID - 4)], ARROW, AW)
line([(elbow_x, Y_MID), (MX, Y_MID)], ARROW, AW)
dot(MX, Y_MID, 5, ARROW)
arrow_h(MX, Y_MID, S4X - SW//2, ARROW, AW)

# solution.json → [3b]
arrow_h(IX + IW//2, Y_BOT, S3BX - SW//2, ARROW, AW)

# [3b] → elbow up → merge junction
elbow2_x = S3BX + SW//2 + 10   # same as elbow_x  → 731
line([(S3BX + SW//2, Y_BOT), (elbow2_x, Y_BOT)], ARROW, AW)
line([(elbow2_x, Y_BOT), (elbow2_x, Y_MID + 4)], ARROW, AW)

# [4] → [5] → [6] → MP4
arrow_h(S4X + SW//2, Y_MID, S5X - SW//2, ARROW, AW)
arrow_h(S5X + SW//2, Y_MID, S6X - SW//2, ARROW, AW)
arrow_h(S6X + SW//2, Y_MID, OX - 55,     ARROW, AW)

# ── save ──────────────────────────────────────────────────────────────────
os.makedirs("docs", exist_ok=True)
out = "docs/pipeline_diagram.png"
img.save(out, "PNG")
print(f"Saved  ->  {out}  ({W}x{H})")

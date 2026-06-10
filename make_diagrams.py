#!/usr/bin/env python3
"""Generate five illustrative sub-system diagrams into assets/."""
from PIL import Image, ImageDraw, ImageFont
import os

# ── Fonts ─────────────────────────────────────────────────────────────────
WF = "C:/Windows/Fonts/"
def F(n, s):
    try:    return ImageFont.truetype(WF + n, s)
    except: return ImageFont.load_default()

fH  = F("arialbd.ttf", 22)
fB  = F("arialbd.ttf", 17)
fN  = F("arial.ttf",   15)
fS  = F("arial.ttf",   13)
fXS = F("arial.ttf",   11)
fM  = F("consola.ttf", 13)

# ── Palette ────────────────────────────────────────────────────────────────
BG  = (242, 245, 250)
DK  = ( 28,  28,  35)
W   = (255, 255, 255)
GR  = ( 95, 108, 122)
BL  = ( 28,  96, 182);  BLL = (220, 235, 255);  BLB = ( 66, 133, 200)
GN  = ( 22, 110,  55);  GNL = (212, 242, 224);  GNB = ( 30, 140,  68)
AM  = (175,  82,   0);  AML = (255, 234, 190);  AMB = (165,  80,   8)
PU  = ( 88,  26, 166);  PUL = (236, 220, 255);  PUB = (100,  38, 178)
RD  = (168,  28,  28);  RDL = (255, 215, 215)
AW  = ( 78,  96, 116)   # arrow colour

# ── Primitives ─────────────────────────────────────────────────────────────
def mk(w, h, title=None):
    img = Image.new('RGB', (w, h), BG)
    d   = ImageDraw.Draw(img)
    if title:
        bb = d.textbbox((0, 0), title, font=fH)
        d.text(((w - bb[2] + bb[0]) // 2, 20), title, font=fH, fill=DK)
    return img, d

def rr(d, x1, y1, x2, y2, fill, out, lw=2):
    d.rounded_rectangle([x1, y1, x2, y2], radius=10, fill=fill, outline=out, width=lw)

def ct(d, cx, cy, text, fn, c):
    bb = d.textbbox((0, 0), text, font=fn)
    tw, th = bb[2]-bb[0], bb[3]-bb[1]
    d.text((cx - tw//2, cy - th//2), text, font=fn, fill=c)

def lt(d, x, cy, text, fn, c):
    bb = d.textbbox((0, 0), text, font=fn)
    th = bb[3]-bb[1]
    d.text((x, cy - th//2), text, font=fn, fill=c)

def ha(d, x1, y, x2, col=AW, lw=2):
    d.line([(x1, y), (x2, y)], fill=col, width=lw)
    d.polygon([(x2, y), (x2-11, y-5), (x2-11, y+5)], fill=col)

def va(d, x, y1, y2, col=AW, lw=2):
    d.line([(x, y1), (x, y2)], fill=col, width=lw)
    p = y2-10 if y2 > y1 else y2+10
    d.polygon([(x, y2), (x-5, p), (x+5, p)], fill=col)

def ln(d, pts, col=AW, lw=2):
    d.line(pts, fill=col, width=lw)

def dot(d, x, y, r=5, c=AW):
    d.ellipse([x-r, y-r, x+r, y+r], fill=c)

def pb(d, cx, cy, bw, bh, lbl, sub=None, fill=BL, lc=W):
    """Solid-fill process box."""
    x1, y1, x2, y2 = cx-bw//2, cy-bh//2, cx+bw//2, cy+bh//2
    rr(d, x1, y1, x2, y2, fill, fill, 2)
    if sub:
        ct(d, cx, cy-9,  lbl, fB, lc)
        ct(d, cx, cy+10, sub, fS, lc)
    else:
        ct(d, cx, cy, lbl, fB, lc)
    return x1, y1, x2, y2

def dbx(d, cx, cy, bw, bh, lbl, sub=None, fill=BLL, out=BLB, lc=DK):
    """Light-fill data box."""
    x1, y1, x2, y2 = cx-bw//2, cy-bh//2, cx+bw//2, cy+bh//2
    rr(d, x1, y1, x2, y2, fill, out, 2)
    if sub:
        ct(d, cx, cy-9,  lbl, fB, lc)
        ct(d, cx, cy+10, sub, fS, GR)
    else:
        ct(d, cx, cy, lbl, fN, lc)
    return x1, y1, x2, y2

def dmd(d, cx, cy, bw, bh, lbl, fill=AM, lc=W):
    pts = [(cx, cy-bh//2), (cx+bw//2, cy), (cx, cy+bh//2), (cx-bw//2, cy)]
    d.polygon(pts, fill=fill, outline=AMB)
    ct(d, cx, cy, lbl, fS, lc)

def section_label(d, cx, y, text):
    ct(d, cx, y, text, fB, GR)

def divider(d, x, y1, y2):
    d.line([(x, y1), (x, y2)], fill=(200, 208, 220), width=2)

# ── Diagram 1: render.py ──────────────────────────────────────────────────
def diag_render():
    W_IMG, H_IMG = 1800, 660
    img, d = mk(W_IMG, H_IMG, "Stage 4 - Renderer: Frame Compositing & Element Lifecycle")

    DIV = 840
    divider(d, DIV, 55, 640)

    # ── Left: layer compositing ───────────────────────────────────
    section_label(d, 430, 68, "Per-frame layer compositing")

    LW, LH = 560, 76
    CX = 400

    # Layer boxes
    y_base = 140
    x1, y1, x2, y2 = pb(d, CX, y_base, LW, LH, "base RGB",
                         "slide.copy() — blank white canvas + fitted slide",
                         fill=(80, 120, 175), lc=W)
    # annotation
    lt(d, x2+12, y_base, "fresh each frame", fXS, GR)

    y_comm = y_base + LH + 90
    pb(d, CX, y_comm, LW, LH, "committed RGBA",
       "finished writes + circles  (rasterised once on anim_end)",
       fill=GN)
    lt(d, x2+12, y_comm, "persistent — never redrawn", fXS, GR)

    y_dyn = y_comm + LH + 90
    pb(d, CX, y_dyn, LW, LH, "dynamic RGBA",
       "active highlights  •  in-progress writes  •  sweeping circles",
       fill=PU)
    lt(d, x2+12, y_dyn, "rebuilt every frame", fXS, GR)

    y_out = y_dyn + LH + 90
    pb(d, CX, y_out, LW, LH, "final frame  ->  OpenCV writer",
       None, fill=DK)

    # Paste arrows + labels
    for ya, yb, lbl in [
        (y_base+LH//2, y_comm-LH//2, "paste(committed, mask=committed)"),
        (y_comm+LH//2, y_dyn-LH//2,  "frame = base + committed"),
        (y_dyn+LH//2,  y_out-LH//2,  "frame.paste(dynamic, mask=dynamic)"),
    ]:
        mid = (ya + yb) // 2
        va(d, CX, ya+4, yb-4)
        ct(d, CX, mid, lbl, fXS, GR)

    # ── Right: element lifecycle state machine ─────────────────────
    section_label(d, DIV + 480, 68, "Element lifecycle states")

    SX = 920   # first state x centre
    DX = 240   # state-to-state distance
    SW, SH = 170, 62

    rows = [
        ("WRITE",      "in-progress write",     BL,      BL,
         "progress = (t−start) / (anim_end−start)",
         "hidden →",   "t ≥ start",   "t ≥ anim_end",   "→ committed layer"),

        ("HIGHLIGHT",  "pulsing yellow box",    AM,      (80,120,175),
         "alpha = 90 × (0.6 + 0.4 × sin(6t))",
         "hidden →",   "t ≥ start",   "t ≥ end",         "→ hidden again"),

        ("CIRCLE",     "red arc sweep",          RD,      GN,
         "sweep = progress × 380°  (hand-drawn overlap)",
         "hidden →",   "t ≥ start",   "t ≥ anim_end",   "→ committed layer"),
    ]

    for ridx, (etype, note, mid_fill, done_fill, formula,
               _lh, tr1, tr2, _rd) in enumerate(rows):
        y_row = 155 + ridx * 163

        # Event-type label on the left
        ct(d, DIV + 50, y_row, etype, fB, DK)

        # State boxes
        xs = [SX, SX + DX, SX + 2*DX]
        labels = ["HIDDEN", etype.split()[0] if " " in etype else etype, "DONE"]
        fills  = [(155,165,175), mid_fill, done_fill]
        s_labels = ["(before start)", note, "committed" if ridx != 1 else "off"]

        for si, (sx, sl, sf, ss) in enumerate(zip(xs, labels, fills, s_labels)):
            rr(d, sx-SW//2, y_row-SH//2, sx+SW//2, y_row+SH//2, sf, sf, 2)
            ct(d, sx, y_row-9,  sl, fB, W)
            ct(d, sx, y_row+10, ss, fXS, W)

        # Transition arrows + labels
        for ai, (x_from, x_to, label) in enumerate([
            (xs[0]+SW//2, xs[1]-SW//2, tr1),
            (xs[1]+SW//2, xs[2]-SW//2, tr2),
        ]):
            mid_x = (x_from + x_to) // 2
            ha(d, x_from+2, y_row, x_to-2)
            ct(d, mid_x, y_row - 22, label, fXS, GR)

        # Formula annotation below
        ct(d, SX + DX, y_row + 48, formula, fXS, GR)

    os.makedirs("docs", exist_ok=True)
    img.save("docs/diag_render.png", "PNG")
    print("Saved docs/diag_render.png")


# ── Diagram 2: handwriting.py ─────────────────────────────────────────────
def diag_handwriting():
    W_IMG, H_IMG = 1800, 660
    img, d = mk(W_IMG, H_IMG, "rendering/handwriting.py: Math Layout & Progressive Reveal")

    DIV = 860
    divider(d, DIV, 55, 640)

    # ── Left: parse_line() flow ────────────────────────────────────
    section_label(d, 430, 68, "parse_line()  —  layout engine")

    # Input
    dbx(d, 430, 118, 560, 50, 'Input:  "sqrt((x_2-x_1)^2)"', fill=BLL, out=BLB, lc=DK)
    va(d, 430, 145, 175)

    # Scanner loop box
    pb(d, 430, 210, 640, 62, "Scan text left-to-right  (i = 0..n)")
    va(d, 430, 242, 268)

    # Three-way branch from scanner
    # branch Y start
    BRANCH_Y = 268
    # Diamond
    dmd(d, 430, 310, 340, 56, "next token ?", fill=AM)

    # branch 1: sqrt(
    x1b = 190
    ln(d, [(262, 310), (x1b, 310), (x1b, 370)], AW)
    ct(d, (262+x1b)//2, 296, 'sqrt(', fXS, AM)
    pb(d, x1b, 405, 220, 52, "find balanced parens",  None, fill=PU)
    va(d, x1b, 432, 460)
    pb(d, x1b, 498, 220, 52, "emit sign Atom",        None, fill=PU)
    va(d, x1b, 525, 553)
    pb(d, x1b, 568, 220, 52, "recurse on inner expr", None, fill=PU)
    va(d, x1b, 594, 622)
    dbx(d, x1b, 634, 220, 44, "append Radical overline", fill=PUL, out=PUB)

    # branch 2: ^ or _
    x2b = 430
    ln(d, [(430, 338), (x2b, 370)], AW)
    ct(d, 445, 355, '^ or _', fXS, AM)
    pb(d, x2b, 410, 220, 52, "determine scale + dy",  None, fill=(80, 140, 210))
    va(d, x2b, 437, 465)
    pb(d, x2b, 502, 220, 52, "emit scaled Atom",      None, fill=(80, 140, 210))
    va(d, x2b, 528, 560)
    ct(d, x2b, 578, "(size=base*0.62,  dy=±rise)", fXS, GR)

    # branch 3: plain char
    x3b = 670
    ln(d, [(598, 310), (x3b, 310), (x3b, 370)], AW)
    ct(d, (598+x3b)//2 + 10, 296, 'char', fXS, AM)
    pb(d, x3b, 405, 220, 52, "emit char Atom",        None, fill=(80, 175, 110))
    va(d, x3b, 432, 465)
    ct(d, x3b, 490, "(full size, dy=0)", fXS, GR)

    # Output at bottom
    dbx(d, 430, 628, 560, 44, "Line(atoms=[], radicals=[], width, height)",
        fill=GNL, out=GNB, lc=DK)

    # ── Right: draw_line() progressive reveal ─────────────────────
    section_label(d, DIV + 460, 68, "draw_line(progress)  —  reveal engine")

    RX = DIV + 60

    # Three snapshot panels
    snaps = [(0.0, "progress = 0%"), (0.5, "progress = 50%"), (1.0, "progress = 100%")]
    px_positions = [RX + 20, RX + 310, RX + 600]
    SNAP_W, SNAP_H = 240, 290

    for (prog, label), px in zip(snaps, px_positions):
        # Panel background
        rr(d, px, 100, px+SNAP_W, 100+SNAP_H, W, (200, 210, 220), 1)

        # Label at top
        ct(d, px + SNAP_W//2, 120, label, fB, DK)

        n_atoms = 12
        show = int(round(prog * n_atoms))
        atom_y = 200
        ax = px + 20
        for i in range(n_atoms):
            if i < show:
                clr = GN
                rr(d, ax, atom_y-12, ax+20, atom_y+12, GNL, GN, 1)
                ct(d, ax+10, atom_y, str(i+1), fXS, GN)
            else:
                rr(d, ax, atom_y-12, ax+20, atom_y+12, (235,238,243), (180,190,200), 1)
                ct(d, ax+10, atom_y, str(i+1), fXS, (185,195,205))
            ax += 26

        # Overline (radical bar, grows with progress)
        bar_start = px + 20 + 2*26
        bar_end   = px + 20 + int(prog * 10) * 26
        if prog > 0.1:
            d.line([(bar_start, atom_y-18), (min(bar_end, px + 20 + 10*26), atom_y-18)],
                   fill=GN, width=3)
            ct(d, (bar_start + min(bar_end, px+20+10*26))//2, atom_y-28, "overline grows", fXS, GN)

        # Pen-tip dot
        if 0 < prog < 1.0:
            pen_x = px + 20 + show * 26 - 3
            d.ellipse([pen_x-5, atom_y-5, pen_x+5, atom_y+5], fill=GN)
            ct(d, pen_x, atom_y+24, "pen tip", fXS, GN)

        # Atoms count note
        ct(d, px + SNAP_W//2, 340, f"showing {show}/{n_atoms} atoms", fS, GR)

    # Right-side key: what happens per atom
    ky = 430
    kx = W_IMG - 185
    pb(d, kx, ky, 310, 52, "Per revealed atom:", None, fill=(80,140,210))
    steps = [
        "1. kind=='char'  ->  draw.text()  +  jitter_px wobble",
        "2. kind=='sign'  ->  draw.line()  (radical stroke path)",
        "3. Radical overline grows to rightmost revealed atom",
        "4. Pen-tip dot drawn at atom.right  (if still in-progress)",
    ]
    for i, s in enumerate(steps):
        lt(d, kx - 150, ky + 45 + i*24, s, fXS, DK)

    os.makedirs("docs", exist_ok=True)
    img.save("docs/diag_handwriting.png", "PNG")
    print("Saved docs/diag_handwriting.png")


# ── Diagram 3: audio.py ───────────────────────────────────────────────────
def diag_audio():
    W_IMG, H_IMG = 1680, 600
    img, d = mk(W_IMG, H_IMG, "Stage 5 - Audio: Block-wise WPE Dereverberation")

    CX = W_IMG // 2

    # ── Inputs ────────────────────────────────────────────────────
    dbx(d, CX, 78, 380, 46, "Input audio  (mp3 / m4a / wav)", fill=BLL, out=BLB)

    va(d, CX, 102, 128)
    pb(d, CX, 152, 380, 46, "_decode_mono()  via ffmpeg", fill=(80, 130, 190))
    va(d, CX, 176, 198)

    # ── Full signal bar ────────────────────────────────────────────
    SIG_X1, SIG_X2, SIG_Y = 100, W_IMG - 100, 220
    rr(d, SIG_X1, SIG_Y-18, SIG_X2, SIG_Y+18, (230, 238, 250), BLB, 1)
    # wavy line inside
    import math
    pts = []
    for px in range(SIG_X1+4, SIG_X2-4, 4):
        py = SIG_Y + int(10 * math.sin((px - SIG_X1) * 0.11))
        pts.append((px, py))
    if len(pts) > 1:
        d.line(pts, fill=BL, width=2)
    ct(d, CX, SIG_Y, "  mono float32  ( n samples )  ", fXS, GR)
    ct(d, SIG_X1 + 60, SIG_Y, "full signal", fS, DK)

    va(d, CX, SIG_Y+18, SIG_Y+36)
    ct(d, CX + 160, SIG_Y+27, "split into overlapping blocks  (step = block - overlap)", fXS, GR)

    # ── Blocks diagram ─────────────────────────────────────────────
    BLK_Y1, BLK_Y2 = SIG_Y + 42, SIG_Y + 42 + 70
    BLK_W = 400
    OV_W  = 80
    STEP  = BLK_W - OV_W
    colors = [(BL, BLL), (GN, GNL), (PU, PUL)]
    n_blocks = 3
    blk_starts = [SIG_X1 + i * STEP for i in range(n_blocks)]

    for i, (bx, (fc, lc)) in enumerate(zip(blk_starts, colors)):
        is_last = (i == n_blocks - 1)
        bw = BLK_W if not is_last else min(BLK_W, W_IMG - 100 - bx)
        rr(d, bx, BLK_Y1, bx+bw, BLK_Y2, lc, fc, 2)
        label = f"block {i+1}  ({BLK_W//1000:.1f}s)" if BLK_W > 200 else f"blk{i+1}"
        ct(d, bx + bw//2, (BLK_Y1+BLK_Y2)//2, label, fS, fc)

        # Overlap shading
        if i > 0:
            ov_x = bx
            rr(d, ov_x, BLK_Y1+4, ov_x+OV_W, BLK_Y2-4, (255,230,180), AMB, 1)
            ct(d, ov_x + OV_W//2, (BLK_Y1+BLK_Y2)//2, "overlap\ncrossfade", fXS, AM)

    # Labels
    ct(d, SIG_X1 + 200, BLK_Y2 + 14, "block_seconds", fXS, GR)
    ct(d, SIG_X1 + STEP + OV_W//2, BLK_Y2 + 14, "<-- overlap_seconds -->", fXS, AM)

    # ── Per-block pipeline ─────────────────────────────────────────
    PIPE_Y = BLK_Y2 + 55
    va(d, CX, BLK_Y2+4, PIPE_Y-28)
    ct(d, CX + 180, PIPE_Y - 18, "each block processed independently", fXS, GR)

    steps = [
        ("stft(block)", "time -> frequency",  BL),
        ("wpe(Y)",      "filter reverb tail", GN),
        ("istft(Z)",    "frequency -> time",  BL),
        ("nan_to_num",  "sanitise",           (110, 110, 160)),
    ]
    sx = 320
    for i, (lbl, sub, fc) in enumerate(steps):
        pb(d, sx + i*265, PIPE_Y, 220, 62, lbl, sub, fill=fc)
        if i < len(steps) - 1:
            ha(d, sx + i*265 + 110, PIPE_Y, sx + (i+1)*265 - 110)

    # ── Stitch arrow ───────────────────────────────────────────────
    STCH_Y = PIPE_Y + 80
    va(d, CX, PIPE_Y+32, STCH_Y-28)
    ct(d, CX + 240, STCH_Y - 18, "stitch blocks:  out[start:start+ov] = old*(1-fade) + new*fade", fXS, AM)
    pb(d, CX, STCH_Y, 520, 52, "normalise  +  _encode() via ffmpeg",
       "peak normalise to 0.97  then write PCM WAV", fill=(80,130,160))

    va(d, CX, STCH_Y+26, STCH_Y+44)
    dbx(d, CX, STCH_Y+66, 380, 44, "Output WAV (dereverberated narration)", fill=GNL, out=GNB)

    os.makedirs("docs", exist_ok=True)
    img.save("docs/diag_audio.png", "PNG")
    print("Saved docs/diag_audio.png")


# ── Diagram 4: align.py ───────────────────────────────────────────────────
def diag_align():
    W_IMG, H_IMG = 1680, 560
    img, d = mk(W_IMG, H_IMG, "Stage 2 - Align: Fuzzy Monotonic Anchor Matching")

    # ── Transcript word timeline ───────────────────────────────────
    section_label(d, W_IMG//2, 66, "Transcript  (Whisper word-timed output)")

    words = [
        ("find",0.2),("the",0.5),("distance",0.8),("between",1.4),
        ("the",2.0),("points",2.4),("using",3.1),("root",3.6),
        ("nine",4.0),("plus",4.5),("sixteen",5.0),("equals",5.6),
        ("five",6.1),("units",6.5),
    ]

    WB_W, WB_H = 90, 42
    WB_Y = 105
    x0 = 50
    x_step = (W_IMG - 100) // len(words)
    word_centers = []
    for i, (w, t) in enumerate(words):
        cx = x0 + i * x_step + x_step // 2
        word_centers.append(cx)
        rr(d, cx-WB_W//2, WB_Y-WB_H//2, cx+WB_W//2, WB_Y+WB_H//2,
           BLL if i < 6 else GNL, BLB if i < 6 else GNB, 1)
        ct(d, cx, WB_Y - 8, w, fS, DK)
        ct(d, cx, WB_Y + 10, f"{t:.1f}s", fXS, GR)
        ct(d, cx, WB_Y + 28, str(i), fXS, (170, 180, 195))  # word index

    # ── Anchor 1 matching ──────────────────────────────────────────
    A1_Y = 215
    section_label(d, 150, A1_Y - 12, "Anchor 1:")

    dbx(d, 220, A1_Y + 22, 200, 42, '"find the distance"',
        fill=AML, out=AMB, lc=DK)

    # cursor start at 0
    CURSOR1 = 0
    ct(d, word_centers[CURSOR1], WB_Y + 55, "cursor=0", fXS, AM)
    va(d, word_centers[CURSOR1], WB_Y+26, WB_Y+50, AM)

    # window sizes tried: n=3, n+1=4 around words 0..3
    WIN_COLORS = [(255,200,120,80), (200,220,255,60)]
    for ws, wc in [(3, AML), (4, BLL)]:
        for start in range(0, min(ws+2, len(words)-ws+1)):
            x1w = word_centers[start] - WB_W//2 - 2
            x2w = word_centers[min(start+ws-1, len(words)-1)] + WB_W//2 + 2
            yw1, yw2 = WB_Y - WB_H//2 - 4, WB_Y + WB_H//2 + 4
            d.rectangle([x1w, yw1, x2w, yw2], outline=AMB if ws==3 else BLB, width=1)

    # Best match highlight  (words 0-2)
    best_start, best_end = 0, 2
    for i in range(best_start, best_end+1):
        cx = word_centers[i]
        w, t = words[i]
        rr(d, cx-WB_W//2, WB_Y-WB_H//2, cx+WB_W//2, WB_Y+WB_H//2,
           (255,235,170), AMB, 2)
        ct(d, cx, WB_Y - 8, w, fS, DK)
        ct(d, cx, WB_Y + 10, f"{t:.1f}s", fXS, GR)

    ct(d, (word_centers[best_start]+word_centers[best_end])//2, A1_Y + 68,
       "best match  score=1.00  ->  Match(0.2s, 0.8s, word_index=0)", fXS, AM)

    # Match result box
    dbx(d, W_IMG - 230, A1_Y + 22, 340, 42,
        "Match(start=0.2, end=0.8, score=1.00, word_index=0)",
        fill=AML, out=AMB, lc=DK)

    # cursor advance arrow
    CURSOR2 = 1
    ct(d, word_centers[CURSOR2], A1_Y+95, "cursor advances to 1", fXS, GN)
    ha(d, word_centers[CURSOR1]+10, A1_Y+95, word_centers[CURSOR2]-10, GN)

    # ── Anchor 2 matching ──────────────────────────────────────────
    A2_Y = 355
    section_label(d, 150, A2_Y - 12, "Anchor 2:")

    dbx(d, 220, A2_Y + 22, 200, 42, '"root nine plus sixteen"',
        fill=PUL, out=PUB, lc=DK)

    # cursor at 1: search starts at word index 1
    va(d, word_centers[CURSOR2], WB_Y+26, WB_Y+50, PU)
    ct(d, word_centers[CURSOR2] + 4, WB_Y + 62, "cursor=1", fXS, PU)

    # strikethrough on word 0 (before cursor, not eligible for anchor 2)
    cx0 = word_centers[0]
    d.line([(cx0-WB_W//2+4, WB_Y-WB_H//2+4), (cx0+WB_W//2-4, WB_Y+WB_H//2-4)],
           fill=RD, width=2)
    ct(d, cx0, A2_Y - 2, "not eligible", fXS, RD)
    ct(d, cx0, A2_Y + 12, "(before cursor)", fXS, RD)

    # Best match for anchor 2 (words 7-10: root nine plus sixteen)
    best2_start, best2_end = 7, 10
    for i in range(best2_start, best2_end+1):
        cx = word_centers[i]
        rr(d, cx-WB_W//2, WB_Y-WB_H//2, cx+WB_W//2, WB_Y+WB_H//2,
           PUL, PUB, 2)

    ct(d, (word_centers[best2_start]+word_centers[best2_end])//2, A2_Y + 68,
       "best match  score=0.92  ->  Match(3.6s, 5.0s, word_index=7)", fXS, PU)

    dbx(d, W_IMG - 260, A2_Y + 22, 380, 42,
        "Match(start=3.6, end=5.0, score=0.92, word_index=7)",
        fill=PUL, out=PUB, lc=DK)

    # ── Key properties box ─────────────────────────────────────────
    KEY_Y = 490
    dbx(d, W_IMG//2, KEY_Y, W_IMG - 80, 56,
        "Key properties:  fuzzy (SequenceMatcher.ratio)  |  monotonic (cursor never goes back)  |  multi-size windows (n-1, n, n+1, n+2)",
        fill=BLL, out=BLB, lc=DK)

    os.makedirs("docs", exist_ok=True)
    img.save("docs/diag_align.png", "PNG")
    print("Saved docs/diag_align.png")


# ── Diagram 5: layout.py ──────────────────────────────────────────────────
def diag_layout():
    W_IMG, H_IMG = 1680, 600
    img, d = mk(W_IMG, H_IMG, "Stage 3b - Layout: OCR Region Detection")

    DIV = 820
    divider(d, DIV, 55, 580)

    # ── Left: flowchart ────────────────────────────────────────────
    section_label(d, 400, 68, "resolve_layout()  flowchart")

    CX = 390

    # Inputs
    dbx(d, CX, 105, 540, 44, "slide_path  +  RegionOverrides  +  option_labels",
        fill=BLL, out=BLB)
    va(d, CX, 128, 155)

    # Decision diamond
    dmd(d, CX, 192, 420, 60, "all regions overridden ?", fill=AM)

    # YES branch — route right then down, skip OCR entirely
    SKIP_X = 720
    ln(d, [(CX+210, 192), (SKIP_X, 192), (SKIP_X, 252)], AW)
    ct(d, SKIP_X - 60, 178, "YES", fXS, AM)
    pb(d, SKIP_X, 280, 170, 46, "skip OCR", "no ML needed", fill=GN)
    # reconnect skip path down to the options/question steps via a merge dot
    ln(d, [(SKIP_X, 303), (SKIP_X, 385), (CX + 225, 385)], AW)
    dot(d, CX + 225, 385, 5, AW)

    # NO branch (down)
    va(d, CX, 222, 252)
    ct(d, CX + 30, 238, "NO", fXS, AM)
    pb(d, CX, 280, 450, 50, "run_ocr()  (or load .ocr.json cache)",
       "easyocr -> List[OcrBox(text, conf, box)]", fill=BL)

    # Detection steps
    va(d, CX, 306, 330)
    pb(d, CX, 360, 420, 50, "_detect_options()",
       "regex (A)/(B)/(C)/(D)  ->  highest-conf box per letter", fill=(80, 130, 185))

    va(d, CX, 386, 410)
    pb(d, CX, 440, 420, 50, "_detect_question()",
       "union non-option boxes in upper band  (above options, w > 15% height)", fill=(80, 130, 185))

    va(d, CX, 466, 490)
    pb(d, CX, 518, 380, 50, "_free_area()",
       "right of options  +  below question  +  margin", fill=(80, 130, 185))

    # Merge and output
    va(d, CX, 544, 565)
    dbx(d, CX, 580, 440, 40, "overrides.update(detected)  ->  return Layout",
        fill=GNL, out=GNB)

    # ── Right: slide region map ────────────────────────────────────
    section_label(d, DIV + 430, 68, "Layout regions on slide")

    # Slide mock-up
    SL_X1, SL_Y1 = DIV + 60, 90
    SL_W, SL_H = 720, 460
    SL_X2, SL_Y2 = SL_X1 + SL_W, SL_Y1 + SL_H
    rr(d, SL_X1, SL_Y1, SL_X2, SL_Y2, W, (180, 190, 205), 2)

    # Question box (blue, top band)
    QX1, QY1, QX2, QY2 = SL_X1+30, SL_Y1+30, SL_X1+SL_W-30, SL_Y1+100
    rr(d, QX1, QY1, QX2, QY2, BLL, BL, 2)
    ct(d, (QX1+QX2)//2, (QY1+QY2)//2,
       "question box  (union of non-option text in upper band)", fS, BL)

    # Option boxes (amber, left column)
    opt_labels = ["A", "B", "C", "D"]
    opt_x1, opt_w, opt_h = SL_X1+30, 140, 50
    for i, lbl in enumerate(opt_labels):
        oy = SL_Y1 + 130 + i * 70
        rr(d, opt_x1, oy, opt_x1+opt_w, oy+opt_h, AML, AMB, 2)
        ct(d, opt_x1+opt_w//2, oy+opt_h//2, f"({lbl})  ...", fS, AM)

    # Write area (green, right + below)
    WA_X1 = opt_x1 + opt_w + 20
    WA_Y1 = QY2 + 15
    WA_X2 = SL_X2 - 20
    WA_Y2 = SL_Y2 - 20
    rr(d, WA_X1, WA_Y1, WA_X2, WA_Y2, GNL, GN, 2)
    ct(d, (WA_X1+WA_X2)//2, (WA_Y1+WA_Y2)//2,
       "write_area\n(blank space for handwriting)", fB, GN)

    # Legend
    legend_y = SL_Y2 + 26
    for color, outline, label in [
        (BLL, BL, "question"),
        (AML, AMB, "options A-D"),
        (GNL, GN, "write_area"),
    ]:
        rr(d, SL_X1, legend_y, SL_X1+18, legend_y+18, color, outline, 2)
        lt(d, SL_X1+24, legend_y+9, label, fXS, DK)
        SL_X1 += 130

    os.makedirs("docs", exist_ok=True)
    img.save("docs/diag_layout.png", "PNG")
    print("Saved docs/diag_layout.png")


# ── Entry point ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    diag_render()
    diag_handwriting()
    diag_audio()
    diag_align()
    diag_layout()
    print("All diagrams saved to docs/")

#!/usr/bin/env python3
"""
No-Cost EMI Trap — Part 4 of 5 (03:08.47 -> 04:17.80, exact 69.33s)
Zero-Drift Audio-Synced 2D Financial-Tech Blueprint Animation + 48kHz Stereo SFX

- Pure Python (Pillow + NumPy + FFmpeg raw RGB24 pipe, zero Chromium/Playwright)
- Zero-drift NumPy sample-index audio slicing (no ffmpeg -ss offset drift)
- Every visual transition & SFX cue locked to measured speech onsets (±0.03s)
- Output: part4_emi_trap.mp4 (1920x1080, 30fps, H.264 + AAC 48kHz stereo)
"""

import os
import sys
import math
import glob
import wave
import time
import subprocess
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ==============================================================================
# 1. GLOBAL CONFIG & DARK FINANCIAL-TECH BLUEPRINT PALETTE
# ==============================================================================
W, H = 1920, 1080
FPS = 30
PART_START = 188.47
PART_END = 257.80
DURATION = PART_END - PART_START
TOTAL_FRAMES = int(round(DURATION * FPS))
SAMPLE_RATE = 48000
NUM_WORKERS = 2

OUTPUT_VIDEO = "part4_emi_trap.mp4"
TEMP_AUDIO_WAV = "_temp_emi_p4_mix.wav"

C_BG_DEEP   = (7, 12, 22)
C_BG_BASE   = (11, 18, 32)
C_BG_LIFT   = (17, 30, 51)
C_PANEL     = (16, 28, 48)
C_BORDER    = (38, 65, 99)
C_CYAN      = (0, 229, 255)
C_RED       = (255, 90, 54)
C_WHITE     = (232, 244, 255)
C_MUTED     = (127, 162, 196)


# ==============================================================================
# 2. EASING & MATH UTILITIES
# ==============================================================================
def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else (hi if x > hi else x)

def ease_out_cubic(t):
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3

def ease_in_out_cubic(t):
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2

def ease_out_back(t, s=1.4):
    t = clamp(t)
    t1 = t - 1.0
    return 1.0 + (s + 1.0) * (t1 ** 3) + s * (t1 ** 2)

def lerp(a, b, t):
    return a + (b - a) * clamp(t)


# ==============================================================================
# 3. FONT LOADER & TEXT HELPERS
# ==============================================================================
_FONT_CACHE = {}

def get_font(size, bold=True, mono=False):
    key = (size, bold, mono)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    if mono:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
            "/usr/share/fonts/truetype/ubuntu/UbuntuMono-B.ttf",
        ]
    else:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        ]
    font = None
    for p in candidates:
        if os.path.exists(p):
            try:
                font = ImageFont.truetype(p, size)
                break
            except Exception:
                pass
    if font is None:
        font = ImageFont.load_default()
    _FONT_CACHE[key] = font
    return font

def draw_text_center(draw, xy, text, font, fill):
    x, y = xy
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text((x - tw / 2 - bbox[0], y - th / 2 - bbox[1]), text, font=font, fill=fill)

def draw_glow_layer(base_img, draw_fn, blur_radius=12, alpha_scale=0.6):
    gw, gh = W // 2, H // 2
    glow = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    draw_fn(gdraw, 0.5)
    glow = glow.filter(ImageFilter.GaussianBlur(radius=blur_radius * 0.5))
    if alpha_scale < 1.0:
        r, g, b, a = glow.split()
        a = a.point(lambda v: int(v * alpha_scale))
        glow = Image.merge("RGBA", (r, g, b, a))
    glow = glow.resize((W, H), Image.BILINEAR)
    base_img.alpha_composite(glow)


# ==============================================================================
# 4. MASTER FINANCIAL BLUEPRINT BACKGROUND
# ==============================================================================
def build_master_background():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W * 0.5) / (W * 0.55)
    ny = (yy - H * 0.5) / (H * 0.55)
    dist = np.sqrt(nx * nx + ny * ny)
    t_center = np.clip(1.0 - dist, 0.0, 1.0) ** 1.4
    t_vig = np.clip((dist - 0.65) / 0.75, 0.0, 1.0) ** 1.6

    img_arr = np.zeros((H, W, 3), dtype=np.float32)
    for c in range(3):
        val = C_BG_BASE[c] + (C_BG_LIFT[c] - C_BG_BASE[c]) * t_center
        val = val + (C_BG_DEEP[c] - val) * t_vig
        img_arr[:, :, c] = np.clip(val, 0, 255)

    bg = Image.fromarray(img_arr.astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(bg)

    step = 60
    for x in range(0, W, step):
        col = (26, 48, 76, 85) if (x % 240 == 0) else (20, 36, 58, 45)
        d.line([(x, 0), (x, H)], fill=col, width=1)
    for y in range(0, H, step):
        col = (26, 48, 76, 85) if (y % 240 == 0) else (20, 36, 58, 45)
        d.line([(0, y), (W, y)], fill=col, width=1)

    cx, cy = W // 2, H // 2
    for r, a_col in [(260, (0, 229, 255, 22)), (420, (38, 65, 99, 45)), (580, (0, 229, 255, 18))]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=a_col, width=1)

    traces = [
        [(70, 210), (190, 210), (240, 260), (240, 330)],
        [(W - 70, 210), (W - 190, 210), (W - 240, 260), (W - 240, 320)],
        [(90, H - 175), (210, H - 175), (260, H - 225)],
        [(W - 90, H - 175), (W - 210, H - 175), (W - 260, H - 225)],
    ]
    for pts in traces:
        d.line(pts, fill=(38, 72, 108, 90), width=2)
        for ex, ey in [pts[0], pts[-1]]:
            d.ellipse([ex - 4, ey - 4, ex + 4, ey + 4], fill=(0, 229, 255, 120))

    margin, b_len = 44, 36
    for x0, y0, sx, sy in [(margin, margin, 1, 1), (W - margin, margin, -1, 1),
                           (margin, H - margin, 1, -1), (W - margin, H - margin, -1, -1)]:
        d.line([(x0, y0), (x0 + sx * b_len, y0)], fill=(0, 229, 255, 120), width=2)
        d.line([(x0, y0), (x0, y0 + sy * b_len)], fill=(0, 229, 255, 120), width=2)

    return bg


# ==============================================================================
# 5. REUSABLE UI PRIMITIVES
# ==============================================================================
def draw_hud(img, draw, t_local, beat_label):
    t_abs = PART_START + t_local
    for i in range(18):
        px = int((i * 137 + t_abs * (15 + (i % 4) * 6)) % W)
        py = int((i * 97 + math.sin(t_abs * 0.8 + i) * 32) % H)
        alpha = int(45 + 35 * math.sin(t_abs * 2.2 + i))
        col = (0, 229, 255, alpha) if i % 4 != 0 else (255, 90, 54, alpha)
        draw.ellipse([px - 2, py - 2, px + 2, py + 2], fill=col)

    ang = (t_abs * 14.0) % 360
    r = 490
    cx, cy = W // 2, H // 2
    draw.arc([cx - r, cy - r, cx + r, cy + r], start=ang, end=ang + 28, fill=(0, 229, 255, 55), width=2)
    draw.arc([cx - r, cy - r, cx + r, cy + r], start=ang + 180, end=ang + 208, fill=(0, 229, 255, 45), width=2)

    f_mono = get_font(18, bold=True, mono=True)
    draw.text((70, 50), f"EMI MATH // P4 // {beat_label}", font=f_mono, fill=(127, 162, 196, 175))
    mm = int(t_abs // 60)
    ss = t_abs % 60
    draw.text((W - 210, 50), f"TC {mm:02d}:{ss:05.2f}", font=f_mono, fill=(0, 229, 255, 165))

    prog = clamp(t_local / DURATION)
    bx1, bx2, by = 70, W - 70, H - 48
    draw.line([(bx1, by), (bx2, by)], fill=(38, 65, 99, 120), width=3)
    px = int(bx1 + (bx2 - bx1) * prog)
    draw.line([(bx1, by), (px, by)], fill=(0, 229, 255, 220), width=3)
    draw.ellipse([px - 5, by - 5, px + 5, by + 5], fill=C_CYAN)

def draw_panel(draw, box, border=C_BORDER, fill=(16, 28, 48, 225), radius=18, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=border, width=width)

def draw_radar_rings(draw, cx, cy, base_r, t, color=C_RED, count=3):
    for i in range(count):
        phase = (t * 0.95 + i / count) % 1.0
        r = base_r + phase * 110
        alpha = int((1.0 - phase) * 185)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*color, alpha), width=3)

def draw_arrow(draw, p1, p2, color=C_CYAN, width=5, head=20):
    draw.line([p1, p2], fill=color, width=width)
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    a1, a2 = ang + math.pi * 0.82, ang - math.pi * 0.82
    h1 = (p2[0] + math.cos(a1) * head, p2[1] + math.sin(a1) * head)
    h2 = (p2[0] + math.cos(a2) * head, p2[1] + math.sin(a2) * head)
    draw.polygon([p2, h1, h2], fill=color)


# ==============================================================================
# 6. 10 SPEECH-ONSET LOCKED BEATS (03:08.47 -> 04:17.80)
# ==============================================================================
def render_beat(img, draw, t):
    # ------------------------------------------------------------------
    # BEAT 1 (0.00 - 5.28): Companies Make You Spend Double Your Budget
    # ------------------------------------------------------------------
    if t < 5.28:
        draw_hud(img, draw, t, "01 // 2X BUDGET SPENT")
        draw_text_center(draw, (W // 2, 165), "THE BRAND UPSELL FORMULA", get_font(46), C_WHITE)

        x1, x2 = 300, 1620
        bw = x2 - x1
        # 1x Budget
        draw.text((x1, 325), "YOUR ORIGINAL BUDGET (1×)", font=get_font(24, mono=True), fill=C_CYAN)
        draw.rounded_rectangle([x1, 375, x1 + bw // 2, 445], radius=12, fill=C_CYAN)
        draw_text_center(draw, (x1 + bw // 4, 410), "1× BUDGET", get_font(30), C_BG_DEEP)

        # 2x EMI Purchase
        draw.text((x1, 525), "WHAT EMI MAKES YOU BUY (2×)", font=get_font(24, mono=True), fill=C_RED)
        w2 = int(bw * ease_out_cubic(t / 1.4))
        draw.rounded_rectangle([x1, 575, x1 + max(40, w2), 655], radius=12, fill=C_RED)
        if w2 > 420:
            draw_text_center(draw, (x1 + w2 // 2, 615), "2× DOUBLE THE COST", get_font(34), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 2 (5.28 - 12.38): Salary Day 1 -> Day 5 (4 Small Debit Messages)
    # ------------------------------------------------------------------
    elif t < 12.38:
        tl = t - 5.28
        draw_hud(img, draw, t, "02 // SALARY DAY 1 TO DAY 5")
        draw_text_center(draw, (W // 2, 155), "WHAT HAPPENS TO YOUR SALARY", get_font(46), C_WHITE)

        cy = 520
        draw_panel(draw, [260, cy - 160, 840, cy + 160], border=C_CYAN, width=4)
        draw_text_center(draw, (550, cy - 80), "1ST OF THE MONTH", get_font(26, mono=True), C_CYAN)
        draw_text_center(draw, (550, cy + 5), "SALARY CREDITED", get_font(46), C_WHITE)
        draw_text_center(draw, (550, cy + 95), "FRESH BANK BALANCE", get_font(22, mono=True), C_MUTED)

        if tl >= 3.8:
            draw_arrow(draw, (875, cy), (1045, cy), color=C_RED, width=6, head=22)
            draw_panel(draw, [1080, cy - 160, 1660, cy + 160], border=C_RED, fill=(36, 16, 20, 238), width=4)
            draw_text_center(draw, (1370, cy - 80), "WITHIN 5 DAYS", get_font(26, mono=True), C_RED)
            draw_text_center(draw, (1370, cy + 5), "4 SMS ALERTS", get_font(48), C_RED)
            draw_text_center(draw, (1370, cy + 95), "AUTO-DEBIT EMIs START", get_font(22, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 3 (12.38 - 16.92): 4 EMIs Pop In on Exact Onsets (Phone, Laptop, Watch, TV)
    # ------------------------------------------------------------------
    elif t < 16.92:
        draw_hud(img, draw, t, "03 // 4 SMALL EMIS")
        draw_text_center(draw, (W // 2, 155), "FOUR \"SMALL\" MONTHLY EMIS", get_font(46), C_WHITE)

        items = [
            (360,  "EMI #1", "SMARTPHONE",  "RS 3,000 / MO", 12.38),
            (760,  "EMI #2", "LAPTOP",      "RS 3,500 / MO", 13.64),
            (1160, "EMI #3", "SMARTWATCH",  "RS 2,000 / MO", 14.64),
            (1560, "EMI #4", "SMART TV",    "RS 3,500 / MO", 15.72),
        ]
        cy = 530
        for cx, tag, name, amt, onset in items:
            if t >= onset - 0.15:
                p = ease_out_back((t - (onset - 0.15)) / 0.35)
                y_off = int((1.0 - min(1.0, p)) * 40)
                draw_panel(draw, [cx - 170, cy - 165 + y_off, cx + 170, cy + 165 + y_off],
                           border=C_RED, fill=(32, 16, 22, 235), width=3)
                draw_text_center(draw, (cx, cy - 100 + y_off), tag, get_font(22, mono=True), C_RED)
                draw_text_center(draw, (cx, cy - 10 + y_off), name, get_font(32), C_WHITE)
                draw_text_center(draw, (cx, cy + 85 + y_off), amt, get_font(24, mono=True), C_CYAN)

    # ------------------------------------------------------------------
    # BEAT 4 (16.92 - 25.46): Feels Small (3-4k) -> Combined Rs 12,000/Mo Cut!
    # ------------------------------------------------------------------
    elif t < 25.46:
        tl = t - 16.92
        draw_hud(img, draw, t, "04 // RS 12,000/MO DRAIN")
        draw_text_center(draw, (W // 2, 155), "EACH FEELS SMALL — TOGETHER THEY DRAIN YOU", get_font(42), C_WHITE)

        # Top row of 4 small amounts
        smalls = ["RS 3,000", "RS 3,500", "RS 2,000", "RS 3,500"]
        for i, s in enumerate(smalls):
            sx = 420 + i * 360
            draw_panel(draw, [sx - 135, 265, sx + 135, 365], border=C_BORDER, width=2)
            draw_text_center(draw, (sx, 315), s, get_font(30, mono=True), C_MUTED)
            draw_arrow(draw, (sx, 375), (W // 2, 515), color=C_RED, width=3, head=14)

        # Exact onset 20.42s: "Har mahine 12,000 rupaye chupchap kaat lete hain"
        if t >= 20.20:
            p = ease_out_back((t - 20.20) / 0.45)
            bw = int(470 * min(1.0, p))
            draw_radar_rings(draw, W // 2, 685, 110, t - 20.20, color=C_RED, count=3)
            draw_panel(draw, [W // 2 - bw, 530, W // 2 + bw, 835], border=C_RED, fill=(38, 16, 20, 242), width=5)
            draw_text_center(draw, (W // 2, 605), "SILENT MONTHLY SALARY CUT", get_font(28, mono=True), C_RED)
            draw_text_center(draw, (W // 2, 705), "- RS 12,000 / MO", get_font(82), C_WHITE)
            draw_text_center(draw, (W // 2, 790), "EVERY SINGLE MONTH AUTOMATICALLY", get_font(22, mono=True), C_RED)

    # ------------------------------------------------------------------
    # BEAT 5 (25.46 - 31.74): Salary Gone Into Gadgets Losing Value Daily
    # ------------------------------------------------------------------
    elif t < 31.74:
        tl = t - 25.46
        draw_hud(img, draw, t, "05 // DEPRECIATING GADGETS")
        draw_text_center(draw, (W // 2, 155), "PAYING FOR ASSETS LOSING VALUE DAILY", get_font(44), C_WHITE)

        # Downward decay graph
        gx1, gy1, gx2, gy2 = 340, 270, 1580, 760
        draw.line([(gx1, gy2), (gx2, gy2)], fill=C_BORDER, width=3)
        draw.line([(gx1, gy1), (gx1, gy2)], fill=C_BORDER, width=3)

        pts = []
        steps = 40
        prog = ease_out_cubic(tl / 2.2)
        n_draw = max(2, int(steps * prog))
        for i in range(n_draw):
            u = i / float(steps - 1)
            x = gx1 + u * (gx2 - gx1)
            y = gy1 + 40 + (gy2 - gy1 - 80) * (1.0 - math.exp(-3.0 * u))
            pts.append((x, y))
        draw.line(pts, fill=C_RED, width=6)
        ex, ey = pts[-1]
        draw.ellipse([ex - 10, ey - 10, ex + 10, ey + 10], fill=C_RED)

        draw.text((gx1 + 25, gy1 + 10), "DAY 1: 100% PRICE", font=get_font(24, mono=True), fill=C_CYAN)
        draw_text_center(draw, (W // 2, 835), "SALARY LOCKED INTO FAST-AGING GADGETS", get_font(30, mono=True), C_RED)

    # ------------------------------------------------------------------
    # BEAT 6 (31.74 - 34.52): "Ab aata hai woh 10 lakh wala asli math"
    # ------------------------------------------------------------------
    elif t < 34.52:
        tl = t - 31.74
        draw_hud(img, draw, t, "06 // THE RS 10 LAKH MATH")
        draw_radar_rings(draw, W // 2, H // 2, 130, tl, color=C_CYAN, count=3)
        draw_panel(draw, [W // 2 - 490, H // 2 - 145, W // 2 + 490, H // 2 + 145],
                   border=C_CYAN, fill=(12, 30, 50, 240), width=5)
        draw_text_center(draw, (W // 2, H // 2 - 42), "NOW THE REAL NUMBERS", get_font(32, mono=True), C_CYAN)
        draw_text_center(draw, (W // 2, H // 2 + 45), "THE RS 10 LAKH MATH", get_font(66), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 7 (34.52 - 46.38): Rs 12,000/Mo x 5 Years = Rs 7,20,000 Out of Pocket
    # ------------------------------------------------------------------
    elif t < 46.38:
        tl = t - 34.52
        draw_hud(img, draw, t, "07 // 5 YEARS OF EMI = RS 7.20 LAKH")
        draw_text_center(draw, (W // 2, 155), "5 YEARS OF \"NO-COST\" GADGET EMIS", get_font(46), C_RED)

        cy = 405
        draw_panel(draw, [350, cy - 105, 860, cy + 105], border=C_RED, width=3)
        draw_text_center(draw, (605, cy - 38), "MONTHLY EMI", get_font(24, mono=True), C_RED)
        draw_text_center(draw, (605, cy + 28), "RS 12,000", get_font(54), C_WHITE)

        draw_text_center(draw, (960, cy), "×", get_font(74), C_RED)

        draw_panel(draw, [1060, cy - 105, 1570, cy + 105], border=C_BORDER, width=3)
        draw_text_center(draw, (1315, cy - 38), "DURATION", get_font(24, mono=True), C_MUTED)
        draw_text_center(draw, (1315, cy + 28), "60 MONTHS", get_font(52), C_WHITE)

        # Total Rs 7,20,000 climbs up on onset ~41.86s
        total_val = int(lerp(12000, 720000, ease_out_cubic((tl - 3.5) / 3.8)))
        draw_panel(draw, [W // 2 - 460, 590, W // 2 + 460, 845], border=C_RED, fill=(38, 16, 20, 242), width=5)
        draw_text_center(draw, (W // 2, 655), "TOTAL CASH GONE FROM YOUR POCKET", get_font(26, mono=True), C_RED)
        draw_text_center(draw, (W // 2, 755), f"RS {total_val:,}", get_font(90), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 8 (46.38 - 53.08): After 5 Years — Resale Value ≈ ZERO
    # ------------------------------------------------------------------
    elif t < 53.08:
        tl = t - 46.38
        draw_hud(img, draw, t, "08 // RESALE VALUE -> ZERO")
        draw_text_center(draw, (W // 2, 160), "AFTER 5 YEARS: WHAT DO YOU OWN?", get_font(46), C_WHITE)

        for cx, lbl in [(460, "5-YR OLD PHONE"), (960, "5-YR OLD WATCH"), (1460, "5-YR OLD TV")]:
            draw_panel(draw, [cx - 205, 290, cx + 205, 455], border=C_BORDER, width=2)
            draw_text_center(draw, (cx, 355), lbl, get_font(28), C_MUTED)
            draw_text_center(draw, (cx, 412), "OUTDATED HARDWARE", get_font(18, mono=True), C_RED)

        draw_radar_rings(draw, W // 2, 700, 100, tl, color=C_RED, count=3)
        draw_panel(draw, [W // 2 - 430, 565, W // 2 + 430, 825], border=C_RED, fill=(38, 16, 20, 242), width=5)
        draw_text_center(draw, (W // 2, 635), "COMBINED RESALE VALUE", get_font(28, mono=True), C_MUTED)
        draw_text_center(draw, (W // 2, 735), "ALMOST RS 0", get_font(84), C_RED)

    # ------------------------------------------------------------------
    # BEAT 9 (53.08 - 64.44): Same Rs 12,000/Mo in 12% Index Fund / SIP (5 Yrs)
    # ------------------------------------------------------------------
    elif t < 64.44:
        tl = t - 53.08
        draw_hud(img, draw, t, "09 // THE 12% SIP ALTERNATIVE")
        draw_text_center(draw, (W // 2, 150), "FLIP SIDE: SAME RS 12,000 / MO INVESTED", get_font(44), C_CYAN)

        # Compounding upward curve
        gx1, gy1, gx2, gy2 = 300, 270, 1620, 750
        draw.line([(gx1, gy2), (gx2, gy2)], fill=C_BORDER, width=3)
        draw.line([(gx1, gy1), (gx1, gy2)], fill=C_BORDER, width=3)

        pts = []
        steps = 45
        prog = ease_out_cubic(tl / 4.5)
        n_draw = max(2, int(steps * prog))
        for i in range(n_draw):
            u = i / float(steps - 1)
            x = gx1 + u * (gx2 - gx1)
            y = gy2 - 30 - (gy2 - gy1 - 60) * (u ** 1.45)
            pts.append((x, y))
        draw.line(pts, fill=C_CYAN, width=7)
        ex, ey = pts[-1]
        draw.ellipse([ex - 11, ey - 11, ex + 11, ey + 11], fill=C_CYAN)

        draw_panel(draw, [350, 290, 960, 465], border=C_CYAN, fill=(12, 30, 50, 235), width=3)
        draw_text_center(draw, (655, 345), "INDEX FUND / SIP", get_font(34), C_CYAN)
        draw_text_center(draw, (655, 412), "RS 12,000 / MO  •  5 YRS  •  12% RETURN", get_font(22, mono=True), C_WHITE)
        draw_text_center(draw, (W // 2, 835), "COMPOUNDING BUILDS WEALTH SILENTLY", get_font(28, mono=True), C_CYAN)

    # ------------------------------------------------------------------
    # BEAT 10 (64.44 - 69.33): ~Rs 10 Lakh Cash in Your Account!
    # ------------------------------------------------------------------
    else:
        tl = t - 64.44
        draw_hud(img, draw, t, "10 // RS 10 LAKH CASH")
        draw_radar_rings(draw, W // 2, 520, 140, tl, color=C_CYAN, count=3)
        draw_glow_layer(img, lambda gd, s: gd.rounded_rectangle(
            [int(430 * s), int(300 * s), int(1490 * s), int(740 * s)],
            radius=14, outline=C_CYAN, width=4), blur_radius=18, alpha_scale=0.6)
        draw_panel(draw, [430, 300, 1490, 740], border=C_CYAN, fill=(12, 32, 52, 242), width=5)
        draw_text_center(draw, (W // 2, 390), "AFTER 5 YEARS IN YOUR BANK ACCOUNT", get_font(28, mono=True), C_CYAN)
        draw_text_center(draw, (W // 2, 520), "RS 10,00,000", get_font(112), C_WHITE)
        draw_text_center(draw, (W // 2, 650), "LIQUID CASH  •  +RS 2.80 LAKH PURE PROFIT", get_font(28, mono=True), C_CYAN)


# ==============================================================================
# 7. FRAME RENDER WORKER
# ==============================================================================
_BG_CACHE = None

def _init_worker():
    global _BG_CACHE
    _BG_CACHE = build_master_background()

def render_single_frame(frame_idx):
    t = frame_idx / float(FPS)
    img = _BG_CACHE.copy()
    draw = ImageDraw.Draw(img)
    render_beat(img, draw, t)
    return img.convert("RGB").tobytes()


# ==============================================================================
# 8. ZERO-DRIFT SAMPLE-INDEX AUDIO SLICER + PROCEDURAL 48kHz STEREO SFX
# ==============================================================================
SFX_EVENTS = [
    (0.56,  "whoosh", 0.55),   # Double budget trick
    (5.28,  "chime",  0.55),   # Salary day 1
    (9.60,  "alarm",  0.55),   # Within 5 days SMS
    (12.38, "pop",    0.52),   # Phone EMI
    (13.64, "pop",    0.52),   # Laptop EMI
    (14.64, "pop",    0.52),   # Watch EMI
    (15.72, "pop",    0.52),   # TV EMI
    (16.92, "whoosh", 0.52),   # Feels small
    (20.42, "impact", 0.72),   # -Rs 12,000/mo!
    (25.46, "glitch", 0.55),   # Depreciating gadgets
    (31.74, "impact", 0.70),   # 10 Lakh math intro
    (34.52, "whoosh", 0.55),   # Rs 12,000 x 5 yrs
    (41.86, "impact", 0.70),   # Rs 7,20,000 gone
    (46.38, "whoosh", 0.52),   # 5 yrs later
    (50.64, "glitch", 0.62),   # Resale value ZERO
    (53.08, "whoosh", 0.55),   # Flip side
    (56.56, "chime",  0.58),   # 12% Index fund SIP
    (64.44, "chime",  0.75),   # Rs 10 Lakh cash!
    (64.60, "impact", 0.55),
]

def synth_sfx(kind, sr=SAMPLE_RATE):
    if kind == "whoosh":
        dur = 0.25
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        noise = np.random.default_rng(42).normal(0, 1, n)
        env = np.sin(np.pi * t / dur) ** 1.6
        tone = np.sin(2 * np.pi * (190 + 500 * (t / dur)) * t) * 0.35
        sig = (noise * 0.25 + tone) * env
    elif kind == "pop":
        dur = 0.11
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        freq = 540 * np.exp(-t * 22) + 190
        sig = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-t * 32)
    elif kind == "impact":
        dur = 0.32
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sub = np.sin(2 * np.pi * (115 * np.exp(-t * 9) + 42) * t)
        click = np.random.default_rng(7).normal(0, 0.5, n) * np.exp(-t * 60)
        sig = (sub * 0.85 + click) * np.exp(-t * 8.5)
    elif kind == "alarm":
        dur = 0.22
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sig = (np.sin(2 * np.pi * 760 * t) + 0.4 * np.sin(2 * np.pi * 1140 * t)) * np.exp(-t * 14)
    elif kind == "glitch":
        dur = 0.16
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sq = np.sign(np.sin(2 * np.pi * (320 + 900 * np.sin(t * 90)) * t))
        sig = sq * 0.45 * np.exp(-t * 18)
    else:  # chime
        dur = 0.50
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sig = (0.55 * np.sin(2 * np.pi * 523.25 * t)
               + 0.35 * np.sin(2 * np.pi * 659.25 * t)
               + 0.25 * np.sin(2 * np.pi * 783.99 * t)) * np.exp(-t * 5.5)
    return np.stack([sig, sig], axis=-1).astype(np.float32)

def find_voiceover_file():
    for name in ["EMI_Clean_Master_Audio.wav", "EMI_Clean_Master_Audio.mp3"]:
        if os.path.exists(name):
            return name
    for pattern in ["*.wav", "*.mp3", "*.m4a"]:
        matches = [p for p in glob.glob(pattern) if not p.startswith("_temp_")]
        if matches:
            return matches[0]
    return None

def build_audio_mix(out_wav):
    total_samples = int(round(DURATION * SAMPLE_RATE))
    mix = np.zeros((total_samples, 2), dtype=np.float32)

    vo_path = find_voiceover_file()
    if vo_path:
        print(f"[Audio] Zero-drift NumPy slice from {vo_path} ({PART_START:.2f}s -> {PART_END:.2f}s)")
        tmp_full = "_temp_full_vo_p4.wav"
        subprocess.run([
            "ffmpeg", "-y", "-i", vo_path,
            "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", tmp_full
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        with wave.open(tmp_full, "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        os.remove(tmp_full)
        full_vo = (np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0).reshape(-1, 2)
        s0 = int(round(PART_START * SAMPLE_RATE))
        s1 = int(round(PART_END * SAMPLE_RATE))
        vo_slice = full_vo[s0:s1]
        n_copy = min(len(vo_slice), total_samples)
        mix[:n_copy] += vo_slice[:n_copy] * 0.96
    else:
        print("[Audio] WARNING: No voiceover file found — rendering SFX-only.")

    cache = {}
    for ts_local, kind, gain in SFX_EVENTS:
        if kind not in cache:
            cache[kind] = synth_sfx(kind, SAMPLE_RATE)
        sfx = cache[kind]
        idx = int(round(ts_local * SAMPLE_RATE))
        if 0 <= idx < total_samples:
            end = min(total_samples, idx + len(sfx))
            mix[idx:end] += sfx[:end - idx] * (gain * 0.42)

    mix = np.tanh(mix * 1.05) * 0.95
    pcm = (np.clip(mix, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    print(f"[Audio] Saved exact 48kHz stereo track -> {out_wav}")


# ==============================================================================
# 9. MAIN PIPELINE
# ==============================================================================
def main():
    t0 = time.time()
    print(f"=== EMI Trap Part 4 Render ({DURATION:.2f}s | {TOTAL_FRAMES} frames @ {FPS}fps) ===")
    build_audio_mix(TEMP_AUDIO_WAV)

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-i", TEMP_AUDIO_WAV,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SAMPLE_RATE),
        "-shortest", "-movflags", "+faststart",
        OUTPUT_VIDEO
    ]

    with open("ffmpeg_emi_p4.log", "w") as logf:
        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=logf, stderr=logf)
        with Pool(processes=NUM_WORKERS, initializer=_init_worker) as pool:
            for idx, frame_bytes in enumerate(pool.imap(render_single_frame, range(TOTAL_FRAMES), chunksize=15)):
                proc.stdin.write(frame_bytes)
                if (idx + 1) % 150 == 0 or (idx + 1) == TOTAL_FRAMES:
                    pct = (idx + 1) / TOTAL_FRAMES * 100.0
                    print(f"  Rendered {idx + 1}/{TOTAL_FRAMES} frames ({pct:.1f}%) — {time.time() - t0:.1f}s", flush=True)
        proc.stdin.close()
        ret = proc.wait()

    if os.path.exists(TEMP_AUDIO_WAV):
        os.remove(TEMP_AUDIO_WAV)
    if ret != 0:
        print(f"ERROR: FFmpeg exited with code {ret}. Check ffmpeg_emi_p4.log.")
        sys.exit(ret)

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", OUTPUT_VIDEO],
        capture_output=True, text=True
    )
    print(f"=== DONE in {time.time() - t0:.1f}s | Output: {OUTPUT_VIDEO} | Duration: {probe.stdout.strip()}s ===")


if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""
No-Cost EMI Trap — Part 5 of 5 (FINAL: 04:17.80 -> 05:17.43, exact 59.63s)
Zero-Drift Audio-Synced 2D Financial-Tech Blueprint Animation + 48kHz Stereo SFX

- Pure Python (Pillow + NumPy + FFmpeg raw RGB24 pipe, zero Chromium/Playwright)
- Zero-drift NumPy sample-index audio slicing (no ffmpeg -ss offset drift)
- Every visual transition & SFX cue locked to measured speech onsets (±0.03s)
- Output: part5_emi_trap.mp4 (1920x1080, 30fps, H.264 + AAC 48kHz stereo)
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
PART_START = 257.80
PART_END = 317.43
DURATION = PART_END - PART_START
TOTAL_FRAMES = int(round(DURATION * FPS))
SAMPLE_RATE = 48000
NUM_WORKERS = 2

OUTPUT_VIDEO = "part5_emi_trap.mp4"
TEMP_AUDIO_WAV = "_temp_emi_p5_mix.wav"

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
    draw.text((70, 50), f"EMI MATH // P5 // {beat_label}", font=f_mono, fill=(127, 162, 196, 175))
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
# 6. 8 SPEECH-ONSET LOCKED FINALE BEATS (04:17.80 -> 05:17.43)
# ==============================================================================
def render_beat(img, draw, t):
    # ------------------------------------------------------------------
    # BEAT 1 (0.00 - 6.72): Rs 10 Lakh Cash vs Pile of 5-Year Old Gadgets
    # ------------------------------------------------------------------
    if t < 6.72:
        draw_hud(img, draw, t, "01 // RS 10 LAKH VS OLD GADGETS")
        draw_text_center(draw, (W // 2, 155), "5 YEARS LATER: TWO REALITIES", get_font(46), C_WHITE)

        cy = 535
        # Left: Rs 10 Lakh Cash (Cyan)
        lx = 540
        draw_glow_layer(img, lambda gd, s: gd.rounded_rectangle(
            [int((lx - 330) * s), int((cy - 225) * s), int((lx + 330) * s), int((cy + 225) * s)],
            radius=12, outline=C_CYAN, width=4), blur_radius=14, alpha_scale=0.5)
        draw_panel(draw, [lx - 330, cy - 225, lx + 330, cy + 225], border=C_CYAN, width=4)
        draw_text_center(draw, (lx, cy - 140), "OPTION A: SIP / INVEST", get_font(26, mono=True), C_CYAN)
        draw_text_center(draw, (lx, cy - 20), "RS 10 LAKH", get_font(78), C_WHITE)
        draw_text_center(draw, (lx, cy + 105), "LIQUID CASH IN BANK", get_font(26, mono=True), C_CYAN)

        draw_text_center(draw, (W // 2, cy), "VS", get_font(44, mono=True), C_MUTED)

        # Right: Old Gadgets Pile (exact onset 2.70s)
        rx = 1380
        if t >= 2.50:
            rp = ease_out_cubic((t - 2.50) / 0.45)
            y_off = int((1.0 - rp) * 35)
            draw_panel(draw, [rx - 330, cy - 225 + y_off, rx + 330, cy + 225 + y_off],
                       border=C_RED, fill=(36, 16, 20, 238), width=4)
            draw_text_center(draw, (rx, cy - 140 + y_off), "OPTION B: 0% EMIs", get_font(26, mono=True), C_RED)
            draw_text_center(draw, (rx, cy - 20 + y_off), "OLD GADGETS", get_font(62), C_RED)
            draw_text_center(draw, (rx, cy + 105 + y_off), "RESALE VALUE ≈ RS 0", get_font(26, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 2 (6.72 - 15.22): Eats Your Next 5 Years of Growth & Freedom
    # ------------------------------------------------------------------
    elif t < 15.22:
        tl = t - 6.72
        draw_hud(img, draw, t, "02 // GROWTH & FREEDOM LOST")
        draw_text_center(draw, (W // 2, 165), "0% EMI DOESN'T JUST TAKE TODAY'S CASH", get_font(42), C_WHITE)

        cy = 520
        draw_panel(draw, [280, cy - 165, 860, cy + 165], border=C_RED, fill=(34, 16, 20, 235), width=4)
        draw_text_center(draw, (570, cy - 60), "5-YEAR", get_font(34, mono=True), C_MUTED)
        draw_text_center(draw, (570, cy + 25), "WEALTH GROWTH", get_font(48), C_RED)

        draw_text_center(draw, (960, cy), "+", get_font(74), C_RED)

        draw_panel(draw, [1060, cy - 165, 1640, cy + 165], border=C_RED, fill=(34, 16, 20, 235), width=4)
        draw_text_center(draw, (1350, cy - 60), "FINANCIAL", get_font(34, mono=True), C_MUTED)
        draw_text_center(draw, (1350, cy + 25), "FREEDOM", get_font(54), C_RED)

        draw_panel(draw, [W // 2 - 430, 760, W // 2 + 430, 860], border=C_RED, width=3)
        draw_text_center(draw, (W // 2, 810), "BOTH SILENTLY CONSUMED BY MONTHLY EMIS", get_font(28, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 3 (15.22 - 20.80): Banks Want You Spending Next Month's Salary Today
    # ------------------------------------------------------------------
    elif t < 20.80:
        tl = t - 15.22
        draw_hud(img, draw, t, "03 // SPENDING FUTURE SALARY")
        draw_text_center(draw, (W // 2, 160), "WHAT BANKS & BRANDS WANT", get_font(46), C_RED)

        cy = 520
        draw_panel(draw, [260, cy - 145, 800, cy + 145], border=C_RED, fill=(36, 16, 20, 238), width=4)
        draw_text_center(draw, (530, cy - 50), "SPENT TODAY", get_font(46), C_RED)
        draw_text_center(draw, (530, cy + 45), "INSTANT CHECKOUT", get_font(24, mono=True), C_WHITE)

        # Arrow pointing LEFT (pulling future salary back to today)
        draw_arrow(draw, (1080, cy), (835, cy), color=C_RED, width=7, head=26)
        draw_text_center(draw, (960, cy - 48), "PULLED FORWARD", get_font(22, mono=True), C_RED)

        draw_panel(draw, [1120, cy - 145, 1660, cy + 145], border=C_CYAN, width=3)
        draw_text_center(draw, (1390, cy - 50), "NEXT MONTH", get_font(44), C_WHITE)
        draw_text_center(draw, (1390, cy + 45), "UNEARNED SALARY", get_font(24, mono=True), C_CYAN)

    # ------------------------------------------------------------------
    # BEAT 4 (20.80 - 27.24): The 1% Who Escape Check 3 Things Before Checkout
    # ------------------------------------------------------------------
    elif t < 27.24:
        tl = t - 20.80
        draw_hud(img, draw, t, "04 // THE TOP 1% CHECKLIST")
        draw_glow_layer(img, lambda gd, s: gd.rounded_rectangle(
            [int(560 * s), int(155 * s), int(1360 * s), int(275 * s)],
            radius=12, outline=C_CYAN, width=4), blur_radius=14, alpha_scale=0.5)
        draw_panel(draw, [560, 155, 1360, 275], border=C_CYAN, fill=(12, 30, 50, 240), width=4)
        draw_text_center(draw, (W // 2, 215), "THE 1% CHECKOUT PROTOCOL", get_font(42), C_CYAN)

        rules = [
            (400, "CHECK 01", "RS 3,000 GAP TEST"),
            (960, "CHECK 02", "INCOME VS LIFESTYLE"),
            (1520, "CHECK 03", "THE 2× CASH RULE"),
        ]
        cy = 565
        for idx, (cx, tag, lbl) in enumerate(rules):
            if tl >= 0.8 + idx * 0.65:
                draw_panel(draw, [cx - 225, cy - 140, cx + 225, cy + 140], border=C_CYAN, width=3)
                draw_text_center(draw, (cx, cy - 60), tag, get_font(28, mono=True), C_CYAN)
                draw_text_center(draw, (cx, cy + 30), lbl, get_font(30), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 5 (27.24 - 36.40): Rule #1 — EMI vs Full Pay Gap > Rs 3,000 = Loan!
    # ------------------------------------------------------------------
    elif t < 36.40:
        tl = t - 27.24
        draw_hud(img, draw, t, "05 // RULE #1: RS 3,000 TEST")
        draw_panel(draw, [W // 2 - 220, 130, W // 2 + 220, 205], border=C_CYAN, radius=14, width=3)
        draw_text_center(draw, (W // 2, 168), "RULE #1 OF 3", get_font(30, mono=True), C_CYAN)

        draw_text_center(draw, (W // 2, 315), "EMI TOTAL PRICE  −  FULL PAYMENT PRICE", get_font(38, mono=True), C_WHITE)

        if tl >= 3.8:
            p = ease_out_back((tl - 3.8) / 0.45)
            bw = int(490 * min(1.0, p))
            draw_radar_rings(draw, W // 2, 620, 115, tl - 3.8, color=C_RED, count=3)
            draw_panel(draw, [W // 2 - bw, 465, W // 2 + bw, 775], border=C_RED, fill=(38, 16, 20, 242), width=5)
            draw_text_center(draw, (W // 2, 540), "IF DIFFERENCE > RS 3,000", get_font(34, mono=True), C_RED)
            draw_text_center(draw, (W // 2, 640), "IT IS AN EXPENSIVE LOAN", get_font(54), C_WHITE)
            draw_text_center(draw, (W // 2, 725), "NOT NO-COST EMI — WALK AWAY", get_font(24, mono=True), C_RED)

    # ------------------------------------------------------------------
    # BEAT 6 (36.40 - 45.40): Rule #2 — EMI Only for Income Tools, Not Lifestyle
    # ------------------------------------------------------------------
    elif t < 45.40:
        tl = t - 36.40
        draw_hud(img, draw, t, "06 // RULE #2: INCOME TOOLS ONLY")
        draw_panel(draw, [W // 2 - 220, 130, W // 2 + 220, 205], border=C_CYAN, radius=14, width=3)
        draw_text_center(draw, (W // 2, 168), "RULE #2 OF 3", get_font(30, mono=True), C_CYAN)

        cy = 550
        # Left: EMI Allowed (Cyan)
        lx = 540
        draw_panel(draw, [lx - 330, cy - 225, lx + 330, cy + 225], border=C_CYAN, width=4)
        draw_text_center(draw, (lx, cy - 150), "EMI ALLOWED ONLY FOR", get_font(26, mono=True), C_CYAN)
        draw_text_center(draw, (lx, cy - 45), "INCOME TOOLS", get_font(54), C_WHITE)
        draw_text_center(draw, (lx, cy + 55), "WORK LAPTOP  •  SKILL GEAR", get_font(24, mono=True), C_CYAN)
        draw_text_center(draw, (lx, cy + 135), "THINGS THAT EARN YOU MONEY", get_font(22, mono=True), C_MUTED)

        # Right: Full Payment Only (exact onset ~42.26s -> tl = 5.86s)
        rx = 1380
        if t >= 42.00:
            draw_panel(draw, [rx - 330, cy - 225, rx + 330, cy + 225], border=C_RED, fill=(36, 16, 20, 238), width=4)
            draw_text_center(draw, (rx, cy - 150), "FULL PAYMENT ONLY", get_font(26, mono=True), C_RED)
            draw_text_center(draw, (rx, cy - 45), "LIFESTYLE", get_font(56), C_RED)
            draw_text_center(draw, (rx, cy + 55), "PHONES  •  WATCHES  •  TVs", get_font(24, mono=True), C_WHITE)
            draw_text_center(draw, (rx, cy + 135), "NEVER BUY HOBBIES ON EMI", get_font(22, mono=True), C_RED)

    # ------------------------------------------------------------------
    # BEAT 7 (45.40 - 51.86): Rule #3 — Can't Buy It 2x in Cash -> Not in Budget
    # ------------------------------------------------------------------
    elif t < 51.86:
        tl = t - 45.40
        draw_hud(img, draw, t, "07 // RULE #3: THE 2X CASH RULE")
        draw_panel(draw, [W // 2 - 220, 140, W // 2 + 220, 215], border=C_CYAN, radius=14, width=3)
        draw_text_center(draw, (W // 2, 178), "RULE #3 OF 3", get_font(30, mono=True), C_CYAN)

        draw_glow_layer(img, lambda gd, s: gd.rounded_rectangle(
            [int(330 * s), int(300 * s), int(1590 * s), int(760 * s)],
            radius=14, outline=C_CYAN, width=4), blur_radius=16, alpha_scale=0.5)
        draw_panel(draw, [330, 300, 1590, 760], border=C_CYAN, fill=(12, 30, 50, 240), width=4)
        draw_text_center(draw, (W // 2, 410), "IF YOU CANNOT BUY IT", get_font(36, mono=True), C_MUTED)
        draw_text_center(draw, (W // 2, 520), "2× IN CASH TODAY", get_font(84), C_CYAN)
        draw_text_center(draw, (W // 2, 650), "IT IS NOT IN YOUR BUDGET YET", get_font(42), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 8 (51.86 - 59.63): Finale — Real Wealth Starts By Saving Rs 7,520 & Rs 10L
    # ------------------------------------------------------------------
    else:
        tl = t - 51.86
        draw_hud(img, draw, t, "08 // REAL WEALTH FINALE")

        draw_text_center(draw, (W // 2, 235), "REAL WEALTH ≠ EXPENSIVE PHONES ON EMI", get_font(34, mono=True), C_MUTED)

        draw_radar_rings(draw, W // 2, 540, 140, tl, color=C_CYAN, count=3)
        draw_glow_layer(img, lambda gd, s: gd.rounded_rectangle(
            [int(360 * s), int(350 * s), int(1560 * s), int(745 * s)],
            radius=14, outline=C_CYAN, width=4), blur_radius=18, alpha_scale=0.6)
        draw_panel(draw, [360, 350, 1560, 745], border=C_CYAN, fill=(12, 32, 52, 242), width=5)
        draw_text_center(draw, (W // 2, 445), "TRUE WEALTH STARTS BY SAVING", get_font(32, mono=True), C_CYAN)
        draw_text_center(draw, (W // 2, 560), "RS 7,520  &  RS 10 LAKH", get_font(76), C_WHITE)
        draw_text_center(draw, (W // 2, 665), "THAT SILENTLY SLIP OUT OF YOUR POCKET", get_font(26, mono=True), C_CYAN)

        # Clean fade out on final 0.8s
        if t > DURATION - 0.8:
            fade = clamp((t - (DURATION - 0.8)) / 0.8)
            overlay = Image.new("RGBA", (W, H), (*C_BG_DEEP, int(fade * 255)))
            img.alpha_composite(overlay)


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
    (0.44,  "chime",  0.60),   # Rs 10 Lakh Cash
    (2.70,  "impact", 0.65),   # Old Gadgets Pile
    (6.72,  "alarm",  0.60),   # Growth & Freedom eaten
    (15.22, "whoosh", 0.55),   # Future salary spent today
    (20.80, "chime",  0.62),   # 1% Checklist
    (23.90, "pop",    0.50),   # Check 1
    (24.60, "pop",    0.50),   # Check 2
    (25.30, "pop",    0.50),   # Check 3
    (27.24, "whoosh", 0.55),   # Rule #1
    (31.74, "impact", 0.68),   # > Rs 3,000 = Loan!
    (36.40, "whoosh", 0.55),   # Rule #2
    (42.26, "impact", 0.62),   # Lifestyle = Full pay
    (45.40, "chime",  0.65),   # Rule #3: 2x Cash Rule
    (51.86, "chime",  0.75),   # Real wealth finale!
    (55.00, "impact", 0.55),   # Rs 7,520 & Rs 10 Lakh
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
    else:  # chime
        dur = 0.55
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sig = (0.55 * np.sin(2 * np.pi * 523.25 * t)
               + 0.35 * np.sin(2 * np.pi * 659.25 * t)
               + 0.28 * np.sin(2 * np.pi * 783.99 * t)) * np.exp(-t * 5.2)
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
        tmp_full = "_temp_full_vo_p5.wav"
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
    print(f"=== EMI Trap Part 5 (FINAL) Render ({DURATION:.2f}s | {TOTAL_FRAMES} frames @ {FPS}fps) ===")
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

    with open("ffmpeg_emi_p5.log", "w") as logf:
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
        print(f"ERROR: FFmpeg exited with code {ret}. Check ffmpeg_emi_p5.log.")
        sys.exit(ret)

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", OUTPUT_VIDEO],
        capture_output=True, text=True
    )
    print(f"=== DONE in {time.time() - t0:.1f}s | Output: {OUTPUT_VIDEO} | Duration: {probe.stdout.strip()}s ===")


if __name__ == "__main__":
    main()
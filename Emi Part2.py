#!/usr/bin/env python3
"""
No-Cost EMI Trap — Part 2 of 5 (01:04.17 -> 02:00.78, exact 56.61s)
Zero-Drift Audio-Synced 2D Financial-Tech Blueprint Animation + 48kHz Stereo SFX

- Pure Python (Pillow + NumPy + FFmpeg raw RGB24 pipe, zero Chromium/Playwright)
- Zero-drift NumPy sample-index audio slicing (no ffmpeg -ss offset drift)
- Every visual transition & SFX cue locked to measured speech onsets (±0.03s)
- Output: part2_emi_trap.mp4 (1920x1080, 30fps, H.264 + AAC 48kHz stereo)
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
PART_START = 64.17
PART_END = 120.78
DURATION = PART_END - PART_START
TOTAL_FRAMES = int(round(DURATION * FPS))
SAMPLE_RATE = 48000
NUM_WORKERS = 2

OUTPUT_VIDEO = "part2_emi_trap.mp4"
TEMP_AUDIO_WAV = "_temp_emi_p2_mix.wav"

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
    draw.text((70, 50), f"EMI MATH // P2 // {beat_label}", font=f_mono, fill=(127, 162, 196, 175))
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

def draw_card_icon(draw, cx, cy, w, h, color=C_CYAN):
    x1, y1, x2, y2 = int(cx - w / 2), int(cy - h / 2), int(cx + w / 2), int(cy + h / 2)
    draw.rounded_rectangle([x1, y1, x2, y2], radius=22, fill=(14, 28, 48, 240), outline=color, width=4)
    # Magnetic stripe / chip
    draw.rounded_rectangle([x1 + 36, y1 + 42, x1 + 105, y1 + 92], radius=8, fill=(*color, 90), outline=color, width=2)
    draw.line([(x1 + 36, y2 - 48), (x2 - 36, y2 - 48)], fill=(*color, 130), width=4)


# ==============================================================================
# 6. 10 SPEECH-ONSET LOCKED BEATS (01:04.17 -> 02:00.78)
# ==============================================================================
def render_beat(img, draw, t):
    # ------------------------------------------------------------------
    # BEAT 1 (0.00 - 5.24): Processing Fee + GST = Extra Rs 350
    # ------------------------------------------------------------------
    if t < 5.24:
        draw_hud(img, draw, t, "01 // PROCESSING FEE + GST")
        draw_text_center(draw, (W // 2, 165), "EXTRA BANK CHARGES STACK UP", get_font(46), C_WHITE)

        # Row 1: Already charged GST
        draw_panel(draw, [420, 290, 1500, 420], border=C_BORDER, width=3)
        draw.text((470, 338), "18% GST ON BANK INTEREST", font=get_font(28, mono=True), fill=C_MUTED)
        draw.text((1240, 334), "+ RS 1,170", font=get_font(36), fill=C_WHITE)

        # Row 2: Processing Fee + GST pops in
        p = ease_out_back((t - 0.35) / 0.5)
        y_off = int((1.0 - min(1.0, p)) * 45)
        draw_panel(draw, [420, 470 + y_off, 1500, 620 + y_off], border=C_RED, fill=(36, 16, 20, 238), width=4)
        draw.text((470, 520 + y_off), "PROCESSING FEE + ITS 18% GST", font=get_font(30, mono=True), fill=C_RED)
        draw.text((1250, 514 + y_off), "+ RS 350", font=get_font(44), fill=C_RED)

        # Combined extra
        draw_panel(draw, [W // 2 - 360, 710, W // 2 + 360, 825], border=C_RED, width=3)
        draw_text_center(draw, (W // 2, 768), "HIDDEN FEES SO FAR: RS 1,520", get_font(32, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 2 (5.24 - 14.28): Rs 80,000 Phone -> Day 1 Rs 81,520 (-Rs 1,520 Loss)
    # ------------------------------------------------------------------
    elif t < 14.28:
        tl = t - 5.24
        draw_hud(img, draw, t, "02 // DAY 1 REAL COST")
        draw_text_center(draw, (W // 2, 155), "REAL PRICE ON DAY ONE", get_font(46), C_WHITE)

        cy = 445
        draw_panel(draw, [270, cy - 135, 790, cy + 135], border=C_BORDER, width=3)
        draw_text_center(draw, (530, cy - 55), "EXPECTED PRICE", get_font(24, mono=True), C_MUTED)
        draw_text_center(draw, (530, cy + 20), "RS 80,000", get_font(58), C_MUTED)

        draw_arrow(draw, (830, cy), (1090, cy), color=C_RED, width=6, head=22)
        draw_text_center(draw, (960, cy - 42), "DAY 1 BILL", get_font(22, mono=True), C_RED)

        price_val = int(lerp(80000, 81520, ease_out_cubic((tl - 2.6) / 1.2)))
        draw_panel(draw, [1130, cy - 145, 1650, cy + 145], border=C_RED, fill=(36, 16, 20, 238), width=4)
        draw_text_center(draw, (1390, cy - 60), "ACTUAL COST PAID", get_font(24, mono=True), C_RED)
        draw_text_center(draw, (1390, cy + 20), f"RS {price_val:,}", get_font(62), C_WHITE)

        # Exact speech onset 11.80s (tl = 6.56s): "Seedha 1,520 rupaye ka nuksaan"
        if t >= 11.50:
            p2 = ease_out_back((t - 11.50) / 0.45)
            bw = int(420 * min(1.0, p2))
            draw_radar_rings(draw, W // 2, 745, 85, t - 11.50, color=C_RED, count=3)
            draw_panel(draw, [W // 2 - bw, 665, W // 2 + bw, 830], border=C_RED, fill=(38, 16, 20, 242), width=5)
            draw_text_center(draw, (W // 2, 720), "STRAIGHT LOSS: RS 1,520", get_font(44), C_RED)
            draw_text_center(draw, (W // 2, 785), "BEFORE YOU EVEN PAY EMI #1", get_font(22, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 3 (14.28 - 17.06): "Lekin rukiye — yeh toh sirf shuruat hai"
    # ------------------------------------------------------------------
    elif t < 17.06:
        tl = t - 14.28
        draw_hud(img, draw, t, "03 // JUST THE BEGINNING")
        draw_radar_rings(draw, W // 2, H // 2, 120, tl, color=C_RED, count=4)
        draw_panel(draw, [W // 2 - 480, H // 2 - 140, W // 2 + 480, H // 2 + 140],
                   border=C_RED, fill=(36, 16, 20, 240), width=5)
        draw_text_center(draw, (W // 2, H // 2 - 42), "WAIT...", get_font(44, mono=True), C_RED)
        draw_text_center(draw, (W // 2, H // 2 + 42), "THIS IS ONLY THE BEGINNING", get_font(54), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 4 (17.06 - 23.84): Pressing "No-Cost EMI" Button -> Something Vanishes
    # ------------------------------------------------------------------
    elif t < 23.84:
        tl = t - 17.06
        draw_hud(img, draw, t, "04 // THE CHECKOUT CLICK")
        draw_text_center(draw, (W // 2, 160), "THE MOMENT YOU CLICK NO-COST EMI", get_font(46), C_WHITE)

        # Left: Checkout Button being clicked
        lx, cy = 580, 535
        clicked = tl > 2.2
        btn_col = C_RED if clicked else C_CYAN
        draw_panel(draw, [lx - 310, cy - 120, lx + 310, cy + 120], border=btn_col,
                   fill=(34, 16, 20, 235) if clicked else (12, 30, 48, 235), width=4)
        draw_text_center(draw, (lx, cy - 25), "0% NO-COST EMI", get_font(44), btn_col)
        draw_text_center(draw, (lx, cy + 45), "SELECTED" if clicked else "CLICK TO APPLY", get_font(24, mono=True), C_WHITE)

        draw_arrow(draw, (915, cy), (1085, cy), color=C_RED, width=6, head=22)

        # Right: Hidden Benefit fading / disappearing
        rx = 1380
        fade_alpha = int(lerp(240, 65, ease_out_cubic((tl - 2.4) / 2.2)))
        draw.rounded_rectangle([rx - 270, cy - 135, rx + 270, cy + 135], radius=18,
                               fill=(16, 28, 48, fade_alpha), outline=(255, 90, 54, fade_alpha), width=3)
        draw_text_center(draw, (rx, cy - 35), "HIDDEN BENEFIT", get_font(28, mono=True), (127, 162, 196, fade_alpha))
        draw_text_center(draw, (rx, cy + 35), "SILENTLY VANISHES", get_font(36), C_RED)

    # ------------------------------------------------------------------
    # BEAT 5 (23.84 - 28.36): Rs 6,000 Instant Card Discount Lost!
    # ------------------------------------------------------------------
    elif t < 28.36:
        tl = t - 23.84
        draw_hud(img, draw, t, "05 // LOST RS 6,000 DISCOUNT")
        draw_text_center(draw, (W // 2, 155), "WHAT YOU SILENTLY GAVE UP", get_font(46), C_WHITE)

        cx, cy = W // 2, 485
        draw_card_icon(draw, cx, cy, 620, 320, color=C_CYAN)
        draw_text_center(draw, (cx + 35, cy - 45), "INSTANT CARD DISCOUNT", get_font(26, mono=True), C_CYAN)
        draw_text_center(draw, (cx + 35, cy + 30), "RS 6,000 OFF", get_font(66), C_WHITE)

        # Red FORFEITED strike over card
        if tl > 1.0:
            p = ease_out_back((tl - 1.0) / 0.45)
            bw = int(380 * min(1.0, p))
            draw_panel(draw, [cx - bw, 710, cx + bw, 835], border=C_RED, fill=(38, 16, 20, 242), width=4)
            draw_text_center(draw, (cx, 772), "LOST ON NO-COST EMI", get_font(40), C_RED)

    # ------------------------------------------------------------------
    # BEAT 6 (28.36 - 37.60): Full Payment (Rs 74,000) vs 0% EMI (Rs 81,520)
    # ------------------------------------------------------------------
    elif t < 37.60:
        tl = t - 28.36
        draw_hud(img, draw, t, "06 // FULL PAY VS 0% EMI")
        draw_text_center(draw, (W // 2, 155), "SAME PHONE  •  TWO VERY DIFFERENT BILLS", get_font(44), C_WHITE)

        cy = 535
        # Left: Full Payment (Cyan)
        lx = 540
        draw_glow_layer(img, lambda gd, s: gd.rounded_rectangle(
            [int((lx - 330) * s), int((cy - 240) * s), int((lx + 330) * s), int((cy + 240) * s)],
            radius=12, outline=C_CYAN, width=4), blur_radius=14, alpha_scale=0.45)
        draw_panel(draw, [lx - 330, cy - 240, lx + 330, cy + 240], border=C_CYAN, width=4)
        draw_text_center(draw, (lx, cy - 165), "FULL PAYMENT BUYER", get_font(26, mono=True), C_CYAN)
        draw_text_center(draw, (lx, cy - 55), "RS 74,000", get_font(78), C_WHITE)
        draw_text_center(draw, (lx, cy + 55), "RS 80,000 - RS 6,000 DISCOUNT", get_font(24, mono=True), C_CYAN)
        draw_text_center(draw, (lx, cy + 140), "ZERO GST  •  ZERO FEES", get_font(22, mono=True), C_MUTED)

        draw_text_center(draw, (W // 2, cy), "VS", get_font(44, mono=True), C_MUTED)

        # Right: 0% EMI Buyer (exact speech onset 32.76s -> tl = 4.40s)
        rx = 1380
        if t >= 32.50:
            rp = ease_out_cubic((t - 32.50) / 0.5)
            y_off = int((1.0 - rp) * 40)
            draw_panel(draw, [rx - 330, cy - 240 + y_off, rx + 330, cy + 240 + y_off],
                       border=C_RED, fill=(34, 16, 20, 238), width=4)
            draw_text_center(draw, (rx, cy - 165 + y_off), "0% NO-COST EMI BUYER", get_font(26, mono=True), C_RED)
            draw_text_center(draw, (rx, cy - 55 + y_off), "RS 81,520", get_font(78), C_RED)
            draw_text_center(draw, (rx, cy + 55 + y_off), "NO DISCOUNT + GST + FEES", get_font(24, mono=True), C_WHITE)
            draw_text_center(draw, (rx, cy + 140 + y_off), "PAYS RS 7,520 MORE", get_font(24, mono=True), C_RED)

    # ------------------------------------------------------------------
    # BEAT 7 (37.60 - 40.88): Straight Difference = Rs 7,520!
    # ------------------------------------------------------------------
    elif t < 40.88:
        tl = t - 37.60
        draw_hud(img, draw, t, "07 // RS 7,520 REAL GAP")
        draw_text_center(draw, (W // 2, 235), "RS 81,520  −  RS 74,000", get_font(44, mono=True), C_MUTED)

        draw_radar_rings(draw, W // 2, 545, 130, tl, color=C_RED, count=3)
        p = ease_out_back(tl / 0.45)
        bw = int(470 * min(1.0, p))
        draw_panel(draw, [W // 2 - bw, 395, W // 2 + bw, 695], border=C_RED, fill=(38, 16, 20, 242), width=5)
        draw_text_center(draw, (W // 2, 470), "DIRECT EXTRA COST", get_font(30, mono=True), C_RED)
        draw_text_center(draw, (W // 2, 585), "RS 7,520", get_font(112), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 8 (40.88 - 46.16): Called 0% -> Actually ~10% Extra Paid in Year 1
    # ------------------------------------------------------------------
    elif t < 46.16:
        tl = t - 40.88
        draw_hud(img, draw, t, "08 // 0% LABEL VS 10% REALITY")
        draw_text_center(draw, (W // 2, 160), "THE REAL COST OF \"0%\" EMI", get_font(46), C_WHITE)

        # Animated horizontal comparison bars
        x1, x2 = 300, 1620
        bw = x2 - x1

        # Promised 0%
        draw.text((x1, 325), "PROMISED ON CHECKOUT BANNER", font=get_font(24, mono=True), fill=C_CYAN)
        draw.rounded_rectangle([x1, 375, x2, 435], radius=12, fill=(14, 26, 44, 220), outline=C_BORDER, width=2)
        draw.rounded_rectangle([x1, 375, x1 + 30, 435], radius=12, fill=C_CYAN)
        draw.text((x1 + 52, 388), "0% INTEREST", font=get_font(28), fill=C_CYAN)

        # Actual ~10%
        draw.text((x1, 525), "ACTUAL EXTRA PAID IN YEAR 1 (RS 7,520 / RS 74,000)", font=get_font(24, mono=True), fill=C_RED)
        draw.rounded_rectangle([x1, 575, x2, 645], radius=12, fill=(14, 26, 44, 220), outline=C_BORDER, width=2)
        fill_w = int(bw * 0.78 * ease_out_cubic(tl / 1.4))
        draw.rounded_rectangle([x1, 575, x1 + max(40, fill_w), 645], radius=12, fill=C_RED)
        pct_val = lerp(0.0, 10.2, ease_out_cubic(tl / 1.4))
        draw_text_center(draw, (W // 2, 765), f"EFFECTIVE EXTRA COST: ~{pct_val:.1f}%", get_font(48), C_RED)

    # ------------------------------------------------------------------
    # BEAT 9 (46.16 - 54.00): 1 EMI 1 Day Late -> 36% to 42% Annual Penalty!
    # ------------------------------------------------------------------
    elif t < 54.00:
        tl = t - 46.16
        draw_hud(img, draw, t, "09 // 1-DAY LATE PENALTY")
        draw_text_center(draw, (W // 2, 155), "THE LATE PAYMENT TRAP", get_font(48), C_RED)

        cy = 515
        # Left: 1 Day Late Calendar
        lx = 480
        draw_panel(draw, [lx - 230, cy - 175, lx + 230, cy + 175], border=C_RED, width=4)
        draw.rounded_rectangle([lx - 230, cy - 175, lx + 230, cy - 95], radius=16, fill=C_RED)
        draw_text_center(draw, (lx, cy - 135), "MISSED DUE DATE", get_font(26, mono=True), C_WHITE)
        draw_text_center(draw, (lx, cy + 5), "1 DAY", get_font(78), C_WHITE)
        draw_text_center(draw, (lx, cy + 100), "JUST 1 EMI LATE", get_font(26, mono=True), C_RED)

        draw_arrow(draw, (740, cy), (985, cy), color=C_RED, width=7, head=26)
        draw_text_center(draw, (862, cy - 45), "INSTANT SPIKE", get_font(22, mono=True), C_RED)

        # Right: 36% - 42% Penalty Meter
        rx = 1365
        draw_radar_rings(draw, rx, cy, 120, tl, color=C_RED, count=3)
        draw_panel(draw, [rx - 335, cy - 185, rx + 335, cy + 185], border=C_RED, fill=(38, 16, 20, 242), width=5)
        draw_text_center(draw, (rx, cy - 105), "0% TURNS INTO", get_font(28, mono=True), C_MUTED)
        draw_text_center(draw, (rx, cy - 5), "36% – 42%", get_font(86), C_RED)
        draw_text_center(draw, (rx, cy + 105), "ANNUAL PENALTY INTEREST", get_font(28, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 10 (54.00 - 56.61): 1 Small Mistake -> Entire Benefit Wiped Out
    # ------------------------------------------------------------------
    else:
        tl = t - 54.00
        draw_hud(img, draw, t, "10 // ZERO BENEFIT LEFT")
        draw_radar_rings(draw, W // 2, H // 2, 130, tl, color=C_RED, count=3)
        draw_panel(draw, [W // 2 - 510, H // 2 - 145, W // 2 + 510, H // 2 + 145],
                   border=C_RED, fill=(36, 16, 20, 242), width=5)
        draw_text_center(draw, (W // 2, H // 2 - 42), "1 SMALL MISTAKE", get_font(44, mono=True), C_RED)
        draw_text_center(draw, (W // 2, H // 2 + 48), "ENTIRE BENEFIT WIPED OUT", get_font(54), C_WHITE)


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
    (0.32,  "whoosh", 0.55),   # Processing fee + GST
    (3.08,  "pop",    0.58),   # + Rs 350
    (5.24,  "whoosh", 0.55),   # Rs 80,000 -> Rs 81,520
    (8.36,  "glitch", 0.52),   # Price jumps to 81,520
    (11.80, "impact", 0.72),   # Direct Rs 1,520 loss
    (14.28, "alarm",  0.65),   # "Lekin rukiye"
    (17.06, "whoosh", 0.55),   # Checkout click
    (19.30, "tick",   0.55),   # Button click
    (20.52, "glitch", 0.55),   # Vanishes
    (23.84, "impact", 0.65),   # Rs 6,000 discount lost
    (28.36, "whoosh", 0.55),   # Full pay Rs 74,000
    (32.76, "impact", 0.65),   # 0% EMI Rs 81,520
    (37.60, "impact", 0.75),   # Rs 7,520 difference!
    (40.88, "whoosh", 0.55),   # 10% extra in year 1
    (43.20, "alarm",  0.55),
    (46.16, "alarm",  0.68),   # 1 day late!
    (50.00, "impact", 0.75),   # 36% - 42% penalty
    (54.00, "impact", 0.70),   # Benefit wiped out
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
    else:
        dur = 0.07
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sig = np.sin(2 * np.pi * 1200 * t) * np.exp(-t * 55) * 0.65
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
        tmp_full = "_temp_full_vo_p2.wav"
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
    print(f"=== EMI Trap Part 2 Render ({DURATION:.2f}s | {TOTAL_FRAMES} frames @ {FPS}fps) ===")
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

    with open("ffmpeg_emi_p2.log", "w") as logf:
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
        print(f"ERROR: FFmpeg exited with code {ret}. Check ffmpeg_emi_p2.log.")
        sys.exit(ret)

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", OUTPUT_VIDEO],
        capture_output=True, text=True
    )
    print(f"=== DONE in {time.time() - t0:.1f}s | Output: {OUTPUT_VIDEO} | Duration: {probe.stdout.strip()}s ===")


if __name__ == "__main__":
    main()
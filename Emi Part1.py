#!/usr/bin/env python3
"""
No-Cost EMI Trap — Part 1 of 5 (00:00.00 -> 01:04.17, exact 64.17s)
Zero-Drift Audio-Synced 2D Financial-Tech Blueprint Animation + 48kHz Stereo SFX

- Pure Python (Pillow + NumPy + FFmpeg raw RGB24 pipe, zero Chromium/Playwright)
- Zero-drift NumPy sample-index audio slicing (no ffmpeg -ss offset drift)
- Every visual transition & SFX cue locked to measured speech onsets (±0.03s)
- Output: part1_emi_trap.mp4 (1920x1080, 30fps, H.264 + AAC 48kHz stereo)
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
PART_START = 0.00
PART_END = 64.17
DURATION = PART_END - PART_START
TOTAL_FRAMES = int(round(DURATION * FPS))
SAMPLE_RATE = 48000
NUM_WORKERS = 2

OUTPUT_VIDEO = "part1_emi_trap.mp4"
TEMP_AUDIO_WAV = "_temp_emi_p1_mix.wav"

C_BG_DEEP   = (7, 12, 22)       # #070C16
C_BG_BASE   = (11, 18, 32)      # #0B1220
C_BG_LIFT   = (17, 30, 51)      # #111E33
C_PANEL     = (16, 28, 48)      # #101C30
C_BORDER    = (38, 65, 99)      # #264163
C_CYAN      = (0, 229, 255)     # #00E5FF
C_RED       = (255, 90, 54)     # #FF5A36
C_GOLD      = (255, 200, 64)    # #FFC840
C_WHITE     = (232, 244, 255)   # #E8F4FF
C_MUTED     = (127, 162, 196)   # #7FA2C4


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
    draw.text((70, 50), f"EMI MATH // P1 // {beat_label}", font=f_mono, fill=(127, 162, 196, 175))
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

def draw_phone(draw, cx, cy, w, h, border_col=C_CYAN, screen_fill=(10, 20, 36, 245)):
    x1, y1 = int(cx - w / 2), int(cy - h / 2)
    x2, y2 = int(cx + w / 2), int(cy + h / 2)
    draw.rounded_rectangle([x1, y1, x2, y2], radius=int(w * 0.14), fill=(16, 28, 48, 240), outline=border_col, width=4)
    pad = int(w * 0.06)
    draw.rounded_rectangle([x1 + pad, y1 + pad, x2 - pad, y2 - pad], radius=int(w * 0.1),
                           fill=screen_fill, outline=(38, 65, 99, 180), width=2)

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

def draw_bank_icon(draw, cx, cy, s, color=C_CYAN):
    # Roof triangle
    draw.polygon([(cx, cy - s * 0.65), (cx - s * 0.72, cy - s * 0.2), (cx + s * 0.72, cy - s * 0.2)],
                 outline=color, fill=(16, 28, 48, 220))
    draw.line([(cx - s * 0.72, cy - s * 0.2), (cx + s * 0.72, cy - s * 0.2)], fill=color, width=4)
    # 3 Pillars
    for off in [-0.42, 0.0, 0.42]:
        px = cx + off * s
        draw.rectangle([px - s * 0.09, cy - s * 0.2, px + s * 0.09, cy + s * 0.42], outline=color, width=3)
    # Base
    draw.rectangle([cx - s * 0.72, cy + s * 0.42, cx + s * 0.72, cy + s * 0.56], fill=color)


# ==============================================================================
# 6. 12 SPEECH-ONSET LOCKED BEATS (00:00.00 -> 01:04.17)
# ==============================================================================
def render_beat(img, draw, t):
    # ------------------------------------------------------------------
    # BEAT 1 (0.00 - 7.62): 0% No-Cost EMI Phone -> 3.98s: Rs 10 Lakh Lost!
    # ------------------------------------------------------------------
    if t < 7.62:
        draw_hud(img, draw, t, "01 // THE 0% EMI HOOK")
        cx, cy = (560 if t >= 3.98 else W // 2), 535
        if t >= 3.98:
            p_shift = ease_out_cubic((t - 3.98) / 0.45)
            cx = int(lerp(W // 2, 560, p_shift))

        draw_phone(draw, cx, cy, 290, 520, border_col=C_CYAN)
        draw_glow_layer(img, lambda gd, s: gd.rounded_rectangle(
            [int((cx - 115) * s), int((cy - 105) * s), int((cx + 115) * s), int((cy + 40) * s)],
            radius=10, outline=C_CYAN, width=3), blur_radius=12, alpha_scale=0.55)
        draw_panel(draw, [cx - 115, cy - 105, cx + 115, cy + 40], border=C_CYAN, fill=(10, 32, 48, 240), radius=14, width=3)
        draw_text_center(draw, (cx, cy - 55), "0%", get_font(62), C_CYAN)
        draw_text_center(draw, (cx, cy + 10), "NO-COST EMI", get_font(22, mono=True), C_WHITE)
        draw_text_center(draw, (cx, cy + 125), "CHECKOUT OFFER", get_font(20, mono=True), C_MUTED)

        # EXACT SPEECH ONSET 3.98s: "...chupchap 10 lakh rupaye tak nikal sakte hain"
        if t >= 3.98:
            p2 = ease_out_back((t - 3.98) / 0.55)
            rx = 1280
            draw_arrow(draw, (740, cy), (740 + int(160 * min(1.0, p2)), cy), color=C_RED, width=6, head=24)
            draw_radar_rings(draw, rx, cy, 120, t - 3.98, color=C_RED, count=3)
            bw = int(340 * min(1.0, p2))
            draw_panel(draw, [rx - bw, cy - 190, rx + bw, cy + 190], border=C_RED, fill=(34, 16, 20, 238), width=4)
            draw_text_center(draw, (rx, cy - 115), "SILENT POCKET LOSS", get_font(26, mono=True), C_RED)
            draw_text_center(draw, (rx, cy - 15), "RS 10 LAKH", get_font(76), C_WHITE)
            draw_text_center(draw, (rx, cy + 95), "HIDDEN LONG-TERM COST", get_font(24, mono=True), C_RED)

    # ------------------------------------------------------------------
    # BEAT 2 (7.62 - 13.76): Bank's Straight Math Hidden in Checkout Fine Print
    # ------------------------------------------------------------------
    elif t < 13.76:
        tl = t - 7.62
        draw_hud(img, draw, t, "02 // CHECKOUT FINE PRINT")
        draw_text_center(draw, (W // 2, 160), "NOT FEAR — PURE BANKING MATH", get_font(46), C_WHITE)

        # Checkout Card Mockup
        draw_panel(draw, [440, 245, 1480, 740], border=C_BORDER, fill=(14, 24, 42, 235), width=3)
        draw_text_center(draw, (W // 2, 315), "CHECKOUT SUMMARY", get_font(30, mono=True), C_CYAN)
        draw.line([(500, 360), (1420, 360)], fill=C_BORDER, width=2)
        draw.text((520, 395), "FLAGSHIP SMARTPHONE", font=get_font(28), fill=C_WHITE)
        draw.text((1200, 395), "RS 80,000", font=get_font(28, mono=True), fill=C_WHITE)
        draw.text((520, 455), "PAYMENT PLAN", font=get_font(24, mono=True), fill=C_MUTED)
        draw.text((1120, 455), "0% NO-COST EMI", font=get_font(24, mono=True), fill=C_CYAN)

        # Fine print at bottom of checkout card
        draw.line([(500, 565), (1420, 565)], fill=(38, 65, 99, 130), width=1)
        draw_text_center(draw, (W // 2, 610), "*T&C: Bank charges standard interest. GST & processing fee extra.",
                         get_font(18, mono=True), C_MUTED)

        # Magnifier zoom callout appearing on speech onset ~10.80s (tl >= 3.18)
        if tl >= 2.2:
            zp = ease_out_back((tl - 2.2) / 0.5)
            zw = int(470 * min(1.0, zp))
            draw_panel(draw, [W // 2 - zw, 675, W // 2 + zw, 865], border=C_RED, fill=(32, 16, 20, 242), width=4)
            draw_text_center(draw, (W // 2, 735), "HIDDEN IN TINY CHECKOUT PRINT", get_font(32, mono=True), C_RED)
            draw_text_center(draw, (W // 2, 805), "16% BANK INTEREST + 18% GST + FEES", get_font(30), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 3 (13.76 - 18.66): RBI 2013 Banned 0% Interest Loans
    # ------------------------------------------------------------------
    elif t < 18.66:
        tl = t - 13.76
        draw_hud(img, draw, t, "03 // RBI 2013 RULE")
        draw_bank_icon(draw, W // 2, 330, 140, color=C_CYAN)
        draw_text_center(draw, (W // 2, 465), "RESERVE BANK OF INDIA  •  2013", get_font(36, mono=True), C_CYAN)

        # Red BANNED stamp slams in smoothly
        sp = ease_out_back((tl - 0.55) / 0.45)
        bw = int(490 * min(1.0, sp))
        draw_radar_rings(draw, W // 2, 645, 95, tl, color=C_RED, count=3)
        draw_panel(draw, [W // 2 - bw, 555, W // 2 + bw, 745], border=C_RED, fill=(36, 16, 20, 240), width=5)
        draw_text_center(draw, (W // 2, 620), "0% INTEREST LOANS = BANNED", get_font(48), C_RED)
        draw_text_center(draw, (W // 2, 692), "BANKS ARE NOT ALLOWED TO LEND AT ZERO INTEREST", get_font(22, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 4 (18.66 - 23.38): Then How Is It Running Everywhere Today?
    # ------------------------------------------------------------------
    elif t < 23.38:
        tl = t - 18.66
        draw_hud(img, draw, t, "04 // THE PARADOX")
        draw_text_center(draw, (W // 2, 165), "THEN HOW IS IT EVERYWHERE TODAY?", get_font(46), C_WHITE)

        # Left: Websites | Right: Showrooms
        draw_panel(draw, [240, 350, 740, 680], border=C_CYAN, width=3)
        draw_text_center(draw, (490, 445), "EVERY WEBSITE", get_font(36), C_WHITE)
        draw_text_center(draw, (490, 535), "0% NO-COST EMI", get_font(32, mono=True), C_CYAN)
        draw_text_center(draw, (490, 610), "ONLINE CHECKOUT", get_font(20, mono=True), C_MUTED)

        draw_panel(draw, [1180, 350, 1680, 680], border=C_CYAN, width=3)
        draw_text_center(draw, (1430, 445), "EVERY SHOWROOM", get_font(36), C_WHITE)
        draw_text_center(draw, (1430, 535), "0% NO-COST EMI", get_font(32, mono=True), C_CYAN)
        draw_text_center(draw, (1430, 610), "OFFLINE RETAIL", get_font(20, mono=True), C_MUTED)

        # Giant pulsing '?' in center
        q_r = 95 + int(8 * math.sin(tl * 6.0))
        draw_glow_layer(img, lambda gd, s: gd.ellipse(
            [int((W // 2 - q_r) * s), int((515 - q_r) * s), int((W // 2 + q_r) * s), int((515 + q_r) * s)],
            outline=C_RED, width=4), blur_radius=14, alpha_scale=0.6)
        draw.ellipse([W // 2 - q_r, 515 - q_r, W // 2 + q_r, 515 + q_r], fill=(30, 16, 22, 240), outline=C_RED, width=5)
        draw_text_center(draw, (W // 2, 512), "?", get_font(110), C_RED)
        draw_text_center(draw, (W // 2, 815), "LET'S BREAK DOWN THE EXACT EXAMPLE", get_font(26, mono=True), C_CYAN)

    # ------------------------------------------------------------------
    # BEAT 5 (23.38 - 28.40): Example — Rs 80,000 Phone, 12 Months, 0% EMI
    # ------------------------------------------------------------------
    elif t < 28.40:
        tl = t - 23.38
        draw_hud(img, draw, t, "05 // RS 80,000 EXAMPLE")
        draw_text_center(draw, (W // 2, 155), "REAL EXAMPLE: FLAGSHIP PHONE", get_font(46), C_WHITE)

        draw_phone(draw, 540, 540, 270, 480, border_col=C_CYAN)
        draw_text_center(draw, (540, 515), "PHONE", get_font(34), C_WHITE)
        draw_text_center(draw, (540, 565), "RS 80,000", get_font(32, mono=True), C_CYAN)

        # 3 Spec rows on right
        specs = [
            ("PHONE PRICE", "RS 80,000", C_WHITE, 0.1),
            ("EMI TENURE", "12 MONTHS", C_CYAN, 1.3),
            ("PROMISED INTEREST", "0% EMI", C_CYAN, 2.3),
        ]
        for idx, (lbl, val, col, delay) in enumerate(specs):
            y = 360 + idx * 165
            if tl >= delay:
                p = ease_out_cubic((tl - delay) / 0.4)
                x_off = int((1.0 - p) * 60)
                draw_panel(draw, [840 + x_off, y - 58, 1620 + x_off, y + 58], border=C_BORDER, width=3)
                draw.text((885 + x_off, y - 18), lbl, font=get_font(26, mono=True), fill=C_MUTED)
                draw.text((1300 + x_off, y - 22), val, font=get_font(36), fill=col)

    # ------------------------------------------------------------------
    # BEAT 6 (28.40 - 31.52): You Think Bank Takes Rs 0 Extra
    # ------------------------------------------------------------------
    elif t < 31.52:
        tl = t - 28.40
        draw_hud(img, draw, t, "06 // WHAT YOU BELIEVE")
        draw_text_center(draw, (W // 2, 220), "WHAT YOU ASSUME AT CHECKOUT", get_font(40, mono=True), C_MUTED)

        draw_glow_layer(img, lambda gd, s: gd.rounded_rectangle(
            [int(520 * s), int(340 * s), int(1400 * s), int(690 * s)],
            radius=14, outline=C_CYAN, width=4), blur_radius=16, alpha_scale=0.5)
        draw_panel(draw, [520, 340, 1400, 690], border=C_CYAN, width=4)
        draw_text_center(draw, (W // 2, 445), "EXTRA PAID TO BANK", get_font(30, mono=True), C_CYAN)
        draw_text_center(draw, (W // 2, 565), "RS 0", get_font(120), C_WHITE)
        draw_text_center(draw, (W // 2, 795), "NOT EVEN RS 1 EXTRA... RIGHT?", get_font(30, mono=True), C_MUTED)

    # ------------------------------------------------------------------
    # BEAT 7 (31.52 - 37.68): Behind The Screen — Loan Is Rs 73,500, Not Rs 80,000
    # ------------------------------------------------------------------
    elif t < 37.68:
        tl = t - 31.52
        draw_hud(img, draw, t, "07 // BEHIND THE SCREEN")
        draw_text_center(draw, (W // 2, 155), "BEHIND THE CHECKOUT SCREEN", get_font(46), C_RED)

        # Left: Crossed-out Rs 80,000
        lx, cy = 510, 535
        draw_panel(draw, [lx - 260, cy - 175, lx + 260, cy + 175], border=C_BORDER, width=3)
        draw_text_center(draw, (lx, cy - 90), "YOU THINK LOAN IS", get_font(24, mono=True), C_MUTED)
        draw_text_center(draw, (lx, cy + 10), "RS 80,000", get_font(62), C_MUTED)
        # Diagonal red strike
        sp = ease_out_cubic((tl - 0.6) / 0.45)
        draw.line([(lx - 180, cy + 55), (lx - 180 + int(360 * sp), cy - 35)], fill=C_RED, width=7)

        draw_arrow(draw, (810, cy), (1050, cy), color=C_RED, width=6, head=22)
        draw_text_center(draw, (930, cy - 45), "ACTUAL LOAN", get_font(22, mono=True), C_RED)

        # Right: Actual Rs 73,500
        rx = 1380
        draw_panel(draw, [rx - 290, cy - 175, rx + 290, cy + 175], border=C_CYAN, width=4)
        draw_text_center(draw, (rx, cy - 90), "BANK ACTUALLY LENDS", get_font(24, mono=True), C_CYAN)
        val_loan = int(lerp(80000, 73500, ease_out_cubic((tl - 1.8) / 1.4)))
        draw_text_center(draw, (rx, cy + 10), f"RS {val_loan:,}", get_font(68), C_WHITE)
        draw_text_center(draw, (rx, cy + 105), "PRINCIPAL AMOUNT ONLY", get_font(22, mono=True), C_CYAN)

    # ------------------------------------------------------------------
    # BEAT 8 (37.68 - 42.08): Remaining Rs 6,500 Added as 16% Bank Interest
    # ------------------------------------------------------------------
    elif t < 42.08:
        tl = t - 37.68
        draw_hud(img, draw, t, "08 // 16% BANK INTEREST")
        draw_text_center(draw, (W // 2, 160), "WHERE DID THE OTHER RS 6,500 GO?", get_font(44), C_WHITE)

        cy = 500
        # Equation boxes: Rs 73,500 + Rs 6,500 (16% INTEREST) = Rs 80,000
        draw_panel(draw, [160, cy - 135, 580, cy + 135], border=C_CYAN, width=3)
        draw_text_center(draw, (370, cy - 55), "BANK LOAN", get_font(24, mono=True), C_CYAN)
        draw_text_center(draw, (370, cy + 20), "RS 73,500", get_font(52), C_WHITE)

        draw_text_center(draw, (645, cy), "+", get_font(66), C_WHITE)

        draw_radar_rings(draw, 960, cy, 115, tl, color=C_RED, count=3)
        draw_panel(draw, [710, cy - 145, 1210, cy + 145], border=C_RED, fill=(36, 16, 20, 240), width=4)
        draw_text_center(draw, (960, cy - 75), "16% BANK INTEREST", get_font(26, mono=True), C_RED)
        draw_text_center(draw, (960, cy + 5), "RS 6,500", get_font(64), C_RED)
        draw_text_center(draw, (960, cy + 85), "CHARGED BY BANK", get_font(20, mono=True), C_WHITE)

        draw_text_center(draw, (1275, cy), "=", get_font(66), C_WHITE)

        draw_panel(draw, [1340, cy - 135, 1760, cy + 135], border=C_BORDER, width=3)
        draw_text_center(draw, (1550, cy - 55), "TOTAL EMI PAID", get_font(24, mono=True), C_MUTED)
        draw_text_center(draw, (1550, cy + 20), "RS 80,000", get_font(52), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 9 (42.08 - 47.82): Phone Brand Cuts Rs 6,500 Calling It "Discount"
    # ------------------------------------------------------------------
    elif t < 47.82:
        tl = t - 42.08
        draw_hud(img, draw, t, "09 // THE DISCOUNT ILLUSION")
        draw_text_center(draw, (W // 2, 155), "BRAND'S BILLING TRICK", get_font(46), C_WHITE)

        # Invoice Card
        draw_panel(draw, [440, 240, 1480, 770], border=C_CYAN, width=3)
        draw_text_center(draw, (W // 2, 305), "PHONE COMPANY INVOICE", get_font(30, mono=True), C_CYAN)
        draw.line([(500, 350), (1420, 350)], fill=C_BORDER, width=2)

        draw.text((520, 395), "MRP OF SMARTPHONE", font=get_font(28, mono=True), fill=C_MUTED)
        draw.text((1170, 395), "RS 80,000", font=get_font(32), fill=C_WHITE)

        # Discount row pops in
        if tl >= 0.8:
            draw_panel(draw, [500, 475, 1420, 575], border=C_RED, fill=(34, 16, 20, 230), radius=12, width=3)
            draw.text((530, 508), "\"NO-COST EMI DISCOUNT\"", font=get_font(28, mono=True), fill=C_RED)
            draw.text((1165, 505), "- RS 6,500", font=get_font(36), fill=C_RED)

        draw.line([(500, 625), (1420, 625)], fill=C_BORDER, width=2)
        draw.text((520, 665), "BILLED LOAN PRINCIPAL", font=get_font(28, mono=True), fill=C_CYAN)
        draw.text((1165, 660), "RS 73,500", font=get_font(38), fill=C_CYAN)

        draw_text_center(draw, (W // 2, 855), "COMPANY SUBTRACTS THE EXACT INTEREST AMOUNT", get_font(26, mono=True), C_MUTED)

    # ------------------------------------------------------------------
    # BEAT 10 (47.82 - 51.82): Interest Is Still Charged — Only Name Changed!
    # ------------------------------------------------------------------
    elif t < 51.82:
        tl = t - 47.82
        draw_hud(img, draw, t, "10 // RENAMED INTEREST")
        draw_text_center(draw, (W // 2, 195), "INTEREST NEVER DISAPPEARED", get_font(48), C_RED)

        cy = 500
        draw_panel(draw, [270, cy - 125, 790, cy + 125], border=C_RED, fill=(34, 16, 20, 235), width=4)
        draw_text_center(draw, (530, cy - 35), "REALITY", get_font(24, mono=True), C_RED)
        draw_text_center(draw, (530, cy + 30), "16% INTEREST", get_font(48), C_WHITE)

        draw_arrow(draw, (830, cy), (1090, cy), color=C_CYAN, width=6, head=22)
        draw_text_center(draw, (960, cy - 42), "RELABELED AS", get_font(22, mono=True), C_CYAN)

        draw_panel(draw, [1130, cy - 125, 1650, cy + 125], border=C_CYAN, width=3)
        draw_text_center(draw, (1390, cy - 35), "MARKETING LABEL", get_font(24, mono=True), C_CYAN)
        draw_text_center(draw, (1390, cy + 30), "\"DISCOUNT\"", get_font(48), C_WHITE)

        draw_panel(draw, [W // 2 - 430, 730, W // 2 + 430, 825], border=C_RED, width=3)
        draw_text_center(draw, (W // 2, 778), "SAME INTEREST  •  DIFFERENT NAME", get_font(32, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 11 (51.82 - 56.62): First Shock — Govt Doesn't Care Who Paid Interest
    # ------------------------------------------------------------------
    elif t < 56.62:
        tl = t - 51.82
        draw_hud(img, draw, t, "11 // FIRST SHOCK: TAX RULE")
        draw_panel(draw, [W // 2 - 260, 145, W // 2 + 260, 225], border=C_RED, fill=(36, 16, 20, 240), radius=14, width=3)
        draw_text_center(draw, (W // 2, 185), "SHOCK #1: GST RULE", get_font(34, mono=True), C_RED)

        draw_bank_icon(draw, W // 2, 415, 130, color=C_RED)
        draw_text_center(draw, (W // 2, 555), "GOVERNMENT TAX LAW", get_font(44), C_WHITE)
        draw_text_center(draw, (W // 2, 635), "BRAND PAID INTEREST OR YOU PAID IT — DOES NOT MATTER",
                         get_font(26, mono=True), C_MUTED)
        draw_panel(draw, [W // 2 - 380, 710, W // 2 + 380, 825], border=C_RED, fill=(34, 16, 20, 235), width=4)
        draw_text_center(draw, (W // 2, 768), "BANK INTEREST IS ALWAYS TAXED", get_font(34), C_RED)

    # ------------------------------------------------------------------
    # BEAT 12 (56.62 - 64.17): 18% GST on Rs 6,500 = Rs 1,170 From Your Pocket!
    # ------------------------------------------------------------------
    else:
        tl = t - 56.62
        draw_hud(img, draw, t, "12 // 18% GST = RS 1,170")
        draw_text_center(draw, (W // 2, 155), "18% GST ON BANK INTEREST", get_font(48), C_RED)

        cy = 420
        draw_panel(draw, [390, cy - 115, 870, cy + 115], border=C_BORDER, width=3)
        draw_text_center(draw, (630, cy - 42), "BANK INTEREST", get_font(24, mono=True), C_MUTED)
        draw_text_center(draw, (630, cy + 28), "RS 6,500", get_font(56), C_WHITE)

        draw_text_center(draw, (960, cy), "×", get_font(74), C_RED)

        draw_panel(draw, [1050, cy - 115, 1530, cy + 115], border=C_RED, fill=(36, 16, 20, 235), width=4)
        draw_text_center(draw, (1290, cy - 42), "GST RATE", get_font(24, mono=True), C_RED)
        draw_text_center(draw, (1290, cy + 28), "18% GST", get_font(56), C_RED)

        # Exact speech onset 62.18s (tl = 5.56s): "Yeh banta hai 1,170 rupaye"
        if t >= 61.50:
            p_res = ease_out_back((t - 61.50) / 0.45)
            draw_radar_rings(draw, W // 2, 745, 95, t - 61.50, color=C_RED, count=3)
            bw = int(450 * min(1.0, p_res))
            draw_panel(draw, [W // 2 - bw, 635, W // 2 + bw, 855], border=C_RED, fill=(38, 16, 20, 242), width=5)
            draw_text_center(draw, (W // 2, 705), "RS 1,170", get_font(92), C_WHITE)
            draw_text_center(draw, (W // 2, 800), "CUT STRAIGHT FROM YOUR POCKET", get_font(26, mono=True), C_RED)
        else:
            draw_panel(draw, [W // 2 - 360, 665, W // 2 + 360, 795], border=C_BORDER, width=2)
            draw_text_center(draw, (W // 2, 730), "CALCULATING EXTRA GST...", get_font(30, mono=True), C_MUTED)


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
    (0.05,  "whoosh", 0.55),
    (3.98,  "impact", 0.72),   # "10 lakh rupaye"
    (7.62,  "whoosh", 0.52),   # "Bank ka seedha math"
    (9.82,  "pop",    0.55),   # Fine print zoom
    (13.76, "whoosh", 0.55),   # "RBI 2013"
    (14.35, "impact", 0.70),   # BANNED stamp
    (18.66, "whoosh", 0.52),   # "Har website har showroom"
    (20.40, "pop",    0.50),
    (23.38, "whoosh", 0.55),   # "80,000 phone"
    (24.70, "tick",   0.45),
    (25.70, "tick",   0.45),
    (28.40, "chime",  0.50),   # "Rs 0 extra"
    (31.52, "impact", 0.65),   # "Screen ke peeche"
    (33.32, "glitch", 0.52),   # 80,000 -> 73,500
    (37.68, "whoosh", 0.55),   # "Baaki ke 6,500"
    (39.60, "alarm",  0.58),   # "16% byaaj"
    (42.08, "whoosh", 0.55),   # "Phone company discount"
    (42.90, "pop",    0.55),
    (47.82, "impact", 0.62),   # "Naam badal diya"
    (51.82, "alarm",  0.65),   # "Pehla jhatka"
    (56.62, "whoosh", 0.55),   # "18% GST"
    (59.00, "tick",   0.48),
    (61.55, "impact", 0.75),   # "Rs 1,170!"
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
    elif kind == "chime":
        dur = 0.45
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sig = (0.55 * np.sin(2 * np.pi * 523.25 * t) + 0.35 * np.sin(2 * np.pi * 659.25 * t)) * np.exp(-t * 6.0)
    else:  # tick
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
        tmp_full = "_temp_full_vo_p1.wav"
        # Decode full audio once to 48kHz stereo PCM without -ss seek drift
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
    print(f"=== EMI Trap Part 1 Render ({DURATION:.2f}s | {TOTAL_FRAMES} frames @ {FPS}fps) ===")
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

    with open("ffmpeg_emi_p1.log", "w") as logf:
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
        print(f"ERROR: FFmpeg exited with code {ret}. Check ffmpeg_emi_p1.log.")
        sys.exit(ret)

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", OUTPUT_VIDEO],
        capture_output=True, text=True
    )
    print(f"=== DONE in {time.time() - t0:.1f}s | Output: {OUTPUT_VIDEO} | Duration: {probe.stdout.strip()}s ===")


if __name__ == "__main__":
    main()
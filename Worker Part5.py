#!/usr/bin/env python3
"""
Silicon Logic — Part 5 of 5 (FINAL: 06:00.35 -> 07:19.97, exact 79.62s)
Audio-Synced 2D Tech-Blueprint Animation Engine + Procedural 48kHz Stereo SFX

GitHub Actions / Mobile-Friendly Standalone Script:
- Pure Python (Pillow + NumPy + FFmpeg raw RGB24 pipe)
- Zero Chromium / Zero Playwright / Low RAM (<600 MB) / Fast CPU Render
- Auto-finds Silicon_Logic_V2_7min_Master.wav in repo root & slices 360.35s -> 439.97s
- Mixes frame-accurate procedural SFX with exact narration pauses
- Output: part5_silicon_logic.mp4 (1920x1080, 30fps, H.264 + AAC 48kHz stereo)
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
# 1. GLOBAL CONFIG & SILICON LOGIC LOCKED COLOR PALETTE
# ==============================================================================
W, H = 1920, 1080
FPS = 30
PART_START = 360.35
PART_END = 439.97
DURATION = PART_END - PART_START
TOTAL_FRAMES = int(round(DURATION * FPS))
SAMPLE_RATE = 48000
NUM_WORKERS = 2

OUTPUT_VIDEO = "part5_silicon_logic.mp4"
TEMP_AUDIO_WAV = "_temp_part5_mix.wav"

C_BG_DEEP   = (7, 12, 22)       # #070C16
C_BG_BASE   = (11, 18, 32)      # #0B1220
C_BG_LIFT   = (17, 30, 51)      # #111E33
C_PANEL     = (16, 28, 48)      # #101C30
C_BORDER    = (38, 65, 99)      # #264163
C_CYAN      = (0, 229, 255)     # #00E5FF
C_RED       = (255, 90, 54)     # #FF5A36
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

def ease_out_back(t, s=1.5):
    t = clamp(t)
    t1 = t - 1.0
    return 1.0 + (s + 1.0) * (t1 ** 3) + s * (t1 ** 2)

def lerp(a, b, t):
    return a + (b - a) * clamp(t)


# ==============================================================================
# 3. FONT LOADER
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

def draw_glow_layer(base_img, draw_fn, blur_radius=12, alpha_scale=0.65):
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
# 4. MASTER SILICON LOGIC BLUEPRINT BACKGROUND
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
    d.arc([cx - 432, cy - 432, cx + 432, cy + 432], start=200, end=255, fill=(0, 229, 255, 45), width=2)
    d.arc([cx - 432, cy - 432, cx + 432, cy + 432], start=20, end=75, fill=(0, 229, 255, 45), width=2)

    traces = [
        [(70, 220), (190, 220), (240, 270), (240, 340)],
        [(W - 70, 220), (W - 190, 220), (W - 240, 270), (W - 240, 330)],
        [(90, H - 180), (210, H - 180), (260, H - 230)],
        [(W - 90, H - 180), (W - 210, H - 180), (W - 260, H - 230)],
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

    for ox, oy in [(64, 110), (W - 120, H - 140)]:
        for r in range(3):
            for c in range(4):
                d.rectangle([ox + c * 12, oy + r * 12, ox + c * 12 + 2, oy + r * 12 + 2], fill=(127, 162, 196, 85))
    return bg


# ==============================================================================
# 5. REUSABLE VECTOR UI PRIMITIVES
# ==============================================================================
def draw_hud_overlay(img, draw, t_local, beat_label):
    t_abs = PART_START + t_local
    for i in range(18):
        px = int((i * 137 + t_abs * (14 + (i % 4) * 6)) % W)
        py = int((i * 97 + math.sin(t_abs * 0.7 + i) * 35) % H)
        alpha = int(45 + 35 * math.sin(t_abs * 2.0 + i))
        col = (0, 229, 255, alpha) if i % 4 != 0 else (255, 90, 54, alpha)
        draw.ellipse([px - 2, py - 2, px + 2, py + 2], fill=col)

    ang = (t_abs * 14.0) % 360
    r = 490
    cx, cy = W // 2, H // 2
    draw.arc([cx - r, cy - r, cx + r, cy + r], start=ang, end=ang + 28, fill=(0, 229, 255, 55), width=2)
    draw.arc([cx - r, cy - r, cx + r, cy + r], start=ang + 180, end=ang + 208, fill=(0, 229, 255, 45), width=2)

    f_mono = get_font(18, bold=True, mono=True)
    draw.text((70, 50), f"SILICON LOGIC // P5 // {beat_label}", font=f_mono, fill=(127, 162, 196, 170))
    mm = int(t_abs // 60)
    ss = t_abs % 60
    draw.text((W - 210, 50), f"TC {mm:02d}:{ss:05.2f}", font=f_mono, fill=(0, 229, 255, 165))

    prog = clamp(t_local / DURATION)
    bx1, bx2, by = 70, W - 70, H - 48
    draw.line([(bx1, by), (bx2, by)], fill=(38, 65, 99, 120), width=3)
    px = int(bx1 + (bx2 - bx1) * prog)
    draw.line([(bx1, by), (px, by)], fill=(0, 229, 255, 220), width=3)
    draw.ellipse([px - 5, by - 5, px + 5, by + 5], fill=C_CYAN)

def draw_panel(draw, box, border=C_BORDER, fill=(16, 28, 48, 220), radius=18, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=border, width=width)

def draw_radar_rings(draw, cx, cy, base_r, t, color=C_RED, count=3):
    for i in range(count):
        phase = (t * 0.9 + i / count) % 1.0
        r = base_r + phase * 110
        alpha = int((1.0 - phase) * 180)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*color, alpha), width=3)

def draw_arrow(draw, p1, p2, color=C_CYAN, width=4, head=18):
    draw.line([p1, p2], fill=color, width=width)
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    a1, a2 = ang + math.pi * 0.82, ang - math.pi * 0.82
    h1 = (p2[0] + math.cos(a1) * head, p2[1] + math.sin(a1) * head)
    h2 = (p2[0] + math.cos(a2) * head, p2[1] + math.sin(a2) * head)
    draw.polygon([p2, h1, h2], fill=color)

def draw_chip_icon(draw, cx, cy, size, color=C_CYAN, core_fill=(16, 28, 48, 235), pins=6):
    half = size // 2
    pin_len = int(size * 0.16)
    step = size / (pins + 1)
    for i in range(1, pins + 1):
        off = -half + i * step
        draw.line([(cx + off, cy - half), (cx + off, cy - half - pin_len)], fill=color, width=4)
        draw.line([(cx + off, cy + half), (cx + off, cy + half + pin_len)], fill=color, width=4)
        draw.line([(cx - half, cy + off), (cx - half - pin_len, cy + off)], fill=color, width=4)
        draw.line([(cx + half, cy + off), (cx + half + pin_len, cy + off)], fill=color, width=4)
    draw.rounded_rectangle([cx - half, cy - half, cx + half, cy + half], radius=18,
                           fill=core_fill, outline=color, width=4)
    inner = int(half * 0.62)
    draw.rounded_rectangle([cx - inner, cy - inner, cx + inner, cy + inner], radius=10,
                           fill=(10, 20, 36, 240), outline=(*color, 180), width=2)

def draw_battery(draw, cx, cy, w, h, level, color=C_CYAN):
    x1, y1 = int(cx - w / 2), int(cy - h / 2)
    x2, y2 = int(cx + w / 2), int(cy + h / 2)
    draw.rounded_rectangle([x1, y1, x2, y2], radius=20, fill=(12, 22, 38, 235), outline=color, width=4)
    # Battery positive terminal nub
    nub_w, nub_h = 22, int(h * 0.36)
    draw.rounded_rectangle([x2, cy - nub_h // 2, x2 + nub_w, cy + nub_h // 2], radius=6, fill=color)
    pad = 14
    segs = 10
    avail_w = (x2 - x1) - pad * 2
    gap = 8
    seg_w = (avail_w - gap * (segs - 1)) / segs
    filled = int(round(clamp(level) * segs))
    for i in range(segs):
        sx1 = x1 + pad + i * (seg_w + gap)
        sx2 = sx1 + seg_w
        if i < filled:
            draw.rounded_rectangle([sx1, y1 + pad, sx2, y2 - pad], radius=6, fill=color)
        else:
            draw.rounded_rectangle([sx1, y1 + pad, sx2, y2 - pad], radius=6, fill=(24, 40, 64, 140))

def draw_eye_icon(draw, cx, cy, r, color=C_MUTED):
    pts_top, pts_bot = [], []
    for i in range(25):
        u = -1.0 + 2.0 * i / 24.0
        x = cx + u * r
        y_off = math.cos(u * math.pi * 0.5) * r * 0.48
        pts_top.append((x, cy - y_off))
        pts_bot.append((x, cy + y_off))
    draw.line(pts_top, fill=color, width=4)
    draw.line(pts_bot, fill=color, width=4)
    pr = r * 0.25
    draw.ellipse([cx - pr, cy - pr, cx + pr, cy + pr], outline=color, width=3)
    draw.ellipse([cx - pr * 0.4, cy - pr * 0.4, cx + pr * 0.4, cy + pr * 0.4], fill=color)

def draw_phone(draw, cx, cy, w, h, border_col=C_CYAN, screen_fill=(10, 20, 36, 245)):
    x1, y1 = int(cx - w / 2), int(cy - h / 2)
    x2, y2 = int(cx + w / 2), int(cy + h / 2)
    draw.rounded_rectangle([x1, y1, x2, y2], radius=int(w * 0.14), fill=(16, 28, 48, 240), outline=border_col, width=4)
    pad = int(w * 0.06)
    draw.rounded_rectangle([x1 + pad, y1 + pad, x2 - pad, y2 - pad], radius=int(w * 0.1),
                           fill=screen_fill, outline=(38, 65, 99, 180), width=2)


# ==============================================================================
# 6. 12 FRAME-SYNCED FINALE BEATS (06:00.35 -> 07:19.97)
# ==============================================================================
def render_beat(img, draw, t):
    # ------------------------------------------------------------------
    # BEAT 1 (0.00 - 6.35): Eye Sees Zero Difference vs Processor 4x Effort
    # ------------------------------------------------------------------
    if t < 6.35:
        draw_hud_overlay(img, draw, t, "01 // 4X PROCESSOR OVERDRIVE")
        p = ease_out_cubic(t / 0.65)
        draw_text_center(draw, (W // 2, 165), "INVISIBLE TO YOUR EYE  •  4× LOAD ON SILICON", get_font(44), C_WHITE)

        # Left card: Human Eye (0% difference)
        lx, cy = 530, 520
        draw_panel(draw, [lx - 260, cy - 210, lx + 260, cy + 210], border=C_BORDER, width=3)
        draw_eye_icon(draw, lx, cy - 55, 115, color=C_MUTED)
        draw_text_center(draw, (lx, cy + 70), "HUMAN EYE", get_font(34), C_WHITE)
        draw_text_center(draw, (lx, cy + 125), "0% VISIBLE DIFFERENCE", get_font(24, mono=True), C_MUTED)

        # Arrow in middle
        if t > 1.2:
            ap = ease_out_cubic((t - 1.2) / 0.5)
            draw_arrow(draw, (825, cy), (825 + int(220 * ap), cy), color=C_RED, width=5, head=22)
            draw_text_center(draw, (945, cy - 42), "WASTED EFFORT", get_font(22, mono=True), C_RED)

        # Right card: Processor 4x overdrive
        rx = 1380
        draw_radar_rings(draw, rx, cy - 30, 95, t, color=C_RED, count=3)
        draw_panel(draw, [rx - 280, cy - 210, rx + 280, cy + 210], border=C_RED, width=3)
        draw_glow_layer(img, lambda gd, s: draw_chip_icon(gd, int(rx * s), int((cy - 45) * s), int(150 * s), C_RED),
                        blur_radius=14, alpha_scale=0.55)
        draw_chip_icon(draw, rx, cy - 45, 150, color=C_RED)
        draw_text_center(draw, (rx, cy - 45), "4×", get_font(54), C_RED)

        load_pct = int(lerp(25, 100, ease_out_cubic((t - 0.8) / 3.0)))
        draw_text_center(draw, (rx, cy + 95), f"PROCESSOR LOAD: {load_pct}%", get_font(30, mono=True), C_WHITE)
        draw_text_center(draw, (rx, cy + 145), "NON-STOP 4× WORKLOAD", get_font(22, mono=True), C_RED)

        # Bottom summary strip
        draw_panel(draw, [W // 2 - 420, 815, W // 2 + 420, 900], border=C_RED, fill=(32, 16, 20, 225), width=2)
        draw_text_center(draw, (W // 2, 858), "ZERO VISUAL GAIN  •  MAXIMUM SILICON STRESS", get_font(28, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 2 (6.35 - 11.55): Impact #1 — Continuous Internal Chip Heat
    # ------------------------------------------------------------------
    elif t < 11.55:
        tl = t - 6.35
        draw_hud_overlay(img, draw, t, "02 // IMPACT 1: CHIP HEAT")
        draw_text_center(draw, (W // 2, 160), "IMPACT #1: CONTINUOUS INTERNAL HEAT", get_font(46), C_RED)

        # Left: Overheating SoC chip with rising heat waves
        cx, cy = 660, 540
        draw_radar_rings(draw, cx, cy, 110, tl, color=C_RED, count=3)
        draw_glow_layer(img, lambda gd, s: draw_chip_icon(gd, int(cx * s), int(cy * s), int(230 * s), C_RED),
                        blur_radius=18, alpha_scale=0.65)
        draw_chip_icon(draw, cx, cy, 230, color=C_RED, core_fill=(42, 18, 18, 240))
        draw_text_center(draw, (cx, cy - 15), "SoC DIE", get_font(32), C_WHITE)
        draw_text_center(draw, (cx, cy + 28), "OVERHEATING", get_font(22, mono=True), C_RED)

        # Animated wavy heat lines rising above chip
        for wi in range(5):
            wx = cx - 100 + wi * 50
            pts = []
            for k in range(14):
                wy = cy - 165 - k * 10
                dx = math.sin(k * 0.7 - tl * 7.0 + wi) * 10
                pts.append((wx + dx, wy))
            draw.line(pts, fill=(255, 90, 54, 190), width=3)

        # Right: Live Thermal Meter
        tx, ty = 1280, 540
        draw_panel(draw, [tx - 280, ty - 230, tx + 280, ty + 230], border=C_RED, width=3)
        temp_c = lerp(36.0, 48.5, ease_out_cubic(tl / 3.4))
        draw_text_center(draw, (tx, ty - 155), "CORE TEMPERATURE", get_font(26, mono=True), C_MUTED)
        draw_text_center(draw, (tx, ty - 70), f"{temp_c:.1f} °C", get_font(80), C_RED)

        # Progress bar
        bx1, bx2, by = tx - 220, tx + 220, ty + 45
        draw.rounded_rectangle([bx1, by - 18, bx2, by + 18], radius=12, fill=(12, 22, 38, 240), outline=C_BORDER, width=2)
        fill_x = int(lerp(bx1 + 60, bx2 - 12, ease_out_cubic(tl / 3.4)))
        draw.rounded_rectangle([bx1 + 4, by - 14, fill_x, by + 14], radius=10, fill=C_RED)
        draw_text_center(draw, (tx, ty + 125), "EXCESS HEAT RADIATION", get_font(26, mono=True), C_WHITE)
        draw_text_center(draw, (tx, ty + 168), "CONSTANT THERMAL LOAD INSIDE PHONE", get_font(20, mono=True), C_MUTED)

    # ------------------------------------------------------------------
    # BEAT 3 (11.55 - 16.30): Impact #2 — 20–30% Faster Daily Battery Drain
    # ------------------------------------------------------------------
    elif t < 16.30:
        tl = t - 11.55
        draw_hud_overlay(img, draw, t, "03 // IMPACT 2: BATTERY DRAIN")
        draw_text_center(draw, (W // 2, 165), "IMPACT #2: DAILY BATTERY DRAIN", get_font(46), C_WHITE)

        # Large draining battery in center
        level = lerp(0.92, 0.24, ease_out_cubic(tl / 3.6))
        b_col = C_CYAN if level > 0.55 else C_RED
        draw_glow_layer(img, lambda gd, s: draw_battery(gd, int((W // 2) * s), int(465 * s), int(640 * s), int(230 * s), level, b_col),
                        blur_radius=16, alpha_scale=0.55)
        draw_battery(draw, W // 2, 465, 640, 230, level, color=b_col)
        draw_text_center(draw, (W // 2, 635), f"CHARGE REMAINING: {int(level * 100)}%", get_font(34, mono=True), b_col)

        # Impact callout badge
        if tl > 0.7:
            bp = ease_out_back((tl - 0.7) / 0.55)
            bw = int(460 * min(1.0, bp))
            draw_panel(draw, [W // 2 - bw, 730, W // 2 + bw, 875], border=C_RED, fill=(32, 16, 20, 235), width=3)
            draw_text_center(draw, (W // 2, 780), "20% – 30% FASTER DRAIN", get_font(46), C_RED)
            draw_text_center(draw, (W // 2, 838), "LOST EVERY SINGLE DAY TO INVISIBLE PIXELS", get_font(22, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 4 (16.30 - 23.65): Chain Reaction — More Daily Charging Cycles
    # ------------------------------------------------------------------
    elif t < 23.65:
        tl = t - 16.30
        draw_hud_overlay(img, draw, t, "04 // THE CHAIN REACTION")
        draw_text_center(draw, (W // 2, 160), "THE HIDDEN CHAIN REACTION", get_font(48), C_WHITE)

        steps = [
            (380, "STEP 01", "FAST DRAIN", "BATTERY DIES EARLY", C_RED, 0.2),
            (960, "STEP 02", "MORE PLUG-INS", "RECHARGING MID-DAY", C_RED, 1.8),
            (1540, "STEP 03", "CYCLE SPIKE", "2× – 3× DAILY CYCLES", C_RED, 3.4),
        ]
        cy = 485
        for idx, (sx, tag, title, sub, col, delay) in enumerate(steps):
            if tl > delay:
                sp = ease_out_cubic((tl - delay) / 0.55)
                y_off = int((1.0 - sp) * 35)
                draw_panel(draw, [sx - 210, cy - 150 + y_off, sx + 210, cy + 150 + y_off], border=col, width=3)
                draw_text_center(draw, (sx, cy - 95 + y_off), tag, get_font(22, mono=True), C_MUTED)
                draw_text_center(draw, (sx, cy - 10 + y_off), title, get_font(38), col)
                draw_text_center(draw, (sx, cy + 65 + y_off), sub, get_font(22, mono=True), C_WHITE)
            if idx < 2 and tl > delay + 0.9:
                ap = ease_out_cubic((tl - (delay + 0.9)) / 0.45)
                x_a = sx + 225
                draw_arrow(draw, (x_a, cy), (x_a + int(125 * ap), cy), color=C_CYAN, width=5, head=20)

        # Live cycle counter bar at bottom
        if tl > 3.8:
            cycles = int(lerp(180, 620, ease_out_cubic((tl - 3.8) / 3.0)))
            draw_panel(draw, [W // 2 - 420, 745, W // 2 + 420, 880], border=C_CYAN, width=3)
            draw_text_center(draw, (W // 2, 790), f"CHARGE CYCLES ACCUMULATED: {cycles}+", get_font(36, mono=True), C_CYAN)
            draw_text_center(draw, (W // 2, 842), "EVERY EXTRA CHARGE AGES THE LITHIUM CELL", get_font(22, mono=True), C_MUTED)

    # ------------------------------------------------------------------
    # BEAT 5 (23.65 - 30.55): Charge Cycles + Heat -> Li-Ion Chemical Breakdown
    # ------------------------------------------------------------------
    elif t < 30.55:
        tl = t - 23.65
        draw_hud_overlay(img, draw, t, "05 // CHEMICAL BREAKDOWN")
        draw_text_center(draw, (W // 2, 155), "LITHIUM-ION CHEMICAL BREAKDOWN", get_font(46), C_RED)

        # Left two converging stress inputs
        draw_panel(draw, [180, 310, 670, 465], border=C_RED, width=3)
        draw_text_center(draw, (425, 365), "HIGH CHARGE CYCLES", get_font(30), C_RED)
        draw_text_center(draw, (425, 420), "CONSTANT VOLTAGE STRESS", get_font(20, mono=True), C_WHITE)

        draw_panel(draw, [180, 565, 670, 720], border=C_RED, width=3)
        draw_text_center(draw, (425, 620), "PROCESSOR HEAT", get_font(30), C_RED)
        draw_text_center(draw, (425, 675), "CONTINUOUS 45°C+ EXPOSURE", get_font(20, mono=True), C_WHITE)

        draw_arrow(draw, (685, 388), (920, 495), color=C_RED, width=5, head=20)
        draw_arrow(draw, (685, 642), (920, 535), color=C_RED, width=5, head=20)

        # Right: Magnified Li-Ion Cell Molecular Grid degrading from Cyan -> Red
        rx, ry = 1340, 515
        draw_panel(draw, [940, 275, 1740, 765], border=C_RED, width=3)
        draw_text_center(draw, (rx, 325), "Li-ION INTERNAL CELL MATRIX", get_font(28, mono=True), C_WHITE)

        degrade_p = ease_in_out_cubic((tl - 0.8) / 4.2)
        cols, rows = 9, 5
        gx0, gy0 = 1040, 405
        dx_s, dy_s = 75, 62
        for r in range(rows):
            for c in range(cols):
                idx = r * cols + c
                thresh = idx / (rows * cols)
                is_damaged = thresh < degrade_p
                jx = math.sin(tl * 9.0 + idx) * (6 if is_damaged else 1)
                jy = math.cos(tl * 8.0 + idx * 1.3) * (6 if is_damaged else 1)
                px = gx0 + c * dx_s + jx
                py = gy0 + r * dy_s + jy
                col = C_RED if is_damaged else C_CYAN
                rad = 11 if is_damaged else 13
                draw.ellipse([px - rad, py - rad, px + rad, py + rad], outline=col, width=3)
                if is_damaged:
                    draw.line([(px - 7, py - 7), (px + 7, py + 7)], fill=C_RED, width=2)
                else:
                    draw.ellipse([px - 4, py - 4, px + 4, py + 4], fill=C_CYAN)

        draw_text_center(draw, (rx, 720), f"CELL DEGRADATION: {int(degrade_p * 100)}%", get_font(28, mono=True), C_RED)
        draw_text_center(draw, (W // 2, 865), "HEAT + CYCLES ACCELERATE ELECTROLYTE DECAY", get_font(26, mono=True), C_MUTED)

    # ------------------------------------------------------------------
    # BEAT 6 (30.55 - 36.60): 4-Year Lifespan Cut Down to 2 Years
    # ------------------------------------------------------------------
    elif t < 36.60:
        tl = t - 30.55
        draw_hud_overlay(img, draw, t, "06 // 4-YEAR VS 2-YEAR LIFESPAN")
        draw_text_center(draw, (W // 2, 165), "BATTERY LIFESPAN CUT IN HALF", get_font(48), C_WHITE)

        x_left, x_right = 260, 1660
        bar_w = x_right - x_left

        # Bar 1: Expected 4 Years
        y1 = 385
        p1 = ease_out_cubic(tl / 1.1)
        draw.text((x_left, y1 - 52), "EXPECTED LIFESPAN (EFFICIENT HARDWARE)", font=get_font(24, mono=True), fill=C_CYAN)
        draw.rounded_rectangle([x_left, y1, x_right, y1 + 66], radius=14, fill=(14, 26, 44, 220), outline=C_BORDER, width=2)
        draw.rounded_rectangle([x_left, y1, int(x_left + bar_w * p1), y1 + 66], radius=14, fill=C_CYAN)
        draw_text_center(draw, (x_right - 130, y1 + 33), "4 YEARS", get_font(32), C_BG_DEEP)

        # Bar 2: Reality < 2 Years
        y2 = 585
        draw.text((x_left, y2 - 52), "REALITY UNDER 4× OVERDRIVE & HEAT", font=get_font(24, mono=True), fill=C_RED)
        draw.rounded_rectangle([x_left, y2, x_right, y2 + 66], radius=14, fill=(14, 26, 44, 220), outline=C_BORDER, width=2)
        if tl > 1.3:
            p2 = ease_out_cubic((tl - 1.3) / 1.1)
            half_x = int(x_left + (bar_w * 0.48) * p2)
            draw.rounded_rectangle([x_left, y2, half_x, y2 + 66], radius=14, fill=C_RED)
            if p2 > 0.6:
                draw_text_center(draw, (x_left + int(bar_w * 0.24), y2 + 33), "< 2 YEARS", get_font(32), C_WHITE)

        # Vertical cutoff line at 2-Year mark
        mid_x = x_left + int(bar_w * 0.48)
        if tl > 2.0:
            draw.line([(mid_x, y1 - 30), (mid_x, y2 + 120)], fill=C_RED, width=4)
            draw_panel(draw, [mid_x - 240, 745, mid_x + 240, 865], border=C_RED, fill=(32, 16, 20, 235), width=3)
            draw_text_center(draw, (mid_x, 785), "CAPACITY COLLAPSE", get_font(32), C_RED)
            draw_text_center(draw, (mid_x, 832), "LOSES PEAK VOLTAGE EARLY", get_font(22, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 7 (36.60 - 44.32): Battery Health Drops -> OS Thermal & Voltage Throttling
    # ------------------------------------------------------------------
    elif t < 44.32:
        tl = t - 36.60
        draw_hud_overlay(img, draw, t, "07 // THERMAL & VOLTAGE THROTTLING")
        draw_text_center(draw, (W // 2, 155), "OS SELF-PROTECTION: CPU THROTTLING", get_font(46), C_RED)

        # Left Panel: Battery Health Gauge dropping below 80%
        lx, cy = 510, 520
        draw_panel(draw, [lx - 260, cy - 220, lx + 260, cy + 220], border=C_RED, width=3)
        health = int(lerp(94, 74, ease_out_cubic(tl / 2.6)))
        draw_text_center(draw, (lx, cy - 155), "BATTERY HEALTH", get_font(26, mono=True), C_MUTED)
        h_col = C_CYAN if health >= 80 else C_RED
        draw_text_center(draw, (lx, cy - 55), f"{health}%", get_font(96), h_col)
        draw.line([(lx - 180, cy + 35), (lx + 180, cy + 35)], fill=C_RED, width=2)
        draw_text_center(draw, (lx, cy + 75), "SAFE THRESHOLD: 80%", get_font(22, mono=True), C_RED)
        draw_text_center(draw, (lx, cy + 125), "RISK: SUDDEN SHUTDOWN", get_font(22, mono=True), C_WHITE)

        # Center trigger arrow
        draw_arrow(draw, (790, cy), (1035, cy), color=C_RED, width=5, head=22)
        draw_text_center(draw, (912, cy - 45), "OS CLAMP", get_font(24, mono=True), C_RED)

        # Right Panel: CPU Clock Speedometer being throttled down
        rx = 1360
        draw_panel(draw, [rx - 300, cy - 220, rx + 300, cy + 220], border=C_RED, width=3)
        ghz = lerp(3.2, 1.7, ease_in_out_cubic((tl - 1.5) / 2.8))
        draw_text_center(draw, (rx, cy - 155), "PROCESSOR CLOCK SPEED", get_font(24, mono=True), C_MUTED)

        # Semi-circular arc gauge
        gr = 135
        gcx, gcy = rx, cy + 35
        draw.arc([gcx - gr, gcy - gr, gcx + gr, gcy + gr], start=180, end=360, fill=C_BORDER, width=14)
        frac = clamp((ghz - 1.0) / 2.5)
        draw.arc([gcx - gr, gcy - gr, gcx + gr, gcy + gr], start=180, end=180 + int(180 * frac), fill=C_RED, width=14)
        ang = math.radians(180 + 180 * frac)
        draw.line([(gcx, gcy), (gcx + math.cos(ang) * (gr - 18), gcy + math.sin(ang) * (gr - 18))], fill=C_WHITE, width=5)
        draw.ellipse([gcx - 10, gcy - 10, gcx + 10, gcy + 10], fill=C_RED)
        draw_text_center(draw, (rx, cy + 105), f"{ghz:.1f} GHz (LOCKED)", get_font(36, mono=True), C_RED)

        # Bottom label
        draw_panel(draw, [W // 2 - 440, 815, W // 2 + 440, 905], border=C_RED, fill=(32, 16, 20, 235), width=3)
        draw_text_center(draw, (W // 2, 860), "THERMAL & VOLTAGE THROTTLING ACTIVE", get_font(32, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 8 (44.32 - 51.45): Year 2 Result — Phone Feels Old & Slow
    # ------------------------------------------------------------------
    elif t < 51.45:
        tl = t - 44.32
        draw_hud_overlay(img, draw, t, "08 // YEAR 2 SLOWDOWN")
        draw_text_center(draw, (W // 2, 160), "2 YEARS LATER: THE SLOWDOWN EFFECT", get_font(46), C_WHITE)

        # Center phone silhouette with stuttering spinner
        cx, cy = 620, 540
        draw_phone(draw, cx, cy, 290, 520, border_col=C_RED)
        # Stuttering loading ring inside phone
        step_ang = int(tl * 4) * 35  # intentionally choppy/stuttering!
        sr = 58
        draw.arc([cx - sr, cy - 60 - sr, cx + sr, cy - 60 + sr], start=step_ang, end=step_ang + 110, fill=C_RED, width=7)
        draw_text_center(draw, (cx, cy + 45), "LOADING...", get_font(24, mono=True), C_RED)
        draw_text_center(draw, (cx, cy + 95), "APP LAG DETECTED", get_font(18, mono=True), C_MUTED)

        # Right diagnostics card
        rx = 1280
        draw_panel(draw, [rx - 360, 310, rx + 360, 770], border=C_RED, width=3)
        draw_text_center(draw, (rx, 375), "USER PERCEPTION", get_font(26, mono=True), C_MUTED)
        draw_text_center(draw, (rx, 455), "“MY PHONE IS OLD”", get_font(46), C_RED)

        metrics = [
            ("UI FRAME RATE", "28 FPS STUTTER", 550),
            ("APP LAUNCH", "2.4× SLOWER", 620),
            ("BATTERY BACKUP", "HALF A DAY", 690),
        ]
        for label, val, my in metrics:
            draw.text((rx - 300, my - 14), label, font=get_font(24, mono=True), fill=C_MUTED)
            draw.text((rx + 30, my - 14), val, font=get_font(24, mono=True), fill=C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 9 (51.45 - 57.45): Hardware Loop Silently Pushes Next Upgrade
    # ------------------------------------------------------------------
    elif t < 57.45:
        tl = t - 51.45
        draw_hud_overlay(img, draw, t, "09 // THE UPGRADE LOOP")
        draw_text_center(draw, (W // 2, 150), "THE SILENT HARDWARE UPGRADE LOOP", get_font(46), C_WHITE)

        # Circular 4-node loop on left-center
        lcx, lcy = 670, 540
        lr = 210
        draw.ellipse([lcx - lr, lcy - lr, lcx + lr, lcy + lr], outline=(255, 90, 54, 150), width=4)
        # Animated rotating dot on ring
        dot_a = tl * 2.2
        dx = lcx + math.cos(dot_a) * lr
        dy = lcy + math.sin(dot_a) * lr
        draw.ellipse([dx - 12, dy - 12, dx + 12, dy + 12], fill=C_RED)

        nodes = [
            (lcx, lcy - lr, "BIG SPECS"),
            (lcx + lr, lcy, "4× HEAT"),
            (lcx, lcy + lr, "BATTERY WEAR"),
            (lcx - lr, lcy, "THROTTLING"),
        ]
        for nx, ny, lbl in nodes:
            draw_panel(draw, [nx - 120, ny - 34, nx + 120, ny + 34], border=C_RED, fill=(18, 28, 46, 245), radius=12, width=2)
            draw_text_center(draw, (nx, ny), lbl, get_font(22, mono=True), C_WHITE)

        # Arrow pushing out to Next Upgrade
        draw_arrow(draw, (960, lcy), (1210, lcy), color=C_RED, width=6, head=24)
        draw_text_center(draw, (1085, lcy - 45), "SILENT PUSH", get_font(22, mono=True), C_RED)

        # Right: Next Upgrade target box
        rx = 1470
        draw_radar_rings(draw, rx, lcy, 95, tl, color=C_RED, count=3)
        draw_panel(draw, [rx - 220, lcy - 175, rx + 220, lcy + 175], border=C_RED, fill=(32, 16, 20, 235), width=4)
        draw_text_center(draw, (rx, lcy - 65), "NEXT", get_font(44), C_WHITE)
        draw_text_center(draw, (rx, lcy + 5), "UPGRADE", get_font(56), C_RED)
        draw_text_center(draw, (rx, lcy + 95), "CYCLE REPEATS EVERY 2 YRS", get_font(20, mono=True), C_MUTED)

    # ------------------------------------------------------------------
    # BEAT 10 (57.45 - 65.50): Next Time You Read Specs -> Ask 1 Engineering Question
    # ------------------------------------------------------------------
    elif t < 65.50:
        tl = t - 57.45
        draw_hud_overlay(img, draw, t, "10 // THE ENGINEERING QUESTION")

        # Top row: 3 gadget categories
        gadgets = [(520, "SMARTPHONES"), (960, "LAPTOPS"), (1400, "GADGETS")]
        for gx, glbl in gadgets:
            draw_panel(draw, [gx - 175, 190, gx + 175, 290], border=C_CYAN, width=2)
            draw_text_center(draw, (gx, 240), glbl, get_font(28, mono=True), C_CYAN)

        # Crossed-out "BIGGEST NUMBER"
        draw_text_center(draw, (W // 2, 405), "STOP CHASING THE BIGGEST NUMBER", get_font(38), C_MUTED)
        if tl > 1.2:
            lp = ease_out_cubic((tl - 1.2) / 0.45)
            draw.line([(W // 2 - 420, 405), (W // 2 - 420 + int(840 * lp), 405)], fill=C_RED, width=5)

        # Center glowing spotlight panel
        if tl > 2.2:
            sp = ease_out_back((tl - 2.2) / 0.65)
            pw = int(600 * min(1.0, sp))
            draw_glow_layer(img, lambda gd, s: gd.rounded_rectangle(
                [int((W // 2 - pw) * s), int(525 * s), int((W // 2 + pw) * s), int(790 * s)],
                radius=12, outline=C_CYAN, width=4), blur_radius=16, alpha_scale=0.6)
            draw_panel(draw, [W // 2 - pw, 525, W // 2 + pw, 790], border=C_CYAN, fill=(14, 30, 52, 240), width=4)
            draw_text_center(draw, (W // 2, 600), "ASK YOURSELF ONE", get_font(34, mono=True), C_CYAN)
            draw_text_center(draw, (W // 2, 695), "ENGINEERING QUESTION", get_font(62), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 11 (65.50 - 73.45): Real Biology & Physics vs 2-Second Closed Lab Test
    # ------------------------------------------------------------------
    elif t < 73.45:
        tl = t - 65.50
        draw_hud_overlay(img, draw, t, "11 // REALITY VS LAB TEST")
        draw_text_center(draw, (W // 2, 155), "THE TWO-SIDE REALITY CHECK", get_font(46), C_WHITE)

        # Left Card: REAL WORLD (Cyan)
        lx, cy = 540, 540
        draw_glow_layer(img, lambda gd, s: gd.rounded_rectangle(
            [int((lx - 340) * s), int((cy - 250) * s), int((lx + 340) * s), int((cy + 250) * s)],
            radius=12, outline=C_CYAN, width=4), blur_radius=14, alpha_scale=0.45)
        draw_panel(draw, [lx - 340, cy - 250, lx + 340, cy + 250], border=C_CYAN, width=4)
        draw_text_center(draw, (lx, cy - 165), "REAL-WORLD VALUE", get_font(26, mono=True), C_CYAN)
        draw_text_center(draw, (lx, cy - 65), "EYE BIOLOGY", get_font(48), C_WHITE)
        draw_text_center(draw, (lx, cy + 10), "+", get_font(42), C_CYAN)
        draw_text_center(draw, (lx, cy + 80), "DAILY PHYSICS", get_font(48), C_WHITE)
        draw_text_center(draw, (lx, cy + 175), "GENUINELY IMPROVES EXPERIENCE", get_font(20, mono=True), C_CYAN)

        # Center VS badge
        draw_panel(draw, [W // 2 - 52, cy - 42, W // 2 + 52, cy + 42], border=C_BORDER, fill=C_BG_DEEP, radius=14, width=2)
        draw_text_center(draw, (W // 2, cy), "OR", get_font(30, mono=True), C_WHITE)

        # Right Card: CLOSED LAB (Red)
        rx = 1380
        if tl > 2.4:
            rp = ease_out_cubic((tl - 2.4) / 0.55)
            y_off = int((1.0 - rp) * 35)
            draw_panel(draw, [rx - 340, cy - 250 + y_off, rx + 340, cy + 250 + y_off], border=C_RED, fill=(30, 16, 22, 230), width=4)
            draw_text_center(draw, (rx, cy - 165 + y_off), "MARKETING TRAP", get_font(26, mono=True), C_RED)
            draw_text_center(draw, (rx, cy - 55 + y_off), "2-SECOND", get_font(56), C_RED)
            draw_text_center(draw, (rx, cy + 35 + y_off), "CLOSED LAB TEST", get_font(44), C_WHITE)
            draw_text_center(draw, (rx, cy + 175 + y_off), "EXISTS ONLY ON THE BOX", get_font(20, mono=True), C_MUTED)

    # ------------------------------------------------------------------
    # BEAT 12 (73.45 - 79.62): Finale — Smart & Efficient Engineering
    # ------------------------------------------------------------------
    else:
        tl = t - 73.45
        draw_hud_overlay(img, draw, t, "12 // SILICON LOGIC FINALE")

        # Top faded crossed-out myth
        draw_text_center(draw, (W // 2, 220), "TRUE POWER ≠ BIGGER NUMBERS", get_font(34, mono=True), C_MUTED)

        # Center precision cyan microchip emblem + orbital pulse
        cx, cy = W // 2, 495
        draw_radar_rings(draw, cx, cy, 115, tl, color=C_CYAN, count=3)
        draw_glow_layer(img, lambda gd, s: draw_chip_icon(gd, int(cx * s), int(cy * s), int(180 * s), C_CYAN),
                        blur_radius=18, alpha_scale=0.65)
        draw_chip_icon(draw, cx, cy, 180, color=C_CYAN)
        draw_text_center(draw, (cx, cy), "SL", get_font(54, mono=True), C_CYAN)

        # Grand closing statement
        p_txt = ease_out_cubic(tl / 0.9)
        y_off = int((1.0 - p_txt) * 28)
        draw_text_center(draw, (W // 2, 715 + y_off), "SMART & EFFICIENT ENGINEERING", get_font(58), C_WHITE)
        draw_text_center(draw, (W // 2, 795 + y_off), "SILICON LOGIC  •  REAL HARDWARE TRUTH", get_font(26, mono=True), C_CYAN)

        # Smooth fade out to deep blueprint dark on final 0.8s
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
# 8. PROCEDURAL 48kHz STEREO SFX ENGINE (34 FRAME-SYNCED CUES)
# ==============================================================================
SFX_EVENTS = [
    # Beat 1: 4x Processor Overdrive
    (0.05, "whoosh", 0.55),
    (1.20, "alarm", 0.50),
    (3.05, "tick", 0.40),
    # Beat 2: Chip Heat
    (6.35, "impact", 0.65),
    (7.60, "alert", 0.50),
    (9.40, "glitch", 0.45),
    # Beat 3: Battery Drain
    (11.55, "whoosh", 0.55),
    (12.30, "impact", 0.60),
    (14.00, "alarm", 0.50),
    # Beat 4: Chain Reaction
    (16.30, "whoosh", 0.55),
    (16.55, "pop", 0.48),
    (18.10, "pop", 0.52),
    (19.70, "pop", 0.55),
    (21.20, "tick", 0.45),
    # Beat 5: Chemical Breakdown
    (23.65, "impact", 0.62),
    (25.20, "glitch", 0.52),
    (27.40, "alarm", 0.48),
    # Beat 6: 4-Year vs 2-Year Lifespan
    (30.55, "whoosh", 0.55),
    (31.90, "impact", 0.60),
    (32.60, "alert", 0.55),
    # Beat 7: Thermal & Voltage Throttling
    (36.60, "whoosh", 0.55),
    (38.10, "alarm", 0.58),
    (40.20, "lock", 0.65),
    # Beat 8: Year 2 Slowdown
    (44.32, "impact", 0.60),
    (46.50, "glitch", 0.48),
    (48.80, "tick", 0.42),
    # Beat 9: Upgrade Loop
    (51.45, "whoosh", 0.55),
    (53.20, "alarm", 0.52),
    (55.00, "impact", 0.58),
    # Beat 10: Engineering Question
    (57.45, "whoosh", 0.55),
    (58.65, "glitch", 0.45),
    (59.65, "chime", 0.62),
    # Beat 11: Reality vs Lab Test
    (65.50, "whoosh", 0.55),
    (67.90, "impact", 0.58),
    # Beat 12: Finale
    (73.45, "chime", 0.72),
    (74.80, "impact", 0.50),
]

def synth_sfx(kind, sr=SAMPLE_RATE):
    if kind == "whoosh":
        dur = 0.28
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        noise = np.random.default_rng(42).normal(0, 1, n)
        env = np.sin(np.pi * t / dur) ** 1.6
        tone = np.sin(2 * np.pi * (180 + 520 * (t / dur)) * t) * 0.35
        sig = (noise * 0.28 + tone) * env
    elif kind == "pop":
        dur = 0.11
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        freq = 540 * np.exp(-t * 22) + 190
        sig = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-t * 32)
    elif kind == "impact":
        dur = 0.34
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sub = np.sin(2 * np.pi * (115 * np.exp(-t * 9) + 42) * t)
        click = np.random.default_rng(7).normal(0, 0.5, n) * np.exp(-t * 60)
        sig = (sub * 0.85 + click) * np.exp(-t * 8.5)
    elif kind == "alarm" or kind == "alert":
        dur = 0.22
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        f = 780 if kind == "alarm" else 640
        sig = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * (f * 1.5) * t)) * np.exp(-t * 14)
    elif kind == "glitch":
        dur = 0.16
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sq = np.sign(np.sin(2 * np.pi * (320 + 900 * np.sin(t * 90)) * t))
        sig = sq * 0.45 * np.exp(-t * 18)
    elif kind == "lock":
        dur = 0.18
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        s1 = np.sin(2 * np.pi * 420 * t) * np.exp(-t * 35)
        s2 = np.sin(2 * np.pi * 260 * np.maximum(0, t - 0.055)) * np.exp(-np.maximum(0, t - 0.055) * 28) * (t >= 0.055)
        sig = (s1 + s2) * 0.75
    elif kind == "chime":
        dur = 0.55
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sig = (0.55 * np.sin(2 * np.pi * 523.25 * t)
               + 0.35 * np.sin(2 * np.pi * 659.25 * t)
               + 0.28 * np.sin(2 * np.pi * 783.99 * t)) * np.exp(-t * 5.2)
    else:  # tick
        dur = 0.07
        n = int(sr * dur)
        t = np.linspace(0, dur, n, endpoint=False)
        sig = np.sin(2 * np.pi * 1200 * t) * np.exp(-t * 55) * 0.65
    stereo = np.stack([sig, sig], axis=-1).astype(np.float32)
    return stereo

def find_voiceover_file():
    preferred = [
        "Silicon_Logic_V2_7min_Master.wav",
        "Silicon_Logic_V2_7min_Master.mp3",
    ]
    for name in preferred:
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
        print(f"[Audio] Found voiceover: {vo_path} (slicing {PART_START:.2f}s -> {PART_END:.2f}s)")
        tmp_vo = "_temp_vo_p5.wav"
        subprocess.run([
            "ffmpeg", "-y", "-ss", str(PART_START), "-t", str(DURATION),
            "-i", vo_path, "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", tmp_vo
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        with wave.open(tmp_vo, "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        vo = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        vo = vo.reshape(-1, 2)
        n_copy = min(len(vo), total_samples)
        mix[:n_copy] += vo[:n_copy] * 0.95
        os.remove(tmp_vo)
    else:
        print("[Audio] WARNING: No voiceover .wav/.mp3 found — rendering SFX-only audio.")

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
    print(f"[Audio] Mixed 48kHz stereo track saved -> {out_wav}")


# ==============================================================================
# 9. MAIN PIPELINE
# ==============================================================================
def main():
    t0 = time.time()
    print(f"=== Silicon Logic Part 5 (FINAL) Render ({DURATION:.2f}s | {TOTAL_FRAMES} frames @ {FPS}fps) ===")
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

    with open("ffmpeg_render_p5.log", "w") as logf:
        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=logf, stderr=logf)
        with Pool(processes=NUM_WORKERS, initializer=_init_worker) as pool:
            for idx, frame_bytes in enumerate(pool.imap(render_single_frame, range(TOTAL_FRAMES), chunksize=15)):
                proc.stdin.write(frame_bytes)
                if (idx + 1) % 150 == 0 or (idx + 1) == TOTAL_FRAMES:
                    pct = (idx + 1) / TOTAL_FRAMES * 100.0
                    elapsed = time.time() - t0
                    print(f"  Rendered {idx + 1}/{TOTAL_FRAMES} frames ({pct:.1f}%) — {elapsed:.1f}s elapsed", flush=True)
        proc.stdin.close()
        ret = proc.wait()

    if os.path.exists(TEMP_AUDIO_WAV):
        os.remove(TEMP_AUDIO_WAV)

    if ret != 0:
        print(f"ERROR: FFmpeg exited with code {ret}. Check ffmpeg_render_p5.log.")
        sys.exit(ret)

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", OUTPUT_VIDEO],
        capture_output=True, text=True
    )
    print(f"=== DONE in {time.time() - t0:.1f}s | Output: {OUTPUT_VIDEO} | Duration: {probe.stdout.strip()}s ===")


if __name__ == "__main__":
    main()
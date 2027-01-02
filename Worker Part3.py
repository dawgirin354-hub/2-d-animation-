#!/usr/bin/env python3
"""
Silicon Logic — Part 3 of 5 (02:54.55 -> 04:27.95, exact 93.40s)
Audio-Synced 2D Tech-Blueprint Animation Engine + Procedural 48kHz Stereo SFX

GitHub Actions / Mobile-Friendly Standalone Script:
- Pure Python (Pillow + NumPy + FFmpeg raw RGB24 pipe)
- Zero Chromium / Zero Playwright / Low RAM (<600 MB) / Fast CPU Render
- Auto-finds Silicon_Logic_V2_7min_Master.wav in repo root & slices 174.55s -> 267.95s
- Mixes frame-accurate procedural SFX with exact narration pauses
- Output: part3_silicon_logic.mp4 (1920x1080, 30fps, H.264 + AAC 48kHz stereo)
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
PART_START = 174.55
PART_END = 267.95
DURATION = PART_END - PART_START
TOTAL_FRAMES = int(round(DURATION * FPS))
SAMPLE_RATE = 48000
NUM_WORKERS = 2

OUTPUT_VIDEO = "part3_silicon_logic.mp4"
TEMP_AUDIO_WAV = "_temp_part3_mix.wav"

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
    draw.text((70, 50), f"SILICON LOGIC // P3 // {beat_label}", font=f_mono, fill=(127, 162, 196, 170))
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

def draw_phone(draw, cx, cy, w, h, border_col=C_CYAN, screen_fill=(8, 14, 24, 245)):
    x1, y1 = int(cx - w / 2), int(cy - h / 2)
    x2, y2 = int(cx + w / 2), int(cy + h / 2)
    draw.rounded_rectangle([x1, y1, x2, y2], radius=int(w * 0.14), fill=(16, 28, 48, 240), outline=border_col, width=4)
    pad = int(w * 0.06)
    draw.rounded_rectangle([x1 + pad, y1 + pad, x2 - pad, y2 - pad], radius=int(w * 0.1),
                           fill=screen_fill, outline=(38, 65, 99, 180), width=2)

def draw_radar_rings(draw, cx, cy, base_r, t, color=C_RED, count=3):
    for i in range(count):
        phase = (t * 0.9 + i / count) % 1.0
        r = base_r + phase * 110
        alpha = int((1.0 - phase) * 180)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*color, alpha), width=3)

def draw_eye_icon(draw, cx, cy, r, t, color=C_CYAN):
    pts_top, pts_bot = [], []
    for i in range(21):
        u = -1.0 + 2.0 * i / 20.0
        x = cx + u * r
        y_off = math.cos(u * math.pi * 0.5) * r * 0.52
        pts_top.append((x, cy - y_off))
        pts_bot.append((x, cy + y_off))
    draw.line(pts_top, fill=color, width=4)
    draw.line(pts_bot, fill=color, width=4)
    px = cx + math.sin(t * 3.0) * r * 0.12
    draw.ellipse([px - r * 0.28, cy - r * 0.28, px + r * 0.28, cy + r * 0.28], outline=color, width=3)
    draw.ellipse([px - r * 0.12, cy - r * 0.12, px + r * 0.12, cy + r * 0.12], fill=color)

def draw_arrow(draw, p1, p2, color=C_CYAN, width=4, head=18):
    draw.line([p1, p2], fill=color, width=width)
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    a1, a2 = ang + math.pi * 0.82, ang - math.pi * 0.82
    h1 = (p2[0] + math.cos(a1) * head, p2[1] + math.sin(a1) * head)
    h2 = (p2[0] + math.cos(a2) * head, p2[1] + math.sin(a2) * head)
    draw.polygon([p2, h1, h2], fill=color)


# ==============================================================================
# 6. 15 FRAME-SYNCED HIGH-DETAIL BEATS (02:54.55 -> 04:27.95)
# ==============================================================================
def render_beat(img, draw, t):
    # ------------------------------------------------------------------
    # BEAT 1 (0.00 - 4.60): Dark Sealed Testing Lab Chamber
    # ------------------------------------------------------------------
    if t < 4.60:
        draw_hud_overlay(img, draw, t, "01 // DARK LAB TEST")
        cx, cy = W // 2, H // 2
        p = ease_out_cubic(t / 1.4)

        # Dark chamber box
        draw_panel(draw, [cx - 460, cy - 250, cx + 460, cy + 250], border=C_CYAN, fill=(6, 10, 18, 245), radius=24, width=4)
        draw_phone(draw, cx, cy + 10, 180, 320, border_col=C_BORDER, screen_fill=(4, 6, 10, 255))

        # Horizontal scanning laser beam
        scan_x = int(lerp(cx - 380, cx + 380, (t * 0.7) % 1.0))
        draw.line([(scan_x, cy - 220), (scan_x, cy + 220)], fill=(0, 229, 255, 160), width=3)

        draw_text_center(draw, (cx, cy - 295), "DARK TESTING LAB  •  1% APL RULE", get_font(36, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 295), "ZERO AMBIENT LIGHT CHAMBER", get_font(26, True, mono=True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 2 (4.60 - 13.60): 99% Screen Pitch Black + 1% Tiny White Dot!
    # ------------------------------------------------------------------
    if t < 13.60:
        dt = t - 4.60
        draw_hud_overlay(img, draw, t, "02 // 99% OFF  |  1% DOT")
        cx, cy = W // 2, H // 2

        draw_phone(draw, cx, cy, 340, 610, border_col=C_CYAN, screen_fill=(3, 5, 8, 255))

        # Left label: 99% BLACK / OFF
        draw_panel(draw, [160, cy - 85, 620, cy + 85], border=C_BORDER, fill=(10, 18, 32, 235), radius=18, width=3)
        draw_text_center(draw, (390, cy - 22), "99% SCREEN", get_font(44, True), C_WHITE)
        draw_text_center(draw, (390, cy + 36), "COMPLETELY OFF (BLACK)", get_font(22, True, mono=True), C_MUTED)
        draw_arrow(draw, (625, cy), (cx - 178, cy), C_MUTED, width=3, head=14)

        # Tiny blazing 1% white dot ignites at dt > 4.2s
        if dt > 4.2:
            dp = ease_out_back((dt - 4.2) / 0.5)
            r = int(14 * dp)
            def glow_dot(g, s):
                g.ellipse([(cx - 48)*s, (cy - 48)*s, (cx + 48)*s, (cy + 48)*s], fill=(232, 244, 255, 220))
            draw_glow_layer(img, glow_dot, blur_radius=24, alpha_scale=0.8)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 255))

            draw_panel(draw, [W - 620, cy - 85, W - 160, cy + 85], border=C_CYAN, fill=(12, 28, 48, 240), radius=18, width=3)
            draw_text_center(draw, (W - 390, cy - 22), "ONLY 1% DOT", get_font(44, True), C_CYAN)
            draw_text_center(draw, (W - 390, cy + 36), "SINGLE WHITE WINDOW", get_font(22, True, mono=True), C_WHITE)
            draw_arrow(draw, (W - 625, cy), (cx + 26, cy), C_CYAN, width=4, head=16)
        return

    # ------------------------------------------------------------------
    # BEAT 3 (13.60 - 18.00): 100% Power Supply Forced into That 1% Dot
    # ------------------------------------------------------------------
    if t < 18.00:
        dt = t - 13.60
        draw_hud_overlay(img, draw, t, "03 // POWER CONCENTRATION")
        cx, cy = W // 2, H // 2

        draw_phone(draw, cx, cy, 340, 610, border_col=C_RED, screen_fill=(4, 6, 10, 255))

        # Power bolts converging from 4 corners to center dot
        sources = [(220, 220), (W - 220, 220), (220, H - 220), (W - 220, H - 220)]
        for idx, (sx, sy) in enumerate(sources):
            draw.line([(sx, sy), (cx, cy)], fill=(255, 90, 54, 110), width=4)
            for k in range(3):
                p = (dt * 1.4 + k * 0.33 + idx * 0.1) % 1.0
                px = lerp(sx, cx, p)
                py = lerp(sy, cy, p)
                draw.ellipse([px - 9, py - 9, px + 9, py + 9], fill=C_RED)

        def glow_core(g, s):
            g.ellipse([(cx - 55)*s, (cy - 55)*s, (cx + 55)*s, (cy + 55)*s], fill=(255, 255, 255, 240))
        draw_glow_layer(img, glow_core, blur_radius=26, alpha_scale=0.85)
        draw.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=(255, 255, 255, 255))
        draw_text_center(draw, (cx, H - 115), "100% DISPLAY POWER  →  1% AREA", get_font(38, True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 4 (18.00 - 24.15): 2-Second Spike to 6000 Nits -> Legal Box Stamp
    # ------------------------------------------------------------------
    if t < 24.15:
        dt = t - 18.00
        draw_hud_overlay(img, draw, t, "04 // 2-SECOND LEGAL LOOPHOLE")
        cx, cy = W // 2, H // 2 - 20

        # Light meter bar surging to 6000 NITS
        p = ease_out_cubic(dt / 1.8)
        nits = int(6000 * p)
        draw_panel(draw, [cx - 460, cy - 200, cx + 460, cy + 160], border=C_CYAN, fill=(12, 24, 42, 240), radius=24, width=4)
        draw_text_center(draw, (cx, cy - 130), "LAB LIGHT METER", get_font(26, True, mono=True), C_MUTED)
        draw_text_center(draw, (cx, cy - 25), f"{nits:,} NITS", get_font(104, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 80), "PEAK DURATION: ONLY 2 SECONDS", get_font(30, True, mono=True), C_RED)

        # Legal Box Claim stamp slams down at dt > 3.6s
        if dt > 3.6:
            sp = ease_out_back((dt - 3.6) / 0.45)
            sy = int(lerp(H + 80, H - 155, sp))
            draw_panel(draw, [cx - 360, sy - 42, cx + 360, sy + 42], border=C_RED, fill=(45, 14, 18, 245), radius=14, width=4)
            draw_text_center(draw, (cx, sy), "LEGAL RIGHT TO PRINT ON BOX", get_font(34, True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 5 (24.15 - 28.40): Full White Screen in Real Sun -> Game Reverses
    # ------------------------------------------------------------------
    if t < 28.40:
        dt = t - 24.15
        draw_hud_overlay(img, draw, t, "05 // 100% WHITE SCREEN")
        cx, cy = W // 2, H // 2

        ep = ease_out_cubic(dt / 1.5)
        draw_phone(draw, cx, cy, 340, 610, border_col=C_RED, screen_fill=(10, 16, 26, 255))
        # White window expanding from 1% dot to 100% full screen
        ww = int(lerp(24, 290, ep))
        wh = int(lerp(24, 550, ep))
        draw.rounded_rectangle([cx - ww // 2, cy - wh // 2, cx + ww // 2, cy + wh // 2],
                               radius=16, fill=(220, 236, 250, 235))
        draw_text_center(draw, (cx, cy), "100%\nWHITE", get_font(48, True), C_BG_BASE)

        if dt > 1.8:
            draw_panel(draw, [cx + 220, cy - 75, cx + 680, cy + 75], border=C_RED, fill=(45, 14, 18, 240), radius=18, width=3)
            draw_text_center(draw, (cx + 450, cy - 18), "GAME REVERSES", get_font(38, True), C_RED)
            draw_text_center(draw, (cx + 450, cy + 34), "PHYSICS TAKES OVER", get_font(22, True, mono=True), C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 6 (28.40 - 38.50): OLED Organic LEDs Overheating & Permanent Burn-In
    # ------------------------------------------------------------------
    if t < 38.50:
        dt = t - 28.40
        draw_hud_overlay(img, draw, t, "06 // OLED THERMAL MELTDOWN")
        cx, cy = W // 2 - 120, H // 2

        heat = clamp((dt - 2.0) / 6.5) if dt > 2.0 else 0.0
        # 8x6 grid of organic LED subpixels shifting from cyan -> fiery orange-red
        cols, rows = 8, 6
        grid_w, grid_h = 640, 440
        x0, y0 = cx - grid_w // 2, cy - grid_h // 2
        draw_panel(draw, [x0 - 24, y0 - 24, x0 + grid_w + 24, y0 + grid_h + 24],
                   border=C_RED if heat > 0.4 else C_CYAN, fill=(10, 16, 28, 240), radius=20, width=4)

        for r in range(rows):
            for c in range(cols):
                px = x0 + c * 80 + 12
                py = y0 + r * 73 + 12
                col = (int(lerp(0, 255, heat)), int(lerp(229, 75, heat)), int(lerp(255, 45, heat)), 225)
                draw.rounded_rectangle([px, py, px + 56, py + 48], radius=8, fill=col)

        # Right side: Live Thermometer Gauge
        tx = W - 360
        draw_panel(draw, [tx - 150, cy - 230, tx + 150, cy + 230], border=C_RED if heat > 0.4 else C_BORDER, fill=(16, 22, 36, 235), radius=22, width=3)
        temp_c = int(34 + heat * 56)
        bar_h = int(240 * (0.2 + 0.8 * heat))
        draw.rounded_rectangle([tx - 24, cy + 90 - bar_h, tx + 24, cy + 90], radius=12, fill=C_RED if heat > 0.4 else C_CYAN)
        draw.rounded_rectangle([tx - 26, cy - 150, tx + 26, cy + 92], radius=14, outline=C_WHITE, width=3)
        draw_text_center(draw, (tx, cy + 145), f"{temp_c}°C", get_font(54, True), C_RED if heat > 0.4 else C_WHITE)
        draw_text_center(draw, (tx, cy - 190), "OLED TEMP", get_font(24, True, mono=True), C_MUTED)

        if heat > 0.6:
            draw_text_center(draw, (cx, cy + 285), "PERMANENT ORGANIC LAYER BURN-IN RISK", get_font(34, True), C_RED)
        else:
            draw_text_center(draw, (cx, cy + 285), "MILLIONS OF ORGANIC LEDs", get_font(34, True, mono=True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 7 (38.50 - 46.55): Thermal Controller Drops 6000 -> 1200–1500 Nits Lock
    # ------------------------------------------------------------------
    if t < 46.55:
        dt = t - 38.50
        draw_hud_overlay(img, draw, t, "07 // THERMAL THROTTLE")
        cx, cy = W // 2, H // 2 + 20

        drop_p = ease_in_out_cubic((dt - 1.5) / 2.6) if dt > 1.5 else 0.0
        cur_nits = int(lerp(6000, 1400, drop_p))

        # Left: Thermal Controller Chip
        lx = int(W * 0.28)
        draw_panel(draw, [lx - 210, cy - 140, lx + 210, cy + 140], border=C_CYAN, fill=(12, 26, 46, 240), radius=22, width=4)
        draw_text_center(draw, (lx, cy - 26), "THERMAL", get_font(48, True), C_WHITE)
        draw_text_center(draw, (lx, cy + 36), "CONTROLLER", get_font(36, True, mono=True), C_CYAN)
        draw_arrow(draw, (lx + 225, cy), (W * 0.50, cy), C_RED, width=6, head=22)

        # Right: Dropping Brightness Bar
        rx = int(W * 0.68)
        draw_panel(draw, [rx - 280, cy - 240, rx + 280, cy + 240], border=C_RED if drop_p > 0.5 else C_CYAN, fill=(14, 24, 42, 235), radius=24, width=3)
        bar_h = int(lerp(280, 75, drop_p))
        draw.rounded_rectangle([rx - 190, cy + 140 - bar_h, rx - 90, cy + 140], radius=10, fill=C_RED if drop_p > 0.5 else C_CYAN)
        draw.rounded_rectangle([rx - 192, cy - 142, rx - 88, cy + 142], radius=12, outline=C_BORDER, width=3)

        draw_text_center(draw, (rx + 85, cy - 35), f"{cur_nits}", get_font(84, True), C_WHITE)
        draw_text_center(draw, (rx + 85, cy + 38), "NITS", get_font(36, True, mono=True), C_RED if drop_p > 0.5 else C_CYAN)
        if drop_p > 0.85:
            draw_text_center(draw, (rx, cy + 195), "LOCKED AT 1200–1500 NITS", get_font(26, True, mono=True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 8 (46.55 - 53.35): After 2 Mins in Sun -> Drops Further to 800 Nits
    # ------------------------------------------------------------------
    if t < 53.35:
        dt = t - 46.55
        draw_hud_overlay(img, draw, t, "08 // 2 MIN IN SUNLIGHT")
        cx, cy = W // 2, H // 2

        p = ease_in_out_cubic(dt / 3.5)
        nits = int(lerp(1400, 800, p))

        # Horizontal step-down bar chart: 6000 -> 1400 -> 800
        bars = [
            ("BOX CLAIM",       6000, 1.00, C_MUTED),
            ("INITIAL LOCK",    1400, 0.25, C_CYAN),
            ("AFTER 2 MIN SUN", nits, lerp(0.25, 0.14, p), C_RED),
        ]
        for i, (lbl, val, frac, col) in enumerate(bars):
            by = cy - 160 + i * 155
            draw.text((260, by - 44), lbl, font=get_font(26, True, mono=True), fill=col)
            draw.rounded_rectangle([260, by, 1460, by + 62], radius=12, fill=(14, 22, 38, 220), outline=C_BORDER, width=2)
            bw = max(60, int(1200 * frac))
            draw.rounded_rectangle([264, by + 4, 264 + bw, by + 58], radius=10, fill=col)
            draw.text((1490, by + 10), f"{val} NITS", font=get_font(36, True), fill=C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 9 (53.35 - 58.15): Chapter Transition -> REFRESH RATE Speed Illusion
    # ------------------------------------------------------------------
    if t < 58.15:
        dt = t - 53.35
        draw_hud_overlay(img, draw, t, "09 // SPEED ILLUSION")
        cx, cy = W // 2, H // 2
        p = ease_out_back(dt / 0.65)

        # High-speed horizontal streak lines
        for i in range(14):
            sy = 180 + i * 54
            sx = int(((dt * (900 + i * 80)) + i * 190) % (W + 400)) - 200
            draw.line([(sx, sy), (sx + 180, sy)], fill=(0, 229, 255, 65), width=3)

        def glow_rr(g, s):
            g.rounded_rectangle([(cx - 460)*s, (cy - 135)*s, (cx + 460)*s, (cy + 135)*s],
                                radius=26*s, outline=(*C_CYAN, 220), width=int(10*s))
        draw_glow_layer(img, glow_rr, blur_radius=20, alpha_scale=0.65)

        draw_panel(draw, [cx - 460 * p, cy - 135 * p, cx + 460 * p, cy + 135 * p],
                   border=C_CYAN, fill=(12, 28, 48, 240), radius=26, width=4)
        draw_text_center(draw, (cx, cy - 22), "REFRESH RATE", get_font(88, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 68), "60 Hz  →  120 Hz  →  144 Hz", get_font(32, True, mono=True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 10 (58.15 - 65.65): 60Hz vs 120Hz Live Motion Comparison
    # ------------------------------------------------------------------
    if t < 65.65:
        dt = t - 58.15
        draw_hud_overlay(img, draw, t, "10 // 60 Hz VS 120 Hz")
        cy = H // 2

        # Left: 60Hz (intentionally stepped/choppy movement)
        lx = int(W * 0.28)
        draw_panel(draw, [lx - 320, cy - 250, lx + 320, cy + 250], border=C_BORDER, fill=(14, 24, 42, 230), radius=24, width=3)
        draw_text_center(draw, (lx, cy - 185), "60 Hz (OLD)", get_font(44, True), C_MUTED)
        stepped_t = math.floor(dt * 7.0) / 7.0
        bx_60 = lx + math.sin(stepped_t * 3.0) * 210
        draw.line([(lx - 220, cy), (lx + 220, cy)], fill=C_BORDER, width=4)
        draw.ellipse([bx_60 - 32, cy - 32, bx_60 + 32, cy + 32], fill=C_MUTED, outline=C_WHITE, width=3)
        draw_text_center(draw, (lx, cy + 165), "NOTICEABLE STEP GAP", get_font(24, True, mono=True), C_MUTED)

        # Right: 120Hz (silky smooth continuous movement + motion trail)
        rx = int(W * 0.72)
        draw_panel(draw, [rx - 320, cy - 250, rx + 320, cy + 250], border=C_CYAN, fill=(12, 28, 48, 235), radius=24, width=4)
        draw_text_center(draw, (rx, cy - 185), "120 Hz (SMOOTH)", get_font(44, True), C_CYAN)
        draw.line([(rx - 220, cy), (rx + 220, cy)], fill=(0, 229, 255, 110), width=4)
        for trail in range(4, 0, -1):
            tx_pos = rx + math.sin((dt - trail * 0.03) * 3.0) * 210
            draw.ellipse([tx_pos - 26, cy - 26, tx_pos + 26, cy + 26], fill=(0, 229, 255, 40 * (5 - trail)))
        bx_120 = rx + math.sin(dt * 3.0) * 210
        draw.ellipse([bx_120 - 32, cy - 32, bx_120 + 32, cy + 32], fill=C_CYAN, outline=C_WHITE, width=3)
        draw_text_center(draw, (rx, cy + 165), "INSTANTLY FELT BY EYE", get_font(24, True, mono=True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 11 (65.65 - 71.95): 60 Hz = 60 Frames/Sec = 16.5 ms Gap
    # ------------------------------------------------------------------
    if t < 71.95:
        dt = t - 65.65
        draw_hud_overlay(img, draw, t, "11 // 16.5 ms FRAME GAP")
        cx, cy = W // 2, H // 2

        draw_text_center(draw, (cx, 175), "60 Hz  =  60 FRAMES / SECOND", get_font(52, True), C_WHITE)

        # Two frame boxes separated by wide caliper gap
        draw_panel(draw, [310, cy - 130, 670, cy + 130], border=C_CYAN, fill=(14, 28, 48, 235), radius=18, width=3)
        draw_text_center(draw, (490, cy), "FRAME 1", get_font(42, True), C_WHITE)

        draw_panel(draw, [1250, cy - 130, 1610, cy + 130], border=C_CYAN, fill=(14, 28, 48, 235), radius=18, width=3)
        draw_text_center(draw, (1430, cy), "FRAME 2", get_font(42, True), C_WHITE)

        # Animated caliper gap indicator
        draw_arrow(draw, (960, cy), (690, cy), C_RED, width=5, head=18)
        draw_arrow(draw, (960, cy), (1230, cy), C_RED, width=5, head=18)
        draw_panel(draw, [780, cy - 60, 1140, cy + 60], border=C_RED, fill=(40, 14, 18, 240), radius=16, width=3)
        draw_text_center(draw, (960, cy), "16.5 ms GAP", get_font(44, True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 12 (71.95 - 76.50): 120 Hz Cuts Gap in HALF -> 8 ms
    # ------------------------------------------------------------------
    if t < 76.50:
        dt = t - 71.95
        draw_hud_overlay(img, draw, t, "12 // GAP CUT IN HALF")
        cx, cy = W // 2, H // 2

        p = ease_in_out_cubic(dt / 1.6)
        gap_half = int(lerp(290, 145, p))
        ms_val = lerp(16.5, 8.3, p)

        draw_text_center(draw, (cx, 175), "120 Hz  →  GAP CUT IN HALF", get_font(52, True), C_CYAN)

        draw_panel(draw, [cx - gap_half - 300, cy - 130, cx - gap_half, cy + 130], border=C_CYAN, fill=(14, 28, 48, 235), radius=18, width=3)
        draw_text_center(draw, (cx - gap_half - 150, cy), "FRAME 1", get_font(40, True), C_WHITE)

        draw_panel(draw, [cx + gap_half, cy - 130, cx + gap_half + 300, cy + 130], border=C_CYAN, fill=(14, 28, 48, 235), radius=18, width=3)
        draw_text_center(draw, (cx + gap_half + 150, cy), "FRAME 2", get_font(40, True), C_WHITE)

        draw_panel(draw, [cx - 130, cy - 55, cx + 130, cy + 55], border=C_CYAN, fill=(12, 34, 56, 245), radius=16, width=4)
        draw_text_center(draw, (cx, cy), f"{ms_val:.1f} ms", get_font(48, True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 13 (76.50 - 81.95): Human Eye Catches Half Gap -> Butter-Smooth Scroll
    # ------------------------------------------------------------------
    if t < 81.95:
        dt = t - 76.50
        draw_hud_overlay(img, draw, t, "13 // BUTTER SMOOTH")
        cy = H // 2

        # Left: Eye tracking smoothly
        lx = int(W * 0.30)
        draw_panel(draw, [lx - 210, cy - 180, lx + 210, cy + 180], border=C_CYAN, fill=(12, 26, 46, 235), radius=24, width=3)
        draw_eye_icon(draw, lx, cy - 25, 110, dt, C_CYAN)
        draw_text_center(draw, (lx, cy + 115), "EYE DETECTS 8 ms", get_font(28, True, mono=True), C_CYAN)

        # Right: Silky scrolling phone feed
        rx = int(W * 0.68)
        draw_phone(draw, rx, cy, 320, 560, border_col=C_CYAN, screen_fill=(10, 20, 36, 245))
        scroll_off = int((dt * 190) % 120)
        for k in range(4):
            ky = cy - 220 + k * 120 - scroll_off
            if cy - 230 < ky < cy + 190:
                draw.rounded_rectangle([rx - 120, ky, rx + 120, ky + 85], radius=14, fill=(18, 36, 62, 235), outline=C_CYAN, width=2)
        draw_text_center(draw, (rx, cy + 335), "BUTTER-SMOOTH SCROLLING", get_font(32, True), C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 14 (81.95 - 87.20): Above 120Hz -> Physics & Biology Link Breaks!
    # ------------------------------------------------------------------
    if t < 87.20:
        dt = t - 81.95
        draw_hud_overlay(img, draw, t, "14 // BIOLOGY LIMIT")
        cx, cy = W // 2, H // 2

        brk = ease_out_cubic((dt - 1.6) / 0.7) if dt > 1.6 else 0.0
        sep = int(brk * 90)

        # Left: PHYSICS
        lx = int(W * 0.27) - sep
        draw_panel(draw, [lx - 210, cy - 125, lx + 210, cy + 125], border=C_CYAN, fill=(12, 28, 48, 235), radius=22, width=4)
        draw_text_center(draw, (lx, cy), "PHYSICS", get_font(52, True), C_CYAN)

        # Right: HUMAN BIOLOGY
        rx = int(W * 0.73) + sep
        draw_panel(draw, [rx - 230, cy - 125, rx + 230, cy + 125], border=C_RED if brk > 0.2 else C_CYAN, fill=(28, 16, 26, 235), radius=22, width=4)
        draw_text_center(draw, (rx, cy), "BIOLOGY", get_font(52, True), C_WHITE)

        # Snapping bridge in middle
        if brk < 0.25:
            draw.line([(lx + 215, cy), (rx - 235, cy)], fill=C_CYAN, width=8)
        else:
            draw.line([(lx + 215, cy), (cx - 45, cy - 25)], fill=C_RED, width=6)
            draw.line([(cx + 45, cy + 25), (rx - 235, cy)], fill=C_RED, width=6)
            draw_radar_rings(draw, cx, cy, 35, dt - 1.6, C_RED, count=2)
            draw_text_center(draw, (cx, cy + 195), "ABOVE 120 Hz  •  LINK BREAKS", get_font(38, True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 15 (87.20 - 93.40): 120Hz vs 144Hz -> Only ~1 Millisecond Difference!
    # ------------------------------------------------------------------
    dt = t - 87.20
    draw_hud_overlay(img, draw, t, "15 // ONLY 1 MILLISECOND")
    cx, cy = W // 2, H // 2

    # Top row comparison
    draw_panel(draw, [240, 210, 780, 410], border=C_CYAN, fill=(14, 28, 48, 235), radius=22, width=3)
    draw_text_center(draw, (510, 280), "120 Hz", get_font(64, True), C_WHITE)
    draw_text_center(draw, (510, 355), "8.3 ms / FRAME", get_font(28, True, mono=True), C_CYAN)

    draw_panel(draw, [1140, 210, 1680, 410], border=C_RED, fill=(32, 16, 22, 235), radius=22, width=3)
    draw_text_center(draw, (1410, 280), "144 Hz", get_font(64, True), C_WHITE)
    draw_text_center(draw, (1410, 355), "6.9 ms / FRAME", get_font(28, True, mono=True), C_RED)

    draw_text_center(draw, (cx, 310), "VS", get_font(56, True), C_MUTED)

    # Bottom giant delta callout
    p = ease_out_back((dt - 1.6) / 0.6) if dt > 1.6 else 0.0
    if p > 0.05:
        def glow_1ms(g, s):
            g.rounded_rectangle([(cx - 460)*s, (620)*s, (cx + 460)*s, (860)*s],
                                radius=26*s, outline=(*C_RED, 220), width=int(10*s))
        draw_glow_layer(img, glow_1ms, blur_radius=20, alpha_scale=0.65)
        draw_panel(draw, [cx - 460 * p, 620, cx + 460 * p, 860], border=C_RED, fill=(42, 14, 18, 240), radius=26, width=4)
        draw_text_center(draw, (cx, 705), "~1 MILLISECOND", get_font(86, True), C_WHITE)
        draw_text_center(draw, (cx, 795), "DIFFERENCE PER FRAME", get_font(30, True, mono=True), C_RED)


# ==============================================================================
# 7. MULTIPROCESSING FRAME RENDERER
# ==============================================================================
_MASTER_BG = None

def _init_worker():
    global _MASTER_BG
    _MASTER_BG = build_master_background()

def render_single_frame(frame_idx):
    t_local = frame_idx / FPS
    img = _MASTER_BG.copy()
    draw = ImageDraw.Draw(img, "RGBA")
    render_beat(img, draw, t_local)
    return img.convert("RGB").tobytes()


# ==============================================================================
# 8. PROCEDURAL 48kHz STEREO SFX + VOICEOVER SLICER
# ==============================================================================
def _env_ad(n, attack_s, sr=SAMPLE_RATE):
    a = max(1, int(attack_s * sr))
    env = np.ones(n, dtype=np.float32)
    env[:min(a, n)] = np.linspace(0.0, 1.0, min(a, n))
    env[min(a, n):] = np.linspace(1.0, 0.0, max(0, n - min(a, n))) ** 1.8
    return env

def synth_sfx(kind, sr=SAMPLE_RATE):
    rng = np.random.default_rng(103)
    if kind == "pop":
        n = int(0.11 * sr)
        f = np.linspace(520, 160, n)
        sig = np.sin(2 * np.pi * np.cumsum(f) / sr) * _env_ad(n, 0.006, sr) * 0.55
    elif kind == "whoosh":
        n = int(0.32 * sr)
        noise = rng.normal(0, 1, n).astype(np.float32)
        sig = np.convolve(noise, np.ones(18, dtype=np.float32) / 18.0, mode="same") * _env_ad(n, 0.12, sr) * 0.42
    elif kind == "tick":
        n = int(0.045 * sr)
        t = np.linspace(0, 0.045, n)
        sig = np.sin(2 * np.pi * 1850 * t) * _env_ad(n, 0.002, sr) * 0.35
    elif kind == "error":
        n = int(0.28 * sr)
        t = np.linspace(0, 0.28, n)
        sig = (np.sin(2*np.pi*190*t) + 0.5*np.sin(2*np.pi*265*t)) * _env_ad(n, 0.01, sr) * 0.40
    elif kind == "thud":
        n = int(0.26 * sr)
        f = np.linspace(145, 42, n)
        sig = np.sin(2 * np.pi * np.cumsum(f) / sr) * _env_ad(n, 0.008, sr) * 0.65
    elif kind == "ping":
        n = int(0.35 * sr)
        t = np.linspace(0, 0.35, n)
        sig = (np.sin(2*np.pi*980*t) + 0.3*np.sin(2*np.pi*1960*t)) * _env_ad(n, 0.005, sr) * 0.32
    elif kind == "riser":
        n = int(0.65 * sr)
        f = np.linspace(180, 740, n)
        sig = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.linspace(0.0, 1.0, n) ** 1.5 * 0.28
    elif kind == "chime":
        n = int(0.55 * sr)
        t = np.linspace(0, 0.55, n)
        sig = (np.sin(2*np.pi*523.25*t) + 0.6*np.sin(2*np.pi*659.25*t) + 0.4*np.sin(2*np.pi*783.99*t)) * _env_ad(n, 0.015, sr) * 0.30
    else:
        sig = np.zeros(int(0.1 * sr), dtype=np.float32)
    return np.stack([sig, sig], axis=1)

SFX_EVENTS = [
    (0.15, "thud",   0.85),
    (2.10, "ping",   0.75),
    (4.65, "whoosh", 0.80),
    (8.85, "pop",    0.90),
    (9.10, "ping",   0.80),
    (13.65, "riser", 0.80),
    (16.10, "pop",   0.85),
    (18.05, "tick",  0.75),
    (19.80, "ping",  0.85),
    (21.65, "thud",  0.95),
    (24.20, "whoosh",0.85),
    (26.20, "error", 0.85),
    (28.45, "whoosh",0.80),
    (32.40, "riser", 0.80),
    (35.80, "error", 0.90),
    (38.55, "tick",  0.75),
    (40.80, "thud",  0.90),
    (44.20, "tick",  0.75),
    (46.60, "whoosh",0.80),
    (50.20, "thud",  0.85),
    (53.40, "whoosh",0.90),
    (55.40, "pop",   0.90),
    (55.80, "chime", 0.85),
    (58.20, "whoosh",0.80),
    (62.00, "chime", 0.80),
    (65.70, "tick",  0.75),
    (68.40, "pop",   0.85),
    (72.00, "whoosh",0.85),
    (73.80, "pop",   0.90),
    (76.55, "whoosh",0.80),
    (79.20, "chime", 0.85),
    (82.00, "riser", 0.80),
    (83.60, "error", 0.90),
    (87.25, "pop",   0.85),
    (88.85, "thud",  0.95),
]

def find_voiceover_file():
    for pattern in ["Silicon_Logic_V2_7min_Master.wav", "*Silicon*Master*.wav", "*.wav", "*.mp3"]:
        matches = [m for m in glob.glob(pattern) if not m.startswith("_temp_")]
        if matches:
            return matches[0]
    return None

def build_audio_mix(out_wav):
    total_samples = int(round(DURATION * SAMPLE_RATE))
    mix = np.zeros((total_samples, 2), dtype=np.float32)

    vo_path = find_voiceover_file()
    if vo_path:
        print(f"[Audio] Found voiceover: {vo_path} (slicing {PART_START:.2f}s -> {PART_END:.2f}s)")
        tmp_vo = "_temp_vo_p3.wav"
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
    print(f"=== Silicon Logic Part 3 Render ({DURATION:.2f}s | {TOTAL_FRAMES} frames @ {FPS}fps) ===")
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

    with open("ffmpeg_render_p3.log", "w") as logf:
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
        print(f"ERROR: FFmpeg exited with code {ret}. Check ffmpeg_render_p3.log.")
        sys.exit(ret)

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", OUTPUT_VIDEO],
        capture_output=True, text=True
    )
    print(f"=== DONE in {time.time() - t0:.1f}s | Output: {OUTPUT_VIDEO} | Duration: {probe.stdout.strip()}s ===")


if __name__ == "__main__":
    main()
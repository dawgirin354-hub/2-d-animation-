#!/usr/bin/env python3
"""
Silicon Logic — Part 4 of 5 (04:27.95 -> 06:00.35, exact 92.40s)
Audio-Synced 2D Tech-Blueprint Animation Engine + Procedural 48kHz Stereo SFX

GitHub Actions / Mobile-Friendly Standalone Script:
- Pure Python (Pillow + NumPy + FFmpeg raw RGB24 pipe)
- Zero Chromium / Zero Playwright / Low RAM (<600 MB) / Fast CPU Render
- Auto-finds Silicon_Logic_V2_7min_Master.wav in repo root & slices 267.95s -> 360.35s
- Mixes frame-accurate procedural SFX with exact narration pauses
- Output: part4_silicon_logic.mp4 (1920x1080, 30fps, H.264 + AAC 48kHz stereo)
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
PART_START = 267.95
PART_END = 360.35
DURATION = PART_END - PART_START
TOTAL_FRAMES = int(round(DURATION * FPS))
SAMPLE_RATE = 48000
NUM_WORKERS = 2

OUTPUT_VIDEO = "part4_silicon_logic.mp4"
TEMP_AUDIO_WAV = "_temp_part4_mix.wav"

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
    draw.text((70, 50), f"SILICON LOGIC // P4 // {beat_label}", font=f_mono, fill=(127, 162, 196, 170))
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

def draw_phone(draw, cx, cy, w, h, border_col=C_CYAN, screen_fill=(10, 20, 36, 245)):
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

def draw_blinking_eye(draw, cx, cy, r, open_amt, color=C_CYAN):
    """open_amt in [0.05..1.0] controls blink closure smoothly."""
    pts_top, pts_bot = [], []
    for i in range(25):
        u = -1.0 + 2.0 * i / 24.0
        x = cx + u * r
        y_off = math.cos(u * math.pi * 0.5) * r * 0.52 * open_amt
        pts_top.append((x, cy - y_off))
        pts_bot.append((x, cy + y_off))
    draw.line(pts_top, fill=color, width=5)
    draw.line(pts_bot, fill=color, width=5)
    if open_amt > 0.25:
        pr = r * 0.28 * min(1.0, open_amt * 1.15)
        draw.ellipse([cx - pr, cy - pr, cx + pr, cy + pr], outline=color, width=4)
        draw.ellipse([cx - pr * 0.45, cy - pr * 0.45, cx + pr * 0.45, cy + pr * 0.45], fill=color)

def draw_brain_nodes(draw, cx, cy, r, t, color=C_CYAN):
    nodes = [
        (-0.55, -0.35), (-0.15, -0.60), (0.35, -0.45), (0.62, -0.10),
        (-0.62, 0.15), (-0.20, 0.05), (0.22, 0.10), (0.48, 0.40),
        (-0.32, 0.52), (0.08, 0.55)
    ]
    edges = [(0,1),(1,2),(2,3),(0,4),(0,5),(1,5),(2,6),(3,6),(3,7),(4,5),(5,6),(6,7),(4,8),(5,8),(8,9),(6,9),(7,9)]
    pts = [(cx + nx * r, cy + ny * r) for nx, ny in nodes]
    for a, b in edges:
        draw.line([pts[a], pts[b]], fill=(*color, 130), width=2)
    for idx, (px, py) in enumerate(pts):
        nr = 6 + 3 * math.sin(t * 5.0 + idx)
        draw.ellipse([px - nr, py - nr, px + nr, py + nr], fill=color)

def draw_arrow(draw, p1, p2, color=C_CYAN, width=4, head=18):
    draw.line([p1, p2], fill=color, width=width)
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    a1, a2 = ang + math.pi * 0.82, ang - math.pi * 0.82
    h1 = (p2[0] + math.cos(a1) * head, p2[1] + math.sin(a1) * head)
    h2 = (p2[0] + math.cos(a2) * head, p2[1] + math.sin(a2) * head)
    draw.polygon([p2, h1, h2], fill=color)


# ==============================================================================
# 6. 12 FRAME-SYNCED HIGH-DETAIL BEATS (04:27.95 -> 06:00.35)
# ==============================================================================
def render_beat(img, draw, t):
    # ------------------------------------------------------------------
    # BEAT 1 (0.00 - 5.70): Human Eye Blink = 300 Milliseconds
    # ------------------------------------------------------------------
    if t < 5.70:
        draw_hud_overlay(img, draw, t, "01 // EYE BLINK SPEED")
        cx, cy = W // 2, H // 2 - 40

        # Smooth blink animation around t=2.4 -> 3.0s
        open_amt = 1.0
        if 2.3 < t < 2.9:
            phase = (t - 2.3) / 0.6
            open_amt = abs(math.cos(phase * math.pi))
            open_amt = max(0.06, open_amt)

        draw_blinking_eye(draw, cx, cy, 220, open_amt, C_CYAN)
        draw_panel(draw, [cx - 340, cy + 170, cx + 340, cy + 285], border=C_CYAN, fill=(12, 26, 46, 240), radius=20, width=3)
        draw_text_center(draw, (cx, cy + 210), "1 EYE BLINK = 300 ms", get_font(48, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 258), "HUMAN BIOLOGICAL BASELINE", get_font(22, True, mono=True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 2 (5.70 - 12.70): 300x Faster Than a Single Blink!
    # ------------------------------------------------------------------
    if t < 12.70:
        dt = t - 5.70
        draw_hud_overlay(img, draw, t, "02 // 300x FASTER THAN BLINK")
        cx, cy = W // 2, H // 2

        p = ease_out_cubic(dt / 1.4)
        # Giant bar: 300 ms blink
        draw.text((240, 250), "1 EYE BLINK", font=get_font(30, True, mono=True), fill=C_CYAN)
        draw.rounded_rectangle([240, 295, 240 + int(1400 * p), 375], radius=12, fill=C_CYAN)
        draw.text((1460, 250), "300 ms", font=get_font(38, True), fill=C_WHITE)

        # Microscopic sliver: 1 ms difference
        draw.text((240, 455), "120 Hz vs 144 Hz GAP", font=get_font(30, True, mono=True), fill=C_RED)
        draw.rounded_rectangle([240, 500, 1640, 580], radius=12, fill=(14, 22, 38, 220), outline=C_BORDER, width=2)
        draw.rounded_rectangle([244, 504, 256, 576], radius=4, fill=C_RED)
        draw.text((285, 518), "1 ms (BARELY VISIBLE)", font=get_font(34, True), fill=C_RED)

        if dt > 2.2:
            bp = ease_out_back((dt - 2.2) / 0.5)
            by = int(lerp(H + 80, 760, bp))
            draw_panel(draw, [cx - 460, by - 65, cx + 460, by + 65], border=C_RED, fill=(42, 14, 18, 240), radius=22, width=4)
            draw_text_center(draw, (cx, by), "300× FASTER THAN A BLINK", get_font(54, True), C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 3 (12.70 - 20.25): Optic Nerve & Visual Cortex Cannot Process 1 ms
    # ------------------------------------------------------------------
    if t < 20.25:
        dt = t - 12.70
        draw_hud_overlay(img, draw, t, "03 // OPTIC NERVE LIMIT")
        cy = H // 2

        # Left: Eye
        lx = 320
        draw_panel(draw, [lx - 150, cy - 130, lx + 150, cy + 130], border=C_CYAN, fill=(12, 26, 46, 235), radius=22, width=3)
        draw_blinking_eye(draw, lx, cy - 15, 95, 1.0, C_CYAN)
        draw_text_center(draw, (lx, cy + 88), "EYE", get_font(28, True), C_WHITE)

        # Right: Visual Cortex Brain
        rx = W - 320
        draw_panel(draw, [rx - 170, cy - 140, rx + 170, cy + 140], border=C_CYAN, fill=(12, 26, 46, 235), radius=22, width=3)
        draw_brain_nodes(draw, rx, cy - 20, 95, dt, C_CYAN)
        draw_text_center(draw, (rx, cy + 96), "VISUAL CORTEX", get_font(26, True, mono=True), C_WHITE)

        # Optic Nerve cable in middle + Red Biological Wall
        draw.line([(lx + 155, cy), (rx - 175, cy)], fill=(0, 229, 255, 110), width=6)
        draw_text_center(draw, (W // 2, cy - 145), "OPTIC NERVE SIGNAL PATH", get_font(28, True, mono=True), C_MUTED)

        # Rapid 1ms pulses getting blocked at center barrier
        for k in range(6):
            p = (dt * 1.6 + k * 0.16) % 1.0
            px = lerp(lx + 160, W // 2 - 20, p)
            draw.ellipse([px - 7, cy - 7, px + 7, cy + 7], fill=C_CYAN)

        draw_panel(draw, [W // 2 - 35, cy - 95, W // 2 + 35, cy + 95], border=C_RED, fill=(55, 16, 18, 240), radius=10, width=4)
        draw_text_center(draw, (W // 2, cy + 170), "CANNOT DETECT 1 ms DIFFERENCE", get_font(40, True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 4 (20.25 - 23.45): Hidden OS Truth Not Shown in Settings
    # ------------------------------------------------------------------
    if t < 23.45:
        dt = t - 20.25
        draw_hud_overlay(img, draw, t, "04 // HIDDEN OS TRUTH")
        cx, cy = W // 2, H // 2
        p = ease_out_back(dt / 0.55)

        draw_radar_rings(draw, cx, cy, 160, dt, C_RED, count=2)
        draw_panel(draw, [cx - 460 * p, cy - 140 * p, cx + 460 * p, cy + 140 * p],
                   border=C_RED, fill=(36, 14, 20, 240), radius=24, width=4)
        draw_text_center(draw, (cx, cy - 26), "HIDDEN IN SETTINGS", get_font(66, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 56), "WHAT YOUR PHONE DOES SILENTLY", get_font(28, True, mono=True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 5 (23.45 - 36.35): YouTube / Instagram / Games -> OS Locks to 60/90 Hz!
    # ------------------------------------------------------------------
    if t < 36.35:
        dt = t - 23.45
        draw_hud_overlay(img, draw, t, "05 // SILENT OS LOCK")
        cx = W // 2

        # Top 3 App Cards popping sequentially
        apps = [
            (0.0,  cx - 430, "YOUTUBE",   "VIDEO STREAM"),
            (1.9,  cx,       "INSTAGRAM", "FEED SCROLL"),
            (3.8,  cx + 430, "GAMES",     "POPULAR TITLES"),
        ]
        for onset, ax, name, sub in apps:
            if dt >= onset:
                ap = ease_out_back((dt - onset) / 0.45)
                draw_panel(draw, [ax - 175 * ap, 185, ax + 175 * ap, 345], border=C_CYAN, fill=(14, 28, 48, 235), radius=20, width=3)
                draw_text_center(draw, (ax, 245), name, get_font(38, True), C_WHITE)
                draw_text_center(draw, (ax, 300), sub, get_font(20, True, mono=True), C_CYAN)

        # OS Battery Saver drops 144 Hz -> 60/90 Hz at dt > 6.5s
        drop = ease_in_out_cubic((dt - 6.5) / 2.2) if dt > 6.5 else 0.0
        cur_hz = int(lerp(144, 60, drop))

        draw_arrow(draw, (cx, 365), (cx, 505), C_RED if drop > 0.2 else C_CYAN, width=7, head=22)
        draw_text_center(draw, (cx + 250, 435), "OS BATTERY SAVER", get_font(26, True, mono=True), C_RED if drop > 0.2 else C_MUTED)

        draw_panel(draw, [cx - 460, 525, cx + 460, 825], border=C_RED if drop > 0.3 else C_CYAN, fill=(16, 24, 42, 240), radius=26, width=4)
        hz_txt = "60 / 90 Hz LOCKED" if drop > 0.85 else f"{cur_hz} Hz"
        draw_text_center(draw, (cx, 645), hz_txt, get_font(84, True), C_RED if drop > 0.5 else C_WHITE)
        draw_text_center(draw, (cx, 755), "SILENTLY THROTTLED FROM 144 Hz", get_font(28, True, mono=True), C_MUTED)
        return

    # ------------------------------------------------------------------
    # BEAT 6 (36.35 - 45.80): 300 KM/H Sports Car Speedometer Locked at 60 KM/H!
    # ------------------------------------------------------------------
    if t < 45.80:
        dt = t - 36.35
        draw_hud_overlay(img, draw, t, "06 // SPORTS CAR LOCK")
        cx, cy = W // 2, H // 2 + 80
        r = 320

        # Speedometer semicircular dial (180 deg -> 360 deg)
        draw.arc([cx - r, cy - r, cx + r, cy + r], start=180, end=360, fill=C_CYAN, width=10)
        # Red software lock zone (60 -> 300 km/h)
        draw.arc([cx - r + 14, cy - r + 14, cx + r - 14, cy + r - 14], start=216, end=360, fill=(255, 90, 54, 150), width=16)

        # Tick marks 0, 60, 120, 180, 240, 300
        for val in [0, 60, 120, 180, 240, 300]:
            ang = math.radians(180 + (val / 300.0) * 180)
            tx = cx + math.cos(ang) * (r + 48)
            ty = cy + math.sin(ang) * (r + 48)
            draw_text_center(draw, (tx, ty), str(val), get_font(30, True, mono=True), C_RED if val == 60 else C_WHITE)

        # Needle revs up to 60 km/h and bounces against the software lock!
        rev = clamp(dt / 2.8)
        target_speed = 60.0 * ease_out_cubic(rev)
        if dt > 3.0:
            target_speed = 60.0 + abs(math.sin(dt * 12.0)) * 6.0
        n_ang = math.radians(180 + (target_speed / 300.0) * 180)
        nx = cx + math.cos(n_ang) * (r - 40)
        ny = cy + math.sin(n_ang) * (r - 40)
        draw.line([(cx, cy), (nx, ny)], fill=C_RED, width=8)
        draw.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=C_WHITE, outline=C_RED, width=5)

        draw_text_center(draw, (cx, 165), "300 KM/H DIAL  •  60 KM/H SOFTWARE LOCK", get_font(44, True), C_WHITE)
        draw_panel(draw, [cx - 290, cy + 55, cx + 290, cy + 150], border=C_RED, fill=(42, 14, 18, 240), radius=18, width=3)
        draw_text_center(draw, (cx, cy + 102), "LOCKED AT 60 KM/H", get_font(42, True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 7 (45.80 - 53.65): Most Dangerous Impact -> 2K / 4K on a 6.5" Screen
    # ------------------------------------------------------------------
    if t < 53.65:
        dt = t - 45.80
        draw_hud_overlay(img, draw, t, "07 // 4K ON 6.5 INCH")
        cx, cy = W // 2, H // 2
        p = ease_out_back(dt / 0.6)

        def glow_4k(g, s):
            g.rounded_rectangle([(cx - 460)*s, (cy - 150)*s, (cx + 460)*s, (cy + 150)*s],
                                radius=26*s, outline=(*C_RED, 220), width=int(10*s))
        draw_glow_layer(img, glow_4k, blur_radius=20, alpha_scale=0.65)

        draw_radar_rings(draw, cx, cy, 180, dt, C_RED, count=3)
        draw_panel(draw, [cx - 460 * p, cy - 150 * p, cx + 460 * p, cy + 150 * p],
                   border=C_RED, fill=(38, 14, 20, 240), radius=26, width=4)
        draw_text_center(draw, (cx, cy - 35), "2K / 4K RESOLUTION", get_font(76, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 62), "ON A TINY 6.5-INCH PHONE SCREEN", get_font(32, True, mono=True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 8 (53.65 - 64.10): 12-Inch Viewing Distance -> 1080p = 400 PPI
    # ------------------------------------------------------------------
    if t < 64.10:
        dt = t - 53.65
        draw_hud_overlay(img, draw, t, "08 // 12 INCH & 400 PPI")
        cy = H // 2

        # Left: Eye
        lx = 320
        draw_blinking_eye(draw, lx, cy, 115, 1.0, C_CYAN)
        draw_text_center(draw, (lx, cy + 115), "YOUR EYE", get_font(28, True, mono=True), C_WHITE)

        # Right: 6.5" Phone
        rx = W - 360
        draw_phone(draw, rx, cy, 220, 390, border_col=C_CYAN)
        draw_text_center(draw, (rx, cy - 35), "1080p", get_font(48, True), C_WHITE)
        draw_text_center(draw, (rx, cy + 25), "FULL HD", get_font(26, True, mono=True), C_CYAN)
        draw_text_center(draw, (rx, cy + 95), "~400 PPI", get_font(36, True), C_CYAN)

        # Dimension arrow between Eye and Phone: 12 INCHES
        draw_arrow(draw, (W // 2, cy), (lx + 145, cy), C_CYAN, width=5, head=18)
        draw_arrow(draw, (W // 2, cy), (rx - 135, cy), C_CYAN, width=5, head=18)
        draw_panel(draw, [W // 2 - 190, cy - 55, W // 2 + 190, cy + 55], border=C_CYAN, fill=(12, 28, 48, 240), radius=16, width=3)
        draw_text_center(draw, (W // 2, cy), "12 INCHES", get_font(44, True), C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 9 (64.10 - 73.25): Retina Resolving Limit Wall at 400 PPI
    # ------------------------------------------------------------------
    if t < 73.25:
        dt = t - 64.10
        draw_hud_overlay(img, draw, t, "09 // RETINA LIMIT")
        cx, cy = W // 2, H // 2 + 60

        # Axes
        ox, oy = 320, 760
        gw, gh = 1260, 480
        draw.line([(ox, oy), (ox + gw, oy)], fill=C_WHITE, width=4)
        draw.line([(ox, oy), (ox, oy - gh)], fill=C_WHITE, width=4)
        draw.text((ox - 30, oy - gh - 45), "PERCEIVED SHARPNESS", font=get_font(26, True, mono=True), fill=C_MUTED)
        draw.text((ox + gw - 160, oy + 24), "PPI DENSITY", font=get_font(26, True, mono=True), fill=C_MUTED)

        # Sharpness curve rising steeply to 400 PPI, then completely FLAT!
        p = ease_out_cubic(dt / 3.5)
        pts = []
        max_i = max(2, int(60 * p))
        for i in range(max_i):
            u = i / 59.0
            px = ox + u * gw
            if u < 0.45:
                val = ease_out_cubic(u / 0.45) * 0.82
            else:
                val = 0.82
            py = oy - val * gh
            pts.append((px, py))
        if len(pts) >= 2:
            draw.line(pts, fill=C_CYAN, width=8)

        # Vertical Red Ceiling Line at 400 PPI (u = 0.45)
        lim_x = int(ox + 0.45 * gw)
        draw.line([(lim_x, oy), (lim_x, oy - gh)], fill=C_RED, width=5)
        draw_text_center(draw, (lim_x, oy + 42), "400 PPI (RETINA LIMIT)", get_font(30, True), C_RED)
        draw_text_center(draw, (lim_x + 330, oy - int(0.88 * gh)), "FLAT LINE — EYE SEES ZERO EXTRA DETAIL", get_font(30, True, mono=True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 10 (73.25 - 79.85): 1080p == 4K Identical Sharpness to Eyes
    # ------------------------------------------------------------------
    if t < 79.85:
        dt = t - 73.25
        draw_hud_overlay(img, draw, t, "10 // IDENTICAL TO EYES")
        cy = H // 2

        lx, rx = int(W * 0.30), int(W * 0.70)
        draw_panel(draw, [lx - 260, cy - 220, lx + 260, cy + 220], border=C_CYAN, fill=(12, 28, 48, 235), radius=24, width=4)
        draw_text_center(draw, (lx, cy - 30), "1080p", get_font(96, True), C_WHITE)
        draw_text_center(draw, (lx, cy + 70), "CRISP & SHARP", get_font(30, True, mono=True), C_CYAN)

        draw_panel(draw, [rx - 260, cy - 220, rx + 260, cy + 220], border=C_CYAN, fill=(12, 28, 48, 235), radius=24, width=4)
        draw_text_center(draw, (rx, cy - 30), "4K UHD", get_font(96, True), C_WHITE)
        draw_text_center(draw, (rx, cy + 70), "LOOKS IDENTICAL", get_font(30, True, mono=True), C_CYAN)

        draw_text_center(draw, (W // 2, cy), "=", get_font(120, True), C_CYAN)
        draw_text_center(draw, (W // 2, H - 140), "TO HUMAN EYES AT 12 INCHES", get_font(34, True, mono=True), C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 11 (79.85 - 85.20): Real Danger Behind the Screen -> Silicon Chip!
    # ------------------------------------------------------------------
    if t < 85.20:
        dt = t - 79.85
        draw_hud_overlay(img, draw, t, "11 // BEHIND THE SCREEN")
        cx, cy = W // 2, H // 2

        peel = ease_in_out_cubic(dt / 2.4)
        # Top glass layer sliding away to the left
        gx = int(lerp(cx, cx - 320, peel))
        draw_panel(draw, [gx - 190, cy - 240, gx + 190, cy + 240], border=C_BORDER, fill=(18, 34, 58, 175), radius=24, width=3)
        draw_text_center(draw, (gx, cy), "GLASS\nSCREEN", get_font(38, True), C_MUTED)

        # Revealed glowing red Silicon Chip underneath/right
        sx = int(lerp(cx, cx + 220, peel))
        draw_radar_rings(draw, sx, cy, 110, dt, C_RED, count=2)
        draw_panel(draw, [sx - 170, cy - 170, sx + 170, cy + 170], border=C_RED, fill=(45, 16, 20, 240), radius=22, width=4)
        draw_text_center(draw, (sx, cy - 20), "SILICON", get_font(54, True), C_WHITE)
        draw_text_center(draw, (sx, cy + 44), "GPU CHIP", get_font(42, True, mono=True), C_RED)
        draw_text_center(draw, (cx, H - 120), "REAL DANGER RUNS BEHIND THE SCREEN", get_font(36, True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 12 (85.20 - 92.40): 4K = 4x Pixel Load Every Single Second on GPU!
    # ------------------------------------------------------------------
    dt = t - 85.20
    draw_hud_overlay(img, draw, t, "12 // 4x GPU PIXEL LOAD")
    cy = H // 2

    # Left: 1080p = 1 single cyan block (2.07M pixels)
    lx = int(W * 0.27)
    draw_panel(draw, [lx - 130, cy - 110, lx + 130, cy + 110], border=C_CYAN, fill=(12, 34, 56, 235), radius=18, width=4)
    draw_text_center(draw, (lx, cy - 16), "1080p", get_font(54, True), C_WHITE)
    draw_text_center(draw, (lx, cy + 46), "1× LOAD", get_font(28, True, mono=True), C_CYAN)

    draw_arrow(draw, (lx + 165, cy), (W * 0.49, cy), C_RED, width=7, head=24)

    # Right: 4K = 2x2 grid of 4 pulsing orange-red blocks (8.29M pixels = 4x!)
    rx = int(W * 0.72)
    pulse = 1.0 + 0.04 * math.sin(dt * 12.0)
    for r in range(2):
        for c in range(2):
            bx = rx + (c - 0.5) * 245
            by = cy + (r - 0.5) * 195
            bw, bh = int(108 * pulse), int(84 * pulse)
            draw_panel(draw, [bx - bw, by - bh, bx + bw, by + bh], border=C_RED, fill=(52, 16, 20, 240), radius=16, width=4)
            draw_text_center(draw, (bx, by), "1080p", get_font(34, True), C_WHITE)

    draw_text_center(draw, (rx, cy - 245), "4K  =  4× PIXELS EVERY SECOND", get_font(42, True), C_RED)
    draw_text_center(draw, (rx, cy + 255), "GPU OVERDRIVE: 8.3 MILLION PIXELS / FRAME", get_font(28, True, mono=True), C_WHITE)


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
    rng = np.random.default_rng(104)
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
    (0.15, "ping",   0.80),
    (2.35, "whoosh", 0.70),
    (2.65, "pop",    0.85),
    (5.75, "whoosh", 0.80),
    (7.95, "thud",   0.95),
    (12.75, "tick",  0.70),
    (13.30, "tick",  0.70),
    (16.80, "error", 0.85),
    (20.30, "whoosh",0.80),
    (21.80, "ping",  0.80),
    (23.50, "pop",   0.85),
    (25.40, "pop",   0.85),
    (27.30, "pop",   0.85),
    (30.00, "riser", 0.75),
    (31.80, "thud",  0.95),
    (36.40, "riser", 0.80),
    (39.40, "thud",  0.90),
    (40.10, "error", 0.85),
    (45.85, "whoosh",0.85),
    (49.50, "thud",  0.95),
    (53.70, "whoosh",0.80),
    (58.00, "tick",  0.75),
    (61.20, "chime", 0.85),
    (64.15, "whoosh",0.80),
    (68.80, "ping",  0.85),
    (70.50, "thud",  0.85),
    (73.30, "pop",   0.85),
    (76.20, "chime", 0.85),
    (79.90, "whoosh",0.85),
    (82.40, "thud",  0.90),
    (85.25, "riser", 0.80),
    (88.20, "thud",  0.95),
    (90.00, "tick",  0.75),
    (90.40, "tick",  0.75),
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
        tmp_vo = "_temp_vo_p4.wav"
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
    print(f"=== Silicon Logic Part 4 Render ({DURATION:.2f}s | {TOTAL_FRAMES} frames @ {FPS}fps) ===")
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

    with open("ffmpeg_render_p4.log", "w") as logf:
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
        print(f"ERROR: FFmpeg exited with code {ret}. Check ffmpeg_render_p4.log.")
        sys.exit(ret)

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", OUTPUT_VIDEO],
        capture_output=True, text=True
    )
    print(f"=== DONE in {time.time() - t0:.1f}s | Output: {OUTPUT_VIDEO} | Duration: {probe.stdout.strip()}s ===")


if __name__ == "__main__":
    main()
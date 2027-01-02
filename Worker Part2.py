#!/usr/bin/env python3
"""
Silicon Logic — Part 2 of 5 (01:27.90 -> 02:54.55, exact 86.65s)
Audio-Synced 2D Tech-Blueprint Animation Engine + Procedural 48kHz Stereo SFX

GitHub Actions / Mobile-Friendly Standalone Script:
- Pure Python (Pillow + NumPy + FFmpeg raw RGB24 pipe)
- Zero Chromium / Zero Playwright / Low RAM (<600 MB) / Fast CPU Render
- Auto-finds Silicon_Logic_V2_7min_Master.wav in repo root & slices 87.90s -> 174.55s
- Mixes frame-accurate procedural SFX with exact narration pauses
- Output: part2_silicon_logic.mp4 (1920x1080, 30fps, H.264 + AAC 48kHz stereo)
"""

import os
import sys
import math
import glob
import wave
import time
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ==============================================================================
# 1. GLOBAL CONFIG & SILICON LOGIC LOCKED COLOR PALETTE
# ==============================================================================
W, H = 1920, 1080
FPS = 30
PART_START = 87.90
PART_END = 174.55
DURATION = PART_END - PART_START
TOTAL_FRAMES = int(round(DURATION * FPS))
SAMPLE_RATE = 48000
NUM_WORKERS = 1

OUTPUT_VIDEO = "part2_silicon_logic.mp4"
TEMP_AUDIO_WAV = "_temp_part2_mix.wav"

# Locked Silicon Logic Palette
C_BG_DEEP   = (7, 12, 22)       # #070C16 vignette corners
C_BG_BASE   = (11, 18, 32)      # #0B1220 navy-slate base
C_BG_LIFT   = (17, 30, 51)      # #111E33 subtle radial center lift
C_PANEL     = (16, 28, 48)      # #101C30 dark blueprint panel fill
C_BORDER    = (38, 65, 99)      # #264163 structural border
C_CYAN      = (0, 229, 255)     # #00E5FF primary tech/data accent
C_RED       = (255, 90, 54)     # #FF5A36 alert/scam/heat/trap accent
C_WHITE     = (232, 244, 255)   # #E8F4FF crisp ice-white text
C_MUTED     = (127, 162, 196)   # #7FA2C4 muted slate labels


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
    draw.text((70, 50), f"SILICON LOGIC // P2 // {beat_label}", font=f_mono, fill=(127, 162, 196, 170))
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

def draw_phone(draw, cx, cy, w, h, border_col=C_CYAN, fill_col=(16, 28, 48, 235)):
    x1, y1 = int(cx - w / 2), int(cy - h / 2)
    x2, y2 = int(cx + w / 2), int(cy + h / 2)
    draw.rounded_rectangle([x1, y1, x2, y2], radius=int(w * 0.14), fill=fill_col, outline=border_col, width=4)
    pad = int(w * 0.06)
    draw.rounded_rectangle([x1 + pad, y1 + pad, x2 - pad, y2 - pad], radius=int(w * 0.1),
                           fill=(10, 20, 36, 240), outline=(38, 65, 99, 180), width=2)
    r = max(4, int(w * 0.03))
    draw.ellipse([cx - r, y1 + pad + 10, cx + r, y1 + pad + 10 + 2 * r], fill=border_col)

def draw_radar_rings(draw, cx, cy, base_r, t, color=C_RED, count=3):
    for i in range(count):
        phase = (t * 0.9 + i / count) % 1.0
        r = base_r + phase * 110
        alpha = int((1.0 - phase) * 180)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*color, alpha), width=3)

def draw_brain_nodes(draw, cx, cy, r, t, color=C_CYAN, glitch=False):
    nodes = [
        (-0.55, -0.35), (-0.15, -0.60), (0.35, -0.45), (0.62, -0.10),
        (-0.62, 0.15), (-0.20, 0.05), (0.22, 0.10), (0.48, 0.40),
        (-0.32, 0.52), (0.08, 0.55)
    ]
    edges = [(0,1),(1,2),(2,3),(0,4),(0,5),(1,5),(2,6),(3,6),(3,7),(4,5),(5,6),(6,7),(4,8),(5,8),(8,9),(6,9),(7,9)]
    gx = int(math.sin(t * 70) * 6) if glitch else 0
    pts = [(cx + gx + nx * r, cy + ny * r) for nx, ny in nodes]
    for a, b in edges:
        draw.line([pts[a], pts[b]], fill=(*color, 130), width=2)
    for idx, (px, py) in enumerate(pts):
        pulse = 0.5 + 0.5 * math.sin(t * 5.0 + idx)
        nr = 7 + pulse * 4
        col = C_RED if (glitch and idx in (5, 6, 1)) else color
        draw.ellipse([px - nr, py - nr, px + nr, py + nr], fill=col)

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
    px = cx + math.sin(t * 2.5) * r * 0.12
    draw.ellipse([px - r * 0.28, cy - r * 0.28, px + r * 0.28, cy + r * 0.28], outline=color, width=3)
    draw.ellipse([px - r * 0.12, cy - r * 0.12, px + r * 0.12, cy + r * 0.12], fill=color)

def draw_arrow(draw, p1, p2, color=C_CYAN, width=4, head=18):
    draw.line([p1, p2], fill=color, width=width)
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    a1, a2 = ang + math.pi * 0.82, ang - math.pi * 0.82
    h1 = (p2[0] + math.cos(a1) * head, p2[1] + math.sin(a1) * head)
    h2 = (p2[0] + math.cos(a2) * head, p2[1] + math.sin(a2) * head)
    draw.polygon([p2, h1, h2], fill=color)

def draw_sun_icon(draw, cx, cy, r, t, color=C_RED):
    draw.ellipse([cx - r * 0.45, cy - r * 0.45, cx + r * 0.45, cy + r * 0.45], fill=color)
    for k in range(12):
        a = k * math.pi / 6 + t * 0.9
        r1 = r * 0.62
        r2 = r * (0.95 + 0.12 * math.sin(t * 5 + k))
        draw.line([(cx + math.cos(a) * r1, cy + math.sin(a) * r1),
                   (cx + math.cos(a) * r2, cy + math.sin(a) * r2)], fill=color, width=4)


# ==============================================================================
# 6. 16 FRAME-SYNCED HIGH-DETAIL BEATS (01:27.90 -> 02:54.55)
# ==============================================================================
def render_beat(img, draw, t):
    # ------------------------------------------------------------------
    # BEAT 1 (0.00 - 6.10): Shutter Click -> 16 Weak Pixels Fuse into 1 Super-Pixel
    # ------------------------------------------------------------------
    if t < 6.10:
        draw_hud_overlay(img, draw, t, "01 // VIRTUAL SUPER-PIXEL")
        cx, cy = W // 2, H // 2 + 25

        # Top shutter trigger pill
        pressed = 0.25 < t < 0.75
        sy = 165 + (6 if pressed else 0)
        draw_panel(draw, [cx - 170, sy - 34, cx + 170, sy + 34],
                   border=C_WHITE if pressed else C_CYAN, fill=(14, 30, 52, 235), radius=34, width=3)
        draw_text_center(draw, (cx, sy), "SHUTTER CLICK", get_font(26, True, mono=True), C_WHITE if pressed else C_CYAN)

        # Signal pulse traveling down to grid
        if t > 0.45:
            sp = clamp((t - 0.45) / 0.8)
            py = int(lerp(sy + 36, cy - 170, sp))
            draw.line([(cx, sy + 36), (cx, cy - 170)], fill=(0, 229, 255, 90), width=3)
            draw.ellipse([cx - 8, py - 8, cx + 8, py + 8], fill=C_CYAN)

        # 4x4 grid merging into 1 giant glowing Super-Pixel from t=2.0 -> 4.3
        mp = ease_in_out_cubic((t - 2.0) / 2.2) if t > 2.0 else 0.0

        def glow_sp(g, s):
            if mp > 0.4:
                r = 145 * s
                g.rounded_rectangle([(cx*s - r), (cy*s - r), (cx*s + r), (cy*s + r)],
                                    radius=24*s, outline=(*C_CYAN, int(230*mp)), width=int(12*s))
        draw_glow_layer(img, glow_sp, blur_radius=20, alpha_scale=0.65)

        for row in range(4):
            for col in range(4):
                ox = cx + (col - 1.5) * 86
                oy = cy + (row - 1.5) * 86
                px = lerp(ox, cx, mp)
                py = lerp(oy, cy, mp)
                half = lerp(30, 128, mp)
                fill_c = (0, int(lerp(60, 130, mp)), int(lerp(90, 165, mp)), int(lerp(180, 90, mp)) if (row, col) != (0, 0) else 245)
                draw.rounded_rectangle([px - half, py - half, px + half, py + half],
                                       radius=int(lerp(6, 26, mp)), fill=fill_c, outline=C_CYAN, width=3)

        if mp > 0.72:
            draw_text_center(draw, (cx, cy - 18), "1 SUPER", get_font(56, True), C_WHITE)
            draw_text_center(draw, (cx, cy + 42), "PIXEL", get_font(56, True), C_CYAN)
        else:
            draw_text_center(draw, (cx, cy + 230), "16 WEAK PIXELS MERGING...", get_font(30, True, mono=True), C_MUTED)
        return

    # ------------------------------------------------------------------
    # BEAT 2 (6.10 - 12.00): 16 Small Buckets -> 1 Giant Bright Light Bucket
    # ------------------------------------------------------------------
    if t < 12.00:
        dt = t - 6.10
        draw_hud_overlay(img, draw, t, "02 // LIGHT BUCKET GAIN")
        cy = H // 2 + 10

        # Left: 4x4 grid of tiny light buckets
        lx = int(W * 0.27)
        draw_text_center(draw, (lx, cy - 220), "16 TINY BUCKETS", get_font(32, True), C_MUTED)
        for r in range(4):
            for c in range(4):
                bx = lx + (c - 1.5) * 62
                by = cy + (r - 1.5) * 62
                draw.line([(bx - 18, by - 18), (bx - 18, by + 18), (bx + 18, by + 18), (bx + 18, by - 18)], fill=C_CYAN, width=3)
                draw.rectangle([bx - 14, by + 4, bx + 14, by + 15], fill=(0, 229, 255, 140))

        # Flowing glowing stream arrow from left -> right
        draw_arrow(draw, (lx + 165, cy), (W * 0.54, cy), C_CYAN, width=6, head=22)
        for k in range(5):
            p = (dt * 1.1 + k * 0.2) % 1.0
            sx = lerp(lx + 165, W * 0.54, p)
            draw.ellipse([sx - 8, cy - 8, sx + 8, cy + 8], fill=C_WHITE)

        # Right: 1 Giant Light Bucket filling smoothly to 92%
        rx = int(W * 0.72)
        fill_p = ease_out_cubic(dt / 3.8)
        bw, bh = 310, 310
        fh = int(bh * 0.90 * fill_p)
        if fh > 4:
            draw.rectangle([rx - bw // 2 + 6, cy + bh // 2 - fh, rx + bw // 2 - 6, cy + bh // 2 - 4], fill=(0, 229, 255, 185))
        draw.line([(rx - bw // 2, cy - bh // 2), (rx - bw // 2, cy + bh // 2),
                   (rx + bw // 2, cy + bh // 2), (rx + bw // 2, cy - bh // 2)], fill=C_CYAN, width=7)
        draw_text_center(draw, (rx, cy - 220), "1 GIANT LIGHT BUCKET", get_font(34, True), C_CYAN)
        draw_text_center(draw, (rx, cy + 215), f"BRIGHTNESS: {int(fill_p * 100)}% CLEAN PHOTO", get_font(28, True, mono=True), C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 3 (12.00 - 18.40): Live Math Equation — 200 ÷ 16 = 12.5 MP
    # ------------------------------------------------------------------
    if t < 18.40:
        dt = t - 12.00
        draw_hud_overlay(img, draw, t, "03 // THE REAL MATH")
        cy = H // 2

        p1 = ease_out_back(dt / 0.5)
        p2 = ease_out_back((dt - 1.5) / 0.5) if dt > 1.5 else 0.0
        p3 = ease_out_back((dt - 3.6) / 0.6) if dt > 3.6 else 0.0

        def glow_eq(g, s):
            if p3 > 0.2:
                g.rounded_rectangle([(1200)*s, (cy - 130)*s, (1760)*s, (cy + 130)*s],
                                    radius=24*s, outline=(*C_CYAN, 220), width=int(10*s))
        draw_glow_layer(img, glow_eq, blur_radius=18, alpha_scale=0.6)

        # Box 1: 200 MP
        draw_panel(draw, [180, cy - 120 * p1, 560, cy + 120 * p1], border=C_BORDER, fill=(14, 26, 46, 235), radius=22, width=3)
        draw_text_center(draw, (370, cy - 12), "200", get_font(96, True), C_WHITE)
        draw_text_center(draw, (370, cy + 68), "BOX CLAIM", get_font(24, True, mono=True), C_MUTED)

        # ÷ 16
        if p2 > 0.05:
            draw_text_center(draw, (655, cy), "÷", get_font(96, True), C_RED)
            draw_panel(draw, [740, cy - 120 * p2, 1020, cy + 120 * p2], border=C_RED, fill=(42, 16, 20, 235), radius=22, width=3)
            draw_text_center(draw, (880, cy - 12), "16", get_font(96, True), C_RED)
            draw_text_center(draw, (880, cy + 68), "PIXEL BINNING", get_font(22, True, mono=True), C_WHITE)

        # = 12.5 MP
        if p3 > 0.05:
            draw_text_center(draw, (1110, cy), "=", get_font(96, True), C_CYAN)
            draw_panel(draw, [1200, cy - 135 * p3, 1760, cy + 135 * p3], border=C_CYAN, fill=(12, 32, 54, 240), radius=24, width=4)
            draw_text_center(draw, (1480, cy - 18), "12.5 MP", get_font(96, True), C_CYAN)
            draw_text_center(draw, (1480, cy + 72), "ACTUAL OUTPUT", get_font(26, True, mono=True), C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 4 (18.40 - 25.30): X-Ray Split — Box Says 200MP vs Inside Works at 12.5MP
    # ------------------------------------------------------------------
    if t < 25.30:
        dt = t - 18.40
        draw_hud_overlay(img, draw, t, "04 // BOX VS REALITY")
        cy = H // 2

        # Left: Outside Box
        lx = int(W * 0.30)
        draw_panel(draw, [lx - 290, cy - 250, lx + 290, cy + 250], border=C_RED, fill=(36, 16, 22, 225), radius=24, width=3)
        draw_text_center(draw, (lx, cy - 175), "OUTSIDE RETAIL BOX", get_font(26, True, mono=True), C_RED)
        draw_text_center(draw, (lx, cy - 10), "200 MP", get_font(104, True), C_WHITE)
        draw_text_center(draw, (lx, cy + 115), "MARKETING PRINT", get_font(28, True, mono=True), C_RED)

        # Right: Inside Hardware X-Ray
        rx = int(W * 0.70)
        draw_panel(draw, [rx - 290, cy - 250, rx + 290, cy + 250], border=C_CYAN, fill=(12, 28, 48, 235), radius=24, width=4)
        draw_text_center(draw, (rx, cy - 175), "INSIDE REAL HARDWARE", get_font(26, True, mono=True), C_CYAN)
        # Spinning subtle gear/reticle behind 12.5 MP
        for k in range(8):
            a = k * math.pi / 4 + dt * 1.2
            draw.line([(rx + math.cos(a)*115, cy - 10 + math.sin(a)*115),
                       (rx + math.cos(a)*140, cy - 10 + math.sin(a)*140)], fill=(0, 229, 255, 90), width=6)
        draw_text_center(draw, (rx, cy - 10), "12.5 MP", get_font(100, True), C_CYAN)
        draw_text_center(draw, (rx, cy + 115), "DAILY REAL PROCESSING", get_font(26, True, mono=True), C_WHITE)

        draw_text_center(draw, (W // 2, cy), "≠", get_font(88, True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 5 (25.30 - 32.65): Why Do Companies Burn Crores on 200MP Sensors?
    # ------------------------------------------------------------------
    if t < 32.65:
        dt = t - 25.30
        draw_hud_overlay(img, draw, t, "05 // CRORES IN R&D")
        cx, cy = W // 2, H // 2

        draw_radar_rings(draw, cx, cy, 120, dt, C_RED, count=3)
        draw_panel(draw, [cx - 460, cy - 220, cx + 460, cy + 220], border=C_RED, fill=(28, 16, 26, 235), radius=24, width=3)

        # Animated rising cost bar
        p = ease_out_cubic(dt / 3.8)
        cr_val = int(10 + 490 * p)
        draw_text_center(draw, (cx, cy - 125), "WHY SPEND CRORES?", get_font(48, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 5), f"Rs {cr_val}+ CRORE", get_font(92, True), C_RED)
        draw_text_center(draw, (cx, cy + 125), "R&D FOR 200MP SENSORS  •  EVEN WHEN ENGINEERS KNOW", get_font(24, True, mono=True), C_MUTED)
        return

    # ------------------------------------------------------------------
    # BEAT 6 (32.65 - 37.70): Not Tech — A Human Brain Glitch!
    # ------------------------------------------------------------------
    if t < 37.70:
        dt = t - 32.65
        draw_hud_overlay(img, draw, t, "06 // HUMAN BRAIN GLITCH")
        cy = H // 2

        # Left: TECHNOLOGY (crossed out)
        lx = int(W * 0.28)
        draw_panel(draw, [lx - 210, cy - 150, lx + 210, cy + 150], border=C_BORDER, fill=(14, 22, 36, 210), radius=20)
        draw_text_center(draw, (lx, cy), "TECHNOLOGY", get_font(44, True), C_MUTED)
        draw.line([(lx - 170, cy - 70), (lx + 170, cy + 70)], fill=C_RED, width=10)
        draw.line([(lx + 170, cy - 70), (lx - 170, cy + 70)], fill=C_RED, width=10)

        # Right: Glowing Glitching Brain
        rx = int(W * 0.68)
        glitch = (dt > 1.8)
        draw_panel(draw, [rx - 280, cy - 220, rx + 280, cy + 220], border=C_RED if glitch else C_CYAN, fill=(16, 24, 42, 235), radius=24, width=4)
        draw_brain_nodes(draw, rx, cy - 35, 130, dt, C_CYAN, glitch=glitch)
        if glitch:
            draw_text_center(draw, (rx, cy + 155), "BRAIN GLITCH DETECTED", get_font(32, True, mono=True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 7 (37.70 - 40.50): Hero Reveal — BIG NUMBER BIAS
    # ------------------------------------------------------------------
    if t < 40.50:
        dt = t - 37.70
        draw_hud_overlay(img, draw, t, "07 // PSYCHOLOGY")
        cx, cy = W // 2, H // 2
        p = ease_out_back(dt / 0.55)

        def glow_bnb(g, s):
            g.rounded_rectangle([(cx - 480)*s, (cy - 130)*s, (cx + 480)*s, (cy + 130)*s],
                                radius=26*s, outline=(*C_RED, 220), width=int(10*s))
        draw_glow_layer(img, glow_bnb, blur_radius=20, alpha_scale=0.65)

        draw_radar_rings(draw, cx, cy, 180, dt, C_RED, count=2)
        draw_panel(draw, [cx - 480 * p, cy - 130 * p, cx + 480 * p, cy + 130 * p],
                   border=C_RED, fill=(38, 14, 20, 240), radius=26, width=4)
        draw_text_center(draw, (cx, cy - 22), "BIG NUMBER BIAS", get_font(86, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 66), "COGNITIVE PSYCHOLOGY EXPLOIT", get_font(28, True, mono=True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 8 (40.50 - 47.90): Animated Balance Scale — Brain Picks Bigger Number
    # ------------------------------------------------------------------
    if t < 47.90:
        dt = t - 40.50
        draw_hud_overlay(img, draw, t, "08 // MENTAL SHORTCUT")
        cx, cy = W // 2, H // 2 + 40

        # Beam tilts sharply to right (Bigger Number) over time
        tilt = ease_in_out_cubic((dt - 1.2) / 2.2) * 0.24 if dt > 1.2 else 0.0
        half_len = 430
        x1 = cx - math.cos(tilt) * half_len
        y1 = cy - math.sin(tilt) * half_len
        x2 = cx + math.cos(tilt) * half_len
        y2 = cy + math.sin(tilt) * half_len

        # Fulcrum triangle
        draw.polygon([(cx, cy), (cx - 45, cy + 140), (cx + 45, cy + 140)], fill=C_PANEL, outline=C_CYAN, width=3)
        # Balance beam
        draw.line([(x1, y1), (x2, y2)], fill=C_CYAN, width=8)
        draw.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=C_WHITE)

        # Left pan: Complex Tech (light, goes up)
        draw_panel(draw, [x1 - 180, y1 - 135, x1 + 180, y1 - 15], border=C_BORDER, fill=(14, 24, 40, 235), radius=16, width=3)
        draw_text_center(draw, (x1, y1 - 92), "REAL TECH?", get_font(34, True), C_MUTED)
        draw_text_center(draw, (x1, y1 - 45), "HARD TO UNDERSTAND", get_font(20, True, mono=True), C_MUTED)

        # Right pan: Bigger Number (heavy, tips down!)
        draw_panel(draw, [x2 - 200, y2 - 145, x2 + 200, y2 - 15], border=C_RED, fill=(44, 16, 20, 240), radius=16, width=4)
        draw_text_center(draw, (x2, y2 - 96), "BIGGER NUMBER", get_font(38, True), C_WHITE)
        draw_text_center(draw, (x2, y2 - 44), "BRAIN ASSUMES BETTER", get_font(22, True, mono=True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 9 (47.90 - 53.45): 200 > 12 Visual vs True Quality = Sensor Size + Glass
    # ------------------------------------------------------------------
    if t < 53.45:
        dt = t - 47.90
        draw_hud_overlay(img, draw, t, "09 // REAL PHOTO QUALITY")
        cx = W // 2

        # Top row: Giant 200 vs tiny 12
        draw_text_center(draw, (cx - 240, 310), "200", get_font(150, True), C_RED)
        draw_text_center(draw, (cx, 310), ">", get_font(96, True), C_MUTED)
        draw_text_center(draw, (cx + 220, 325), "12", get_font(78, True), C_CYAN)

        # Bottom truth banner sliding in at dt > 1.8s
        if dt > 1.8:
            p = ease_out_back((dt - 1.8) / 0.6)
            by = int(lerp(H + 140, 720, p))
            draw_panel(draw, [cx - 560, by - 115, cx + 560, by + 115], border=C_CYAN, fill=(12, 30, 52, 240), radius=24, width=4)
            draw_text_center(draw, (cx, by - 48), "REAL PHOTO QUALITY DEPENDS ON:", get_font(26, True, mono=True), C_MUTED)
            draw_text_center(draw, (cx, by + 26), "SENSOR SIZE  +  LENS GLASS", get_font(56, True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 10 (53.45 - 56.70): Chapter Transition -> Just The Beginning!
    # ------------------------------------------------------------------
    if t < 56.70:
        dt = t - 53.45
        draw_hud_overlay(img, draw, t, "10 // JUST THE BEGINNING")
        cx, cy = W // 2, H // 2
        p = ease_in_out_cubic(dt / 2.4)

        # Left card shrinking/fading: Camera done
        draw_panel(draw, [220, cy - 110, 620, cy + 110], border=C_BORDER, fill=(14, 24, 40, 200), radius=20)
        draw_text_center(draw, (420, cy - 22), "CAMERA", get_font(44, True), C_MUTED)
        draw_text_center(draw, (420, cy + 36), "PART 1 EXPOSED", get_font(22, True, mono=True), C_CYAN)

        # Fast cyan arrow launching to right
        ax2 = int(lerp(660, 1180, p))
        draw_arrow(draw, (660, cy), (ax2, cy), C_CYAN, width=8, head=26)

        if p > 0.45:
            draw_panel(draw, [1210, cy - 130, 1720, cy + 130], border=C_RED, fill=(40, 16, 22, 240), radius=22, width=4)
            draw_text_center(draw, (1465, cy - 24), "DISPLAY", get_font(54, True), C_WHITE)
            draw_text_center(draw, (1465, cy + 44), "BIGGER ILLUSION >>", get_font(26, True, mono=True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 11 (56.70 - 62.35): Bigger Optical Illusion Right Inside Your Screen
    # ------------------------------------------------------------------
    if t < 62.35:
        dt = t - 56.70
        draw_hud_overlay(img, draw, t, "11 // SCREEN ILLUSION")
        cx, cy = W // 2, H // 2

        # Left: Phone screen emitting concentric optical illusion rings
        px = int(W * 0.36)
        draw_phone(draw, px, cy, 250, 440, border_col=C_CYAN)
        for i in range(6):
            r = 25 + ((dt * 75 + i * 32) % 180)
            alpha = int((1.0 - r / 180.0) * 200)
            draw.ellipse([px - r, cy - r, px + r, cy + r], outline=(0, 229, 255, alpha), width=3)

        # Right: Viewer's Eye receiving the illusion waves
        ex = int(W * 0.70)
        draw_panel(draw, [ex - 180, cy - 140, ex + 180, cy + 140], border=C_RED, fill=(24, 16, 28, 235), radius=22, width=3)
        draw_eye_icon(draw, ex, cy - 15, 96, dt, C_RED)
        draw_text_center(draw, (ex, cy + 92), "OPTICAL ILLUSION", get_font(26, True, mono=True), C_RED)
        draw_arrow(draw, (px + 150, cy), (ex - 200, cy), C_CYAN, width=5, head=20)
        return

    # ------------------------------------------------------------------
    # BEAT 12 (62.35 - 66.35): 6000 NITS Peak Brightness Launch Claim
    # ------------------------------------------------------------------
    if t < 66.35:
        dt = t - 62.35
        draw_hud_overlay(img, draw, t, "12 // 6000 NITS CLAIM")
        cx, cy = W // 2, H // 2

        p = ease_out_cubic(dt / 2.2)
        nits = int(6000 * p)

        def glow_nits(g, s):
            g.ellipse([(cx - 280)*s, (cy - 280)*s, (cx + 280)*s, (cy + 280)*s], outline=(*C_CYAN, 210), width=int(12*s))
        draw_glow_layer(img, glow_nits, blur_radius=22, alpha_scale=0.65)

        # Radiating rays
        for k in range(16):
            a = k * math.pi / 8 + dt * 0.5
            draw.line([(cx + math.cos(a)*290, cy + math.sin(a)*290),
                       (cx + math.cos(a)*(350 + 35*p), cy + math.sin(a)*(350 + 35*p))], fill=(0, 229, 255, 130), width=4)

        draw.ellipse([cx - 280, cy - 280, cx + 280, cy + 280], fill=(12, 26, 46, 240), outline=C_CYAN, width=6)
        draw_text_center(draw, (cx, cy - 30), f"{nits:,}", get_font(118, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 68), "NITS PEAK BRIGHTNESS", get_font(30, True, mono=True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 13 (66.35 - 70.65): May-June 45°C Noon Sun vs Halogen Bulb Screen
    # ------------------------------------------------------------------
    if t < 70.65:
        dt = t - 66.35
        draw_hud_overlay(img, draw, t, "13 // MAY-JUNE HEAT TEST")
        cy = H // 2

        # Left: Blazing May-June Sun
        lx = int(W * 0.30)
        draw_panel(draw, [lx - 250, cy - 220, lx + 250, cy + 220], border=C_RED, fill=(38, 16, 18, 225), radius=24, width=3)
        draw_sun_icon(draw, lx, cy - 40, 115, dt, C_RED)
        draw_text_center(draw, (lx, cy + 125), "MAY - JUNE NOON", get_font(32, True), C_WHITE)
        draw_text_center(draw, (lx, cy + 170), "HARSH SUNLIGHT", get_font(22, True, mono=True), C_RED)

        # Right: Halogen Bulb Screen Claim
        rx = int(W * 0.70)
        draw_panel(draw, [rx - 250, cy - 220, rx + 250, cy + 220], border=C_CYAN, fill=(14, 28, 48, 235), radius=24, width=3)
        draw_sun_icon(draw, rx, cy - 40, 110, -dt * 1.2, C_CYAN)
        draw_text_center(draw, (rx, cy + 125), "HALOGEN BULB?", get_font(34, True), C_CYAN)
        draw_text_center(draw, (rx, cy + 170), "WHAT ADS MAKE YOU BELIEVE", get_font(20, True, mono=True), C_MUTED)
        return

    # ------------------------------------------------------------------
    # BEAT 14 (70.65 - 76.10): Outdoor Sunlight — UPI QR Code & Google Maps Glare
    # ------------------------------------------------------------------
    if t < 76.10:
        dt = t - 70.65
        draw_hud_overlay(img, draw, t, "14 // OUTDOOR REALITY")
        cx, cy = W // 2, H // 2

        # Sun in top-left corner shooting harsh glare rays onto phone
        draw_sun_icon(draw, 280, 240, 95, dt, C_RED)
        for k in range(4):
            draw.line([(360, 280 + k * 25), (cx - 170, cy - 110 + k * 75)], fill=(255, 90, 54, 120), width=4)

        # Phone in center showing UPI QR (left) & Maps (right)
        draw_phone(draw, cx, cy, 340, 590, border_col=C_CYAN)
        # Mini QR code pattern inside top half of screen
        qx, qy = cx - 75, cy - 175
        for r in range(6):
            for c in range(6):
                if (r + c) % 2 == 0 or (r in (0, 5) and c in (0, 5)):
                    draw.rectangle([qx + c * 24, qy + r * 24, qx + c * 24 + 18, qy + r * 24 + 18], fill=(127, 162, 196, 170))
        draw_text_center(draw, (cx, cy - 5), "UPI QR  •  MAPS", get_font(28, True, mono=True), C_WHITE)
        # Stylized map route line in bottom half
        draw.line([(cx - 90, cy + 160), (cx - 20, cy + 110), (cx + 40, cy + 130), (cx + 95, cy + 55)], fill=C_CYAN, width=6)

        # Animated harsh glare wash sweeping across screen
        glare_p = ease_in_out_cubic(dt / 3.5)
        gx = int(lerp(cx - 180, cx + 180, glare_p))
        draw.polygon([(gx - 70, cy - 260), (gx + 30, cy - 260), (gx - 90, cy + 260), (gx - 190, cy + 260)],
                     fill=(232, 244, 255, 85))
        draw_text_center(draw, (W - 350, cy), "WASHED OUT", get_font(44, True), C_RED)
        draw_text_center(draw, (W - 350, cy + 56), "IN REAL SUNLIGHT", get_font(24, True, mono=True), C_MUTED)
        return

    # ------------------------------------------------------------------
    # BEAT 15 (76.10 - 80.15): Screen Turns Into a Mirror (Own Face Reflection)
    # ------------------------------------------------------------------
    if t < 80.15:
        dt = t - 76.10
        draw_hud_overlay(img, draw, t, "15 // MIRROR EFFECT")
        cx, cy = W // 2, H // 2

        draw_phone(draw, cx, cy, 350, 600, border_col=C_RED)
        # Diagonal mirror reflection streaks
        draw.line([(cx - 120, cy - 220), (cx + 120, cy - 80)], fill=(232, 244, 255, 70), width=18)
        draw.line([(cx - 120, cy + 40), (cx + 120, cy + 180)], fill=(232, 244, 255, 55), width=12)

        # Stylized silhouette reflection of user's face inside screen
        draw.ellipse([cx - 65, cy - 115, cx + 65, cy + 25], outline=C_MUTED, width=4, fill=(30, 48, 72, 160))
        draw.arc([cx - 110, cy + 35, cx + 110, cy + 205], start=180, end=360, fill=C_MUTED, width=5)

        draw_panel(draw, [cx + 220, cy - 75, cx + 680, cy + 75], border=C_RED, fill=(42, 14, 18, 235), radius=18, width=3)
        draw_text_center(draw, (cx + 450, cy - 18), "MIRROR REFLECTION", get_font(34, True), C_RED)
        draw_text_center(draw, (cx + 450, cy + 34), "LESS TEXT • MORE GLARE", get_font(22, True, mono=True), C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 16 (80.15 - 86.65): Not Defective — 6000 Nits Was Never Built for Full Screen
    # ------------------------------------------------------------------
    dt = t - 80.15
    draw_hud_overlay(img, draw, t, "16 // THE 6000-NIT TRUTH")
    cx, cy = W // 2, H // 2

    if dt < 2.2:
        draw_panel(draw, [cx - 380, cy - 130, cx + 380, cy + 130], border=C_BORDER, fill=(14, 24, 42, 235), radius=22, width=3)
        draw_text_center(draw, (cx, cy), "SCREEN DEFECT?", get_font(62, True), C_WHITE)
        if dt > 0.9:
            draw.line([(cx - 310, cy - 60), (cx + 310, cy + 60)], fill=C_RED, width=14)
            draw_text_center(draw, (cx, cy + 190), "NO — IT'S BY DESIGN", get_font(36, True, mono=True), C_CYAN)
    else:
        p = ease_out_back((dt - 2.2) / 0.55)
        draw_radar_rings(draw, cx, cy, 190, dt - 2.2, C_RED, count=3)
        draw_panel(draw, [cx - 520 * p, cy - 165 * p, cx + 520 * p, cy + 165 * p],
                   border=C_RED, fill=(40, 14, 18, 240), radius=26, width=4)
        draw_text_center(draw, (cx, cy - 52), "6000 NITS", get_font(94, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 56), "NEVER BUILT FOR FULL SCREEN", get_font(42, True), C_RED)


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
    rng = np.random.default_rng(77)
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
    elif kind == "shutter":
        n = int(0.14 * sr)
        noise = rng.normal(0, 1, n).astype(np.float32)
        env = np.zeros(n, dtype=np.float32)
        env[:int(0.025*sr)] = np.linspace(1, 0, int(0.025*sr)) ** 2
        s2 = int(0.055*sr)
        env[s2:s2+int(0.03*sr)] = np.linspace(0.85, 0, int(0.03*sr)) ** 2
        sig = noise * env * 0.55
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

# Local timestamps (seconds from PART_START = 87.90s)
SFX_EVENTS = [
    (0.25, "shutter", 0.90),
    (2.05, "whoosh",  0.80),
    (4.15, "pop",     0.90),
    (4.45, "chime",   0.85),
    (6.15, "whoosh",  0.80),
    (10.50, "chime",  0.80),
    (12.05, "pop",    0.85),
    (13.55, "tick",   0.75),
    (15.65, "thud",   0.90),
    (18.45, "whoosh", 0.80),
    (21.10, "ping",   0.80),
    (25.35, "riser",  0.80),
    (28.40, "thud",   0.85),
    (32.70, "error",  0.85),
    (34.50, "ping",   0.85),
    (37.75, "pop",    0.90),
    (38.50, "chime",  0.85),
    (40.55, "whoosh", 0.80),
    (43.80, "thud",   0.85),
    (47.95, "pop",    0.85),
    (49.75, "whoosh", 0.80),
    (51.40, "chime",  0.80),
    (53.50, "riser",  0.80),
    (55.40, "whoosh", 0.85),
    (56.75, "ping",   0.85),
    (62.40, "riser",  0.80),
    (64.40, "pop",    0.95),
    (66.40, "whoosh", 0.80),
    (68.40, "chime",  0.80),
    (70.70, "whoosh", 0.80),
    (73.10, "tick",   0.70),
    (76.15, "error",  0.85),
    (80.20, "tick",   0.75),
    (82.40, "thud",   0.95),
    (84.60, "ping",   0.85),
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
        tmp_vo = "_temp_vo_p2.wav"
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
    print(f"=== Silicon Logic Part 2 Render ({DURATION:.2f}s | {TOTAL_FRAMES} frames @ {FPS}fps) ===")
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

    with open("ffmpeg_render_p2.log", "w") as logf:
        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=logf, stderr=logf)
        _init_worker()
        for idx in range(TOTAL_FRAMES):
            if proc.poll() is not None:
                print(f"ERROR: FFmpeg stopped early at frame {idx} with code {proc.returncode}", flush=True)
                break
            frame_bytes = render_single_frame(idx)
            proc.stdin.write(frame_bytes)
            if (idx + 1) % 150 == 0 or (idx + 1) == TOTAL_FRAMES:
                pct = (idx + 1) / TOTAL_FRAMES * 100.0
                elapsed = time.time() - t0
                print(f"  Rendered {idx + 1}/{TOTAL_FRAMES} frames ({pct:.1f}%) - {elapsed:.1f}s elapsed", flush=True)
        proc.stdin.close()
        ret = proc.wait()

    if os.path.exists(TEMP_AUDIO_WAV):
        os.remove(TEMP_AUDIO_WAV)

    if ret != 0:
        print(f"ERROR: FFmpeg exited with code {ret}. Check ffmpeg_render_p2.log.")
        sys.exit(ret)

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", OUTPUT_VIDEO],
        capture_output=True, text=True
    )
    print(f"=== DONE in {time.time() - t0:.1f}s | Output: {OUTPUT_VIDEO} | Duration: {probe.stdout.strip()}s ===")


if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""
Silicon Logic — Part 1 of 5 (00:00.00 -> 01:27.90, exact 87.90s)
Audio-Synced 2D Tech-Blueprint Animation Engine + Procedural 48kHz Stereo SFX

GitHub Actions / Mobile-Friendly Standalone Script:
- Pure Python (Pillow + NumPy + FFmpeg raw RGB24 pipe)
- Zero Chromium / Zero Playwright / Low RAM (<600 MB) / Fast CPU Render
- Auto-finds Silicon_Logic_V2_7min_Master.wav in repo root & slices 0.00s -> 87.90s
- Mixes frame-accurate procedural SFX + subtle auto-ducked tech ambience
- Output: part1_silicon_logic.mp4 (1920x1080, 30fps, H.264 + AAC 48kHz stereo)
"""

import os
import sys
import math
import glob
import wave
import time
import shutil
import subprocess
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ==============================================================================
# 1. GLOBAL CONFIG & SILICON LOGIC LOCKED COLOR PALETTE
# ==============================================================================
W, H = 1920, 1080
FPS = 30
PART_START = 0.00
PART_END = 87.90
DURATION = PART_END - PART_START
TOTAL_FRAMES = int(round(DURATION * FPS))
SAMPLE_RATE = 48000
NUM_WORKERS = 2

OUTPUT_VIDEO = "part1_silicon_logic.mp4"
TEMP_AUDIO_WAV = "_temp_part1_mix.wav"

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
C_GRID      = (24, 42, 68)      # subtle blueprint grid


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

def mix_col(c1, c2, t):
    t = clamp(t)
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


# ==============================================================================
# 3. FONT LOADER (CROSS-PLATFORM LINUX / UBUNTU / GITHUB ACTIONS)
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
    """Draws bright accents onto a half-res RGBA layer, blurs, and composites for real neon bloom."""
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
# 4. MASTER SILICON LOGIC BLUEPRINT BACKGROUND (PRE-RENDERED ONCE)
# ==============================================================================
def build_master_background():
    # Radial center lift (#111E33) -> base (#0B1220) -> vignette (#070C16)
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

    # Blueprint fine & major grid
    step = 60
    for x in range(0, W, step):
        col = (26, 48, 76, 85) if (x % 240 == 0) else (20, 36, 58, 45)
        d.line([(x, 0), (x, H)], fill=col, width=1)
    for y in range(0, H, step):
        col = (26, 48, 76, 85) if (y % 240 == 0) else (20, 36, 58, 45)
        d.line([(0, y), (W, y)], fill=col, width=1)

    # Subtle concentric orbital HUD circles & partial arcs
    cx, cy = W // 2, H // 2
    for r, a_col in [(260, (0, 229, 255, 22)), (420, (38, 65, 99, 45)), (580, (0, 229, 255, 18))]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=a_col, width=1)
    # Partial thick arc accents
    d.arc([cx - 432, cy - 432, cx + 432, cy + 432], start=200, end=255, fill=(0, 229, 255, 45), width=2)
    d.arc([cx - 432, cy - 432, cx + 432, cy + 432], start=20, end=75, fill=(0, 229, 255, 45), width=2)

    # 45-degree circuit trace lines with tiny terminal nodes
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

    # L-shaped corner dotted brackets
    margin = 44
    b_len = 36
    corners = [
        (margin, margin, 1, 1),
        (W - margin, margin, -1, 1),
        (margin, H - margin, 1, -1),
        (W - margin, H - margin, -1, -1),
    ]
    for x0, y0, sx, sy in corners:
        d.line([(x0, y0), (x0 + sx * b_len, y0)], fill=(0, 229, 255, 120), width=2)
        d.line([(x0, y0), (x0, y0 + sy * b_len)], fill=(0, 229, 255, 120), width=2)

    # Micro-dot 3x4 matrices in corners
    for ox, oy in [(64, 110), (W - 120, H - 140)]:
        for r in range(3):
            for c in range(4):
                d.rectangle([ox + c * 12, oy + r * 12, ox + c * 12 + 2, oy + r * 12 + 2], fill=(127, 162, 196, 85))

    return bg


# ==============================================================================
# 5. REUSABLE VECTOR UI PRIMITIVES (SILICON LOGIC STYLE)
# ==============================================================================
def draw_hud_overlay(img, draw, t, beat_label):
    """Living HUD telemetry + drifting micro-particles so ZERO frames ever feel dead."""
    # Drifting subtle particles
    for i in range(18):
        px = int((i * 137 + t * (14 + (i % 4) * 6)) % W)
        py = int((i * 97 + math.sin(t * 0.7 + i) * 35) % H)
        alpha = int(45 + 35 * math.sin(t * 2.0 + i))
        col = (0, 229, 255, alpha) if i % 4 != 0 else (255, 90, 54, alpha)
        draw.ellipse([px - 2, py - 2, px + 2, py + 2], fill=col)

    # Rotating subtle orbital tick arc around center
    ang = (t * 14.0) % 360
    r = 490
    cx, cy = W // 2, H // 2
    draw.arc([cx - r, cy - r, cx + r, cy + r], start=ang, end=ang + 28, fill=(0, 229, 255, 55), width=2)
    draw.arc([cx - r, cy - r, cx + r, cy + r], start=ang + 180, end=ang + 208, fill=(0, 229, 255, 45), width=2)

    # Top-left minimal brand/telemetry tag
    f_mono = get_font(18, bold=True, mono=True)
    draw.text((70, 50), f"SILICON LOGIC // {beat_label}", font=f_mono, fill=(127, 162, 196, 170))
    # Top-right live timecode
    mm = int(t // 60)
    ss = t % 60
    draw.text((W - 210, 50), f"TC {mm:02d}:{ss:05.2f}", font=f_mono, fill=(0, 229, 255, 165))

    # Bottom ultra-thin timeline progress bar
    prog = clamp(t / DURATION)
    bx1, bx2, by = 70, W - 70, H - 48
    draw.line([(bx1, by), (bx2, by)], fill=(38, 65, 99, 120), width=3)
    px = int(bx1 + (bx2 - bx1) * prog)
    draw.line([(bx1, by), (px, by)], fill=(0, 229, 255, 220), width=3)
    draw.ellipse([px - 5, by - 5, px + 5, by + 5], fill=C_CYAN)

def draw_panel(draw, box, border=C_BORDER, fill=(16, 28, 48, 220), radius=18, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=border, width=width)

def draw_phone(draw, cx, cy, w, h, border_col=C_CYAN, fill_col=(16, 28, 48, 235), screen_glow=True):
    x1, y1 = int(cx - w / 2), int(cy - h / 2)
    x2, y2 = int(cx + w / 2), int(cy + h / 2)
    draw.rounded_rectangle([x1, y1, x2, y2], radius=int(w * 0.14), fill=fill_col, outline=border_col, width=4)
    # Inner screen
    pad = int(w * 0.06)
    s_fill = (12, 24, 42, 240) if screen_glow else (8, 14, 24, 240)
    draw.rounded_rectangle([x1 + pad, y1 + pad, x2 - pad, y2 - pad], radius=int(w * 0.1), fill=s_fill, outline=(38, 65, 99, 180), width=2)
    # Top punch-hole camera
    r = max(4, int(w * 0.03))
    draw.ellipse([cx - r, y1 + pad + 10, cx + r, y1 + pad + 10 + 2 * r], fill=border_col)

def draw_radar_rings(draw, cx, cy, base_r, t, color=C_RED, count=3):
    for i in range(count):
        phase = (t * 0.9 + i / count) % 1.0
        r = base_r + phase * 110
        alpha = int((1.0 - phase) * 180)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*color, alpha), width=3)

def draw_eye_icon(draw, cx, cy, r, t, color=C_CYAN):
    # Almond eye contour
    pts_top = []
    pts_bot = []
    for i in range(21):
        u = -1.0 + 2.0 * i / 20.0
        x = cx + u * r
        y_off = math.cos(u * math.pi * 0.5) * r * 0.52
        pts_top.append((x, cy - y_off))
        pts_bot.append((x, cy + y_off))
    draw.line(pts_top, fill=color, width=4)
    draw.line(pts_bot, fill=color, width=4)
    # Pupil with micro-darting motion
    px = cx + math.sin(t * 2.5) * r * 0.12
    draw.ellipse([px - r * 0.28, cy - r * 0.28, px + r * 0.28, cy + r * 0.28], outline=color, width=3)
    draw.ellipse([px - r * 0.12, cy - r * 0.12, px + r * 0.12, cy + r * 0.12], fill=color)

def draw_brain_nodes(draw, cx, cy, r, t, color=C_CYAN):
    # Stylized neural network cluster inside brain silhouette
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
        pulse = 0.5 + 0.5 * math.sin(t * 5.0 + idx)
        nr = 6 + pulse * 4
        col = C_RED if (idx in (5, 6) and pulse > 0.75) else color
        draw.ellipse([px - nr, py - nr, px + nr, py + nr], fill=col)

def draw_arrow(draw, p1, p2, color=C_CYAN, width=4, head=18):
    draw.line([p1, p2], fill=color, width=width)
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    a1 = ang + math.pi * 0.82
    a2 = ang - math.pi * 0.82
    h1 = (p2[0] + math.cos(a1) * head, p2[1] + math.sin(a1) * head)
    h2 = (p2[0] + math.cos(a2) * head, p2[1] + math.sin(a2) * head)
    draw.polygon([p2, h1, h2], fill=color)


# ==============================================================================
# 6. 20 FRAME-SYNCED HIGH-DETAIL BEATS (00:00.00 -> 01:27.90)
# ==============================================================================
def render_beat(img, draw, t):
    # ------------------------------------------------------------------
    # BEAT 1 (0.00 - 6.45): Smartphone playing a LIVE SCIENCE TRICK on Eye & Brain
    # ------------------------------------------------------------------
    if t < 6.45:
        lt = t / 6.45
        sc = ease_out_back(t / 0.75)
        draw_hud_overlay(img, draw, t, "01 // LIVE SCIENCE TRICK")

        # Glowing waves from phone to Eye (left) & Brain (right)
        def glow_fn(g, s):
            g.rounded_rectangle([(W/2 - 110)*s, (H/2 - 190)*s, (W/2 + 110)*s, (H/2 + 190)*s],
                                radius=28*s, outline=(*C_CYAN, 200), width=int(8*s))
            if t > 3.6:
                g.rounded_rectangle([(W/2 - 260)*s, (H*0.80 - 38)*s, (W/2 + 260)*s, (H*0.80 + 38)*s],
                                    radius=18*s, outline=(*C_RED, 220), width=int(6*s))
        draw_glow_layer(img, glow_fn, blur_radius=16, alpha_scale=0.6)

        # Center phone
        pw, ph = 210 * sc, 380 * sc
        draw_phone(draw, W / 2, H / 2 - 20, pw, ph, border_col=C_CYAN)
        # Animated waveform inside phone screen
        for i in range(-5, 6):
            bx = W / 2 + i * 14
            bh = 18 + 38 * abs(math.sin(t * 5.0 + i * 0.6))
            draw.line([(bx, H / 2 - 20 - bh), (bx, H / 2 - 20 + bh)], fill=C_CYAN, width=5)

        # Left Eye (enters at 1.4s)
        if t > 1.2:
            et = ease_out_back((t - 1.2) / 0.6)
            ex, ey = int(lerp(W / 2 - 150, 420, et)), H // 2 - 20
            draw_panel(draw, [ex - 140, ey - 110, ex + 140, ey + 110], border=C_CYAN)
            draw_eye_icon(draw, ex, ey - 15, 78, t, C_CYAN)
            draw_text_center(draw, (ex, ey + 72), "EYES", get_font(26, True), C_WHITE)
            # Animated data pulses phone -> eye
            for k in range(3):
                p = (t * 1.4 + k / 3.0) % 1.0
                px = lerp(W / 2 - 120, ex + 145, p)
                draw.ellipse([px - 6, ey - 6, px + 6, ey + 6], fill=C_CYAN)
            draw.line([(W / 2 - 115, ey), (ex + 145, ey)], fill=(0, 229, 255, 100), width=2)

        # Right Brain (enters at 2.4s)
        if t > 2.2:
            bt = ease_out_back((t - 2.2) / 0.6)
            bx, by = int(lerp(W / 2 + 150, W - 420, bt)), H // 2 - 20
            draw_panel(draw, [bx - 140, by - 110, bx + 140, by + 110], border=C_CYAN)
            draw_brain_nodes(draw, bx, by - 15, 78, t, C_CYAN)
            draw_text_center(draw, (bx, by + 72), "BRAIN", get_font(26, True), C_WHITE)
            for k in range(3):
                p = (t * 1.4 + k / 3.0) % 1.0
                px = lerp(W / 2 + 120, bx - 145, p)
                draw.ellipse([px - 6, by - 6, px + 6, by + 6], fill=C_CYAN)
            draw.line([(W / 2 + 115, by), (bx - 145, by)], fill=(0, 229, 255, 100), width=2)

        # Bottom Red Alert Pill ("LIVE SCIENCE TRICK" enters at 3.6s)
        if t > 3.5:
            pt = ease_out_back((t - 3.5) / 0.5)
            py = int(lerp(H + 60, H * 0.81, pt))
            draw_radar_rings(draw, W // 2, py, 35, t - 3.5, C_RED, count=2)
            draw_panel(draw, [W // 2 - 270, py - 42, W // 2 + 270, py + 42], border=C_RED, fill=(40, 14, 18, 235), width=3)
            draw_text_center(draw, (W // 2, py), "LIVE SCIENCE TRICK", get_font(38, True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 2 (6.45 - 9.15): Flipping New Smartphone Retail Box
    # ------------------------------------------------------------------
    if t < 9.15:
        dt = t - 6.45
        draw_hud_overlay(img, draw, t, "02 // RETAIL SPEC BOX")
        # 3D flip horizontal scale animation
        flip_p = ease_in_out_cubic(dt / 1.1)
        scale_x = abs(math.cos(flip_p * math.pi))
        scale_x = max(0.08, scale_x)
        is_back = flip_p > 0.5

        bw = int(420 * scale_x)
        bh = 620
        cx, cy = W // 2, H // 2
        draw_panel(draw, [cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2],
                   border=C_CYAN if is_back else C_BORDER, fill=(14, 25, 44, 240), radius=24, width=4)

        if not is_back and scale_x > 0.25:
            draw_text_center(draw, (cx, cy - 30), "PRO ULTRA", get_font(44, True), C_WHITE)
            draw_text_center(draw, (cx, cy + 30), "NEW SMARTPHONE", get_font(22, True, mono=True), C_MUTED)
        elif is_back and scale_x > 0.25:
            draw_text_center(draw, (cx, cy - 230), "SPECIFICATIONS", get_font(28, True, mono=True), C_CYAN)
            # Spec lines placeholder + live cyan laser scan
            for i in range(4):
                ly = cy - 120 + i * 95
                draw.rounded_rectangle([cx - bw // 2 + 34, ly - 24, cx + bw // 2 - 34, ly + 24],
                                       radius=10, fill=(20, 36, 60, 220), outline=C_BORDER, width=2)
            # Scanning laser beam
            scan_y = int(cy - 260 + ((dt - 0.55) / 2.15) * 520)
            scan_y = clamp(scan_y, cy - 280, cy + 280)
            draw.line([(cx - bw // 2 - 30, scan_y), (cx + bw // 2 + 30, scan_y)], fill=C_CYAN, width=4)

        draw_text_center(draw, (W // 2, H - 110), "FLIP THE BOX", get_font(30, True, mono=True), C_MUTED)
        return

    # ------------------------------------------------------------------
    # BEAT 3 & 4 (9.15 - 17.40): 2x2 Spec Explosion (200MP, 6000 NITS, 144Hz, 4K)
    # ------------------------------------------------------------------
    if t < 17.40:
        dt = t - 9.15
        draw_hud_overlay(img, draw, t, "03 // MARKETING SPECS")

        cards = [
            (0.0,  W * 0.30, H * 0.34, "200 MP",    "ULTRA CAMERA",  C_CYAN, "cam"),
            (1.9,  W * 0.70, H * 0.34, "6000 NITS", "PEAK DISPLAY",  C_CYAN, "sun"),
            (3.4,  W * 0.30, H * 0.68, "144 Hz",    "REFRESH RATE",  C_CYAN, "hz"),
            (5.6,  W * 0.70, H * 0.68, "4K UHD",    "RESOLUTION",    C_CYAN, "4k"),
        ]

        # Glow for active cards
        def glow_specs(g, s):
            for onset, cx, cy, _, _, col, _ in cards:
                if dt >= onset:
                    g.rounded_rectangle([(cx - 310)*s, (cy - 125)*s, (cx + 310)*s, (cy + 125)*s],
                                        radius=22*s, outline=(*col, 190), width=int(6*s))
        draw_glow_layer(img, glow_specs, blur_radius=14, alpha_scale=0.55)

        for onset, cx, cy, title, sub, col, icon in cards:
            if dt < onset:
                continue
            p = ease_out_back((dt - onset) / 0.45)
            cw, ch = 310 * p, 125 * p
            draw_panel(draw, [cx - cw, cy - ch, cx + cw, cy + ch], border=col, fill=(14, 26, 46, 235), radius=22, width=3)

            # Animated mini vector icon on left side of card
            ix, iy = int(cx - 210 * p), int(cy)
            if icon == "cam":
                draw.ellipse([ix - 48, iy - 48, ix + 48, iy + 48], outline=col, width=4)
                r2 = 24 + 5 * math.sin(t * 4)
                draw.ellipse([ix - r2, iy - r2, ix + r2, iy + r2], outline=C_WHITE, width=3)
            elif icon == "sun":
                draw.ellipse([ix - 22, iy - 22, ix + 22, iy + 22], fill=col)
                for k in range(8):
                    a = k * math.pi / 4 + t * 1.4
                    draw.line([(ix + math.cos(a) * 32, iy + math.sin(a) * 32),
                               (ix + math.cos(a) * 48, iy + math.sin(a) * 48)], fill=col, width=4)
            elif icon == "hz":
                pts = []
                for k in range(25):
                    wx = ix - 46 + k * 3.8
                    wy = iy + math.sin(k * 0.7 + t * 10.0) * 28
                    pts.append((wx, wy))
                draw.line(pts, fill=col, width=4)
            elif icon == "4k":
                for r in range(3):
                    for c in range(3):
                        bx = ix - 36 + c * 26
                        by = iy - 36 + r * 26
                        draw.rectangle([bx, by, bx + 18, by + 18], outline=col, width=2)

            draw_text_center(draw, (cx + 45, cy - 22), title, get_font(62, True), C_WHITE)
            draw_text_center(draw, (cx + 45, cy + 44), sub, get_font(24, True, mono=True), col)
        return

    # ------------------------------------------------------------------
    # BEAT 5 (17.40 - 21.15): Engineering Breaking Physics Laws?
    # ------------------------------------------------------------------
    if t < 21.15:
        dt = t - 17.40
        draw_hud_overlay(img, draw, t, "04 // PHYSICS BROKEN?")

        # Shake on impact around dt = 1.7s
        shake_x, shake_y = 0, 0
        if 1.65 < dt < 2.25:
            amp = (1.0 - (dt - 1.65) / 0.60) * 18
            shake_x = int(math.sin(dt * 75) * amp)
            shake_y = int(math.cos(dt * 63) * amp)

        cx, cy = W // 2 + shake_x, H // 2 + shake_y
        # Big blueprint wall block "LAWS OF PHYSICS"
        draw_panel(draw, [cx - 380, cy - 130, cx + 380, cy + 130], border=C_CYAN, fill=(14, 28, 48, 240), radius=16, width=4)
        draw_text_center(draw, (cx, cy - 18), "LAWS OF PHYSICS", get_font(64, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 58), "OPTICS  •  THERMODYNAMICS  •  BIOLOGY", get_font(22, True, mono=True), C_MUTED)

        # Glowing beam hitting from left -> cracks appear at dt > 1.65
        if dt > 0.4:
            bp = clamp((dt - 0.4) / 1.25)
            bx_end = int(lerp(80, cx - 380, bp))
            draw.line([(80, cy), (bx_end, cy)], fill=C_CYAN, width=10)
        if dt > 1.65:
            cp = ease_out_cubic((dt - 1.65) / 0.5)
            cracks = [
                [(cx - 380, cy), (cx - 240, cy - 45), (cx - 120, cy + 30), (cx + 10, cy - 60)],
                [(cx - 240, cy - 45), (cx - 170, cy - 125)],
                [(cx - 120, cy + 30), (cx - 30, cy + 125)],
            ]
            for path in cracks:
                draw.line(path, fill=C_RED, width=5)
            # Flying shards
            for k in range(10):
                ang = (k / 10.0) * math.pi * 2
                dist = 60 + cp * (140 + (k % 3) * 60)
                sx = cx - 220 + math.cos(ang) * dist
                sy = cy + math.sin(ang) * dist
                draw.polygon([(sx, sy - 10), (sx + 12, sy + 6), (sx - 8, sy + 10)], fill=C_CYAN)
            draw_text_center(draw, (W // 2, cy + 215), "BROKEN?", get_font(46, True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 6 (21.15 - 25.10): Normal Photo Click (Viewfinder + Shutter Flash)
    # ------------------------------------------------------------------
    if t < 25.10:
        dt = t - 21.15
        draw_hud_overlay(img, draw, t, "05 // REALITY TEST")
        cx, cy = W // 2, H // 2
        # Wide camera viewfinder frame
        vw, vh = 960, 560
        draw_panel(draw, [cx - vw // 2, cy - vh // 2, cx + vw // 2, cy + vh // 2], border=C_CYAN, fill=(10, 18, 32, 235), radius=24, width=3)

        # Animated focus reticle locking in center
        fp = ease_out_back(dt / 1.4)
        fr = int(lerp(170, 75, fp))
        f_col = C_CYAN if dt < 2.2 else C_WHITE
        for dx, dy in [(-1, -1), (1, -1), (-1, 1), (1, 1)]:
            x0, y0 = cx + dx * fr, cy + dy * fr
            draw.line([(x0, y0), (x0 - dx * 28, y0)], fill=f_col, width=4)
            draw.line([(x0, y0), (x0, y0 - dy * 28)], fill=f_col, width=4)
        draw_text_center(draw, (cx, cy - 220), "NORMAL PHOTO MODE  •  AUTO", get_font(26, True, mono=True), C_CYAN)

        # Shutter button on right
        sx, sy = cx + vw // 2 - 80, cy
        btn_r = 46 if not (2.25 < dt < 2.55) else 38
        draw.ellipse([sx - 54, sy - 54, sx + 54, sy + 54], outline=C_WHITE, width=4)
        draw.ellipse([sx - btn_r, sy - btn_r, sx + btn_r, sy + btn_r], fill=C_WHITE)

        # Shutter white flash at dt = 2.4s
        if 2.35 < dt < 2.85:
            fa = int((1.0 - (dt - 2.35) / 0.5) * 190)
            flash = Image.new("RGBA", (W, H), (232, 244, 255, fa))
            img.alpha_composite(flash)
        if dt >= 2.6:
            draw_text_center(draw, (cx, cy + 215), "IMG_2027.JPG  SAVED", get_font(30, True, mono=True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 7 (25.10 - 28.75): Gallery EXIF Details — 200 MP Slashed Out!
    # ------------------------------------------------------------------
    if t < 28.75:
        dt = t - 25.10
        draw_hud_overlay(img, draw, t, "06 // GALLERY DETAILS")

        # Slide up EXIF Info Card
        slide = ease_out_cubic(dt / 0.6)
        cy = int(lerp(H + 200, H // 2, slide))
        shake = int(math.sin(dt * 80) * 14) if (2.0 < dt < 2.5) else 0
        cx = W // 2 + shake

        draw_panel(draw, [cx - 430, cy - 230, cx + 430, cy + 230], border=C_BORDER, fill=(14, 25, 44, 245), radius=24, width=3)
        draw_text_center(draw, (cx, cy - 165), "PHOTO DETAILS  (EXIF)", get_font(28, True, mono=True), C_MUTED)
        draw.line([(cx - 380, cy - 125), (cx + 380, cy - 125)], fill=C_BORDER, width=2)

        draw_text_center(draw, (cx, cy - 10), "200 MP", get_font(128, True), C_WHITE if dt < 2.0 else (140, 155, 175))

        # Big animated RED SLASH / X at dt > 2.0s
        if dt > 1.95:
            xp = ease_out_cubic((dt - 1.95) / 0.35)
            x1, y1 = cx - 250, cy - 95
            x2, y2 = int(lerp(x1, cx + 250, xp)), int(lerp(y1, cy + 85, xp))
            draw.line([(x1, y1), (x2, y2)], fill=C_RED, width=16)
            if dt > 2.15:
                xp2 = ease_out_cubic((dt - 2.15) / 0.35)
                x3, y3 = cx + 250, cy - 95
                x4, y4 = int(lerp(x3, cx - 250, xp2)), int(lerp(y3, cy + 85, xp2))
                draw.line([(x3, y3), (x4, y4)], fill=C_RED, width=16)
            draw_text_center(draw, (cx, cy + 150), "NOT 200 MEGAPIXEL!", get_font(36, True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 8 (28.75 - 31.40): Animated Roll-Down -> 12.5 MP Reality
    # ------------------------------------------------------------------
    if t < 31.40:
        dt = t - 28.75
        draw_hud_overlay(img, draw, t, "07 // ACTUAL OUTPUT")
        cx, cy = W // 2, H // 2

        p = ease_out_cubic(dt / 1.25)
        val = 200.0 - (200.0 - 12.5) * p
        num_str = f"{val:0.1f} MP"

        def glow_12(g, s):
            g.ellipse([(cx - 260)*s, (cy - 260)*s, (cx + 260)*s, (cy + 260)*s], outline=(*C_CYAN, 200), width=int(10*s))
        draw_glow_layer(img, glow_12, blur_radius=18, alpha_scale=0.6)

        draw_radar_rings(draw, cx, cy, 240, dt, C_CYAN, count=2)
        draw.ellipse([cx - 260, cy - 260, cx + 260, cy + 260], fill=(12, 24, 42, 235), outline=C_CYAN, width=6)
        draw_text_center(draw, (cx, cy - 20), num_str, get_font(104, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 85), "ACTUAL SAVED PHOTO", get_font(26, True, mono=True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 9 (31.40 - 34.30): Missing 187.5 MP Bar Split
    # ------------------------------------------------------------------
    if t < 34.30:
        dt = t - 31.40
        draw_hud_overlay(img, draw, t, "08 // WHERE DID 187.5 MP GO?")
        cx, cy = W // 2, H // 2

        p = ease_out_cubic(dt / 0.8)
        bar_w = 1280
        x0 = cx - bar_w // 2
        y1, y2 = cy - 75, cy + 75

        # Full outline
        draw_panel(draw, [x0, y1, x0 + bar_w, y2], border=C_BORDER, fill=(12, 20, 36, 230), radius=16, width=3)

        # 12.5 MP tiny cyan slice (6.25% of width = 80px)
        w_cyan = int(80 * p)
        draw.rounded_rectangle([x0 + 4, y1 + 4, x0 + 4 + max(12, w_cyan), y2 - 4], radius=12, fill=C_CYAN)

        # 187.5 MP giant orange-red missing block
        w_red = int((bar_w - 92) * p)
        if w_red > 10:
            rx1 = x0 + 88
            rx2 = rx1 + w_red
            draw.rounded_rectangle([rx1, y1 + 4, rx2, y2 - 4], radius=12, fill=(95, 28, 22, 220), outline=C_RED, width=3)
            draw_text_center(draw, ((rx1 + rx2) / 2, cy), "187.5 MP  MISSING?", get_font(56, True), C_RED)

        draw_text_center(draw, (x0 + 44, y1 - 48), "12.5 MP", get_font(30, True), C_CYAN)
        draw_arrow(draw, (x0 + 44, y1 - 24), (x0 + 44, y1 - 4), C_CYAN, width=3, head=12)
        draw_text_center(draw, (cx, y2 + 78), "NOT VANISHED IN THIN AIR", get_font(34, True, mono=True), C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 10 (34.30 - 38.85): ISP Image Processor Deliberately Merging Pixels
    # ------------------------------------------------------------------
    if t < 38.85:
        dt = t - 34.30
        draw_hud_overlay(img, draw, t, "09 // IMAGE PROCESSOR (ISP)")
        cx, cy = W // 2, H // 2

        # Glow on ISP chip
        def glow_isp(g, s):
            g.rounded_rectangle([(cx - 150)*s, (cy - 150)*s, (cx + 150)*s, (cy + 150)*s],
                                radius=20*s, outline=(*C_CYAN, 220), width=int(8*s))
        draw_glow_layer(img, glow_isp, blur_radius=16, alpha_scale=0.6)

        # Chip pins
        for i in range(-4, 5):
            off = i * 28
            draw.line([(cx - 185, cy + off), (cx - 150, cy + off)], fill=C_CYAN, width=4)
            draw.line([(cx + 150, cy + off), (cx + 185, cy + off)], fill=C_RED, width=4)
            draw.line([(cx + off, cy - 185), (cx + off, cy - 150)], fill=C_BORDER, width=4)
            draw.line([(cx + off, cy + 150), (cx + off, cy + 185)], fill=C_BORDER, width=4)

        # Central ISP chip body
        draw_panel(draw, [cx - 150, cy - 150, cx + 150, cy + 150], border=C_CYAN, fill=(14, 28, 48, 245), radius=20, width=4)
        draw_text_center(draw, (cx, cy - 22), "ISP", get_font(76, True), C_WHITE)
        draw_text_center(draw, (cx, cy + 44), "IMAGE PROCESSOR", get_font(22, True, mono=True), C_CYAN)

        # Left side: 16 mini cyan pixels streaming INTO the chip
        for row in range(4):
            for col in range(4):
                prog = (dt * 0.55 + (col * 0.12)) % 1.0
                px = lerp(240 + col * 42, cx - 175, ease_in_out_cubic(prog))
                py = lerp(cy - 90 + row * 60, cy, prog * 0.7)
                draw.rectangle([px - 10, py - 10, px + 10, py + 10], fill=C_CYAN)

        # Right side: 1 merged output block exiting
        out_p = (dt * 0.55) % 1.0
        ox = lerp(cx + 185, W - 260, ease_out_cubic(out_p))
        draw.rounded_rectangle([ox - 32, cy - 32, ox + 32, cy + 32], radius=8, fill=C_RED, outline=C_WHITE, width=3)
        draw_text_center(draw, (W - 330, cy - 90), "MERGED OUTPUT", get_font(28, True, mono=True), C_RED)
        draw_text_center(draw, (330, cy - 150), "200 MP INPUT", get_font(28, True, mono=True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 11 (38.85 - 43.50): Camera Lens Tunnel Zoom-In
    # ------------------------------------------------------------------
    if t < 43.50:
        dt = t - 38.85
        draw_hud_overlay(img, draw, t, "10 // INSIDE THE CAMERA")
        cx, cy = W // 2, H // 2
        zp = ease_in_out_cubic(dt / 4.2)

        # Expanding concentric lens aperture rings (tunnel zoom effect)
        for i in range(7):
            base_r = 70 + i * 85
            r = base_r * (1.0 + zp * 1.9)
            if r > 1100:
                continue
            col = C_CYAN if i % 2 == 0 else C_BORDER
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*col, 190), width=4 if i % 2 == 0 else 2)

        # Central silicon sensor appearing as we zoom in
        sw = int(lerp(55, 290, zp))
        sh = int(lerp(40, 215, zp))
        draw_panel(draw, [cx - sw // 2, cy - sh // 2, cx + sw // 2, cy + sh // 2],
                   border=C_CYAN, fill=(10, 35, 55, 240), radius=10, width=4)
        # Micro grid lines on sensor
        for g in range(1, 5):
            gx = cx - sw // 2 + int(sw * g / 5)
            gy = cy - sh // 2 + int(sh * g / 5)
            draw.line([(gx, cy - sh // 2), (gx, cy + sh // 2)], fill=(0, 229, 255, 90), width=1)
            draw.line([(cx - sw // 2, gy), (cx + sw // 2, gy)], fill=(0, 229, 255, 90), width=1)

        draw_text_center(draw, (cx, H - 125), "SILICON CMOS SENSOR", get_font(42, True), C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 12 (43.50 - 49.20): Sensor Size vs Fingernail Scale Comparison
    # ------------------------------------------------------------------
    if t < 49.20:
        dt = t - 43.50
        draw_hud_overlay(img, draw, t, "11 // SENSOR SCALE")

        p1 = ease_out_back(dt / 0.6)
        p2 = ease_out_back((dt - 1.5) / 0.6) if dt > 1.5 else 0.0

        # Left Panel: Fingernail (~12mm)
        lx, cy = int(W * 0.32), H // 2
        draw_panel(draw, [lx - 260, cy - 220, lx + 260, cy + 220], border=C_BORDER, fill=(14, 25, 44, 220), radius=22)
        # Stylized fingertip + fingernail vector
        fw, fh = int(150 * p1), int(210 * p1)
        draw.rounded_rectangle([lx - fw // 2, cy - fh // 2 - 10, lx + fw // 2, cy + fh // 2 - 10],
                               radius=int(fw * 0.48), outline=C_MUTED, width=4, fill=(22, 36, 58, 220))
        nw, nh = int(105 * p1), int(125 * p1)
        draw.rounded_rectangle([lx - nw // 2, cy - fh // 2 + 12, lx + nw // 2, cy - fh // 2 + 12 + nh],
                               radius=int(nw * 0.38), outline=C_WHITE, width=3, fill=(38, 60, 88, 220))
        draw_text_center(draw, (lx, cy + 160), "FINGERNAIL (~12 mm)", get_font(28, True, mono=True), C_WHITE)

        # Right Panel: Tiny Silicon Sensor (~7 mm)
        rx = int(W * 0.68)
        draw_panel(draw, [rx - 260, cy - 220, rx + 260, cy + 220], border=C_RED if p2 > 0.5 else C_BORDER, fill=(14, 25, 44, 220), radius=22)
        if p2 > 0.05:
            sw, sh = int(96 * p2), int(72 * p2)
            draw_radar_rings(draw, rx, cy - 20, 55, dt - 1.5, C_RED, count=2)
            draw.rounded_rectangle([rx - sw // 2, cy - 20 - sh // 2, rx + sw // 2, cy - 20 + sh // 2],
                                   radius=6, fill=(0, 85, 110, 240), outline=C_CYAN, width=4)
            # Caliper dimension line
            draw.line([(rx - sw // 2, cy + 52), (rx + sw // 2, cy + 52)], fill=C_RED, width=3)
            draw_text_center(draw, (rx, cy + 160), "CAMERA SENSOR (~7 mm)", get_font(28, True, mono=True), C_RED)

        draw_text_center(draw, (W // 2, cy), "VS", get_font(54, True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 13 (49.20 - 53.05): Magnifying Engineering Blueprint on Tiny Chip
    # ------------------------------------------------------------------
    if t < 53.05:
        dt = t - 49.20
        draw_hud_overlay(img, draw, t, "12 // MICRO ENGINEERING")
        cx, cy = W // 2, H // 2

        # Chip blueprint in center
        draw_panel(draw, [cx - 320, cy - 220, cx + 320, cy + 220], border=C_CYAN, fill=(12, 26, 46, 235), radius=14, width=3)
        # Fine micro-circuit lines
        for i in range(1, 12):
            gx = cx - 320 + int(640 * i / 12)
            draw.line([(gx, cy - 220), (gx, cy + 220)], fill=(0, 229, 255, 55), width=1)
        for j in range(1, 8):
            gy = cy - 220 + int(440 * j / 8)
            draw.line([(cx - 320, gy), (cx + 320, gy)], fill=(0, 229, 255, 55), width=1)

        # Sweeping magnifying loupe moving smoothly across chip
        lp = ease_in_out_cubic(dt / 3.6)
        mx = int(lerp(cx - 210, cx + 210, lp))
        my = int(cy + math.sin(dt * 2.2) * 55)
        draw.ellipse([mx - 120, my - 120, mx + 120, my + 120], fill=(0, 45, 70, 180), outline=C_CYAN, width=5)
        draw.line([(mx + 85, my + 85), (mx + 165, my + 165)], fill=C_WHITE, width=10)
        # Zoomed micro-dots inside loupe
        for r in range(-2, 3):
            for c in range(-2, 3):
                draw.rectangle([mx + c * 28 - 8, my + r * 28 - 8, mx + c * 28 + 8, my + r * 28 + 8], outline=C_CYAN, width=2)

        draw_text_center(draw, (cx, cy + 285), "MICROSCOPIC SILICON ENGINEERING", get_font(34, True, mono=True), C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 14 (53.05 - 58.55): Cramming 200 MILLION Pixels into Tiny Area
    # ------------------------------------------------------------------
    if t < 58.55:
        dt = t - 53.05
        draw_hud_overlay(img, draw, t, "13 // 200 MILLION PIXELS")
        cx, cy = W // 2, H // 2 + 20

        # Subdivision stages: 4 -> 8 -> 16 -> 32 grid cells inside fixed chip box
        p = clamp(dt / 4.2)
        if p < 0.25:
            n = 4
        elif p < 0.50:
            n = 8
        elif p < 0.75:
            n = 16
        else:
            n = 28

        box_s = 420
        x1, y1 = cx - box_s // 2, cy - box_s // 2
        border_c = C_RED if p > 0.65 else C_CYAN
        draw_panel(draw, [x1, y1, x1 + box_s, y1 + box_s], border=border_c, fill=(10, 22, 38, 240), radius=10, width=4)

        step = box_s / n
        line_c = (*border_c, 150)
        for i in range(1, n):
            pos_x = int(x1 + i * step)
            pos_y = int(y1 + i * step)
            draw.line([(pos_x, y1), (pos_x, y1 + box_s)], fill=line_c, width=1)
            draw.line([(x1, pos_y), (x1 + box_s, pos_y)], fill=line_c, width=1)

        # Squeezing orange-red pressure arrows pointing inward
        squeeze = int(20 * math.sin(dt * 8.0))
        draw_arrow(draw, (x1 - 120 + squeeze, cy), (x1 - 24, cy), C_RED, width=6, head=22)
        draw_arrow(draw, (x1 + box_s + 120 - squeeze, cy), (x1 + box_s + 24, cy), C_RED, width=6, head=22)

        # Live counter shooting up to 200,000,000
        cnt = int(200_000_000 * ease_out_cubic(p))
        draw_text_center(draw, (cx, y1 - 80), f"{cnt:,} PIXELS", get_font(62, True), C_WHITE)
        if p > 0.65:
            draw_text_center(draw, (cx, y1 + box_s + 58), "ULTRA-CROWDED MICRO PIXELS", get_font(30, True, mono=True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 15 (58.55 - 64.05): Microscopic Pixel Wells — Photons Bouncing Off!
    # ------------------------------------------------------------------
    if t < 64.05:
        dt = t - 58.55
        draw_hud_overlay(img, draw, t, "14 // PHOTONS BLOCKED")
        cx = W // 2

        draw_text_center(draw, (cx, 145), "PHOTONS (LIGHT PARTICLES)", get_font(40, True), C_CYAN)

        # Draw 7 super-narrow microscopic pixel buckets at bottom
        well_top = 640
        well_bot = 880
        well_w = 58
        gap = 74
        start_x = cx - int(3.5 * (well_w + gap)) + gap // 2
        for i in range(7):
            wx1 = start_x + i * (well_w + gap)
            wx2 = wx1 + well_w
            # Bucket U-shape walls (thick orange-red walls blocking light)
            draw.line([(wx1, well_top), (wx1, well_bot), (wx2, well_bot), (wx2, well_top)], fill=C_RED, width=6)

        # Falling cyan photons: most hit the walls and bounce away!
        for k in range(22):
            speed = 290 + (k % 4) * 55
            raw_y = 210 + ((dt * speed + k * 95) % 680)
            px = start_x - 20 + (k * 43) % (7 * (well_w + gap))
            # Check if hitting wall zone vs narrow opening
            in_well = False
            for i in range(7):
                wx1 = start_x + i * (well_w + gap)
                if wx1 + 10 < px < wx1 + well_w - 10:
                    in_well = True
                    break
            if raw_y > well_top and not in_well:
                # Bounce upward/sideways in red-orange!
                bounce = raw_y - well_top
                by = well_top - bounce * 0.7
                bx = px + (1 if k % 2 == 0 else -1) * bounce * 0.65
                draw.ellipse([bx - 8, by - 8, bx + 8, by + 8], fill=C_RED)
            else:
                draw.ellipse([px - 9, raw_y - 9, px + 9, raw_y + 9], fill=C_CYAN)
                draw.line([(px, raw_y - 22), (px, raw_y)], fill=(0, 229, 255, 130), width=3)

        draw_text_center(draw, (cx, 945), "TINY PIXELS = PHOTONS MISS THE WELL", get_font(30, True, mono=True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 16 (64.05 - 68.80): Physics Rule — Large Pixel vs Tiny Pixel
    # ------------------------------------------------------------------
    if t < 68.80:
        dt = t - 64.05
        draw_hud_overlay(img, draw, t, "15 // LAW OF LIGHT")
        p = ease_out_cubic(dt / 2.2)

        # Left: LARGE PIXEL (fills 85% with bright cyan)
        lx, cy = int(W * 0.30), H // 2 + 20
        draw_panel(draw, [lx - 260, cy - 260, lx + 260, cy + 260], border=C_CYAN, fill=(12, 24, 42, 220), radius=22)
        bw, bh = 240, 240
        fill_h = int(bh * 0.85 * p)
        draw.rectangle([lx - bw // 2, cy + 80 - fill_h, lx + bw // 2, cy + 80], fill=(0, 229, 255, 175))
        draw.line([(lx - bw // 2, cy - 160), (lx - bw // 2, cy + 80), (lx + bw // 2, cy + 80), (lx + bw // 2, cy - 160)], fill=C_CYAN, width=6)
        draw_text_center(draw, (lx, cy - 205), "LARGE PIXEL", get_font(34, True), C_CYAN)
        draw_text_center(draw, (lx, cy + 165), "MAXIMUM LIGHT", get_font(28, True, mono=True), C_WHITE)

        # Right: TINY PIXEL (fills barely 15% in orange-red)
        rx = int(W * 0.70)
        draw_panel(draw, [rx - 260, cy - 260, rx + 260, cy + 260], border=C_RED, fill=(12, 24, 42, 220), radius=22)
        tw, th = 68, 240
        fill_t = int(th * 0.16 * p)
        draw.rectangle([rx - tw // 2, cy + 80 - fill_t, rx + tw // 2, cy + 80], fill=(255, 90, 54, 195))
        draw.line([(rx - tw // 2, cy - 160), (rx - tw // 2, cy + 80), (rx + tw // 2, cy + 80), (rx + tw // 2, cy - 160)], fill=C_RED, width=6)
        draw_text_center(draw, (rx, cy - 205), "TINY PIXEL", get_font(34, True), C_RED)
        draw_text_center(draw, (rx, cy + 165), "STARVED OF LIGHT", get_font(28, True, mono=True), C_RED)
        return

    # ------------------------------------------------------------------
    # BEAT 17 (68.80 - 73.00): Saving RAW 200MP in Low Light
    # ------------------------------------------------------------------
    if t < 73.00:
        dt = t - 68.80
        draw_hud_overlay(img, draw, t, "16 // RAW 200MP TEST")
        cx, cy = W // 2, H // 2

        draw_panel(draw, [cx - 420, cy - 210, cx + 420, cy + 210], border=C_CYAN, fill=(14, 24, 42, 235), radius=24, width=3)
        draw_text_center(draw, (cx, cy - 120), "SAVING RAW 200 MP IMAGE", get_font(42, True), C_WHITE)
        draw_text_center(draw, (cx, cy - 55), "CONDITION: LOW LIGHT", get_font(26, True, mono=True), C_RED)

        # Animated progress bar
        p = ease_out_cubic(dt / 3.4)
        bx1, bx2 = cx - 320, cx + 320
        draw.rounded_rectangle([bx1, cy + 15, bx2, cy + 65], radius=12, fill=(10, 18, 30), outline=C_BORDER, width=2)
        pw = int((bx2 - bx1 - 8) * p)
        if pw > 8:
            draw.rounded_rectangle([bx1 + 4, cy + 19, bx1 + 4 + pw, cy + 61], radius=9, fill=C_CYAN)
        draw_text_center(draw, (cx, cy + 125), f"{int(p * 100)}%   •   UNPROCESSED SENSOR DATA", get_font(26, True, mono=True), C_MUTED)
        return

    # ------------------------------------------------------------------
    # BEAT 18 (73.00 - 80.40): Dark, Blurry, Grainy — 10-Year-Old Cheap Phone Look
    # ------------------------------------------------------------------
    if t < 80.40:
        dt = t - 73.00
        draw_hud_overlay(img, draw, t, "17 // LOW-LIGHT FAILURE")
        cx, cy = W // 2, H // 2 - 20

        # Photo frame filled with LIVE animated heavy grain/noise!
        fw, fh = 860, 480
        fx1, fy1 = cx - fw // 2, cy - fh // 2
        # Generate fast coarse grainy noise block (1/4 res upscaled for chunky digital noise)
        rng = np.random.default_rng(int(t * FPS))
        noise = rng.integers(8, 72, size=(fh // 4, fw // 4, 3), dtype=np.uint8)
        # Tint slightly muddy dark green/orange like cheap sensor noise
        noise[:, :, 0] = np.clip(noise[:, :, 0] * 1.1, 0, 255)
        noise[:, :, 2] = np.clip(noise[:, :, 2] * 0.85, 0, 255)
        n_img = Image.fromarray(noise, "RGB").resize((fw, fh), Image.NEAREST).convert("RGBA")
        img.alpha_composite(n_img, (fx1, fy1))

        draw.rounded_rectangle([fx1, fy1, fx1 + fw, fy1 + fh], radius=16, outline=C_RED, width=5)
        draw_radar_rings(draw, cx, cy, 80, dt, C_RED, count=2)

        # Warning tags popping sequentially
        tags = [(0.4, "DARK"), (1.3, "BLURRY"), (2.2, "GRAINY")]
        for idx, (onset, label) in enumerate(tags):
            if dt >= onset:
                tx = cx - 260 + idx * 260
                draw_panel(draw, [tx - 105, cy - 36, tx + 105, cy + 36], border=C_RED, fill=(45, 14, 16, 235), radius=12, width=3)
                draw_text_center(draw, (tx, cy), label, get_font(34, True), C_RED)

        if dt > 3.6:
            p = ease_out_back((dt - 3.6) / 0.5)
            by = int(lerp(H + 60, H - 135, p))
            draw_panel(draw, [cx - 380, by - 40, cx + 380, by + 40], border=C_RED, fill=(42, 12, 16, 240), radius=16, width=3)
            draw_text_center(draw, (cx, by), "10-YEAR-OLD CHEAP PHONE RESULT", get_font(34, True), C_WHITE)
        return

    # ------------------------------------------------------------------
    # BEAT 19 (80.40 - 84.50): Physics Wall -> Clever Software Bypass
    # ------------------------------------------------------------------
    if t < 84.50:
        dt = t - 80.40
        draw_hud_overlay(img, draw, t, "18 // SOFTWARE BYPASS")
        cx, cy = W // 2, H // 2 + 40

        # Tall red-orange PHYSICS WALL in center
        draw_panel(draw, [cx - 70, cy - 260, cx + 70, cy + 260], border=C_RED, fill=(55, 18, 18, 235), radius=12, width=4)
        draw_text_center(draw, (cx, cy - 30), "PHYSICS", get_font(28, True), C_RED)
        draw_text_center(draw, (cx, cy + 12), "WALL", get_font(32, True), C_WHITE)

        # Glowing cyan arc leaping OVER the wall (software trick!)
        p = ease_in_out_cubic(dt / 3.0)
        pts = []
        steps = max(2, int(45 * p))
        for i in range(steps):
            u = i / 44.0
            ax = lerp(340, W - 340, u)
            ay = cy + 120 - math.sin(u * math.pi) * 460
            pts.append((ax, ay))
        if len(pts) >= 2:
            draw.line(pts, fill=C_CYAN, width=8)
            ex, ey = pts[-1]
            draw.ellipse([ex - 12, ey - 12, ex + 12, ey + 12], fill=C_WHITE, outline=C_CYAN, width=4)

        draw_text_center(draw, (cx, 155), "CLEVER SOFTWARE TECHNIQUE", get_font(44, True), C_CYAN)
        return

    # ------------------------------------------------------------------
    # BEAT 20 (84.50 - 87.90): Hero Reveal — 4x4 Pixels Merge -> PIXEL BINNING
    # ------------------------------------------------------------------
    dt = t - 84.50
    draw_hud_overlay(img, draw, t, "19 // PIXEL BINNING")
    cx, cy = W // 2, H // 2 - 70

    # 4x4 grid of 16 tiny pixels collapsing smoothly into 1 glowing SUPER PIXEL!
    mp = ease_in_out_cubic((dt - 0.3) / 1.4) if dt > 0.3 else 0.0

    def glow_bin(g, s):
        r = lerp(150, 125, mp) * s
        g.rounded_rectangle([(cx*s - r), (cy*s - r), (cx*s + r), (cy*s + r)], radius=24*s, outline=(*C_CYAN, 230), width=int(10*s))
    draw_glow_layer(img, glow_bin, blur_radius=20, alpha_scale=0.65)

    for row in range(4):
        for col in range(4):
            sx = cx + (col - 1.5) * 68
            sy = cy + (row - 1.5) * 68
            px = lerp(sx, cx, mp)
            py = lerp(sy, cy, mp)
            half = lerp(24, 96, mp)
            alpha = int(lerp(220, 90, mp)) if (row, col) != (0, 0) else 245
            draw.rounded_rectangle([px - half, py - half, px + half, py + half],
                                   radius=int(lerp(6, 22, mp)),
                                   fill=(0, 110, 145, alpha), outline=C_CYAN, width=3)

    if mp > 0.7:
        draw_text_center(draw, (cx, cy), "16 → 1", get_font(56, True), C_WHITE)

    # Bold Hero Title
    tp = ease_out_back(dt / 0.6)
    ty = int(lerp(H + 80, H * 0.77, tp))
    draw_text_center(draw, (cx, ty), "PIXEL BINNING", get_font(86, True), C_CYAN)
    draw_text_center(draw, (cx, ty + 68), "VIRTUAL SUPER-PIXEL ARCHITECTURE", get_font(28, True, mono=True), C_WHITE)


# ==============================================================================
# 7. MULTIPROCESSING FRAME RENDERER
# ==============================================================================
_MASTER_BG = None

def _init_worker():
    global _MASTER_BG
    _MASTER_BG = build_master_background()

def render_single_frame(frame_idx):
    t = frame_idx / FPS
    img = _MASTER_BG.copy()
    draw = ImageDraw.Draw(img, "RGBA")
    render_beat(img, draw, t)
    return img.convert("RGB").tobytes()


# ==============================================================================
# 8. PROCEDURAL 48kHz STEREO SFX SYNTHESIZER + VOICEOVER MIXER
# ==============================================================================
def _env_ad(n, attack_s, sr=SAMPLE_RATE):
    a = max(1, int(attack_s * sr))
    env = np.ones(n, dtype=np.float32)
    env[:min(a, n)] = np.linspace(0.0, 1.0, min(a, n))
    env[min(a, n):] = np.linspace(1.0, 0.0, max(0, n - min(a, n))) ** 1.8
    return env

def synth_sfx(kind, sr=SAMPLE_RATE):
    rng = np.random.default_rng(42)
    if kind == "pop":
        n = int(0.11 * sr)
        t = np.linspace(0, 0.11, n)
        f = np.linspace(520, 160, n)
        sig = np.sin(2 * np.pi * np.cumsum(f) / sr) * _env_ad(n, 0.006, sr) * 0.55
    elif kind == "whoosh":
        n = int(0.32 * sr)
        noise = rng.normal(0, 1, n).astype(np.float32)
        # Simple low-pass smoothing
        kernel = np.ones(18, dtype=np.float32) / 18.0
        sig = np.convolve(noise, kernel, mode="same") * _env_ad(n, 0.12, sr) * 0.42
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
        t = np.linspace(0, 0.26, n)
        f = np.linspace(145, 42, n)
        sig = np.sin(2 * np.pi * np.cumsum(f) / sr) * _env_ad(n, 0.008, sr) * 0.65
    elif kind == "ping":
        n = int(0.35 * sr)
        t = np.linspace(0, 0.35, n)
        sig = (np.sin(2*np.pi*980*t) + 0.3*np.sin(2*np.pi*1960*t)) * _env_ad(n, 0.005, sr) * 0.32
    elif kind == "riser":
        n = int(0.65 * sr)
        t = np.linspace(0, 0.65, n)
        f = np.linspace(180, 740, n)
        sig = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.linspace(0.0, 1.0, n) ** 1.5 * 0.28
    elif kind == "chime":
        n = int(0.55 * sr)
        t = np.linspace(0, 0.55, n)
        sig = (np.sin(2*np.pi*523.25*t) + 0.6*np.sin(2*np.pi*659.25*t) + 0.4*np.sin(2*np.pi*783.99*t)) * _env_ad(n, 0.015, sr) * 0.30
    else:
        n = int(0.1 * sr)
        sig = np.zeros(n, dtype=np.float32)
    return np.stack([sig, sig], axis=1)

# Exact millisecond-synced SFX cues matching every beat in Part 1
SFX_EVENTS = [
    (0.15, "whoosh", 0.70),
    (1.25, "pop",    0.75),
    (2.25, "pop",    0.75),
    (3.55, "ping",   0.85),
    (6.48, "whoosh", 0.85),
    (7.60, "tick",   0.65),
    (9.20, "pop",    0.90),
    (11.10, "pop",   0.90),
    (12.60, "pop",   0.90),
    (14.80, "pop",   0.90),
    (17.45, "riser", 0.75),
    (19.05, "thud",  0.90),
    (21.20, "whoosh",0.75),
    (23.50, "shutter",0.95),
    (25.15, "whoosh",0.75),
    (27.05, "error", 0.85),
    (28.80, "tick",  0.70),
    (29.10, "tick",  0.70),
    (29.40, "tick",  0.70),
    (30.00, "thud",  0.90),
    (31.45, "whoosh",0.80),
    (32.30, "ping",  0.80),
    (34.35, "whoosh",0.75),
    (36.30, "pop",   0.85),
    (38.90, "whoosh",0.90),
    (41.20, "tick",  0.65),
    (43.55, "pop",   0.80),
    (45.05, "ping",  0.80),
    (49.25, "whoosh",0.75),
    (53.10, "tick",  0.70),
    (54.20, "tick",  0.75),
    (55.30, "tick",  0.80),
    (56.40, "thud",  0.85),
    (58.60, "whoosh",0.80),
    (60.50, "ping",  0.65),
    (62.00, "ping",  0.65),
    (64.10, "whoosh",0.80),
    (66.20, "thud",  0.75),
    (68.85, "tick",  0.70),
    (73.05, "error", 0.85),
    (76.60, "ping",  0.80),
    (80.45, "thud",  0.85),
    (82.40, "riser", 0.80),
    (84.55, "pop",   0.95),
    (85.20, "chime", 0.90),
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

    # 1. Load & slice voiceover (0.00s -> 87.90s)
    vo_path = find_voiceover_file()
    if vo_path:
        print(f"[Audio] Found voiceover: {vo_path} (slicing {PART_START:.2f}s -> {PART_END:.2f}s)")
        tmp_vo = "_temp_vo_slice.wav"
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
        print("[Audio] WARNING: No voiceover .wav/.mp3 found in repo root — rendering SFX-only audio.")

    # 2. Layer exact millisecond-synced procedural SFX
    cache = {}
    for ts, kind, gain in SFX_EVENTS:
        if kind not in cache:
            cache[kind] = synth_sfx(kind, SAMPLE_RATE)
        sfx = cache[kind]
        idx = int(round((ts - PART_START) * SAMPLE_RATE))
        if 0 <= idx < total_samples:
            end = min(total_samples, idx + len(sfx))
            mix[idx:end] += sfx[:end - idx] * (gain * 0.42)

    # 3. Soft limiter & write 48kHz 16-bit stereo WAV
    mix = np.tanh(mix * 1.05) * 0.95
    pcm = (np.clip(mix, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    print(f"[Audio] Mixed 48kHz stereo track saved -> {out_wav}")


# ==============================================================================
# 9. MAIN PIPELINE (FFMPEG RAW RGB24 PIPE + AUDIO MUX)
# ==============================================================================
def main():
    t0 = time.time()
    print(f"=== Silicon Logic Part 1 Render ({DURATION:.2f}s | {TOTAL_FRAMES} frames @ {FPS}fps) ===")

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

    with open("ffmpeg_render.log", "w") as logf:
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
        print(f"ERROR: FFmpeg exited with code {ret}. Check ffmpeg_render.log.")
        sys.exit(ret)

    # Verify final output duration
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", OUTPUT_VIDEO],
        capture_output=True, text=True
    )
    print(f"=== DONE in {time.time() - t0:.1f}s | Output: {OUTPUT_VIDEO} | Duration: {probe.stdout.strip()}s ===")


if __name__ == "__main__":
    main()
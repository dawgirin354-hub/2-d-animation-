#!/usr/bin/env python3
"""
No-Cost EMI Trap — Part 3 of 5 (02:00.78 -> 03:08.47, exact 67.69s)
Zero-Drift Audio-Synced 2D Financial-Tech Blueprint Animation + 48kHz Stereo SFX

- Pure Python (Pillow + NumPy + FFmpeg raw RGB24 pipe, zero Chromium/Playwright)
- Zero-drift NumPy sample-index audio slicing (no ffmpeg -ss offset drift)
- Every visual transition & SFX cue locked to measured speech onsets (±0.03s)
- Output: part3_emi_trap.mp4 (1920x1080, 30fps, H.264 + AAC 48kHz stereo)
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
PART_START = 120.78
PART_END = 188.47
DURATION = PART_END - PART_START
TOTAL_FRAMES = int(round(DURATION * FPS))
SAMPLE_RATE = 48000
NUM_WORKERS = 2

OUTPUT_VIDEO = "part3_emi_trap.mp4"
TEMP_AUDIO_WAV = "_temp_emi_p3_mix.wav"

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
    draw.text((70, 50), f"EMI MATH // P3 // {beat_label}", font=f_mono, fill=(127, 162, 196, 175))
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


# ==============================================================================
# 6. 11 SPEECH-ONSET LOCKED BEATS (02:00.78 -> 03:08.47)
# ==============================================================================
def render_beat(img, draw, t):
    # ------------------------------------------------------------------
    # BEAT 1 (0.00 - 5.32): Hit #3 — 95% People Don't Even Know This!
    # ------------------------------------------------------------------
    if t < 5.32:
        draw_hud(img, draw, t, "01 // HIT #3: THE 95% BLIND SPOT")
        draw_panel(draw, [W // 2 - 260, 135, W // 2 + 260, 215], border=C_RED, fill=(36, 16, 20, 240), radius=14, width=3)
        draw_text_center(draw, (W // 2, 175), "HIT #3: HIDDEN TRAP", get_font(34, mono=True), C_RED)

        cx, cy = W // 2, 535
        r = 185
        sweep = int(342 * ease_out_cubic((t - 0.5) / 1.4))  # 95% of 360 deg
        draw.arc([cx - r, cy - r, cx + r, cy + r], start=0, end=360, fill=C_BORDER, width=26)
        draw.arc([cx - r, cy - r, cx + r, cy + r], start=-90, end=-90 + sweep, fill=C_RED, width=26)
        draw_text_center(draw, (cx, cy - 25), "95%", get_font(94), C_WHITE)
        draw_text_center(draw, (cx, cy + 52), "DON'T KNOW THIS", get_font(24, mono=True), C_RED)
        draw_text_center(draw, (W // 2, 825), "SILENT CREDIT SCORE DAMAGE", get_font(30, mono=True), C_MUTED)

    # ------------------------------------------------------------------
    # BEAT 2 (5.32 - 10.24): Card Limit Rs 1,00,000 + Rs 80,000 Phone EMI
    # ------------------------------------------------------------------
    elif t < 10.24:
        tl = t - 5.32
        draw_hud(img, draw, t, "02 // CREDIT CARD LIMIT")
        draw_text_center(draw, (W // 2, 160), "YOUR CREDIT CARD EXAMPLE", get_font(46), C_WHITE)

        cy = 520
        draw_panel(draw, [260, cy - 165, 860, cy + 165], border=C_CYAN, width=4)
        draw_text_center(draw, (560, cy - 85), "CREDIT CARD LIMIT", get_font(26, mono=True), C_CYAN)
        draw_text_center(draw, (560, cy + 5), "RS 1,00,000", get_font(66), C_WHITE)
        draw_text_center(draw, (560, cy + 100), "TOTAL AVAILABLE CREDIT", get_font(22, mono=True), C_MUTED)

        draw_arrow(draw, (895, cy), (1025, cy), color=C_CYAN, width=6, head=22)

        draw_panel(draw, [1060, cy - 165, 1660, cy + 165], border=C_RED, fill=(34, 16, 20, 235), width=4)
        draw_text_center(draw, (1360, cy - 85), "PHONE ON 12-MO EMI", get_font(26, mono=True), C_RED)
        draw_text_center(draw, (1360, cy + 5), "RS 80,000", get_font(66), C_RED)
        draw_text_center(draw, (1360, cy + 100), "PURCHASED ON THIS CARD", get_font(22, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 3 (10.24 - 13.88): You Think Only Rs 6,500/Month Is Used
    # ------------------------------------------------------------------
    elif t < 13.88:
        tl = t - 10.24
        draw_hud(img, draw, t, "03 // WHAT YOU THINK IS USED")
        draw_text_center(draw, (W // 2, 220), "WHAT YOU ASSUME", get_font(38, mono=True), C_MUTED)
        draw_panel(draw, [440, 330, 1480, 680], border=C_CYAN, width=4)
        draw_text_center(draw, (W // 2, 435), "MONTHLY EMI OUTFLOW", get_font(28, mono=True), C_CYAN)
        draw_text_center(draw, (W // 2, 545), "RS 6,500 / MO", get_font(88), C_WHITE)
        draw_text_center(draw, (W // 2, 780), "ONLY 6.5% OF YOUR CARD LIMIT... RIGHT?", get_font(28, mono=True), C_MUTED)

    # ------------------------------------------------------------------
    # BEAT 4 (13.88 - 18.40): Bank Blocks Full Rs 80,000 Limit on Day 1!
    # ------------------------------------------------------------------
    elif t < 18.40:
        tl = t - 13.88
        draw_hud(img, draw, t, "04 // DAY 1 LIMIT BLOCK")
        draw_text_center(draw, (W // 2, 165), "REALITY: BANK BLOCKS FULL RS 80,000", get_font(46), C_RED)

        x1, x2, y1, y2 = 240, 1680, 420, 560
        bw = x2 - x1
        draw.rounded_rectangle([x1, y1, x2, y2], radius=18, fill=(14, 26, 44, 235), outline=C_BORDER, width=3)
        fill_w = int(bw * 0.80 * ease_out_cubic(tl / 1.1))
        draw.rounded_rectangle([x1 + 4, y1 + 4, x1 + max(40, fill_w), y2 - 4], radius=14, fill=C_RED)
        draw_text_center(draw, (x1 + int(bw * 0.40), (y1 + y2) // 2), "RS 80,000 BLOCKED ON DAY 1", get_font(38), C_WHITE)
        draw_text_center(draw, (x2 - int(bw * 0.10), (y1 + y2) // 2), "RS 20K", get_font(28, mono=True), C_CYAN)

        draw_panel(draw, [W // 2 - 420, 675, W // 2 + 420, 810], border=C_RED, fill=(36, 16, 20, 238), width=4)
        draw_text_center(draw, (W // 2, 725), "LIMIT LOCKED IMMEDIATELY", get_font(36), C_RED)
        draw_text_center(draw, (W // 2, 778), "RELEASES SLOWLY OVER 12 MONTHS", get_font(22, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 5 (18.40 - 22.02): Credit Card Utilization Jumps to 80%!
    # ------------------------------------------------------------------
    elif t < 22.02:
        tl = t - 18.40
        draw_hud(img, draw, t, "05 // 80% UTILIZATION SPIKE")
        draw_text_center(draw, (W // 2, 160), "CREDIT UTILIZATION RATIO", get_font(46), C_WHITE)

        cx, cy = W // 2, 620
        r = 250
        pct = lerp(10.0, 80.0, ease_out_cubic(tl / 1.3))
        draw.arc([cx - r, cy - r, cx + r, cy + r], start=180, end=360, fill=C_BORDER, width=24)
        draw.arc([cx - r, cy - r, cx + r, cy + r], start=180, end=180 + int(180 * pct / 100.0), fill=C_RED, width=24)
        ang = math.radians(180 + 180 * pct / 100.0)
        draw.line([(cx, cy), (cx + math.cos(ang) * (r - 28), cy + math.sin(ang) * (r - 28))], fill=C_WHITE, width=7)
        draw.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=C_RED)

        draw_text_center(draw, (cx, cy + 85), f"{int(pct)}% UTILIZED", get_font(76), C_RED)
        draw_text_center(draw, (cx, cy + 165), "RED ALERT ZONE FOR CREDIT BUREAUS", get_font(26, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 6 (22.02 - 30.26): >30% Usage -> CIBIL Score Silently Drops!
    # ------------------------------------------------------------------
    elif t < 30.26:
        tl = t - 22.02
        draw_hud(img, draw, t, "06 // 30% RULE -> CIBIL DROP")
        draw_text_center(draw, (W // 2, 155), "THE 30% RULE & YOUR CIBIL SCORE", get_font(46), C_WHITE)

        cy = 530
        # Left: 30% Rule Violation
        lx = 530
        draw_panel(draw, [lx - 290, cy - 200, lx + 290, cy + 200], border=C_BORDER, width=3)
        draw_text_center(draw, (lx, cy - 130), "SAFE CREDIT USAGE", get_font(24, mono=True), C_CYAN)
        draw_text_center(draw, (lx, cy - 55), "< 30%", get_font(72), C_CYAN)
        draw.line([(lx - 210, cy + 20), (lx + 210, cy + 20)], fill=C_BORDER, width=2)
        draw_text_center(draw, (lx, cy + 75), "YOUR USAGE: 80%", get_font(36), C_RED)
        draw_text_center(draw, (lx, cy + 135), "LIMIT RULE BROKEN", get_font(22, mono=True), C_RED)

        draw_arrow(draw, (855, cy), (1055, cy), color=C_RED, width=6, head=22)

        # Right: Dropping CIBIL Score (exact onset ~26.70s -> tl = 4.68s)
        rx = 1380
        cibil = int(lerp(785, 712, ease_in_out_cubic((tl - 2.6) / 3.2)))
        draw_radar_rings(draw, rx, cy, 115, tl, color=C_RED, count=3)
        draw_panel(draw, [rx - 290, cy - 200, rx + 290, cy + 200], border=C_RED, fill=(36, 16, 20, 238), width=4)
        draw_text_center(draw, (rx, cy - 130), "CIBIL SCORE", get_font(28, mono=True), C_RED)
        draw_text_center(draw, (rx, cy - 10), f"{cibil}", get_font(104), C_WHITE)
        draw_text_center(draw, (rx, cy + 115), "SILENTLY FALLING", get_font(28, mono=True), C_RED)

    # ------------------------------------------------------------------
    # BEAT 7 (30.26 - 41.96): 2 Years Later -> Home / Car / Business Loan Costlier
    # ------------------------------------------------------------------
    elif t < 41.96:
        tl = t - 30.26
        draw_hud(img, draw, t, "07 // 2 YEARS LATER: BIG LOANS")
        draw_text_center(draw, (W // 2, 155), "2 YEARS LATER: WHEN YOU NEED A REAL LOAN", get_font(44), C_WHITE)

        cards = [
            (400, "HOME LOAN", "+0.75% TO 1.5%", "HIGHER INTEREST", 2.0),
            (960, "CAR LOAN", "+1.0% TO 2.0%", "HIGHER INTEREST", 3.2),
            (1520, "BUSINESS LOAN", "+1.5% TO 3.0%", "HIGHER INTEREST", 4.4),
        ]
        cy = 485
        for cx, title, rate, sub, delay in cards:
            if tl >= delay:
                p = ease_out_cubic((tl - delay) / 0.5)
                y_off = int((1.0 - p) * 35)
                draw_panel(draw, [cx - 225, cy - 155 + y_off, cx + 225, cy + 155 + y_off],
                           border=C_RED, fill=(32, 16, 22, 235), width=3)
                draw_text_center(draw, (cx, cy - 80 + y_off), title, get_font(34), C_WHITE)
                draw_text_center(draw, (cx, cy + 10 + y_off), rate, get_font(38, mono=True), C_RED)
                draw_text_center(draw, (cx, cy + 95 + y_off), sub, get_font(22, mono=True), C_MUTED)

        if tl >= 6.8:
            draw_panel(draw, [W // 2 - 460, 735, W // 2 + 460, 860], border=C_RED, fill=(38, 16, 20, 240), width=4)
            draw_text_center(draw, (W // 2, 798), "LOWER CIBIL = BANK CHARGES HIGHER INTEREST", get_font(30, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 8 (41.96 - 47.38): 1 Cheap Phone EMI Costs Lakhs on Future Loans
    # ------------------------------------------------------------------
    elif t < 47.38:
        tl = t - 41.96
        draw_hud(img, draw, t, "08 // LAKHS IN EXTRA INTEREST")
        cy = 520
        draw_panel(draw, [240, cy - 155, 760, cy + 155], border=C_CYAN, width=3)
        draw_text_center(draw, (500, cy - 55), "1 CHEAP PHONE", get_font(36), C_WHITE)
        draw_text_center(draw, (500, cy + 25), "\"0%\" EMI", get_font(44, mono=True), C_CYAN)

        draw_arrow(draw, (795, cy), (1045, cy), color=C_RED, width=7, head=26)
        draw_text_center(draw, (920, cy - 45), "DOMINO EFFECT", get_font(22, mono=True), C_RED)

        draw_radar_rings(draw, 1380, cy, 120, tl, color=C_RED, count=3)
        draw_panel(draw, [1080, cy - 175, 1680, cy + 175], border=C_RED, fill=(38, 16, 20, 242), width=5)
        draw_text_center(draw, (1380, cy - 85), "FUTURE BIG LOANS", get_font(26, mono=True), C_MUTED)
        draw_text_center(draw, (1380, cy + 5), "+ LAKHS EXTRA", get_font(56), C_RED)
        draw_text_center(draw, (1380, cy + 95), "PAID IN HIGHER INTEREST", get_font(24, mono=True), C_WHITE)

    # ------------------------------------------------------------------
    # BEAT 9 (47.38 - 53.30): Bigger Mind Game — You Wanted a Rs 30,000 Phone
    # ------------------------------------------------------------------
    elif t < 53.30:
        tl = t - 47.38
        draw_hud(img, draw, t, "09 // THE MIND GAME")
        draw_text_center(draw, (W // 2, 160), "THE BIGGER GAME: YOUR BRAIN", get_font(46), C_CYAN)

        draw_brain_nodes(draw, 580, 535, 175, tl, color=C_CYAN)
        draw_panel(draw, [900, 365, 1620, 705], border=C_CYAN, width=4)
        draw_text_center(draw, (1260, 445), "YOUR PLANNED BUDGET", get_font(26, mono=True), C_CYAN)
        draw_text_center(draw, (1260, 545), "RS 30,000", get_font(86), C_WHITE)
        draw_text_center(draw, (1260, 640), "WHAT YOU WALKED INTO THE STORE FOR", get_font(20, mono=True), C_MUTED)

    # ------------------------------------------------------------------
    # BEAT 10 (53.30 - 62.74): Showroom Pitch: "+Rs 2,000/mo -> Rs 80,000 Flagship!"
    # ------------------------------------------------------------------
    elif t < 62.74:
        tl = t - 53.30
        draw_hud(img, draw, t, "10 // THE RS 2,000 UPSELL")
        draw_text_center(draw, (W // 2, 155), "THE SHOWROOM SALES TRICK", get_font(46), C_WHITE)

        cy = 485
        draw_panel(draw, [220, cy - 130, 640, cy + 130], border=C_CYAN, width=3)
        draw_text_center(draw, (430, cy - 45), "YOUR BUDGET", get_font(24, mono=True), C_CYAN)
        draw_text_center(draw, (430, cy + 25), "RS 30,000", get_font(52), C_WHITE)

        draw_arrow(draw, (675, cy), (1155, cy), color=C_RED, width=6, head=24)
        draw_panel(draw, [725, cy - 105, 1105, cy - 20], border=C_RED, fill=(36, 16, 20, 240), radius=12, width=3)
        draw_text_center(draw, (915, cy - 62), "\"JUST +RS 2,000 / MO\"", get_font(26, mono=True), C_RED)

        draw_panel(draw, [1190, cy - 150, 1700, cy + 150], border=C_RED, fill=(36, 16, 20, 238), width=4)
        draw_text_center(draw, (1445, cy - 75), "FLAGSHIP UPSELL", get_font(26, mono=True), C_RED)
        draw_text_center(draw, (1445, cy + 5), "RS 80,000", get_font(66), C_WHITE)
        draw_text_center(draw, (1445, cy + 90), "0% NO-COST EMI", get_font(26, mono=True), C_CYAN)

        draw_panel(draw, [W // 2 - 420, 735, W // 2 + 420, 845], border=C_BORDER, width=2)
        draw_text_center(draw, (W // 2, 790), "2.6× OVER YOUR ORIGINAL BUDGET", get_font(32, mono=True), C_RED)

    # ------------------------------------------------------------------
    # BEAT 11 (62.74 - 67.69): Brain Never Feels Rs 80,000 Pain — Only Sees Rs 2,000
    # ------------------------------------------------------------------
    else:
        tl = t - 62.74
        draw_hud(img, draw, t, "11 // PAINLESS SPENDING TRAP")
        draw_text_center(draw, (W // 2, 160), "HOW EMI TURNS OFF SPENDING PAIN", get_font(46), C_WHITE)

        cy = 515
        draw_panel(draw, [260, cy - 155, 840, cy + 155], border=C_BORDER, width=3)
        draw_text_center(draw, (550, cy - 70), "REAL PAIN (HIDDEN)", get_font(24, mono=True), C_MUTED)
        draw_text_center(draw, (550, cy + 15), "RS 80,000", get_font(64), C_MUTED)
        draw.line([(360, cy + 50), (740, cy - 20)], fill=C_RED, width=6)

        draw_panel(draw, [1080, cy - 155, 1660, cy + 155], border=C_RED, fill=(36, 16, 20, 238), width=4)
        draw_text_center(draw, (1370, cy - 70), "WHAT YOUR BRAIN SEES", get_font(24, mono=True), C_RED)
        draw_text_center(draw, (1370, cy + 15), "RS 2,000 / MO", get_font(58), C_WHITE)
        draw_text_center(draw, (1370, cy + 95), "FEELS TINY & HARMLESS", get_font(22, mono=True), C_RED)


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
    (0.46,  "alarm",  0.65),   # Hit #3
    (1.82,  "impact", 0.65),   # 95% don't know
    (5.32,  "whoosh", 0.55),   # Card limit 1 lakh
    (7.58,  "pop",    0.52),   # 80,000 phone EMI
    (10.24, "whoosh", 0.52),   # 6,500/mo
    (13.88, "impact", 0.72),   # Full 80,000 blocked!
    (18.40, "alarm",  0.65),   # 80% utilization!
    (22.02, "whoosh", 0.55),   # 30% rule
    (26.70, "glitch", 0.62),   # CIBIL drops!
    (30.26, "whoosh", 0.55),   # 2 years later
    (32.28, "pop",    0.50),   # Home loan
    (33.50, "pop",    0.50),   # Car loan
    (34.70, "pop",    0.50),   # Business loan
    (37.50, "alarm",  0.60),   # Higher interest
    (41.96, "impact", 0.72),   # Lakhs extra
    (47.38, "whoosh", 0.55),   # Brain game
    (50.68, "pop",    0.52),   # Rs 30,000 budget
    (53.30, "whoosh", 0.55),   # Showroom pitch
    (56.08, "tick",   0.52),   # +Rs 2,000/mo
    (58.42, "impact", 0.68),   # Rs 80,000 flagship
    (62.74, "glitch", 0.58),   # Brain doesn't feel pain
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
        tmp_full = "_temp_full_vo_p3.wav"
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
    print(f"=== EMI Trap Part 3 Render ({DURATION:.2f}s | {TOTAL_FRAMES} frames @ {FPS}fps) ===")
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

    with open("ffmpeg_emi_p3.log", "w") as logf:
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
        print(f"ERROR: FFmpeg exited with code {ret}. Check ffmpeg_emi_p3.log.")
        sys.exit(ret)

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", OUTPUT_VIDEO],
        capture_output=True, text=True
    )
    print(f"=== DONE in {time.time() - t0:.1f}s | Output: {OUTPUT_VIDEO} | Duration: {probe.stdout.strip()}s ===")


if __name__ == "__main__":
    main()
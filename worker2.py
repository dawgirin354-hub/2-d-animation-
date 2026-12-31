#!/usr/bin/env python3
"""
Standalone 2D Hyper-Retention Video Renderer for GitHub Actions (ubuntu-latest)
Synced frame-for-frame to EMI_Clean_Master_Audio.wav (317.43s)
Dependencies: Python 3.11 stdlib + playwright (chromium) + ffmpeg + fonts-dejavu-core
Command: python worker.py
Output:  output.mp4 (1280x720, 20fps, 317.43s, silent H.264, root directory)
"""

import math
import multiprocessing as mp
import os
import shutil
import subprocess
import tempfile
import time

WIDTH = 1280
HEIGHT = 720
FPS = 20
DURATION = 317.43
TOTAL_FRAMES = int(round(DURATION * FPS))
OUTPUT_MP4 = "output.mp4"

# Master Finance Editorial Palette
BG_CREAM = "#F4EFE6"
GRID_LINE = "#E5DDD0"
GREEN = "#0F3D2E"
GREEN_LIGHT = "#1F7A5C"
GREEN_SOFT = "#D8ECE4"
RED = "#C82829"
RED_SOFT = "#F9DADA"
INK = "#1A1C1E"
SLATE = "#5C646B"
GOLD = "#D49A2A"
CARD = "#FFFDF9"

# 60 audio-synced scenes (avg 5.29s overall; 9 rapid cuts in first 31s)
SCENES = [
    # --- HOOK: 0.0s - 31.3s ---
    (0.0,   3.8,  "phone_happy",       "0% EMI",           "NO COST?"),
    (3.8,   7.2,  "pocket_drain_10l",  "₹10 LAKH",         "SILENT COST"),
    (7.2,   10.0, "bank_math_gears",   "BANK MATH",        "CHECKOUT TRAP"),
    (10.0,  13.3, "magnify_fineprint", "*T&C APPLY",       "HIDDEN TERMS"),
    (13.3,  18.0, "rbi_ban_stamp",     "RBI 2013",         "0% BANNED"),
    (18.0,  23.0, "web_and_showroom",  "ONLINE + STORE",   "HOW IS IT LIVE?"),
    (23.0,  26.2, "phone_80k_tag",     "₹80,000",          "12 MONTHS"),
    (26.2,  28.8, "calendar_12m",      "12 EMIs",          "0% STICKER"),
    (28.8,  31.3, "piggy_zero_halo",   "₹0 EXTRA?",        "WHAT YOU THINK"),
    # --- BEHIND THE SCENES: 31.3s - 51.5s ---
    (31.3,  37.0, "curtain_loan_73k",  "₹73,500",          "REAL BANK LOAN"),
    (37.0,  42.0, "interest_block_16", "+₹6,500",          "16% INTEREST"),
    (42.0,  47.2, "sticker_cover",     "DISCOUNT",         "RENAMED INTEREST"),
    (47.2,  51.5, "mask_reveal",       "SAME INTEREST",    "NEW LABEL"),
    # --- LAYER 1: GST + PROCESSING FEE: 51.5s - 77.8s ---
    (51.5,  53.8, "lightning_crack",   "SHOCK #1",         "HIDDEN TAX"),
    (53.8,  57.5, "tax_pillar",        "GOVT TAX",         "NO EXEMPTION"),
    (57.5,  64.5, "scissors_gst",      "18% GST",          "-₹1,170"),
    (64.5,  69.5, "receipt_fee",       "PROC. FEE + GST",  "-₹350"),
    (69.5,  74.0, "odometer_81520",    "₹81,520",          "DAY-1 PRICE"),
    (74.0,  77.8, "stamp_1520_loss",   "-₹1,520",          "DIRECT LOSS"),
    # --- LAYER 2: LOST DISCOUNT + PENALTY: 77.8s - 121.2s ---
    (77.8,  81.2, "iceberg_peek",      "JUST THE TIP",     "LOOK DEEPER"),
    (81.2,  87.5, "button_vanish",     "NO-COST EMI",      "OFFER GONE"),
    (87.5,  92.5, "coupon_rip_6k",     "-₹6,000",          "DISCOUNT LOST"),
    (92.5,  97.0, "cash_buyer_74k",    "₹74,000",          "FULL PAYMENT"),
    (97.0,  101.5,"bars_74k_vs_81k",   "₹74K vs ₹81.5K",   "REAL GAP"),
    (101.5, 105.0,"gap_7520_caliper",  "-₹7,520",          "YEAR-1 LOSS"),
    (105.0, 110.0,"ring_10pct_extra",  "~10% EXTRA",       "PAID TO BANK"),
    (110.0, 117.5,"speedo_42_penalty", "1 DAY LATE",       "36–42% PENALTY"),
    (117.5, 121.2,"domino_collapse",   "1 MISTAKE",        "ZERO BENEFIT"),
    # --- LAYER 3: CREDIT LIMIT & CIBIL: 121.2s - 167.8s ---
    (121.2, 125.8,"crowd_95pct",       "95% UNAWARE",      "HIDDEN HIT #3"),
    (125.8, 131.5,"card_1lakh_limit",  "₹1,00,000",        "CARD LIMIT"),
    (131.5, 135.0,"tiny_emi_illusion", "₹6,500 / MO",      "LOOKS SMALL"),
    (135.0, 139.2,"padlock_80k_block", "₹80,000 LOCKED",   "DAY 1 BLOCK"),
    (139.2, 143.0,"util_meter_80pct",  "80% USED",         "SAFE LIMIT: 30%"),
    (143.0, 150.5,"cibil_gauge_drop",  "CIBIL SCORE",      "SILENT DROP"),
    (150.5, 153.5,"calendar_2yrs",     "+2 YEARS",         "DELAYED PAIN"),
    (153.5, 162.5,"loans_higher_rate", "HOME / CAR LOAN",  "HIGHER INTEREST"),
    (162.5, 167.8,"lever_phone_loan",  "1 PHONE EMI",      "LAKHS EXTRA"),
    # --- LAYER 4: UPGRADE TRAP + SALARY PAIN: 167.8s - 219.8s ---
    (167.8, 171.2,"brain_trap_rings",  "MIND GAME",        "PSYCHOLOGY"),
    (171.2, 176.2,"budget_30k_box",    "₹30,000",          "YOUR BUDGET"),
    (176.2, 183.0,"upgrade_2k_mo",     "+₹2,000 / MO",     "₹80K FLAGSHIP"),
    (183.0, 188.5,"lens_filter_pain",  "₹2K VISIBLE",      "₹80K HIDDEN"),
    (188.5, 193.5,"budget_snap_2x",    "2.5X OVER",        "BUDGET BROKEN"),
    (193.5, 198.2,"salary_tank_1st",   "1ST OF MONTH",     "SALARY IN"),
    (198.2, 204.8,"four_sms_popups",   "4 DEBIT SMS",      "IN 5 DAYS"),
    (204.8, 208.8,"four_small_coins",  "₹3K + ₹3K + ₹3K",  "NO PAIN FELT"),
    (208.8, 213.8,"pipes_drain_12k",   "-₹12,000 / MO",    "SILENT DRAIN"),
    (213.8, 219.8,"conveyor_old_tech", "LOSING VALUE",     "EVERY DAY"),
    # --- LAYER 5: THE 10 LAKH MATH: 219.8s - 273.0s ---
    (219.8, 223.2,"vault_10l_intro",   "₹10,00,000",       "THE REAL MATH"),
    (223.2, 234.5,"stack_5yr_720k",    "₹7,20,000",        "SPENT IN 5 YRS"),
    (234.5, 241.5,"gadget_graveyard",  "RESALE: ~₹0",      "5 YRS LATER"),
    (241.5, 252.5,"sip_curve_12pct",   "12% SIP",          "₹12,000 / MO"),
    (252.5, 258.0,"sip_peak_10lakh",   "₹10,00,000",       "CASH IN HAND"),
    (258.0, 264.5,"scale_10l_vs_0",    "₹10L vs ₹0",       "YOUR CHOICE"),
    (264.5, 273.0,"chains_5yr_growth", "5 YRS LOCKED",     "FREEDOM LOST"),
    # --- CLOSING: TOP 1% 3-RULE ESCAPE: 273.0s - 317.43s ---
    (273.0, 278.5,"future_salary_pull","NEXT SALARY",      "SPENT TODAY"),
    (278.5, 285.0,"top1_shield",       "TOP 1% RULES",     "3 CHECKS"),
    (285.0, 294.0,"rule1_diff_3k",     "RULE 1",           "GAP > ₹3,000 = NO"),
    (294.0, 303.0,"rule2_asset_split", "RULE 2",           "INCOME vs LUXURY"),
    (303.0, 309.5,"rule3_2x_cash",     "RULE 3",           "2X CASH RULE"),
    (309.5, 317.45,"finale_vault_save","₹10L SAVED",       "REAL WEALTH"),
]


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def ease_out_back(t):
    t = clamp(t)
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def ease_out_cubic(t):
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out(t):
    t = clamp(t)
    return 3 * t * t - 2 * t * t * t


def svg_banknote(x, y, w=170, h=84, rot=0, label="₹500", burn=0.0, opacity=1.0):
    burn_svg = ""
    if burn > 0.01:
        bw = w * 0.35 * burn
        burn_svg = f'''
        <path d="M {w-bw:.1f} 0 Q {w-bw*0.5:.1f} {h*0.3:.1f} {w-bw*0.8:.1f} {h*0.6:.1f} T {w-bw*0.3:.1f} {h:.1f} L {w} {h} L {w} 0 Z" fill="{INK}" opacity="0.88"/>
        <path d="M {w-bw:.1f} 0 Q {w-bw*0.5:.1f} {h*0.3:.1f} {w-bw*0.8:.1f} {h*0.6:.1f} T {w-bw*0.3:.1f} {h:.1f}" fill="none" stroke="#FF6B2B" stroke-width="5"/>
        <circle cx="{w-bw*0.7:.1f}" cy="{h*0.25:.1f}" r="{4+burn*4:.1f}" fill="#FF9F1C"/>
        <circle cx="{w-bw*0.4:.1f}" cy="{h*0.72:.1f}" r="{3+burn*3:.1f}" fill="{RED}"/>
        '''
    fsize = int(h * (0.24 if len(label) > 4 else 0.33))
    return f'''
    <g transform="translate({x:.1f},{y:.1f}) rotate({rot:.1f})" opacity="{opacity:.2f}">
      <rect x="0" y="0" width="{w}" height="{h}" rx="8" fill="#E3EDE6" stroke="{GREEN}" stroke-width="4"/>
      <rect x="8" y="8" width="{w-16}" height="{h-16}" rx="4" fill="none" stroke="{GREEN_LIGHT}" stroke-width="1.5" stroke-dasharray="6,4"/>
      <circle cx="{w*0.5:.1f}" cy="{h*0.5:.1f}" r="{h*0.28:.1f}" fill="{GREEN_SOFT}" stroke="{GREEN}" stroke-width="2.5"/>
      <text x="{w*0.5:.1f}" y="{h*0.58:.1f}" text-anchor="middle" font-size="{fsize}" font-weight="900" fill="{GREEN}">{label}</text>
      {burn_svg}
    </g>
    '''


def svg_phone(x, y, w=185, h=340, rot=0, screen_bg=INK, badge="", badge_bg=GREEN, badge_fg="#FFF"):
    badge_svg = ""
    if badge:
        badge_svg = f'''
        <rect x="{w*0.12:.1f}" y="{h*0.34:.1f}" width="{w*0.76:.1f}" height="{h*0.28:.1f}" rx="14" fill="{badge_bg}"/>
        <text x="{w*0.5:.1f}" y="{h*0.52:.1f}" text-anchor="middle" font-size="{int(w*0.19)}" font-weight="900" fill="{badge_fg}">{badge}</text>
        '''
    return f'''
    <g transform="translate({x:.1f},{y:.1f}) rotate({rot:.1f})">
      <rect x="8" y="10" width="{w}" height="{h}" rx="28" fill="#D5CCB9"/>
      <rect x="0" y="0" width="{w}" height="{h}" rx="28" fill="{INK}" stroke="#2F353B" stroke-width="4"/>
      <rect x="11" y="14" width="{w-22}" height="{h-28}" rx="20" fill="{screen_bg}"/>
      <rect x="{w*0.34:.1f}" y="22" width="{w*0.32:.1f}" height="10" rx="5" fill="#2A2E33"/>
      {badge_svg}
    </g>
    '''


def svg_badge(x, y, text, bg=RED, fg="#FFF", size=34, rot=0, scale=1.0):
    pad_x = max(28, len(text) * size * 0.34 + 34)
    w = pad_x * 2
    h = size * 1.9
    return f'''
    <g transform="translate({x:.1f},{y:.1f}) rotate({rot:.1f}) scale({scale:.3f})">
      <rect x="{-w/2:.1f}" y="{-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" rx="12" fill="{bg}"/>
      <text x="0" y="{size*0.34:.1f}" text-anchor="middle" font-size="{size}" font-weight="900" fill="{fg}" letter-spacing="1">{text}</text>
    </g>
    '''


def build_scene_svg(stype, title, sub, p, t_abs):
    """Returns rich, continuously moving 2D vector illustration SVG for each scene."""
    e = ease_out_back(p * 2.2)
    e2 = ease_out_cubic(p * 1.6)
    bob = math.sin(t_abs * 5.0) * 8.0
    pulse = 1.0 + math.sin(t_abs * 6.5) * 0.035
    parts = []

    if stype == "phone_happy":
        parts.append(svg_phone(545, 165 + (1 - e) * 180 + bob * 0.5, 190, 355, rot=-4 + math.sin(t_abs * 4) * 2, badge="0% EMI", badge_bg=GREEN_LIGHT))
        for i, (sx, sy) in enumerate([(420, 210), (850, 200), (400, 440), (870, 430)]):
            sc = clamp((p - i * 0.08) * 3.0) * pulse
            parts.append(f'<g transform="translate({sx},{sy + bob*(0.6 if i%2 else -0.6):.1f}) scale({sc:.2f})">'
                         f'<path d="M0,-24 L7,-7 L24,0 L7,7 L0,24 L-7,7 L-24,0 L-7,-7 Z" fill="{GOLD}"/></g>')
        parts.append(svg_badge(640, 615, "0% NO-COST EMI", bg=GREEN, size=34, scale=e2))

    elif stype == "pocket_drain_10l":
        parts.append(f'<g transform="translate(150,210)">'
                     f'<rect x="0" y="0" width="270" height="240" rx="28" fill="{INK}"/>'
                     f'<rect x="20" y="24" width="230" height="190" rx="18" fill="#2A2F35" stroke="{GOLD}" stroke-width="3" stroke-dasharray="10,6"/>'
                     f'<text x="135" y="135" text-anchor="middle" font-size="34" font-weight="900" fill="{BG_CREAM}">WALLET</text></g>')
        for i in range(4):
            prog = (p * 1.4 + i * 0.25) % 1.0
            nx = 380 + prog * 340
            ny = 290 + math.sin(prog * math.pi * 2 + i) * 38
            parts.append(svg_banknote(nx, ny, 145, 70, rot=prog * 22 - 10, burn=prog))
        sc = ease_out_back(clamp((p - 0.12) * 2.2)) * pulse
        parts.append(f'<g transform="translate(940,330) scale({sc:.3f})">'
                     f'<rect x="-215" y="-120" width="430" height="240" rx="22" fill="{RED}"/>'
                     f'<text x="0" y="-15" text-anchor="middle" font-size="78" font-weight="900" fill="#FFF">₹10 LAKH</text>'
                     f'<text x="0" y="55" text-anchor="middle" font-size="30" font-weight="800" fill="{RED_SOFT}">SILENT COST</text></g>')

    elif stype == "bank_math_gears":
        ang = t_abs * 55
        for gx, gy, gr, col, dr in [(430, 350, 95, GREEN, 1), (610, 290, 68, RED, -1.4), (770, 385, 84, INK, 1.1)]:
            teeth = "".join(f'<rect x="-12" y="{-gr-16}" width="24" height="28" rx="4" fill="{col}" transform="rotate({k*30})"/>' for k in range(12))
            parts.append(f'<g transform="translate({gx},{gy}) rotate({ang*dr:.1f})">{teeth}'
                         f'<circle r="{gr}" fill="{col}"/><circle r="{gr*0.42:.1f}" fill="{BG_CREAM}"/></g>')
        parts.append(svg_badge(640, 585, "BANK MATH = HIDDEN FEES", bg=INK, size=34, scale=e2))

    elif stype == "magnify_fineprint":
        parts.append(f'<rect x="250" y="120" width="780" height="440" rx="22" fill="{CARD}" stroke="{INK}" stroke-width="5"/>')
        parts.append(f'<rect x="295" y="165" width="330" height="58" rx="10" fill="{GREEN_SOFT}"/>')
        parts.append(f'<text x="460" y="205" text-anchor="middle" font-size="32" font-weight="900" fill="{GREEN}">0% NO-COST EMI ✓</text>')
        for row in range(4):
            parts.append(f'<rect x="295" y="{255+row*36}" width="{620-row*55}" height="14" rx="7" fill="#DDD4C5"/>')
        parts.append(f'<text x="300" y="455" font-size="18" font-weight="700" fill="{RED}">*16% interest + 18% GST + processing fee + instant discount void</text>')
        mx = 370 + ease_in_out(p) * 460
        my = 440 + math.sin(t_abs * 5) * 10
        parts.append(f'<g transform="translate({mx:.1f},{my:.1f})">'
                     f'<circle cx="0" cy="0" r="95" fill="#FFF" fill-opacity="0.92" stroke="{RED}" stroke-width="10"/>'
                     f'<line x1="68" y1="68" x2="145" y2="145" stroke="{INK}" stroke-width="20" stroke-linecap="round"/>'
                     f'<text x="0" y="-10" text-anchor="middle" font-size="28" font-weight="900" fill="{RED}">*T&amp;C</text>'
                     f'<text x="0" y="28" text-anchor="middle" font-size="26" font-weight="900" fill="{INK}">HIDDEN</text></g>')

    elif stype == "rbi_ban_stamp":
        parts.append(f'<g transform="translate(360,95)">'
                     f'<rect x="10" y="12" width="560" height="490" rx="16" fill="#D7CEBC"/>'
                     f'<rect x="0" y="0" width="560" height="490" rx="16" fill="{CARD}" stroke="{INK}" stroke-width="5"/>'
                     f'<rect x="0" y="0" width="560" height="86" rx="14" fill="{GREEN}"/>'
                     f'<text x="280" y="55" text-anchor="middle" font-size="34" font-weight="900" fill="#FFF">RBI CIRCULAR • 2013</text>'
                     f'<text x="280" y="170" text-anchor="middle" font-size="42" font-weight="900" fill="{INK}">0% INTEREST LOAN</text>'
                     f'<rect x="70" y="210" width="420" height="16" rx="8" fill="#DCD3C4"/>'
                     f'<rect x="110" y="245" width="340" height="16" rx="8" fill="#DCD3C4"/></g>')
        st_scale = 2.4 - 1.4 * ease_out_back(clamp((p - 0.18) * 2.8))
        st_op = clamp((p - 0.15) * 6.0)
        parts.append(f'<g transform="translate(640,395) rotate(-12) scale({st_scale:.3f})" opacity="{st_op:.2f}">'
                     f'<rect x="-210" y="-68" width="420" height="136" rx="16" fill="none" stroke="{RED}" stroke-width="12"/>'
                     f'<rect x="-198" y="-56" width="396" height="112" rx="10" fill="{RED_SOFT}" fill-opacity="0.9"/>'
                     f'<text x="0" y="22" text-anchor="middle" font-size="68" font-weight="900" fill="{RED}">BANNED</text></g>')

    elif stype == "web_and_showroom":
        parts.append(f'<g transform="translate(130,190) scale({e2:.3f})">'
                     f'<rect x="20" y="0" width="340" height="220" rx="16" fill="{INK}"/>'
                     f'<rect x="38" y="18" width="304" height="184" rx="8" fill="{CARD}"/>'
                     f'<rect x="0" y="220" width="380" height="24" rx="10" fill="{SLATE}"/>'
                     f'<rect x="68" y="68" width="244" height="80" rx="12" fill="{GREEN}"/>'
                     f'<text x="190" y="120" text-anchor="middle" font-size="34" font-weight="900" fill="#FFF">0% EMI</text></g>')
        parts.append(f'<g transform="translate(770,180) scale({e2:.3f})">'
                     f'<rect x="20" y="65" width="340" height="210" rx="10" fill="{CARD}" stroke="{INK}" stroke-width="5"/>'
                     f'<path d="M0,75 L380,75 L350,0 L30,0 Z" fill="{RED}"/>'
                     f'<text x="190" y="50" text-anchor="middle" font-size="30" font-weight="900" fill="#FFF">SHOWROOM</text>'
                     f'<rect x="65" y="125" width="250" height="82" rx="12" fill="{GREEN}"/>'
                     f'<text x="190" y="177" text-anchor="middle" font-size="34" font-weight="900" fill="#FFF">0% EMI</text></g>')
        parts.append(f'<g transform="translate(640,320) scale({pulse*e:.3f})">'
                     f'<circle r="68" fill="{GOLD}" stroke="{INK}" stroke-width="5"/>'
                     f'<text x="0" y="28" text-anchor="middle" font-size="84" font-weight="900" fill="{INK}">?</text></g>')

    elif stype == "phone_80k_tag":
        parts.append(svg_phone(340, 160 + bob * 0.5, 195, 360, rot=-5, badge="₹80,000", badge_bg=INK))
        parts.append(f'<g transform="translate(790,320) scale({e:.3f})">'
                     f'<rect x="-210" y="-110" width="420" height="220" rx="22" fill="{CARD}" stroke="{GREEN}" stroke-width="6"/>'
                     f'<text x="0" y="-15" text-anchor="middle" font-size="68" font-weight="900" fill="{INK}">₹80,000</text>'
                     f'<text x="0" y="55" text-anchor="middle" font-size="32" font-weight="800" fill="{GREEN}">12 MONTHS • 0%</text></g>')

    elif stype == "calendar_12m":
        filled = int(clamp(p * 1.15) * 12) + 1
        parts.append(f'<rect x="220" y="125" width="840" height="450" rx="22" fill="{CARD}" stroke="{INK}" stroke-width="5"/>')
        parts.append(f'<rect x="220" y="125" width="840" height="80" rx="18" fill="{GREEN}"/>')
        parts.append(f'<text x="640" y="178" text-anchor="middle" font-size="36" font-weight="900" fill="#FFF">12-MONTH 0% EMI PLAN</text>')
        for m in range(12):
            c = m % 4
            r = m // 4
            bx = 270 + c * 195
            by = 235 + r * 105
            act = m < filled
            parts.append(f'<rect x="{bx}" y="{by}" width="165" height="80" rx="12" fill="{GREEN_SOFT if act else "#EFE9DC"}" stroke="{GREEN if act else "#C7BEB0"}" stroke-width="3"/>')
            parts.append(f'<text x="{bx+82}" y="{by+52}" text-anchor="middle" font-size="30" font-weight="900" fill="{GREEN if act else SLATE}">M{m+1}</text>')

    elif stype == "piggy_zero_halo":
        parts.append(f'<g transform="translate(640,340) scale({e*pulse:.3f})">'
                     f'<ellipse cx="0" cy="-165" rx="95" ry="22" fill="none" stroke="{GOLD}" stroke-width="9"/>'
                     f'<circle cx="0" cy="0" r="135" fill="{GREEN_SOFT}" stroke="{GREEN}" stroke-width="7"/>'
                     f'<text x="0" y="12" text-anchor="middle" font-size="78" font-weight="900" fill="{GREEN}">₹0</text>'
                     f'<text x="0" y="68" text-anchor="middle" font-size="28" font-weight="800" fill="{INK}">EXTRA INTEREST?</text></g>')

    elif stype == "curtain_loan_73k":
        parts.append(f'<text x="640" y="110" text-anchor="middle" font-size="40" font-weight="900" fill="{INK}">BEHIND THE SCREEN</text>')
        parts.append(f'<rect x="290" y="170" width="230" height="390" rx="16" fill="#DDD5C7" stroke="{SLATE}" stroke-width="4" stroke-dasharray="10,6"/>')
        parts.append(f'<text x="405" y="340" text-anchor="middle" font-size="46" font-weight="900" fill="{SLATE}">₹80,000</text>')
        parts.append(f'<text x="405" y="390" text-anchor="middle" font-size="24" font-weight="800" fill="{SLATE}">STICKER PRICE</text>')
        h_val = 340 * e2
        parts.append(f'<rect x="740" y="{560-h_val:.1f}" width="250" height="{h_val:.1f}" rx="16" fill="{GREEN}"/>')
        parts.append(f'<text x="865" y="{560-h_val-24:.1f}" text-anchor="middle" font-size="54" font-weight="900" fill="{GREEN}">₹73,500</text>')
        parts.append(f'<text x="865" y="520" text-anchor="middle" font-size="26" font-weight="900" fill="#FFF">ACTUAL LOAN</text>')

    elif stype == "interest_block_16":
        parts.append(f'<rect x="460" y="350" width="360" height="210" rx="16" fill="{GREEN}"/>')
        parts.append(f'<text x="640" y="455" text-anchor="middle" font-size="52" font-weight="900" fill="#FFF">₹73,500</text>')
        parts.append(f'<text x="640" y="505" text-anchor="middle" font-size="26" font-weight="800" fill="{GREEN_SOFT}">LOAN PRINCIPAL</text>')
        drop_y = 60 + ease_out_back(clamp(p * 1.8)) * 155
        parts.append(f'<g transform="translate(460,{drop_y:.1f})">'
                     f'<rect x="0" y="0" width="360" height="125" rx="16" fill="{RED}"/>'
                     f'<text x="180" y="58" text-anchor="middle" font-size="48" font-weight="900" fill="#FFF">+ ₹6,500</text>'
                     f'<text x="180" y="100" text-anchor="middle" font-size="26" font-weight="800" fill="{RED_SOFT}">16% BANK INTEREST</text></g>')

    elif stype == "sticker_cover":
        parts.append(f'<rect x="370" y="230" width="540" height="220" rx="22" fill="{RED}"/>')
        parts.append(f'<text x="640" y="355" text-anchor="middle" font-size="58" font-weight="900" fill="#FFF">16% INTEREST</text>')
        slide_x = 960 - ease_out_cubic(clamp((p - 0.1) * 1.7)) * 590
        rot = (1 - ease_out_cubic(clamp((p - 0.1) * 1.7))) * 18 - 3
        parts.append(f'<g transform="translate({slide_x:.1f},230) rotate({rot:.1f})">'
                     f'<rect x="0" y="0" width="540" height="220" rx="22" fill="{GREEN_LIGHT}" stroke="{INK}" stroke-width="5"/>'
                     f'<text x="270" y="105" text-anchor="middle" font-size="52" font-weight="900" fill="#FFF">DISCOUNT</text>'
                     f'<text x="270" y="162" text-anchor="middle" font-size="36" font-weight="800" fill="{GREEN_SOFT}">- ₹6,500</text></g>')

    elif stype == "mask_reveal":
        parts.append(f'<rect x="370" y="260" width="540" height="220" rx="22" fill="{RED}"/>')
        parts.append(f'<text x="640" y="365" text-anchor="middle" font-size="54" font-weight="900" fill="#FFF">16% INTEREST</text>')
        parts.append(f'<text x="640" y="425" text-anchor="middle" font-size="28" font-weight="800" fill="{RED_SOFT}">STILL ACTIVE</text>')
        lift = ease_in_out(clamp((p - 0.1) * 1.6)) * 185
        parts.append(f'<g transform="translate(370,{260 - lift:.1f}) rotate({-lift*0.06:.1f})">'
                     f'<rect x="0" y="0" width="540" height="190" rx="22" fill="{GREEN}" stroke="{INK}" stroke-width="4"/>'
                     f'<text x="270" y="112" text-anchor="middle" font-size="48" font-weight="900" fill="#FFF">"DISCOUNT"</text></g>')

    elif stype == "lightning_crack":
        parts.append(f'<g transform="translate(640,340) scale({e*pulse:.3f})">'
                     f'<circle r="190" fill="{RED_SOFT}"/>'
                     f'<polygon points="20,-175 -95,15 -5,15 -45,175 105,-25 10,-25" fill="{RED}" stroke="{INK}" stroke-width="6"/>'
                     f'</g>')
        parts.append(svg_badge(640, 600, "HIDDEN SHOCK #1", bg=RED, size=38, scale=e2))

    elif stype == "tax_pillar":
        parts.append(f'<g transform="translate(640,330) scale({e2:.3f})">'
                     f'<polygon points="-240,-95 0,-200 240,-95" fill="{INK}"/>'
                     f'<rect x="-220" y="-95" width="440" height="28" fill="{SLATE}"/>'
                     f'<rect x="-185" y="-67" width="42" height="190" fill="{CARD}" stroke="{INK}" stroke-width="4"/>'
                     f'<rect x="-21" y="-67" width="42" height="190" fill="{CARD}" stroke="{INK}" stroke-width="4"/>'
                     f'<rect x="143" y="-67" width="42" height="190" fill="{CARD}" stroke="{INK}" stroke-width="4"/>'
                     f'<rect x="-235" y="123" width="470" height="34" rx="6" fill="{INK}"/>'
                     f'<text x="0" y="38" text-anchor="middle" font-size="54" font-weight="900" fill="{RED}">18% GST</text></g>')

    elif stype == "scissors_gst":
        snip = abs(math.sin(t_abs * 8.0)) * 22
        parts.append(f'<rect x="180" y="240" width="380" height="190" rx="18" fill="{GREEN_SOFT}" stroke="{GREEN}" stroke-width="5"/>')
        parts.append(f'<text x="370" y="330" text-anchor="middle" font-size="50" font-weight="900" fill="{GREEN}">₹6,500</text>')
        parts.append(f'<text x="370" y="380" text-anchor="middle" font-size="26" font-weight="800" fill="{INK}">INTEREST</text>')
        parts.append(f'<g transform="translate(640,335)">'
                     f'<line x1="-70" y1="{-35-snip:.1f}" x2="85" y2="25" stroke="{INK}" stroke-width="14" stroke-linecap="round"/>'
                     f'<line x1="-70" y1="{35+snip:.1f}" x2="85" y2="-25" stroke="{RED}" stroke-width="14" stroke-linecap="round"/>'
                     f'<circle cx="-75" cy="{-38-snip:.1f}" r="22" fill="none" stroke="{INK}" stroke-width="8"/>'
                     f'<circle cx="-75" cy="{38+snip:.1f}" r="22" fill="none" stroke="{RED}" stroke-width="8"/></g>')
        parts.append(f'<g transform="translate(950,335) scale({e:.3f})">'
                     f'<rect x="-175" y="-105" width="350" height="210" rx="20" fill="{RED}"/>'
                     f'<text x="0" y="-10" text-anchor="middle" font-size="60" font-weight="900" fill="#FFF">-₹1,170</text>'
                     f'<text x="0" y="50" text-anchor="middle" font-size="30" font-weight="800" fill="{RED_SOFT}">18% GST TAX</text></g>')

    elif stype == "receipt_fee":
        rh = 140 + ease_out_cubic(p * 1.4) * 320
        parts.append(f'<rect x="380" y="95" width="520" height="36" rx="18" fill="{INK}"/>')
        parts.append(f'<rect x="415" y="115" width="450" height="{rh:.1f}" rx="8" fill="{CARD}" stroke="{INK}" stroke-width="4"/>')
        parts.append(f'<text x="640" y="185" text-anchor="middle" font-size="30" font-weight="900" fill="{INK}">BANK EMI STATEMENT</text>')
        if p > 0.2:
            parts.append(f'<text x="455" y="255" font-size="28" font-weight="700" fill="{SLATE}">GST on Interest</text>'
                         f'<text x="825" y="255" text-anchor="end" font-size="30" font-weight="900" fill="{RED}">₹1,170</text>')
        if p > 0.45:
            parts.append(f'<text x="455" y="325" font-size="28" font-weight="700" fill="{SLATE}">Processing + GST</text>'
                         f'<text x="825" y="325" text-anchor="end" font-size="30" font-weight="900" fill="{RED}">₹350</text>')
        if p > 0.65:
            parts.append(f'<line x1="455" y1="365" x2="825" y2="365" stroke="{INK}" stroke-width="3" stroke-dasharray="8,6"/>'
                         f'<text x="640" y="425" text-anchor="middle" font-size="42" font-weight="900" fill="{RED}">EXTRA: ₹1,520</text>')

    elif stype == "odometer_81520":
        val = int(80000 + ease_out_cubic(p * 1.4) * 1520)
        parts.append(f'<rect x="240" y="200" width="800" height="260" rx="26" fill="{INK}" stroke="{RED}" stroke-width="7"/>')
        parts.append(f'<text x="640" y="358" text-anchor="middle" font-size="112" font-weight="900" fill="#FFF">₹{val:,}</text>')
        parts.append(svg_badge(640, 545, "DAY-1 REAL COST", bg=RED, size=34, scale=e2))

    elif stype == "stamp_1520_loss":
        parts.append(svg_phone(270, 170 + bob * 0.4, 185, 340, rot=-4, badge="₹81,520", badge_bg=RED))
        parts.append(f'<g transform="translate(820,340) scale({e*pulse:.3f})">'
                     f'<rect x="-240" y="-120" width="480" height="240" rx="24" fill="{RED}"/>'
                     f'<text x="0" y="-10" text-anchor="middle" font-size="78" font-weight="900" fill="#FFF">-₹1,520</text>'
                     f'<text x="0" y="58" text-anchor="middle" font-size="32" font-weight="800" fill="{RED_SOFT}">INSTANT LOSS</text></g>')

    elif stype == "iceberg_peek":
        shift = ease_in_out(p) * 120
        water_y = 280 - shift
        parts.append(f'<rect x="0" y="{water_y:.1f}" width="1280" height="{720-water_y:.1f}" fill="#17242A"/>')
        parts.append(f'<polygon points="640,{110-shift:.1f} 520,{water_y:.1f} 760,{water_y:.1f}" fill="{CARD}" stroke="{INK}" stroke-width="4"/>')
        parts.append(f'<polygon points="520,{water_y:.1f} 760,{water_y:.1f} 930,{water_y+190:.1f} 780,{water_y+380:.1f} 480,{water_y+360:.1f} 350,{water_y+170:.1f}" fill="{RED}" stroke="#8E191A" stroke-width="5"/>')
        parts.append(f'<text x="640" y="{water_y-25:.1f}" text-anchor="middle" font-size="34" font-weight="900" fill="{INK}">-₹1,520</text>')
        parts.append(f'<text x="640" y="{water_y+140:.1f}" text-anchor="middle" font-size="54" font-weight="900" fill="#FFF">-₹7,520</text>')
        parts.append(f'<text x="640" y="{water_y+250:.1f}" text-anchor="middle" font-size="66" font-weight="900" fill="{GOLD}">-₹10 LAKH</text>')

    elif stype == "button_vanish":
        parts.append(f'<rect x="170" y="260" width="410" height="120" rx="20" fill="{INK}"/>')
        parts.append(f'<text x="375" y="334" text-anchor="middle" font-size="38" font-weight="900" fill="#FFF">NO-COST EMI</text>')
        cx = 520 - ease_out_cubic(p * 2.0) * 100
        cy = 440 - ease_out_cubic(p * 2.0) * 80
        parts.append(f'<polygon points="{cx:.1f},{cy:.1f} {cx+50:.1f},{cy+22:.1f} {cx+24:.1f},{cy+32:.1f} {cx+14:.1f},{cy+58:.1f}" fill="{RED}" stroke="#FFF" stroke-width="3"/>')
        op = clamp(1.0 - (p - 0.25) * 1.4)
        parts.append(f'<g transform="translate(720,245) translate(0,{-(1-op)*60:.1f})" opacity="{op:.2f}">'
                     f'<rect x="0" y="0" width="380" height="150" rx="18" fill="{GREEN_LIGHT}" stroke="{GREEN}" stroke-width="5" stroke-dasharray="10,6"/>'
                     f'<text x="190" y="68" text-anchor="middle" font-size="44" font-weight="900" fill="#FFF">₹6,000 OFF</text>'
                     f'<text x="190" y="116" text-anchor="middle" font-size="24" font-weight="800" fill="{GREEN_SOFT}">CARD DISCOUNT</text></g>')

    elif stype == "coupon_rip_6k":
        sep = ease_out_cubic(clamp((p - 0.1) * 1.8)) * 75
        parts.append(f'<g transform="translate({450-sep:.1f},240) rotate({-sep*0.18:.1f})">'
                     f'<rect x="0" y="0" width="210" height="190" rx="16" fill="{GREEN}"/>'
                     f'<text x="105" y="112" text-anchor="middle" font-size="52" font-weight="900" fill="#FFF">₹6,000</text></g>')
        parts.append(f'<g transform="translate({660+sep:.1f},240) rotate({sep*0.18:.1f})">'
                     f'<rect x="0" y="0" width="210" height="190" rx="16" fill="{RED}"/>'
                     f'<text x="105" y="112" text-anchor="middle" font-size="46" font-weight="900" fill="#FFF">VOID ✕</text></g>')
        parts.append(svg_badge(640, 565, "INSTANT DISCOUNT GONE", bg=RED, size=34, scale=e2))

    elif stype == "cash_buyer_74k":
        parts.append(svg_banknote(260, 270 + bob * 0.5, 220, 108, rot=-6, label="CASH"))
        parts.append(svg_banknote(290, 315 + bob * 0.5, 220, 108, rot=4, label="₹500"))
        parts.append(f'<g transform="translate(820,335) scale({e:.3f})">'
                     f'<rect x="-220" y="-120" width="440" height="240" rx="22" fill="{GREEN}"/>'
                     f'<text x="0" y="-10" text-anchor="middle" font-size="76" font-weight="900" fill="#FFF">₹74,000</text>'
                     f'<text x="0" y="55" text-anchor="middle" font-size="30" font-weight="800" fill="{GREEN_SOFT}">FULL PAYMENT</text></g>')

    elif stype == "bars_74k_vs_81k":
        h1 = 290 * e2
        h2 = 410 * e2
        parts.append(f'<rect x="310" y="{560-h1:.1f}" width="240" height="{h1:.1f}" rx="16" fill="{GREEN}"/>')
        parts.append(f'<text x="430" y="{560-h1-24:.1f}" text-anchor="middle" font-size="48" font-weight="900" fill="{GREEN}">₹74,000</text>')
        parts.append(f'<text x="430" y="605" text-anchor="middle" font-size="28" font-weight="900" fill="{INK}">CASH BUYER</text>')
        parts.append(f'<rect x="730" y="{560-h2:.1f}" width="240" height="{h2:.1f}" rx="16" fill="{RED}"/>')
        parts.append(f'<text x="850" y="{560-h2-24:.1f}" text-anchor="middle" font-size="48" font-weight="900" fill="{RED}">₹81,520</text>')
        parts.append(f'<text x="850" y="605" text-anchor="middle" font-size="28" font-weight="900" fill="{RED}">0% EMI BUYER</text>')

    elif stype == "gap_7520_caliper":
        parts.append(f'<rect x="240" y="340" width="220" height="220" rx="14" fill="{GREEN}" opacity="0.35"/>')
        parts.append(f'<rect x="820" y="160" width="220" height="400" rx="14" fill="{RED}"/>')
        parts.append(f'<line x1="460" y1="340" x2="800" y2="340" stroke="{INK}" stroke-width="4" stroke-dasharray="10,8"/>')
        parts.append(f'<line x1="460" y1="160" x2="800" y2="160" stroke="{RED}" stroke-width="4" stroke-dasharray="10,8"/>')
        parts.append(f'<g transform="translate(640,250) scale({e*pulse:.3f})">'
                     f'<rect x="-175" y="-70" width="350" height="140" rx="18" fill="{RED}"/>'
                     f'<text x="0" y="22" text-anchor="middle" font-size="66" font-weight="900" fill="#FFF">-₹7,520</text></g>')

    elif stype == "ring_10pct_extra":
        circ = 2 * math.pi * 150
        dash = circ * (0.10 + 0.25 * e2)
        parts.append(f'<g transform="translate(640,340)">'
                     f'<circle r="150" fill="none" stroke="#DDD4C5" stroke-width="42"/>'
                     f'<circle r="150" fill="none" stroke="{RED}" stroke-width="42" stroke-dasharray="{dash:.1f} {circ:.1f}" transform="rotate(-90)"/>'
                     f'<text x="0" y="10" text-anchor="middle" font-size="72" font-weight="900" fill="{RED}">10%</text>'
                     f'<text x="0" y="62" text-anchor="middle" font-size="28" font-weight="900" fill="{INK}">EXTRA PAID</text></g>')

    elif stype == "speedo_42_penalty":
        ang = -90 + ease_out_back(clamp(p * 1.6)) * 165
        parts.append(f'<g transform="translate(640,445)">'
                     f'<path d="M -230 0 A 230 230 0 0 1 230 0" fill="none" stroke="#DCD3C4" stroke-width="44"/>'
                     f'<path d="M 70 -219 A 230 230 0 0 1 230 0" fill="none" stroke="{RED}" stroke-width="44"/>'
                     f'<line x1="0" y1="0" x2="0" y2="-185" stroke="{INK}" stroke-width="14" stroke-linecap="round" transform="rotate({ang:.1f})"/>'
                     f'<circle r="24" fill="{RED}"/>'
                     f'<text x="-215" y="55" text-anchor="middle" font-size="34" font-weight="900" fill="{GREEN}">0%</text>'
                     f'<text x="200" y="55" text-anchor="middle" font-size="40" font-weight="900" fill="{RED}">42% APR</text></g>')
        parts.append(svg_badge(640, 125, "1 DAY LATE = 36–42% PENALTY", bg=RED, size=34, scale=e2))

    elif stype == "domino_collapse":
        for i in range(5):
            fall = ease_out_cubic(clamp((p - i * 0.12) * 2.5)) * (58 if i < 4 else 78)
            dx = 300 + i * 150
            parts.append(f'<g transform="translate({dx},490) rotate({fall:.1f})">'
                         f'<rect x="-32" y="-210" width="64" height="210" rx="10" fill="{RED if i==4 else INK}"/>'
                         f'<circle cx="0" cy="-160" r="10" fill="{BG_CREAM}"/>'
                         f'<circle cx="0" cy="-55" r="10" fill="{BG_CREAM}"/></g>')
        parts.append(svg_badge(640, 585, "ZERO BENEFIT LEFT", bg=RED, size=34, scale=e2))

    elif stype == "crowd_95pct":
        for i in range(20):
            c = i % 10
            r = i // 10
            px = 230 + c * 90
            py = 220 + r * 145
            is_one = (i == 19)
            col = GREEN if is_one else "#BFB6A7"
            sc = (1.15 if is_one else 1.0) * ease_out_cubic(clamp(p * 2.5 - i * 0.03))
            parts.append(f'<g transform="translate({px},{py}) scale({sc:.2f})">'
                         f'<circle cx="0" cy="-26" r="18" fill="{col}"/>'
                         f'<path d="M-24,30 C-24,-2 24,-2 24,30 Z" fill="{col}"/></g>')
        parts.append(svg_badge(640, 555, "95% DON'T KNOW THIS", bg=RED, size=38, scale=e2))

    elif stype == "card_1lakh_limit":
        parts.append(f'<g transform="translate(320,180) scale({e2:.3f})">'
                     f'<rect x="12" y="14" width="640" height="360" rx="28" fill="#D5CCB9"/>'
                     f'<rect x="0" y="0" width="640" height="360" rx="28" fill="{INK}"/>'
                     f'<rect x="55" y="110" width="84" height="62" rx="10" fill="{GOLD}"/>'
                     f'<text x="55" y="75" font-size="28" font-weight="800" fill="{GREEN_SOFT}">CREDIT CARD</text>'
                     f'<text x="55" y="255" font-size="60" font-weight="900" fill="#FFF">LIMIT: ₹1,00,000</text>'
                     f'<text x="55" y="310" font-size="26" font-weight="700" fill="#9DA6AF">AVAILABLE CREDIT</text></g>')

    elif stype == "tiny_emi_illusion":
        parts.append(f'<rect x="190" y="290" width="900" height="90" rx="18" fill="#DDD5C7"/>')
        w_tiny = 68 * e2
        parts.append(f'<rect x="190" y="290" width="{w_tiny:.1f}" height="90" rx="18" fill="{GREEN}"/>')
        parts.append(f'<text x="640" y="240" text-anchor="middle" font-size="52" font-weight="900" fill="{GREEN}">₹6,500 / MONTH</text>')
        parts.append(f'<text x="640" y="455" text-anchor="middle" font-size="32" font-weight="800" fill="{SLATE}">LOOKS TINY ON PAPER...</text>')

    elif stype == "padlock_80k_block":
        parts.append(f'<rect x="190" y="285" width="900" height="100" rx="18" fill="#DDD5C7"/>')
        bw = 720 * e2
        parts.append(f'<rect x="190" y="285" width="{bw:.1f}" height="100" rx="18" fill="{RED}"/>')
        parts.append(f'<text x="550" y="352" text-anchor="middle" font-size="44" font-weight="900" fill="#FFF">₹80,000 BLOCKED</text>')
        ly = 80 + ease_out_back(clamp((p - 0.15) * 2.2)) * 90
        parts.append(f'<g transform="translate(960,{ly:.1f})">'
                     f'<path d="M-32,0 L-32,-38 A32,32 0 0 1 32,-38 L32,0" fill="none" stroke="{INK}" stroke-width="14"/>'
                     f'<rect x="-50" y="0" width="100" height="82" rx="14" fill="{GOLD}" stroke="{INK}" stroke-width="5"/>'
                     f'<circle cx="0" cy="40" r="12" fill="{INK}"/></g>')

    elif stype == "util_meter_80pct":
        parts.append(f'<rect x="190" y="290" width="900" height="96" rx="18" fill="#DDD5C7"/>')
        uw = 720 * e2
        parts.append(f'<rect x="190" y="290" width="{uw:.1f}" height="96" rx="18" fill="{RED}"/>')
        parts.append(f'<line x1="460" y1="245" x2="460" y2="430" stroke="{GREEN}" stroke-width="6" stroke-dasharray="10,6"/>')
        parts.append(f'<text x="460" y="225" text-anchor="middle" font-size="28" font-weight="900" fill="{GREEN}">30% SAFE LIMIT</text>')
        parts.append(f'<text x="910" y="225" text-anchor="middle" font-size="44" font-weight="900" fill="{RED}">80% DANGER</text>')

    elif stype == "cibil_gauge_drop":
        ang = 60 - ease_out_cubic(clamp(p * 1.4)) * 115
        score = int(785 - ease_out_cubic(clamp(p * 1.4)) * 115)
        parts.append(f'<g transform="translate(640,455)">'
                     f'<path d="M -230 0 A 230 230 0 0 1 -75 -217" fill="none" stroke="{RED}" stroke-width="46"/>'
                     f'<path d="M -75 -217 A 230 230 0 0 1 75 -217" fill="none" stroke="{GOLD}" stroke-width="46"/>'
                     f'<path d="M 75 -217 A 230 230 0 0 1 230 0" fill="none" stroke="{GREEN}" stroke-width="46"/>'
                     f'<line x1="0" y1="0" x2="0" y2="-185" stroke="{INK}" stroke-width="14" stroke-linecap="round" transform="rotate({ang:.1f})"/>'
                     f'<circle r="24" fill="{INK}"/>'
                     f'<text x="0" y="80" text-anchor="middle" font-size="76" font-weight="900" fill="{RED if score<720 else GREEN}">{score}</text></g>')
        parts.append(svg_badge(640, 115, "CIBIL SCORE DROPPING", bg=RED, size=34, scale=e2))

    elif stype == "calendar_2yrs":
        yr = 2027 + int(p * 2.2)
        parts.append(f'<g transform="translate(640,340) scale({e:.3f})">'
                     f'<rect x="-185" y="-145" width="370" height="290" rx="24" fill="{CARD}" stroke="{INK}" stroke-width="6"/>'
                     f'<rect x="-185" y="-145" width="370" height="75" rx="20" fill="{RED}"/>'
                     f'<text x="0" y="-95" text-anchor="middle" font-size="34" font-weight="900" fill="#FFF">FAST FORWARD</text>'
                     f'<text x="0" y="55" text-anchor="middle" font-size="104" font-weight="900" fill="{INK}">{yr}</text></g>')

    elif stype == "loans_higher_rate":
        items = [("HOME LOAN", 270, "8.5% → 10.2%"), ("CAR LOAN", 640, "9% → 11.5%"), ("BUSINESS", 1010, "11% → 14%")]
        for idx, (nm, cx, rt) in enumerate(items):
            sc = ease_out_back(clamp((p - idx * 0.14) * 2.4))
            parts.append(f'<g transform="translate({cx},340) scale({sc:.3f})">'
                         f'<rect x="-150" y="-140" width="300" height="280" rx="20" fill="{CARD}" stroke="{RED}" stroke-width="5"/>'
                         f'<polygon points="0,-95 -60,-35 60,-35" fill="{RED}"/>'
                         f'<rect x="-18" y="-35" width="36" height="55" fill="{RED}"/>'
                         f'<text x="0" y="65" text-anchor="middle" font-size="30" font-weight="900" fill="{INK}">{nm}</text>'
                         f'<text x="0" y="110" text-anchor="middle" font-size="28" font-weight="900" fill="{RED}">{rt}</text></g>')

    elif stype == "lever_phone_loan":
        tilt = -12 + ease_out_cubic(p * 1.5) * 24
        parts.append(f'<polygon points="640,460 595,555 685,555" fill="{INK}"/>')
        parts.append(f'<g transform="translate(640,460) rotate({tilt:.1f})">'
                     f'<rect x="-380" y="-12" width="760" height="24" rx="10" fill="{INK}"/>'
                     f'<rect x="-340" y="-120" width="90" height="108" rx="14" fill="{GREEN}"/>'
                     f'<text x="-295" y="-56" text-anchor="middle" font-size="22" font-weight="900" fill="#FFF">PHONE</text>'
                     f'<rect x="150" y="-210" width="210" height="198" rx="18" fill="{RED}"/>'
                     f'<text x="255" y="-118" text-anchor="middle" font-size="38" font-weight="900" fill="#FFF">+₹3–5L</text>'
                     f'<text x="255" y="-68" text-anchor="middle" font-size="24" font-weight="800" fill="{RED_SOFT}">LOAN COST</text></g>')

    elif stype == "brain_trap_rings":
        for r_i in range(4):
            rad = 90 + ((p * 260 + r_i * 65) % 260)
            op = clamp(1.0 - rad / 350.0)
            parts.append(f'<circle cx="640" cy="340" r="{rad:.1f}" fill="none" stroke="{RED}" stroke-width="6" opacity="{op:.2f}"/>')
        parts.append(f'<circle cx="640" cy="340" r="105" fill="{INK}"/>'
                     f'<text x="640" y="356" text-anchor="middle" font-size="40" font-weight="900" fill="{GOLD}">MIND TRAP</text>')

    elif stype == "budget_30k_box":
        parts.append(f'<rect x="360" y="185" width="560" height="310" rx="24" fill="{GREEN_SOFT}" stroke="{GREEN}" stroke-width="6" stroke-dasharray="14,8"/>')
        parts.append(f'<text x="640" y="325" text-anchor="middle" font-size="84" font-weight="900" fill="{GREEN}">₹30,000</text>')
        parts.append(f'<text x="640" y="400" text-anchor="middle" font-size="34" font-weight="800" fill="{INK}">YOUR ORIGINAL BUDGET</text>')

    elif stype == "upgrade_2k_mo":
        parts.append(svg_phone(290, 165 + bob * 0.4, 195, 355, rot=-4, badge="₹80,000", badge_bg=RED))
        parts.append(f'<g transform="translate(825,335) scale({e*pulse:.3f})">'
                     f'<rect x="-235" y="-115" width="470" height="230" rx="24" fill="{GREEN_LIGHT}"/>'
                     f'<text x="0" y="-10" text-anchor="middle" font-size="56" font-weight="900" fill="#FFF">+₹2,000/MO</text>'
                     f'<text x="0" y="55" text-anchor="middle" font-size="30" font-weight="800" fill="{GREEN_SOFT}">"ONLY A LITTLE MORE"</text></g>')

    elif stype == "lens_filter_pain":
        parts.append(f'<text x="340" y="365" text-anchor="middle" font-size="88" font-weight="900" fill="{RED}" opacity="{0.85 - 0.6*e2:.2f}">₹80,000</text>')
        parts.append(f'<g transform="translate(870,340) scale({e:.3f})">'
                     f'<circle r="155" fill="{CARD}" stroke="{GREEN}" stroke-width="10"/>'
                     f'<text x="0" y="15" text-anchor="middle" font-size="68" font-weight="900" fill="{GREEN}">₹2,000</text>'
                     f'<text x="0" y="65" text-anchor="middle" font-size="24" font-weight="800" fill="{SLATE}">WHAT BRAIN SEES</text></g>')

    elif stype == "budget_snap_2x":
        bw = 260 + ease_out_back(p * 1.6) * 580
        parts.append(f'<rect x="190" y="290" width="{bw:.1f}" height="100" rx="18" fill="{RED}"/>')
        parts.append(f'<line x1="450" y1="220" x2="450" y2="450" stroke="{GREEN}" stroke-width="8" stroke-dasharray="12,8"/>')
        parts.append(f'<text x="450" y="200" text-anchor="middle" font-size="30" font-weight="900" fill="{GREEN}">₹30K BUDGET</text>')
        parts.append(f'<text x="{190+bw-20:.1f}" y="356" text-anchor="end" font-size="44" font-weight="900" fill="#FFF">₹80,000 (2.5X)</text>')

    elif stype == "salary_tank_1st":
        fh = 340 * e2
        parts.append(f'<rect x="440" y="150" width="400" height="390" rx="24" fill="{CARD}" stroke="{INK}" stroke-width="6"/>')
        parts.append(f'<rect x="450" y="{530-fh:.1f}" width="380" height="{fh:.1f}" rx="18" fill="{GREEN_LIGHT}"/>')
        parts.append(f'<text x="640" y="365" text-anchor="middle" font-size="46" font-weight="900" fill="{INK if fh<200 else "#FFF"}">SALARY IN</text>')
        parts.append(svg_badge(640, 610, "1ST OF MONTH", bg=GREEN, size=32, scale=e2))

    elif stype == "four_sms_popups":
        msgs = [("PHONE EMI", "-₹3,500", 0.0), ("LAPTOP EMI", "-₹3,500", 0.18), ("WATCH EMI", "-₹2,000", 0.36), ("TV EMI", "-₹3,000", 0.54)]
        for i, (nm, amt, dly) in enumerate(msgs):
            sc = ease_out_back(clamp((p - dly) * 3.0))
            by = 115 + i * 130
            parts.append(f'<g transform="translate(640,{by+45}) scale({sc:.3f})">'
                         f'<rect x="-360" y="-48" width="720" height="96" rx="18" fill="{CARD}" stroke="{RED}" stroke-width="4"/>'
                         f'<circle cx="-305" cy="0" r="24" fill="{RED}"/>'
                         f'<text x="-305" y="10" text-anchor="middle" font-size="28" font-weight="900" fill="#FFF">!</text>'
                         f'<text x="-255" y="12" font-size="34" font-weight="900" fill="{INK}">{nm}</text>'
                         f'<text x="325" y="12" text-anchor="end" font-size="38" font-weight="900" fill="{RED}">{amt}</text></g>')

    elif stype == "four_small_coins":
        for i in range(4):
            cx = 265 + i * 250
            sc = ease_out_back(clamp((p - i * 0.1) * 2.5))
            parts.append(f'<g transform="translate({cx},330) scale({sc:.3f})">'
                         f'<circle r="85" fill="{GOLD}" stroke="{INK}" stroke-width="5"/>'
                         f'<circle r="68" fill="none" stroke="#FFF" stroke-width="3" stroke-dasharray="8,6"/>'
                         f'<text x="0" y="16" text-anchor="middle" font-size="44" font-weight="900" fill="{INK}">₹3K</text></g>')
        parts.append(svg_badge(640, 535, "EACH FEELS SMALL...", bg=SLATE, size=34, scale=e2))

    elif stype == "pipes_drain_12k":
        for i in range(4):
            py = 175 + i * 110
            parts.append(f'<path d="M 160 {py} L 470 {py} L 590 340" fill="none" stroke="{RED}" stroke-width="24" stroke-linecap="round"/>')
            parts.append(f'<text x="270" y="{py-18}" font-size="26" font-weight="900" fill="{INK}">₹3,000</text>')
        parts.append(f'<line x1="590" y1="340" x2="770" y2="340" stroke="{RED}" stroke-width="52" stroke-linecap="round"/>')
        parts.append(f'<g transform="translate(960,340) scale({e*pulse:.3f})">'
                     f'<rect x="-200" y="-110" width="400" height="220" rx="22" fill="{RED}"/>'
                     f'<text x="0" y="-10" text-anchor="middle" font-size="60" font-weight="900" fill="#FFF">-₹12,000</text>'
                     f'<text x="0" y="52" text-anchor="middle" font-size="30" font-weight="800" fill="{RED_SOFT}">EVERY MONTH</text></g>')

    elif stype == "conveyor_old_tech":
        parts.append(f'<line x1="160" y1="260" x2="1120" y2="490" stroke="{INK}" stroke-width="26" stroke-linecap="round"/>')
        for i, lbl in enumerate(["PHONE", "WATCH", "TV"]):
            prog = (p * 0.9 + i * 0.33) % 1.0
            gx = 200 + prog * 840
            gy = 200 + prog * 230
            parts.append(f'<g transform="translate({gx:.1f},{gy:.1f}) rotate(13)">'
                         f'<rect x="-65" y="-50" width="130" height="90" rx="14" fill="{RED if prog>0.6 else GREEN}"/>'
                         f'<text x="0" y="8" text-anchor="middle" font-size="24" font-weight="900" fill="#FFF">{lbl}</text></g>')
        parts.append(svg_badge(640, 120, "DEPRECIATING EVERY DAY", bg=RED, size=34, scale=e2))

    elif stype == "vault_10l_intro":
        parts.append(f'<g transform="translate(640,340) scale({e*pulse:.3f})">'
                     f'<rect x="-360" y="-145" width="720" height="290" rx="28" fill="{INK}" stroke="{GOLD}" stroke-width="8"/>'
                     f'<text x="0" y="15" text-anchor="middle" font-size="108" font-weight="900" fill="{GOLD}">₹10,00,000</text>'
                     f'<text x="0" y="88" text-anchor="middle" font-size="32" font-weight="800" fill="#FFF">THE 5-YEAR REAL MATH</text></g>')

    elif stype == "stack_5yr_720k":
        for yr in range(5):
            bh = (yr + 1) * 70 * ease_out_cubic(clamp((p - yr * 0.1) * 2.2))
            bx = 210 + yr * 175
            parts.append(f'<rect x="{bx}" y="{540-bh:.1f}" width="125" height="{bh:.1f}" rx="12" fill="{RED}"/>')
            parts.append(f'<text x="{bx+62}" y="585" text-anchor="middle" font-size="28" font-weight="900" fill="{INK}">YR {yr+1}</text>')
        parts.append(svg_badge(640, 115, "₹12K × 60 MO = ₹7,20,000 SPENT", bg=RED, size=36, scale=e2))

    elif stype == "gadget_graveyard":
        for i, (gx, lbl) in enumerate([(330, "OLD PHONE"), (640, "OLD WATCH"), (950, "OLD TV")]):
            parts.append(f'<g transform="translate({gx},310) rotate({(i-1)*10})">'
                         f'<rect x="-110" y="-85" width="220" height="170" rx="18" fill="#CBC2B4" stroke="{SLATE}" stroke-width="5"/>'
                         f'<line x1="-80" y1="-55" x2="80" y2="55" stroke="{RED}" stroke-width="8"/>'
                         f'<line x1="80" y1="-55" x2="-80" y2="55" stroke="{RED}" stroke-width="8"/>'
                         f'<text x="0" y="125" text-anchor="middle" font-size="26" font-weight="900" fill="{SLATE}">{lbl}</text></g>')
        parts.append(svg_badge(640, 560, "RESALE VALUE ≈ ₹0", bg=RED, size=42, scale=e * pulse))

    elif stype == "sip_curve_12pct":
        heights = [90, 155, 235, 330, 430]
        for i, mh in enumerate(heights):
            bh = mh * ease_out_cubic(clamp((p - i * 0.12) * 2.2))
            bx = 220 + i * 175
            parts.append(f'<rect x="{bx}" y="{560-bh:.1f}" width="120" height="{bh:.1f}" rx="12" fill="{GREEN_LIGHT if i<4 else GREEN}"/>')
            parts.append(f'<text x="{bx+60}" y="602" text-anchor="middle" font-size="26" font-weight="900" fill="{INK}">YR {i+1}</text>')
        parts.append(svg_badge(420, 130, "12% SIP • ₹12,000 / MO", bg=GREEN, size=34, scale=e2))

    elif stype == "sip_peak_10lakh":
        parts.append(svg_banknote(220, 290 + bob * 0.5, 200, 96, rot=-8, label="₹500"))
        parts.append(svg_banknote(860, 290 - bob * 0.5, 200, 96, rot=8, label="₹500"))
        parts.append(f'<g transform="translate(640,340) scale({e*pulse:.3f})">'
                     f'<rect x="-300" y="-135" width="600" height="270" rx="26" fill="{GREEN}"/>'
                     f'<text x="0" y="10" text-anchor="middle" font-size="94" font-weight="900" fill="#FFF">₹10 LAKH</text>'
                     f'<text x="0" y="80" text-anchor="middle" font-size="32" font-weight="800" fill="{GREEN_SOFT}">CASH IN YOUR ACCOUNT</text></g>')

    elif stype == "scale_10l_vs_0":
        tilt = -11 * e2
        parts.append(f'<rect x="625" y="210" width="30" height="350" rx="10" fill="{INK}"/>')
        parts.append(f'<rect x="520" y="545" width="240" height="32" rx="14" fill="{INK}"/>')
        parts.append(f'<g transform="translate(640,235) rotate({tilt:.1f})">'
                     f'<rect x="-360" y="-10" width="720" height="20" rx="10" fill="{INK}"/>'
                     f'<line x1="-310" y1="10" x2="-310" y2="170" stroke="{INK}" stroke-width="5"/>'
                     f'<rect x="-430" y="170" width="240" height="125" rx="16" fill="{GREEN}"/>'
                     f'<text x="-310" y="232" text-anchor="middle" font-size="42" font-weight="900" fill="#FFF">₹10 LAKH</text>'
                     f'<text x="-310" y="272" text-anchor="middle" font-size="24" font-weight="800" fill="{GREEN_SOFT}">CASH</text>'
                     f'<line x1="310" y1="10" x2="310" y2="170" stroke="{INK}" stroke-width="5"/>'
                     f'<rect x="190" y="170" width="240" height="125" rx="16" fill="{RED}"/>'
                     f'<text x="310" y="232" text-anchor="middle" font-size="42" font-weight="900" fill="#FFF">~₹0</text>'
                     f'<text x="310" y="272" text-anchor="middle" font-size="24" font-weight="800" fill="{RED_SOFT}">OLD GADGETS</text></g>')

    elif stype == "chains_5yr_growth":
        parts.append(f'<path d="M 220 500 L 560 350 L 720 400 L 1060 180" fill="none" stroke="{GREEN}" stroke-width="16" stroke-linecap="round"/>')
        sc = ease_out_back(clamp(p * 1.8))
        parts.append(f'<g transform="translate(640,340) scale({sc:.3f})">'
                     f'<line x1="-220" y1="-120" x2="220" y2="120" stroke="{RED}" stroke-width="26" stroke-linecap="round"/>'
                     f'<line x1="220" y1="-120" x2="-220" y2="120" stroke="{RED}" stroke-width="26" stroke-linecap="round"/>'
                     f'<circle r="68" fill="{INK}" stroke="{GOLD}" stroke-width="8"/>'
                     f'<text x="0" y="14" text-anchor="middle" font-size="34" font-weight="900" fill="#FFF">5 YRS</text></g>')

    elif stype == "future_salary_pull":
        sx = 920 - ease_in_out(p) * 320
        parts.append(f'<rect x="160" y="240" width="320" height="200" rx="20" fill="{RED}"/>'
                     f'<text x="320" y="330" text-anchor="middle" font-size="38" font-weight="900" fill="#FFF">SPENT TODAY</text>'
                     f'<text x="320" y="382" text-anchor="middle" font-size="26" font-weight="800" fill="{RED_SOFT}">CHECKOUT</text>')
        parts.append(f'<g transform="translate({sx:.1f},260)">'
                     f'<rect x="-150" y="0" width="300" height="160" rx="18" fill="{GREEN}"/>'
                     f'<text x="0" y="75" text-anchor="middle" font-size="34" font-weight="900" fill="#FFF">NEXT MONTH</text>'
                     f'<text x="0" y="120" text-anchor="middle" font-size="30" font-weight="800" fill="{GREEN_SOFT}">SALARY</text></g>')

    elif stype == "top1_shield":
        parts.append(f'<g transform="translate(640,330) scale({e:.3f})">'
                     f'<path d="M 0,-195 L 165,-135 L 145,45 C 125,135 0,200 0,200 C 0,200 -125,135 -145,45 L -165,-135 Z" fill="{GREEN}" stroke="{GOLD}" stroke-width="10"/>'
                     f'<text x="0" y="-20" text-anchor="middle" font-size="74" font-weight="900" fill="#FFF">TOP 1%</text>'
                     f'<text x="0" y="52" text-anchor="middle" font-size="34" font-weight="900" fill="{GOLD}">3 RULES</text></g>')

    elif stype == "rule1_diff_3k":
        parts.append(svg_badge(640, 125, "RULE 1 • CHECK THE GAP", bg=GREEN, size=34, scale=e2))
        parts.append(f'<rect x="210" y="220" width="860" height="250" rx="24" fill="{CARD}" stroke="{INK}" stroke-width="5"/>')
        parts.append(f'<text x="640" y="330" text-anchor="middle" font-size="62" font-weight="900" fill="{INK}">EMI − CASH &gt; ₹3,000</text>')
        parts.append(svg_badge(640, 445, "SKIP • EXPENSIVE LOAN", bg=RED, size=38, scale=e * pulse))

    elif stype == "rule2_asset_split":
        parts.append(svg_badge(640, 110, "RULE 2 • INCOME vs LUXURY", bg=GREEN, size=34, scale=e2))
        parts.append(f'<g transform="translate(360,365) scale({e2:.3f})">'
                     f'<rect x="-220" y="-150" width="440" height="300" rx="22" fill="{GREEN_SOFT}" stroke="{GREEN}" stroke-width="6"/>'
                     f'<text x="0" y="-35" text-anchor="middle" font-size="44" font-weight="900" fill="{GREEN}">WORK LAPTOP</text>'
                     f'<text x="0" y="30" text-anchor="middle" font-size="30" font-weight="800" fill="{INK}">EARNS MONEY</text>'
                     f'<text x="0" y="105" text-anchor="middle" font-size="44" font-weight="900" fill="{GREEN}">✓ EMI OK</text></g>')
        parts.append(f'<g transform="translate(920,365) scale({e2:.3f})">'
                     f'<rect x="-220" y="-150" width="440" height="300" rx="22" fill="{RED_SOFT}" stroke="{RED}" stroke-width="6"/>'
                     f'<text x="0" y="-35" text-anchor="middle" font-size="44" font-weight="900" fill="{RED}">LUXURY TECH</text>'
                     f'<text x="0" y="30" text-anchor="middle" font-size="30" font-weight="800" fill="{INK}">LOSES VALUE</text>'
                     f'<text x="0" y="105" text-anchor="middle" font-size="44" font-weight="900" fill="{RED}">✕ CASH ONLY</text></g>')

    elif stype == "rule3_2x_cash":
        parts.append(svg_badge(640, 120, "RULE 3 • THE 2X CASH RULE", bg=GREEN, size=34, scale=e2))
        parts.append(svg_banknote(220, 265 + bob * 0.4, 210, 102, rot=-5, label="1X CASH"))
        parts.append(svg_banknote(460, 265 - bob * 0.4, 210, 102, rot=5, label="2X CASH"))
        parts.append(f'<text x="745" y="340" text-anchor="middle" font-size="72" font-weight="900" fill="{INK}">=</text>')
        parts.append(f'<g transform="translate(960,320) scale({e:.3f})">'
                     f'<rect x="-155" y="-95" width="310" height="190" rx="22" fill="{GREEN}"/>'
                     f'<text x="0" y="18" text-anchor="middle" font-size="48" font-weight="900" fill="#FFF">BUY IT ✓</text></g>')

    else:
        parts.append(f'<g transform="translate(640,325) scale({e*pulse:.3f})">'
                     f'<rect x="-380" y="-155" width="760" height="310" rx="28" fill="{GREEN}" stroke="{GOLD}" stroke-width="8"/>'
                     f'<text x="0" y="-30" text-anchor="middle" font-size="44" font-weight="900" fill="{GOLD}">SAVED FROM THE TRAP</text>'
                     f'<text x="0" y="55" text-anchor="middle" font-size="78" font-weight="900" fill="#FFF">₹7,520 + ₹10L</text>'
                     f'<text x="0" y="118" text-anchor="middle" font-size="28" font-weight="800" fill="{GREEN_SOFT}">REAL WEALTH STARTS HERE</text></g>')

    return "\n".join(parts)


def render_frame_html(frame_idx):
    t = frame_idx / FPS
    scene = SCENES[-1]
    for s in SCENES:
        if s[0] <= t < s[1]:
            scene = s
            break
    s_start, s_end, stype, title, sub = scene
    p = clamp((t - s_start) / max(0.001, s_end - s_start))
    overall_p = clamp(t / DURATION)
    scene_svg = build_scene_svg(stype, title, sub, p, t)

    return f'''<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{
  width:{WIDTH}px; height:{HEIGHT}px; overflow:hidden;
  background:{BG_CREAM};
  font-family: "DejaVu Sans", Arial, Helvetica, sans-serif;
}}
</style></head>
<body>
<svg width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <pattern id="grid" width="48" height="48" patternUnits="userSpaceOnUse">
      <path d="M 48 0 L 0 0 0 48" fill="none" stroke="{GRID_LINE}" stroke-width="1.5"/>
    </pattern>
  </defs>
  <rect width="{WIDTH}" height="{HEIGHT}" fill="{BG_CREAM}"/>
  <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#grid)"/>
  <path d="M 28 52 L 28 28 L 52 28" fill="none" stroke="{INK}" stroke-width="3" opacity="0.35"/>
  <path d="M 1228 28 L 1252 28 L 1252 52" fill="none" stroke="{INK}" stroke-width="3" opacity="0.35"/>
  <path d="M 28 668 L 28 692 L 52 692" fill="none" stroke="{INK}" stroke-width="3" opacity="0.35"/>
  <path d="M 1228 692 L 1252 692 L 1252 668" fill="none" stroke="{INK}" stroke-width="3" opacity="0.35"/>
  {scene_svg}
  <rect x="0" y="710" width="{WIDTH}" height="10" fill="{GRID_LINE}"/>
  <rect x="0" y="710" width="{WIDTH * overall_p:.1f}" height="10" fill="{RED}"/>
</svg>
</body>
</html>'''


def _worker_render_chunk(args):
    worker_id, start_f, end_f, out_dir = args
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
        )
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        for f in range(start_f, end_f):
            page.set_content(render_frame_html(f), wait_until="domcontentloaded")
            page.screenshot(
                path=os.path.join(out_dir, f"f_{f:06d}.jpg"),
                type="jpeg",
                quality=90,
            )
            if (f - start_f) % 250 == 0:
                print(f"[Worker {worker_id}] Frame {f}/{end_f}", flush=True)
        browser.close()
    return end_f - start_f


def main():
    t0 = time.time()
    workers = min(4, max(2, os.cpu_count() or 4))
    tmp_dir = tempfile.mkdtemp(prefix="gh_emi_frames_")
    print(f"Rendering {TOTAL_FRAMES} frames ({DURATION}s @ {FPS}fps) using {workers} workers...", flush=True)
    try:
        chunk = math.ceil(TOTAL_FRAMES / workers)
        tasks = []
        for w in range(workers):
            s = w * chunk
            e = min(TOTAL_FRAMES, s + chunk)
            if s < e:
                tasks.append((w, s, e, tmp_dir))

        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=len(tasks)) as pool:
            pool.map(_worker_render_chunk, tasks)

        print(f"Encoding {OUTPUT_MP4} with FFmpeg...", flush=True)
        cmd = [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", os.path.join(tmp_dir, "f_%06d.jpg"),
            "-c:v", "libx264", "-preset", "fast", "-crf", "19",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-an", OUTPUT_MP4,
        ]
        subprocess.run(cmd, check=True)

        elapsed = time.time() - t0
        size_mb = os.path.getsize(OUTPUT_MP4) / (1024 * 1024)
        print(f"DONE: {OUTPUT_MP4} ({size_mb:.2f} MB) in {elapsed / 60:.1f} min", flush=True)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
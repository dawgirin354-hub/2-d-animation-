#!/usr/bin/env python3
"""
Silicon Logic Video #2 (7m 20s) — Single-File GitHub Actions Renderer (worker.py)
Environment: ubuntu-latest (4 vCPU, 16 GB RAM), Python 3.11
Dependencies: Python stdlib + playwright (chromium) + ffmpeg + fonts-dejavu-core ONLY
Output: output.mp4 (1920x1080 @ 30fps, exact 439.97s video-only synced to Silicon_Logic_V2_7min_Master.wav)
Theme: Silicon Logic Signature Tech-Blueprint (#0B1220 / #00E5FF / #FF5A36)
"""

import os
import sys
import math
import time
import base64
import shutil
import tempfile
import subprocess
import multiprocessing as mp
from playwright.sync_api import sync_playwright

TOTAL_DUR = 439.97
FPS = 30
W, H = 1920, 1080
OUTPUT_MP4 = "output.mp4"
NUM_WORKERS = min(4, max(1, os.cpu_count() or 4))

HTML_DOC = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  html, body { width: 1920px; height: 1080px; overflow: hidden; background: #0B1220; }
  canvas { display: block; width: 1920px; height: 1080px; }
</style>
</head>
<body>
<canvas id="c" width="1920" height="1080"></canvas>
<script>
const W = 1920, H = 1080, TOTAL_DUR = 439.97;
const canvas = document.getElementById("c");
const ctx = canvas.getContext("2d", { alpha: false });

// Locked Silicon Logic Brand Palette
const C_BG = "#0B1220";
const C_CYAN = "#00E5FF";
const C_ORANGE = "#FF5A36";
const C_WHITE = "#ECF6FF";
const C_MUTED = "#80A4C8";
const C_PANEL = "#0F192C";
const C_PANEL_CYAN = "#0A2234";
const C_PANEL_ALERT = "#241216";
const C_STROKE = "#223E60";
const FONT_FAM = '"DejaVu Sans", sans-serif';

// 61 exact timestamps synced to Silicon_Logic_V2_7min_Master.wav (439.97s)
const BEATS = [
  [0.00,   "b01_phone_optical_trick"],
  [6.62,   "b02_box_spec_burst"],
  [17.71,  "b03_physics_atom_crack"],
  [21.44,  "b04_shutter_gallery_slide"],
  [27.36,  "b05_200_to_12_5_reveal"],
  [31.70,  "b06_isp_merge_vacuum"],
  [39.08,  "b07_camera_cutaway_zoom"],
  [43.74,  "b08_fingernail_vs_sensor"],
  [49.33,  "b09_200m_cram_grid"],
  [57.52,  "b10_photons_bounce_off"],
  [64.25,  "b11_small_vs_big_bucket"],
  [69.00,  "b12_raw_lowlight_grain"],
  [80.58,  "b13_wall_break_binning"],
  [88.00,  "b14_shutter_16_to_1_fuse"],
  [95.78,  "b15_16_buckets_to_1_glow"],
  [100.06, "b16_200_div_16_math"],
  [106.36, "b17_box_vs_inside_split"],
  [113.04, "b18_factory_money_burn"],
  [120.69, "b19_brain_glitch_nodes"],
  [128.65, "b20_bias_balance_scale"],
  [135.59, "b21_big_lens_vs_200_tag"],
  [141.31, "b22_zoom_into_display"],
  [149.88, "b23_6000_nits_flare"],
  [154.41, "b24_blazing_sun_halogen"],
  [158.79, "b25_upi_qr_mirror_glare"],
  [168.16, "b26_full_screen_blocked"],
  [174.74, "b27_dark_lab_chamber"],
  [179.31, "b28_99_black_1pct_dot"],
  [188.29, "b29_power_pipe_to_dot_lux"],
  [198.88, "b30_sun_hits_white_screen"],
  [203.10, "b31_oled_organic_burn"],
  [212.92, "b32_thermal_clamp_1200"],
  [221.34, "b33_heat_drop_to_800"],
  [228.03, "b34_refresh_wave_intro"],
  [232.84, "b35_60_vs_120_balls"],
  [240.34, "b36_frame_gap_16_vs_8ms"],
  [250.83, "b37_eye_smooth_tracking"],
  [257.31, "b38_biology_limit_wall"],
  [261.87, "b39_120_vs_144_1ms_twin"],
  [270.19, "b40_eye_blink_300ms_bar"],
  [280.81, "b41_optic_nerve_overload"],
  [288.43, "b42_hidden_os_settings"],
  [291.63, "b43_app_icons_60hz_locks"],
  [304.48, "b44_car_300_vs_60_gate"],
  [313.83, "b45_phone_4k_grid_zoom"],
  [321.69, "b46_12inch_eye_cone_400ppi"],
  [332.30, "b47_retina_resolution_cap"],
  [341.43, "b48_1080p_vs_4k_identical"],
  [347.99, "b49_xray_behind_screen_gpu"],
  [352.88, "b50_4x_pixel_flood_chip"],
  [360.54, "b51_invisible_4x_load_gauge"],
  [366.82, "b52_heat_ripples_battery_drop"],
  [376.79, "b53_daily_charge_cycle_loop"],
  [384.16, "b54_lithium_cell_fracture"],
  [391.04, "b55_4yr_bar_snaps_2yr"],
  [397.42, "b56_os_voltage_throttle_clock"],
  [407.04, "b57_slow_phone_lag_spinner"],
  [411.94, "b58_upgrade_conveyor_loop"],
  [417.45, "b59_devices_specs_scanner"],
  [425.94, "b60_biology_vs_2sec_lab"],
  [433.88, "b61_efficient_chip_finale"],
];

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const easeOut = x => { x = clamp(x); return 1 - Math.pow(1 - x, 3); };
const easeIO = x => { x = clamp(x); return 3 * x * x - 2 * x * x * x; };
const easeBack = x => { x = clamp(x); const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };

function lerpHex(hex1, hex2, t) {
  t = clamp(t);
  const p = h => [parseInt(h.slice(1,3),16), parseInt(h.slice(3,5),16), parseInt(h.slice(5,7),16)];
  const a = p(hex1), b = p(hex2);
  const r = Math.round(a[0] + (b[0] - a[0]) * t);
  const g = Math.round(a[1] + (b[1] - a[1]) * t);
  const bl = Math.round(a[2] + (b[2] - a[2]) * t);
  return `rgb(${r},${g},${bl})`;
}

// Pre-render static Silicon Logic Blueprint Background onto offscreen canvas once
const bgCanvas = document.createElement("canvas");
bgCanvas.width = W; bgCanvas.height = H;
const bg = bgCanvas.getContext("2d");

(function buildBlueprintBg() {
  const grd = bg.createRadialGradient(W * 0.5, H * 0.48, 80, W * 0.5, H * 0.48, W * 0.65);
  grd.addColorStop(0, "#122036");
  grd.addColorStop(0.55, "#0B1220");
  grd.addColorStop(1, "#070C16");
  bg.fillStyle = grd;
  bg.fillRect(0, 0, W, H);

  // Thin blueprint grid lines
  bg.strokeStyle = "rgba(0, 229, 255, 0.075)";
  bg.lineWidth = 1;
  for (let x = 120; x < W; x += 120) { bg.beginPath(); bg.moveTo(x, 0); bg.lineTo(x, H); bg.stroke(); }
  for (let y = 108; y < H; y += 108) { bg.beginPath(); bg.moveTo(0, y); bg.lineTo(W, y); bg.stroke(); }

  // Grid intersection plus-ticks
  bg.strokeStyle = "rgba(0, 229, 255, 0.16)";
  for (let x = 120; x < W; x += 240) {
    for (let y = 108; y < H; y += 216) {
      bg.beginPath(); bg.moveTo(x - 4, y); bg.lineTo(x + 4, y); bg.moveTo(x, y - 4); bg.lineTo(x, y + 4); bg.stroke();
    }
  }

  // Concentric orbital HUD circles & arcs
  const circles = [
    [520, 540, 355, 0.10, 2], [520, 540, 285, 0.06, 1],
    [960, 540, 475, 0.11, 2], [960, 540, 415, 0.15, 2],
    [1400, 540, 375, 0.10, 2], [1400, 540, 310, 0.07, 1],
  ];
  for (const [cx, cy, r, a, lw] of circles) {
    bg.strokeStyle = `rgba(0, 229, 255, ${a})`;
    bg.lineWidth = lw;
    bg.beginPath(); bg.arc(cx, cy, r, 0, Math.PI * 2); bg.stroke();
  }
  bg.strokeStyle = "rgba(0, 229, 255, 0.25)";
  bg.lineWidth = 3;
  bg.beginPath(); bg.arc(960, 540, 415, Math.PI * 1.15, Math.PI * 1.85); bg.stroke();
  bg.beginPath(); bg.arc(960, 540, 415, Math.PI * 0.2, Math.PI * 0.8); bg.stroke();
  bg.fillStyle = "rgba(0, 229, 255, 0.34)";
  for (const [tx, ty] of [[960, 540 - 415], [960, 540 + 415], [520, 540 - 355]]) {
    bg.fillRect(tx - 6, ty - 6, 12, 12);
  }

  // Micro-dot & dashed line clusters
  bg.fillStyle = "rgba(0, 229, 255, 0.26)";
  for (let i = 0; i < 8; i++) bg.fillRect(132 + i * 16, 234, 5, 5);
  for (let r = 0; r < 2; r++) for (let c = 0; c < 4; c++) bg.fillRect(132 + c * 15, 788 + r * 15, 5, 5);
  for (let i = 0; i < 10; i++) bg.fillRect(1620 + i * 16, 122, 5, 5);
  for (let i = 0; i < 8; i++) bg.fillRect(1780, 122 + i * 16, 5, 5);
  for (let r = 0; r < 2; r++) for (let c = 0; c < 3; c++) bg.fillRect(1732 + c * 15, 270 + r * 15, 5, 5);
  bg.strokeStyle = "rgba(0, 229, 255, 0.22)";
  bg.lineWidth = 2;
  for (let i = 0; i < 6; i++) {
    const dx = 1660 + i * 20;
    bg.beginPath(); bg.moveTo(dx, 956); bg.lineTo(dx + 10, 956); bg.stroke();
  }

  // Subtle 45-degree PCB circuit traces on left & right margins
  const traces = [
    [[0,390],[140,390],[175,425],[235,425]],
    [[0,460],[105,460],[145,500],[210,500]],
    [[0,620],[125,620],[165,580],[225,580]],
    [[0,690],[95,690],[135,730],[195,730]],
    [[W,380],[1780,380],[1740,420],[1685,420]],
    [[W,670],[1770,670],[1730,630],[1675,630]],
  ];
  for (const pts of traces) {
    bg.strokeStyle = "rgba(0, 229, 255, 0.15)";
    bg.lineWidth = 2;
    bg.beginPath(); bg.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) bg.lineTo(pts[i][0], pts[i][1]);
    bg.stroke();
    const [ex, ey] = pts[pts.length - 1];
    bg.strokeStyle = "rgba(0, 229, 255, 0.32)";
    bg.beginPath(); bg.arc(ex, ey, 5, 0, Math.PI * 2); bg.stroke();
    const [mx, my] = pts[1];
    bg.fillStyle = "rgba(0, 229, 255, 0.32)";
    bg.beginPath(); bg.arc(mx, my, 3, 0, Math.PI * 2); bg.fill();
  }
})();

// ---------- Drawing Helpers ----------
function roundRect(x, y, w, h, r) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
}

function drawText(txt, x, y, size, color = C_WHITE, align = "center") {
  ctx.save();
  ctx.font = `bold ${Math.max(12, Math.round(size))}px ${FONT_FAM}`;
  ctx.fillStyle = color;
  ctx.textAlign = align;
  ctx.textBaseline = "middle";
  ctx.fillText(txt, x, y);
  ctx.restore();
}

function drawRipple(cx, cy, t, baseR = 50, color = C_ORANGE) {
  const pulse = (t * 1.8) % 1.0;
  for (let k = 0; k < 3; k++) {
    const f = (pulse + k * 0.33) % 1.0;
    ctx.save();
    ctx.globalAlpha = (1 - f) * 0.65;
    ctx.strokeStyle = color;
    ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(cx, cy, baseR + f * 78, 0, Math.PI * 2); ctx.stroke();
    ctx.restore();
  }
}

function drawHudTag(x, y, text, color = C_CYAN, size = 34) {
  ctx.save();
  ctx.font = `bold ${Math.round(size)}px ${FONT_FAM}`;
  const tw = ctx.measureText(text).width;
  const w = Math.max(130, tw + 46);
  const h = size * 1.65;
  ctx.shadowColor = color;
  ctx.shadowBlur = 16;
  ctx.fillStyle = "rgba(15, 25, 44, 0.92)";
  ctx.strokeStyle = color;
  ctx.lineWidth = 3;
  roundRect(x - w / 2, y - h / 2, w, h, 12);
  ctx.fill(); ctx.stroke();
  ctx.shadowBlur = 0;
  drawText(text, x, y, size, color);
  ctx.restore();
}

function drawPhone(cx, cy, pw, ph, accent = C_CYAN, screenBg = "#070D18", back = false) {
  const x = cx - pw / 2, y = cy - ph / 2;
  ctx.save();
  ctx.shadowColor = accent;
  ctx.shadowBlur = 18;
  ctx.fillStyle = "#121E32";
  ctx.strokeStyle = accent;
  ctx.lineWidth = 5;
  roundRect(x, y, pw, ph, 42);
  ctx.fill(); ctx.stroke();
  ctx.shadowBlur = 0;
  if (back) {
    const ix = x + 26, iy = y + 26, iw = pw * 0.48, ih = ph * 0.30;
    ctx.fillStyle = "#0A1220";
    ctx.strokeStyle = accent;
    ctx.lineWidth = 3;
    roundRect(ix, iy, iw, ih, 24); ctx.fill(); ctx.stroke();
    const lr = iw * 0.24;
    drawLens(ix + iw * 0.34, iy + ih * 0.32, lr, accent, 0);
    drawLens(ix + iw * 0.34, iy + ih * 0.72, lr, C_CYAN, 0);
    ctx.fillStyle = C_WHITE;
    ctx.beginPath(); ctx.arc(ix + iw * 0.74, iy + ih * 0.50, 10, 0, Math.PI * 2); ctx.fill();
  } else {
    const m = 14;
    ctx.fillStyle = screenBg;
    ctx.strokeStyle = C_STROKE;
    ctx.lineWidth = 2;
    roundRect(x + m, y + m, pw - 2 * m, ph - 2 * m, 30); ctx.fill(); ctx.stroke();
    const nw = pw * 0.28;
    ctx.fillStyle = "#040810";
    roundRect(cx - nw / 2, y + m + 12, nw, 16, 8); ctx.fill();
  }
  ctx.restore();
}

function drawLens(cx, cy, r, accent = C_CYAN, blades = 0) {
  r = Math.max(8, r);
  ctx.save();
  ctx.shadowColor = accent; ctx.shadowBlur = 16;
  ctx.fillStyle = "#0B1220"; ctx.strokeStyle = C_STROKE; ctx.lineWidth = 7;
  ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  ctx.shadowBlur = 0;
  ctx.fillStyle = "#060B14"; ctx.strokeStyle = accent; ctx.lineWidth = 4;
  ctx.beginPath(); ctx.arc(cx, cy, r * 0.80, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  ctx.fillStyle = "#0E182A"; ctx.strokeStyle = accent; ctx.globalAlpha = 0.55; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(cx, cy, r * 0.52, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  ctx.globalAlpha = 1;
  if (blades > 0.01) {
    const ir = r * 0.80 * (1 - 0.72 * clamp(blades));
    ctx.strokeStyle = accent; ctx.lineWidth = 4;
    for (let k = 0; k < 6; k++) {
      const a = k * Math.PI / 3 + blades * 0.5;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a) * r * 0.80, cy + Math.sin(a) * r * 0.80);
      ctx.lineTo(cx + Math.cos(a + 1.1) * ir, cy + Math.sin(a + 1.1) * ir);
      ctx.stroke();
    }
  }
  ctx.fillStyle = accent; ctx.globalAlpha = 0.4;
  ctx.beginPath(); ctx.arc(cx, cy, r * 0.22, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = C_WHITE; ctx.globalAlpha = 0.75;
  ctx.beginPath(); ctx.arc(cx - r * 0.26, cy - r * 0.26, r * 0.11, 0, Math.PI * 2); ctx.fill();
  ctx.restore();
}

function drawChip(cx, cy, size, hotFrac = 0, t = 0, label1 = "SoC", label2 = "") {
  const half = size / 2;
  const col = lerpHex(C_CYAN, C_ORANGE, hotFrac);
  if (hotFrac > 0.35) drawRipple(cx, cy, t, half + 22, C_ORANGE);
  ctx.save();
  ctx.fillStyle = col;
  for (let i = 0; i < 7; i++) {
    const off = -half * 0.72 + i * (size * 0.72 / 6);
    ctx.fillRect(cx + off - 5, cy - half - 34, 10, 34);
    ctx.fillRect(cx + off - 5, cy + half, 10, 34);
    ctx.fillRect(cx - half - 34, cy + off - 5, 34, 10);
    ctx.fillRect(cx + half, cy + off - 5, 34, 10);
  }
  ctx.shadowColor = col; ctx.shadowBlur = 20;
  ctx.fillStyle = "#0E182A"; ctx.strokeStyle = col; ctx.lineWidth = 6;
  roundRect(cx - half, cy - half, size, size, 24); ctx.fill(); ctx.stroke();
  ctx.shadowBlur = 0;
  const ih = half * 0.60;
  ctx.fillStyle = hotFrac > 0.35 ? "rgba(255,90,54,0.22)" : "rgba(0,229,255,0.18)";
  ctx.strokeStyle = col; ctx.lineWidth = 4;
  roundRect(cx - ih, cy - ih, ih * 2, ih * 2, 14); ctx.fill(); ctx.stroke();
  if (label2) {
    drawText(label1, cx, cy - 16, size * 0.11, C_WHITE);
    drawText(label2, cx, cy + 24, size * 0.12, col);
  } else {
    drawText(label1, cx, cy, size * 0.14, C_WHITE);
  }
  ctx.restore();
}

function drawGauge(cx, cy, r, frac, color, valTxt, subTxt = "") {
  ctx.save();
  const sA = 150 * Math.PI / 180, eA = 390 * Math.PI / 180;
  ctx.lineCap = "round";
  ctx.strokeStyle = "#1C2E4A"; ctx.lineWidth = 26;
  ctx.beginPath(); ctx.arc(cx, cy, r, sA, eA); ctx.stroke();
  const curA = sA + clamp(frac) * (240 * Math.PI / 180);
  if (curA > sA + 0.03) {
    ctx.shadowColor = color; ctx.shadowBlur = 18;
    ctx.strokeStyle = color; ctx.lineWidth = 26;
    ctx.beginPath(); ctx.arc(cx, cy, r, sA, curA); ctx.stroke();
    ctx.shadowBlur = 0;
  }
  ctx.strokeStyle = C_WHITE; ctx.lineWidth = 8;
  ctx.beginPath(); ctx.moveTo(cx, cy);
  ctx.lineTo(cx + Math.cos(curA) * (r - 32), cy + Math.sin(curA) * (r - 32));
  ctx.stroke();
  ctx.fillStyle = color; ctx.strokeStyle = C_WHITE; ctx.lineWidth = 4;
  ctx.beginPath(); ctx.arc(cx, cy, 18, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  drawText(valTxt, cx, cy + r - 18, 54, color);
  if (subTxt) drawText(subTxt, cx, cy + r + 38, 28, C_MUTED);
  ctx.restore();
}

function drawEye(cx, cy, scale = 1, blink = 0, accent = C_CYAN) {
  const rx = 165 * scale;
  const ry = Math.max(6, 76 * scale * (1 - clamp(blink)));
  ctx.save();
  ctx.shadowColor = accent; ctx.shadowBlur = 16;
  ctx.fillStyle = C_PANEL; ctx.strokeStyle = accent; ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.moveTo(cx - rx, cy);
  ctx.quadraticCurveTo(cx, cy - ry * 1.9, cx + rx, cy);
  ctx.quadraticCurveTo(cx, cy + ry * 1.9, cx - rx, cy);
  ctx.closePath(); ctx.fill(); ctx.stroke();
  ctx.shadowBlur = 0;
  if (ry > 18) {
    const ir = Math.min(50 * scale, ry - 6);
    ctx.fillStyle = accent;
    ctx.beginPath(); ctx.arc(cx, cy, ir, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#070C16";
    ctx.beginPath(); ctx.arc(cx, cy, Math.max(6, ir * 0.48), 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = C_WHITE;
    ctx.beginPath(); ctx.arc(cx + ir * 0.32, cy - ir * 0.28, ir * 0.14, 0, Math.PI * 2); ctx.fill();
  }
  ctx.restore();
}

function drawBrain(cx, cy, scale = 1, glitch = 0, accent = C_CYAN) {
  const s = scale;
  ctx.save();
  ctx.fillStyle = C_PANEL; ctx.lineWidth = 6;
  ctx.strokeStyle = accent;
  ctx.beginPath(); ctx.ellipse(cx - 82 * s + glitch, cy, 92 * s, 140 * s, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  ctx.strokeStyle = C_ORANGE;
  ctx.beginPath(); ctx.ellipse(cx + 82 * s - glitch, cy, 92 * s, 140 * s, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  const nodes = [
    [cx - 105 * s, cy - 55 * s], [cx - 55 * s, cy - 10 * s], [cx - 95 * s, cy + 55 * s],
    [cx + 105 * s, cy - 55 * s], [cx + 55 * s, cy - 10 * s], [cx + 95 * s, cy + 55 * s],
  ];
  ctx.strokeStyle = "rgba(0,229,255,0.35)"; ctx.lineWidth = 2;
  for (let i = 0; i < nodes.length; i++) {
    for (let j = i + 1; j < nodes.length; j++) {
      ctx.beginPath(); ctx.moveTo(nodes[i][0], nodes[i][1]); ctx.lineTo(nodes[j][0], nodes[j][1]); ctx.stroke();
    }
  }
  ctx.fillStyle = C_CYAN;
  for (const [nx, ny] of nodes) { ctx.beginPath(); ctx.arc(nx, ny, 9, 0, Math.PI * 2); ctx.fill(); }
  ctx.restore();
}

function drawBattery(cx, cy, bw, bh, pct, color = C_ORANGE) {
  const x = cx - bw / 2, y = cy - bh / 2;
  ctx.save();
  ctx.shadowColor = color; ctx.shadowBlur = 16;
  ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 7;
  roundRect(x, y, bw, bh, 30); ctx.fill(); ctx.stroke();
  ctx.shadowBlur = 0;
  ctx.fillStyle = C_CYAN;
  roundRect(x + bw + 8, y + bh * 0.3, 26, bh * 0.4, 9); ctx.fill();
  const fw = Math.max(24, (bw - 40) * clamp(pct / 100));
  ctx.fillStyle = color;
  roundRect(x + 20, y + 20, fw, bh - 40, 18); ctx.fill();
  drawText(`${Math.round(pct)}%`, cx, cy, 72, C_WHITE);
  ctx.restore();
}

function drawCar(xl, yg, scale = 1, wrot = 0) {
  const s = scale;
  ctx.save();
  ctx.shadowColor = C_ORANGE; ctx.shadowBlur = 14;
  ctx.fillStyle = C_ORANGE; ctx.strokeStyle = C_WHITE; ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(xl, yg - 40 * s);
  ctx.lineTo(xl + 28 * s, yg - 96 * s);
  ctx.lineTo(xl + 155 * s, yg - 110 * s);
  ctx.lineTo(xl + 250 * s, yg - 158 * s);
  ctx.lineTo(xl + 405 * s, yg - 158 * s);
  ctx.lineTo(xl + 490 * s, yg - 104 * s);
  ctx.lineTo(xl + 555 * s, yg - 84 * s);
  ctx.lineTo(xl + 555 * s, yg - 40 * s);
  ctx.closePath(); ctx.fill(); ctx.stroke();
  ctx.shadowBlur = 0;
  ctx.fillStyle = C_CYAN;
  ctx.beginPath();
  ctx.moveTo(xl + 260 * s, yg - 146 * s);
  ctx.lineTo(xl + 395 * s, yg - 146 * s);
  ctx.lineTo(xl + 462 * s, yg - 104 * s);
  ctx.lineTo(xl + 195 * s, yg - 104 * s);
  ctx.closePath(); ctx.fill();
  for (const wx of [xl + 115 * s, xl + 445 * s]) {
    const wy = yg - 36 * s, r = 44 * s;
    ctx.fillStyle = C_BG; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 6;
    ctx.beginPath(); ctx.arc(wx, wy, r, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.strokeStyle = C_WHITE; ctx.lineWidth = 4;
    for (let k = 0; k < 3; k++) {
      const a = wrot + k * Math.PI / 3;
      ctx.beginPath();
      ctx.moveTo(wx - Math.cos(a) * r * 0.65, wy - Math.sin(a) * r * 0.65);
      ctx.lineTo(wx + Math.cos(a) * r * 0.65, wy + Math.sin(a) * r * 0.65);
      ctx.stroke();
    }
  }
  ctx.restore();
}

function drawPadlock(cx, cy, scale = 1, color = C_ORANGE) {
  const s = scale;
  ctx.save();
  ctx.strokeStyle = color; ctx.lineWidth = 12 * s;
  ctx.beginPath(); ctx.arc(cx, cy - 44 * s, 36 * s, Math.PI, 0); ctx.stroke();
  ctx.shadowColor = color; ctx.shadowBlur = 14;
  ctx.fillStyle = C_PANEL_ALERT; ctx.strokeStyle = color; ctx.lineWidth = 6 * s;
  roundRect(cx - 52 * s, cy - 40 * s, 104 * s, 86 * s, 16 * s); ctx.fill(); ctx.stroke();
  ctx.shadowBlur = 0;
  ctx.fillStyle = color;
  ctx.beginPath(); ctx.arc(cx, cy + 1 * s, 11 * s, 0, Math.PI * 2); ctx.fill();
  ctx.fillRect(cx - 4 * s, cy + 6 * s, 8 * s, 22 * s);
  ctx.restore();
}

function drawSun(cx, cy, r, t, color = C_ORANGE) {
  ctx.save();
  ctx.strokeStyle = color; ctx.lineWidth = 11; ctx.lineCap = "round";
  for (let i = 0; i < 12; i++) {
    const a = (i * 30 + t * 50) * Math.PI / 180;
    ctx.beginPath();
    ctx.moveTo(cx + Math.cos(a) * (r + 18), cy + Math.sin(a) * (r + 18));
    ctx.lineTo(cx + Math.cos(a) * (r + 75), cy + Math.sin(a) * (r + 75));
    ctx.stroke();
  }
  ctx.shadowColor = color; ctx.shadowBlur = 24;
  ctx.fillStyle = color; ctx.strokeStyle = C_WHITE; ctx.lineWidth = 6;
  ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  ctx.restore();
}

function drawBucket(cx, cy, bw, bh, fillFrac, color = C_CYAN) {
  const x0 = cx - bw / 2, y0 = cy - bh / 2, x1 = cx + bw / 2, y1 = cy + bh / 2;
  const fh = (bh - 16) * clamp(fillFrac);
  ctx.save();
  if (fh > 4) {
    ctx.fillStyle = color; ctx.globalAlpha = 0.7;
    ctx.fillRect(x0 + 8, y1 - 8 - fh, bw - 16, fh);
    ctx.globalAlpha = 1;
  }
  ctx.strokeStyle = color; ctx.lineWidth = 7; ctx.lineCap = "round"; ctx.lineJoin = "round";
  ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x0, y1); ctx.lineTo(x1, y1); ctx.lineTo(x1, y0); ctx.stroke();
  ctx.restore();
}

function drawIsoBox(cx, cy, w, h, openFrac = 0) {
  const x0 = cx - w / 2, y0 = cy - h / 2, lid = openFrac * 95;
  ctx.save();
  if (openFrac > 0.1) {
    ctx.fillStyle = `rgba(0, 229, 255, ${0.20 * openFrac})`;
    ctx.beginPath();
    ctx.moveTo(x0 + 20, y0 + 30); ctx.lineTo(x0 + w - 20, y0 + 30);
    ctx.lineTo(x0 + w + 90, y0 - 140); ctx.lineTo(x0 - 90, y0 - 140);
    ctx.closePath(); ctx.fill();
  }
  ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 5;
  roundRect(x0, y0 + 30, w, h - 30, 22); ctx.fill(); ctx.stroke();
  ctx.fillStyle = "#14243E"; ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 5;
  roundRect(x0 - 8, y0 - lid, w + 16, 75, 18); ctx.fill(); ctx.stroke();
  ctx.restore();
}

// ---------- Master Frame Renderer ----------
window.renderAt = function(t) {
  ctx.drawImage(bgCanvas, 0, 0);

  // Live ambient blueprint signal pulses
  const p1 = (t * 195) % W;
  ctx.strokeStyle = "rgba(0,229,255,0.35)"; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(p1 - 75, 108); ctx.lineTo(p1, 108); ctx.stroke();
  ctx.fillStyle = C_CYAN;
  ctx.beginPath(); ctx.arc(p1, 108, 3.5, 0, Math.PI * 2); ctx.fill();
  const p2 = W - ((t * 150) % W);
  ctx.beginPath(); ctx.moveTo(p2, 972); ctx.lineTo(p2 + 65, 972); ctx.stroke();
  const aR = ((t * 16) % 360) * Math.PI / 180;
  ctx.strokeStyle = "rgba(0,229,255,0.32)"; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(960, 540, 475, aR, aR + 0.72); ctx.stroke();

  // Locate active beat
  let idx = 0;
  for (let i = BEATS.length - 1; i >= 0; i--) {
    if (t >= BEATS[i][0]) { idx = i; break; }
  }
  const [st, bid] = BEATS[idx];
  const et = idx + 1 < BEATS.length ? BEATS[idx + 1][0] : TOTAL_DUR;
  const dur = Math.max(0.5, et - st);
  const lt = t - st;
  const p = clamp(lt / dur);

  // Cut micro-shake
  const sx = Math.sin(lt * 95) * Math.max(0, 1 - lt / 0.14) * 7;
  const sy = Math.cos(lt * 85) * Math.max(0, 1 - lt / 0.14) * 5;

  // Subtle bottom timeline bar only (zero top title bar!)
  ctx.fillStyle = "rgba(0,229,255,0.12)"; ctx.fillRect(0, H - 5, W, 5);
  ctx.fillStyle = C_CYAN; ctx.fillRect(0, H - 5, W * clamp(t / TOTAL_DUR), 5);

  if (bid === "b01_phone_optical_trick") {
    const s = easeBack(lt / 0.35);
    drawPhone(460 + sx, 540 + sy, 290 * s, 550 * s, C_CYAN);
    ctx.strokeStyle = C_CYAN; ctx.lineWidth = 5;
    for (let k = 0; k < 5; k++) {
      const wx = 620 + ((lt * 340 + k * 95) % 480);
      ctx.beginPath(); ctx.arc(wx, 540, 110, -0.7, 0.7); ctx.stroke();
    }
    drawEye(1180, 440, 1.05, Math.max(0, Math.sin(lt * 3.5) - 0.8) * 4);
    drawBrain(1460, 620, 0.82, Math.sin(lt * 30) * 4);
    ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 5;
    ctx.beginPath(); ctx.moveTo(1320, 455); ctx.lineTo(1410, 520); ctx.stroke();
  } else if (bid === "b02_box_spec_burst") {
    drawIsoBox(960 + sx, 680 + sy, 420, 340, easeOut(lt / 0.65));
    const specs = [[0.9,420,310,"200MP",C_ORANGE],[3.2,760,220,"6000 NITS",C_ORANGE],[5.5,1160,220,"144Hz",C_CYAN],[7.8,1500,310,"4K",C_ORANGE]];
    for (const [dl, tx, ty, txt, col] of specs) {
      const u = easeBack((lt - dl) / 0.35);
      if (u > 0.02) {
        const cx = 960 + (tx - 960) * u, cy = 600 + (ty - 600) * u;
        ctx.strokeStyle = col; ctx.globalAlpha = 0.45; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(960, 560); ctx.lineTo(cx, cy); ctx.stroke();
        ctx.globalAlpha = 1;
        drawHudTag(cx, cy, txt, col, 46);
      }
    }
  } else if (bid === "b03_physics_atom_crack") {
    const cr = easeOut((lt - 1.2) / 0.5), cx = 960 + sx, cy = 540 + sy;
    drawRipple(cx, cy, lt, 160, cr < 0.3 ? C_CYAN : C_ORANGE);
    ctx.strokeStyle = cr > 0.4 ? C_ORANGE : C_CYAN; ctx.lineWidth = 4;
    for (let k = 0; k < 3; k++) {
      ctx.save(); ctx.translate(cx, cy); ctx.rotate(lt * 2.2 + k * Math.PI / 3);
      ctx.beginPath(); ctx.ellipse(0, 0, 280 + cr * 40, 110 + cr * 20, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
    }
    ctx.fillStyle = C_CYAN; ctx.beginPath(); ctx.arc(cx, cy, 34, 0, Math.PI * 2); ctx.fill();
    if (cr > 0.2) {
      ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 10;
      ctx.beginPath(); ctx.moveTo(cx - 160, cy - 180); ctx.lineTo(cx - 20, cy); ctx.lineTo(cx + 35, cy - 30); ctx.lineTo(cx + 180, cy + 190); ctx.stroke();
    }
  } else if (bid === "b04_shutter_gallery_slide") {
    drawPhone(960 + sx, 540 + sy, 420, 780, C_CYAN);
    if (lt < 1.8) {
      drawLens(960, 480, 145, C_CYAN, Math.max(0, 1 - Math.abs(lt - 0.7) * 3.5));
      if (Math.abs(lt - 0.7) < 0.14) { ctx.fillStyle = "rgba(236,246,255,0.85)"; roundRect(764, 164, 392, 752, 30); ctx.fill(); }
    } else {
      const u = easeOut((lt - 1.8) / 0.45), dy = 920 - u * 430;
      ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 4;
      roundRect(778, dy, 364, 370, 24); ctx.fill(); ctx.stroke();
      drawText("IMG_4092.JPG", 960, dy + 55, 34, C_WHITE);
      drawText("4080 x 3060", 960, dy + 130, 32, C_MUTED);
      drawHudTag(960, dy + 255, "12.5 MP", C_ORANGE, 48);
    }
  } else if (bid === "b05_200_to_12_5_reveal") {
    const sl = easeOut(lt / 0.35);
    drawRipple(960, 540, lt, 170, C_ORANGE);
    drawText("200 MP", 610, 540, 126, C_MUTED);
    ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 18;
    ctx.beginPath(); ctx.moveTo(390, 580); ctx.lineTo(390 + 440 * sl, 500); ctx.stroke();
    ctx.strokeStyle = C_CYAN; ctx.lineWidth = 10;
    ctx.beginPath(); ctx.moveTo(870, 540); ctx.lineTo(1050, 540); ctx.stroke();
    ctx.fillStyle = C_CYAN;
    ctx.beginPath(); ctx.moveTo(1050, 512); ctx.lineTo(1095, 540); ctx.lineTo(1050, 568); ctx.fill();
    drawHudTag(1340, 540, "12.5 MP", C_CYAN, 84 * Math.max(0.3, easeBack((lt - 0.5) / 0.35)));
  } else if (bid === "b06_isp_merge_vacuum") {
    drawChip(960 + sx, 540 + sy, 310, 0.45, lt, "ISP", "MERGE");
    ctx.fillStyle = C_ORANGE;
    for (let k = 0; k < 36; k++) {
      const a = k * (Math.PI * 2 / 36) + lt * 0.8;
      const dist = Math.max(140, 620 - ((lt * 260 + k * 42) % 520));
      ctx.beginPath(); ctx.arc(960 + Math.cos(a) * dist, 540 + Math.sin(a) * dist, 7, 0, Math.PI * 2); ctx.fill();
    }
    drawHudTag(960, 865, "-187.5 MP MERGED", C_ORANGE, 40);
  } else if (bid === "b07_camera_cutaway_zoom") {
    const z = easeIO(p);
    drawPhone(960 - z * 140, 540 + z * 120, 380 + z * 280, 720 + z * 340, C_CYAN, "#070D18", true);
    if (z > 0.35) drawChip(1340, 540, 60 + (z - 0.35) * 210, 0.15, lt, "CMOS");
  } else if (bid === "b08_fingernail_vs_sensor") {
    const s = easeBack(lt / 0.35);
    ctx.fillStyle = "#182A44"; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 6;
    roundRect(505, 320, 230, 440, 115); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#26466C"; roundRect(538, 355, 164, 170, 65); ctx.fill(); ctx.stroke();
    drawText("FINGERNAIL", 620, 830, 36, C_MUTED);
    drawText(">", 960, 540, 130, C_ORANGE);
    const sr = 72 * s;
    drawRipple(1300, 540, lt, 82, C_ORANGE);
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 6;
    roundRect(1300 - sr, 540 - sr, sr * 2, sr * 2, 14); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "rgba(255,90,54,0.7)";
    roundRect(1300 - sr / 2, 540 - sr / 2, sr, sr, 8); ctx.fill();
    drawText('1/1.4" SENSOR', 1300, 830, 36, C_ORANGE);
  } else if (bid === "b09_200m_cram_grid") {
    const sub = p < 0.33 ? 4 : (p < 0.66 ? 8 : 14), box = 560, x0 = 960 - 280, y0 = 540 - 280;
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 6;
    roundRect(x0 - 16, y0 - 16, box + 32, box + 32, 24); ctx.fill(); ctx.stroke();
    const step = box / sub;
    ctx.fillStyle = C_PANEL_ALERT; ctx.strokeStyle = "rgba(255,90,54,0.75)"; ctx.lineWidth = 1.5;
    for (let r = 0; r < sub; r++) for (let c = 0; c < sub; c++) {
      ctx.fillRect(x0 + c * step + 2, y0 + r * step + 2, step - 4, step - 4);
      ctx.strokeRect(x0 + c * step + 2, y0 + r * step + 2, step - 4, step - 4);
    }
    drawHudTag(960, 910, "200,000,000 PIXELS", C_ORANGE, 44);
  } else if (bid === "b10_photons_bounce_off") {
    for (let c = 0; c < 12; c++) drawBucket(456 + c * 90, 720, 62, 160, 0.18, C_ORANGE);
    for (let k = 0; k < 18; k++) {
      const cyc = (lt * 1.4 + k * 0.21) % 1.0, px = 456 + (k % 12) * 90;
      if (cyc < 0.55) {
        ctx.fillStyle = C_CYAN;
        ctx.beginPath(); ctx.arc(px, 140 + (cyc / 0.55) * 485, 10, 0, Math.PI * 2); ctx.fill();
      } else {
        const b = (cyc - 0.55) / 0.45;
        ctx.fillStyle = C_ORANGE; ctx.globalAlpha = 1 - b;
        ctx.beginPath(); ctx.arc(px + (k % 2 === 0 ? 1 : -1) * b * 110, 625 - b * 220, 8, 0, Math.PI * 2); ctx.fill();
        ctx.globalAlpha = 1;
      }
    }
    drawHudTag(960, 155, "PHOTONS BLOCKED", C_ORANGE, 40);
  } else if (bid === "b11_small_vs_big_bucket") {
    drawBucket(600, 600, 110, 260, 0.20 + 0.05 * Math.sin(lt * 5), C_ORANGE);
    drawBucket(1300, 600, 340, 260, 0.84 + 0.06 * Math.sin(lt * 4), C_CYAN);
    for (let k = 0; k < 6; k++) {
      const py = 160 + ((lt * 320 + k * 75) % 340);
      ctx.fillStyle = C_ORANGE; ctx.beginPath(); ctx.arc(600, py, 8, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = C_CYAN;
      for (const ox of [-90, -30, 30, 90]) { ctx.beginPath(); ctx.arc(1300 + ox, py, 9, 0, Math.PI * 2); ctx.fill(); }
    }
    drawHudTag(600, 815, "0.56 um", C_ORANGE, 38);
    drawHudTag(1300, 815, "2.24 um", C_CYAN, 38);
  } else if (bid === "b12_raw_lowlight_grain") {
    drawPhone(960 + sx, 540 + sy, 760, 480, C_ORANGE, "#080C14");
    const seed = Math.floor(lt * 18) + 7;
    for (let i = 0; i < 240; i++) {
      const nx = 610 + ((i * 197 + seed * 53) % 680);
      const ny = 330 + ((i * 131 + seed * 89) % 410);
      ctx.fillStyle = (nx + ny) % 3 === 0 ? "rgba(255,90,54,0.65)" : "rgba(128,164,200,0.45)";
      ctx.fillRect(nx, ny, 12, 12);
    }
    drawHudTag(960, 865, "RAW 200MP LOW LIGHT = NOISE", C_ORANGE, 40);
  } else if (bid === "b13_wall_break_binning") {
    const br = easeOut((lt - 1.2) / 0.65), gap = br * 360;
    ctx.fillStyle = C_PANEL_ALERT; ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 6;
    roundRect(320 - gap, 280, 635, 520, 16); ctx.fill(); ctx.stroke();
    roundRect(965 + gap, 280, 635, 520, 16); ctx.fill(); ctx.stroke();
    if (br > 0.15) drawChip(960, 540, 240 * br, 0, lt, "BINNING");
  } else if (bid === "b14_shutter_16_to_1_fuse") {
    const m = easeIO((lt - 0.5) / 2.2);
    drawLens(500, 540, 230, C_ORANGE, Math.max(0, 1 - lt * 1.4));
    for (let r = 0; r < 4; r++) for (let c = 0; c < 4; c++) {
      const px = (385 + c * 60) + ((1295 + c * 32) - (385 + c * 60)) * m;
      const py = (425 + r * 60) + ((475 + r * 32) - (425 + r * 60)) * m;
      ctx.fillStyle = lerpHex(C_ORANGE, C_CYAN, m);
      ctx.strokeStyle = C_WHITE; ctx.lineWidth = 2;
      roundRect(px, py, 50, 50, 8); ctx.fill(); ctx.stroke();
    }
    const box = 170 + m * 25;
    ctx.fillStyle = C_PANEL_CYAN; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 7;
    roundRect(1360 - box, 540 - box, box * 2, box * 2, 32); ctx.fill(); ctx.stroke();
    drawText("16 -> 1", 1360, 540, 70, C_WHITE);
  } else if (bid === "b15_16_buckets_to_1_glow") {
    drawBucket(560, 560, 260, 240, 0.35, C_ORANGE);
    ctx.strokeStyle = C_CYAN; ctx.lineWidth = 10;
    ctx.beginPath(); ctx.moveTo(740, 560); ctx.lineTo(1080, 560); ctx.stroke();
    ctx.fillStyle = C_CYAN; ctx.beginPath(); ctx.moveTo(1080, 534); ctx.lineTo(1125, 560); ctx.lineTo(1080, 586); ctx.fill();
    drawBucket(1360, 560, 340, 300, 0.35 + easeIO(p) * 0.58, C_CYAN);
    drawHudTag(1360, 790, "SUPER PIXEL", C_CYAN, 40);
  } else if (bid === "b16_200_div_16_math") {
    drawText("200", 520, 540, 148, C_ORANGE);
    drawText("/", 760, 540, 120, C_MUTED);
    drawText("16", 950, 540, 148, C_CYAN);
    drawText("=", 1140, 540, 120, C_WHITE);
    drawHudTag(1450, 540, "12.5 MP", C_CYAN, 74 * Math.max(0.3, easeBack(lt / 0.35)));
  } else if (bid === "b17_box_vs_inside_split") {
    drawIsoBox(540, 560, 340, 400, 0);
    drawHudTag(540, 590, "200MP", C_ORANGE, 56);
    ctx.strokeStyle = C_STROKE; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(960, 180); ctx.lineTo(960, 900); ctx.stroke();
    drawPhone(1380, 560, 320, 600, C_CYAN);
    drawChip(1380, 540, 190, 0, lt, "12.5MP");
  } else if (bid === "b18_factory_money_burn") {
    drawChip(1260, 540, 280, 0.75, lt, "200MP", "R&D");
    for (let k = 0; k < 8; k++) {
      const cyc = (lt * 1.1 + k * 0.14) % 1.0;
      const bx = 420 + cyc * 660, by = 540 - Math.sin(cyc * Math.PI) * 90;
      ctx.fillStyle = C_PANEL_ALERT; ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 3;
      roundRect(bx - 48, by - 26, 96, 52, 8); ctx.fill(); ctx.stroke();
      drawText("Rs.", bx, by, 28, C_ORANGE);
    }
    drawHudTag(600, 780, "CRORES SPENT ?", C_ORANGE, 44);
  } else if (bid === "b19_brain_glitch_nodes") {
    const gl = Math.floor(lt * 6) % 3 === 0 ? Math.sin(lt * 45) * 10 : 0;
    drawBrain(960, 520, 1.55, gl, C_CYAN);
    drawRipple(1110, 440, lt, 45, C_ORANGE);
    ctx.fillStyle = C_ORANGE; ctx.beginPath(); ctx.arc(1110, 440, 20, 0, Math.PI * 2); ctx.fill();
    drawHudTag(960, 845, "BIG NUMBER BIAS", C_ORANGE, 46);
  } else if (bid === "b20_bias_balance_scale") {
    const tilt = easeIO(clamp(lt / 1.4)) * 0.34, cx = 960, cy = 560;
    ctx.fillStyle = C_STROKE; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(cx - 40, cy + 220); ctx.lineTo(cx + 40, cy + 220); ctx.lineTo(cx, cy + 10); ctx.closePath(); ctx.fill(); ctx.stroke();
    const dx = Math.cos(tilt) * 380, dy = Math.sin(tilt) * 380;
    ctx.strokeStyle = C_CYAN; ctx.lineWidth = 12;
    ctx.beginPath(); ctx.moveTo(cx - dx, cy - dy); ctx.lineTo(cx + dx, cy + dy); ctx.stroke();
    drawHudTag(cx - dx, cy - dy - 55, "12 MP", C_CYAN, 46);
    drawHudTag(cx + dx, cy + dy - 65, "200 MP", C_ORANGE, 62);
  } else if (bid === "b21_big_lens_vs_200_tag") {
    drawLens(640, 540, 250, C_CYAN, 0);
    drawHudTag(640, 865, "BIG SENSOR + LENS", C_CYAN, 38);
    drawText(">", 1040, 540, 120, C_CYAN);
    drawHudTag(1380, 540, "200MP STICKER", C_ORANGE, 40);
  } else if (bid === "b22_zoom_into_display") {
    const z = easeIO(p);
    drawPhone(960, 540, 360 + z * 160, 680 + z * 120, z > 0.5 ? C_ORANGE : C_CYAN);
    const ly = 240 + ((lt * 320) % 600);
    ctx.strokeStyle = C_CYAN; ctx.lineWidth = 6;
    ctx.beginPath(); ctx.moveTo(740, ly); ctx.lineTo(1180, ly); ctx.stroke();
  } else if (bid === "b23_6000_nits_flare") {
    drawRipple(960, 540, lt, 190, C_ORANGE);
    drawPhone(960 + sx, 540 + sy, 340, 640, C_ORANGE, "#301612");
    drawText("6000", 960, 500, 112, C_WHITE);
    drawText("NITS", 960, 600, 56, C_ORANGE);
  } else if (bid === "b24_blazing_sun_halogen") {
    drawSun(560, 540, 115, lt, C_ORANGE);
    ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 6;
    for (let k = 0; k < 5; k++) {
      const rx = 760 + ((lt * 360 + k * 90) % 380);
      ctx.beginPath(); ctx.moveTo(rx, 460 + k * 40); ctx.lineTo(rx + 70, 460 + k * 40); ctx.stroke();
    }
    drawPhone(1340, 540, 320, 600, C_CYAN, "#142D41");
    ctx.fillStyle = "rgba(236,246,255,0.8)"; ctx.beginPath(); ctx.arc(1340, 540, 80, 0, Math.PI * 2); ctx.fill();
  } else if (bid === "b25_upi_qr_mirror_glare") {
    drawPhone(960, 540, 390, 720, C_ORANGE, "#0A121E");
    ctx.fillStyle = "rgba(0,229,255,0.25)";
    for (let r = 0; r < 5; r++) for (let c = 0; c < 5; c++) if ((r + c) % 2 === 0) ctx.fillRect(850 + c * 46, 390 + r * 46, 36, 36);
    const gl = ((lt * 260) % 480) - 240;
    ctx.fillStyle = "rgba(236,246,255,0.52)";
    ctx.beginPath(); ctx.moveTo(780 + gl, 200); ctx.lineTo(900 + gl, 200); ctx.lineTo(1080 + gl, 880); ctx.lineTo(960 + gl, 880); ctx.closePath(); ctx.fill();
    drawHudTag(1420, 540, "MIRROR GLARE", C_ORANGE, 42);
  } else if (bid === "b26_full_screen_blocked") {
    drawPhone(960, 540, 380, 700, C_ORANGE, "#D2E1F0");
    const sl = easeOut(lt / 0.4);
    ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 20; ctx.lineCap = "round";
    ctx.beginPath(); ctx.moveTo(810, 330); ctx.lineTo(810 + 300 * sl, 750); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(1110, 330); ctx.lineTo(1110 - 300 * sl, 750); ctx.stroke();
    drawHudTag(960, 940, "NEVER FULL SCREEN", C_ORANGE, 40);
  } else if (bid === "b27_dark_lab_chamber") {
    ctx.fillStyle = "rgba(5,9,18,0.96)"; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 4;
    roundRect(320, 200, 1280, 680, 28); ctx.fill(); ctx.stroke();
    drawPhone(640, 540, 280, 520, C_ORANGE, "#020408");
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 5;
    roundRect(1200, 460, 260, 160, 18); ctx.fill(); ctx.stroke();
    drawText("LUX LAB", 1330, 540, 36, C_CYAN);
    ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(785, 540); ctx.lineTo(1200, 540); ctx.stroke();
  } else if (bid === "b28_99_black_1pct_dot") {
    drawPhone(960, 540, 410, 760, C_ORANGE, "#020408");
    drawRipple(960, 540, lt, 38, C_ORANGE);
    for (const [rr, aa] of [[58, 0.22], [34, 0.48], [16, 1.0]]) {
      ctx.fillStyle = `rgba(236,246,255,${aa})`;
      ctx.beginPath(); ctx.arc(960, 540, rr, 0, Math.PI * 2); ctx.fill();
    }
    ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 5;
    ctx.beginPath(); ctx.moveTo(990, 540); ctx.lineTo(1300, 430); ctx.stroke();
    drawHudTag(1440, 410, "ONLY 1% DOT", C_ORANGE, 40);
    drawHudTag(460, 640, "99% BLACK", C_MUTED, 40);
  } else if (bid === "b29_power_pipe_to_dot_lux") {
    drawPhone(560, 540, 340, 640, C_ORANGE, "#020408");
    for (const [rr, aa] of [[55, 0.25], [22, 1.0]]) {
      ctx.fillStyle = `rgba(236,246,255,${aa})`;
      ctx.beginPath(); ctx.arc(560, 540, rr, 0, Math.PI * 2); ctx.fill();
    }
    ctx.fillStyle = C_ORANGE;
    for (let k = 0; k < 4; k++) {
      const a = k * Math.PI / 2 + 0.78, dist = 210 - ((lt * 220) % 180);
      ctx.beginPath(); ctx.arc(560 + Math.cos(a) * dist, 540 + Math.sin(a) * dist, 8, 0, Math.PI * 2); ctx.fill();
    }
    const f = easeOut(clamp(lt / 1.8));
    drawGauge(1340, 520, 225, f, C_ORANGE, `${Math.round(f * 6000)} NITS`, `${Math.min(2, lt * 0.5).toFixed(1)}s / 2.0s`);
  } else if (bid === "b30_sun_hits_white_screen") {
    drawSun(500, 420, 100, lt, C_ORANGE);
    drawPhone(1240, 540, 360, 660, C_ORANGE, "#EBF5FF");
    drawRipple(1240, 540, lt, 170, C_ORANGE);
  } else if (bid === "b31_oled_organic_burn") {
    const heat = easeOut(p);
    for (let r = 0; r < 6; r++) for (let c = 0; c < 8; c++) {
      ctx.fillStyle = lerpHex(C_CYAN, C_ORANGE, clamp(heat * 1.4 - (r + c) * 0.05));
      ctx.strokeStyle = "rgba(236,246,255,0.5)"; ctx.lineWidth = 2;
      roundRect(560 + c * 105, 240 + r * 105, 82, 82, 14); ctx.fill(); ctx.stroke();
    }
    drawHudTag(960, 920, "OLED THERMAL BURN RISK", C_ORANGE, 42);
  } else if (bid === "b32_thermal_clamp_1200") {
    const drop = easeOut(clamp(lt / 2.2)), nits = Math.round(6000 - drop * 4650);
    const col = nits < 2400 ? C_ORANGE : C_CYAN;
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_STROKE; ctx.lineWidth = 5;
    roundRect(340, 440, 1240, 100, 50); ctx.fill(); ctx.stroke();
    ctx.fillStyle = col;
    roundRect(348, 448, Math.max(70, 1224 * (nits / 6000)), 84, 42); ctx.fill();
    drawText(`${nits} NITS`, 960, 680, 122, col);
    drawHudTag(960, 310, "THERMAL CONTROLLER LOCK", C_ORANGE, 40);
  } else if (bid === "b33_heat_drop_to_800") {
    const drop = easeOut(clamp(lt / 2.0)), nits = Math.round(1250 - drop * 450);
    drawGauge(600, 530, 210, 0.55 + drop * 0.35, C_ORANGE, `${Math.round(38 + drop * 9)} C`, "HEAT");
    drawGauge(1320, 530, 210, nits / 6000, C_ORANGE, `${nits} NITS`, "SUNLIGHT");
  } else if (bid === "b34_refresh_wave_intro") {
    ctx.strokeStyle = C_CYAN; ctx.lineWidth = 8; ctx.beginPath();
    for (let x = 260; x <= 1660; x += 12) {
      const y = 540 + Math.sin(x * 0.025 - lt * 12) * 165;
      if (x === 260) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.stroke();
    drawHudTag(960, 820, "REFRESH RATE (Hz)", C_CYAN, 46);
  } else if (bid === "b35_60_vs_120_balls") {
    const cyc = (lt * 0.72) % 1.0, xs = 320 + cyc * 1280, xc = 320 + (Math.floor(cyc * 9) / 9) * 1280;
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 5;
    roundRect(290, 320, 1340, 100, 50); ctx.fill(); ctx.stroke();
    ctx.fillStyle = C_ORANGE; ctx.beginPath(); ctx.arc(xc, 370, 38, 0, Math.PI * 2); ctx.fill();
    drawHudTag(420, 250, "60 Hz", C_ORANGE, 38);
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 5;
    roundRect(290, 640, 1340, 100, 50); ctx.fill(); ctx.stroke();
    ctx.fillStyle = C_CYAN; ctx.beginPath(); ctx.arc(xs, 690, 38, 0, Math.PI * 2); ctx.fill();
    drawHudTag(420, 570, "120 Hz", C_CYAN, 38);
  } else if (bid === "b36_frame_gap_16_vs_8ms") {
    ctx.fillStyle = C_PANEL_ALERT; ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 5;
    roundRect(320, 310, 1280, 120, 20); ctx.fill(); ctx.stroke();
    ctx.fillStyle = C_ORANGE;
    for (let i = 0; i < 5; i++) ctx.fillRect(360 + i * 280, 322, 20, 96);
    drawHudTag(960, 240, "60Hz = 16.5 ms GAP", C_ORANGE, 40);
    ctx.fillStyle = C_PANEL_CYAN; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 5;
    roundRect(320, 640, 1280, 120, 20); ctx.fill(); ctx.stroke();
    ctx.fillStyle = C_CYAN;
    for (let i = 0; i < 10; i++) ctx.fillRect(360 + i * 136, 652, 18, 96);
    drawHudTag(960, 570, "120Hz = 8.3 ms (HALF)", C_CYAN, 40);
  } else if (bid === "b37_eye_smooth_tracking") {
    const ox = 960 + Math.sin(lt * 3) * 520;
    drawEye(960, 380, 1.25, 0, C_CYAN);
    ctx.strokeStyle = "rgba(0,229,255,0.45)"; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(960, 440); ctx.lineTo(ox, 700); ctx.stroke();
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 4;
    roundRect(380, 665, 1160, 70, 35); ctx.fill(); ctx.stroke();
    ctx.fillStyle = C_CYAN; ctx.beginPath(); ctx.arc(ox, 700, 32, 0, Math.PI * 2); ctx.fill();
  } else if (bid === "b38_biology_limit_wall") {
    drawEye(560, 540, 1.2, 0, C_CYAN);
    ctx.fillStyle = C_ORANGE; ctx.fillRect(950, 220, 26, 640);
    drawRipple(963, 540, lt, 70, C_ORANGE);
    drawHudTag(1340, 540, "BIOLOGY LIMIT", C_ORANGE, 46);
  } else if (bid === "b39_120_vs_144_1ms_twin") {
    const x = 320 + ((lt * 0.8) % 1.0) * 1280;
    drawHudTag(640, 340, "120Hz: 8.3 ms", C_CYAN, 48);
    drawHudTag(1280, 340, "144Hz: 6.9 ms", C_ORANGE, 48);
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_STROKE; ctx.lineWidth = 4;
    roundRect(290, 600, 1340, 90, 45); ctx.fill(); ctx.stroke();
    ctx.fillStyle = C_CYAN; ctx.beginPath(); ctx.arc(x, 645, 32, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "rgba(255,90,54,0.82)"; ctx.beginPath(); ctx.arc(x + 12, 645, 32, 0, Math.PI * 2); ctx.fill();
    drawHudTag(960, 815, "GAP = ~1 ms", C_ORANGE, 44);
  } else if (bid === "b40_eye_blink_300ms_bar") {
    drawEye(960, 340, 1.45, Math.max(0, (Math.sin(lt * 4.5) - 0.65) * 3), C_CYAN);
    ctx.fillStyle = C_CYAN; roundRect(320, 590, 1280, 75, 16); ctx.fill();
    drawText("1 BLINK = 300 ms", 960, 627, 38, C_BG);
    ctx.fillStyle = C_ORANGE; ctx.fillRect(320, 725, 16, 70);
    drawHudTag(580, 760, "1 ms (300X FASTER)", C_ORANGE, 36);
  } else if (bid === "b41_optic_nerve_overload") {
    drawEye(440, 540, 1.05, 0, C_CYAN);
    ctx.strokeStyle = C_CYAN; ctx.lineWidth = 10;
    ctx.beginPath(); ctx.moveTo(610, 540); ctx.lineTo(1180, 540); ctx.stroke();
    ctx.fillStyle = C_ORANGE;
    for (let k = 0; k < 6; k++) {
      const px = 640 + ((lt * 420 + k * 90) % 520);
      ctx.beginPath(); ctx.arc(px, 540, 10, 0, Math.PI * 2); ctx.fill();
    }
    drawBrain(1400, 540, 1.0, Math.sin(lt * 40) * 6);
  } else if (bid === "b42_hidden_os_settings") {
    drawPhone(960, 540, 380, 700, C_CYAN);
    ctx.strokeStyle = C_CYAN; ctx.lineWidth = 16; ctx.lineCap = "round";
    for (let i = 0; i < 8; i++) {
      const a = (i * 45 + lt * 60) * Math.PI / 180;
      ctx.beginPath(); ctx.moveTo(960 + Math.cos(a) * 55, 440 + Math.sin(a) * 55);
      ctx.lineTo(960 + Math.cos(a) * 88, 440 + Math.sin(a) * 88); ctx.stroke();
    }
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 8;
    ctx.beginPath(); ctx.arc(960, 440, 58, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    drawPadlock(960, 680, 1.1, C_ORANGE);
  } else if (bid === "b43_app_icons_60hz_locks") {
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 5;
    roundRect(350, 300, 260, 180, 34); ctx.fill(); ctx.stroke();
    ctx.fillStyle = C_ORANGE; ctx.beginPath(); ctx.moveTo(450, 345); ctx.lineTo(450, 435); ctx.lineTo(535, 390); ctx.closePath(); ctx.fill();
    ctx.fillStyle = C_PANEL; roundRect(850, 300, 220, 180, 44); ctx.fill(); ctx.stroke();
    ctx.strokeStyle = C_CYAN; ctx.lineWidth = 8; ctx.beginPath(); ctx.arc(960, 390, 45, 0, Math.PI * 2); ctx.stroke();
    ctx.fillStyle = C_PANEL; ctx.lineWidth = 5; roundRect(1310, 320, 260, 140, 55); ctx.fill(); ctx.stroke();
    ctx.strokeStyle = C_CYAN; ctx.lineWidth = 8;
    ctx.beginPath(); ctx.moveTo(1375, 390); ctx.lineTo(1425, 390); ctx.moveTo(1400, 365); ctx.lineTo(1400, 415); ctx.stroke();
    ctx.fillStyle = C_ORANGE; ctx.beginPath(); ctx.arc(1498, 388, 12, 0, Math.PI * 2); ctx.fill();
    [480, 960, 1440].forEach((cx, i) => {
      const lp = easeBack((lt - 0.8 - i * 0.45) / 0.3);
      if (lp > 0.05) drawPadlock(cx, 660, 1.15 * Math.min(1, lp), C_ORANGE);
    });
    drawHudTag(960, 860, "OS LOCKED: 60 / 90 Hz", C_ORANGE, 44);
  } else if (bid === "b44_car_300_vs_60_gate") {
    const rev = easeOut(lt / 1.1), brk = easeOut((lt - 1.5) / 0.8);
    const spd = clamp(rev * 0.96 - brk * 0.74, 0.16, 0.98);
    drawGauge(480, 540, 215, spd, brk > 0.2 ? C_ORANGE : C_CYAN, `${Math.round(spd * 300)} KM/H`, brk > 0.4 ? "LIMIT: 60" : "300 MAX");
    ctx.fillStyle = "#0E182A"; ctx.strokeStyle = C_STROKE; ctx.lineWidth = 2;
    ctx.fillRect(860, 740, 980, 120); ctx.strokeRect(860, 740, 980, 120);
    const dash = (lt * 290 * (1 - brk * 0.92)) % 150;
    ctx.fillStyle = C_CYAN;
    for (let i = 0; i < 7; i++) ctx.fillRect(880 + i * 150 - dash, 795, 75, 12);
    drawCar(830 + easeOut(lt / 1.8) * 200, 775, 0.95, lt * 15 * (1 - brk * 0.9));
    drawRipple(1650, 420, lt, 65, C_ORANGE);
    ctx.fillStyle = C_ORANGE; ctx.fillRect(1620, 460, 32, 300);
    drawHudTag(1665, 420, "60 CAP", C_ORANGE, 36);
  } else if (bid === "b45_phone_4k_grid_zoom") {
    drawPhone(960 + sx, 540 + sy, 360, 680, C_ORANGE);
    ctx.strokeStyle = "rgba(255,90,54,0.55)"; ctx.lineWidth = 2;
    for (let r = 0; r < 10; r++) for (let c = 0; c < 5; c++) ctx.strokeRect(820 + c * 56, 260 + r * 56, 48, 48);
    drawHudTag(960, 540, "2K / 4K", C_ORANGE, 56);
    drawHudTag(1400, 540, "6.5 INCH", C_CYAN, 40);
  } else if (bid === "b46_12inch_eye_cone_400ppi") {
    drawEye(400, 540, 1.15, 0, C_CYAN);
    ctx.fillStyle = "rgba(0,229,255,0.11)"; ctx.strokeStyle = "rgba(0,229,255,0.6)"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(565, 540); ctx.lineTo(1320, 320); ctx.lineTo(1320, 760); ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.strokeStyle = C_CYAN; ctx.lineWidth = 8;
    ctx.beginPath(); ctx.moveTo(590, 540); ctx.lineTo(590 + 680 * easeOut(lt / 0.6), 540); ctx.stroke();
    drawHudTag(930, 475, "12 INCH (30 CM)", C_CYAN, 34);
    drawPhone(1440, 540, 240, 460, C_CYAN);
    drawHudTag(1440, 835, "1080p = 400 PPI", C_CYAN, 36);
  } else if (bid === "b47_retina_resolution_cap") {
    drawEye(640, 540, 1.3, 0, C_CYAN);
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 8;
    ctx.beginPath(); ctx.arc(1280, 540, 200, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "rgba(0,229,255,0.55)";
    for (let r = 0; r < 6; r++) for (let c = 0; c < 6; c++) ctx.fillRect(1160 + c * 40, 420 + r * 40, 34, 34);
    drawHudTag(1280, 825, "RETINA LIMIT", C_CYAN, 40);
  } else if (bid === "b48_1080p_vs_4k_identical") {
    drawPhone(580, 540, 310, 590, C_CYAN);
    drawHudTag(580, 540, "1080p", C_CYAN, 50);
    drawText("=", 960, 540, 130, C_WHITE);
    drawPhone(1340, 540, 310, 590, C_ORANGE);
    drawHudTag(1340, 540, "4K", C_ORANGE, 50);
  } else if (bid === "b49_xray_behind_screen_gpu") {
    drawPhone(960, 540, 440, 800, C_CYAN, "#08101C");
    drawChip(960, 540, 260, easeOut(p) * 0.7, lt, "GPU", "SILICON");
  } else if (bid === "b50_4x_pixel_flood_chip") {
    drawChip(1280, 540, 300, 0.85, lt, "4X PIXELS", "LOAD");
    for (let lane = 0; lane < 4; lane++) {
      const ly = 330 + lane * 140;
      ctx.strokeStyle = "rgba(255,90,54,0.45)"; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(320, ly); ctx.lineTo(1080, 540); ctx.stroke();
      ctx.fillStyle = C_ORANGE;
      for (let k = 0; k < 3; k++) {
        const u = (lt * 1.1 + k * 0.33 + lane * 0.1) % 1.0;
        roundRect(340 + u * 730 - 18, ly + (540 - ly) * u - 18, 36, 36, 6); ctx.fill();
      }
    }
  } else if (bid === "b51_invisible_4x_load_gauge") {
    drawEye(560, 520, 1.2, 0, C_CYAN);
    drawHudTag(560, 740, "EYE: 0% DIFF", C_CYAN, 38);
    drawGauge(1340, 520, 225, 0.75 + 0.22 * easeOut(p), C_ORANGE, "400%", "GPU WORKLOAD");
  } else if (bid === "b52_heat_ripples_battery_drop") {
    drawChip(520, 540, 290, 0.95, lt, "GPU", "HEAT");
    const sh = (lt * 190) % 90;
    ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 12;
    ctx.beginPath(); ctx.moveTo(740, 540); ctx.lineTo(1050, 540); ctx.stroke();
    ctx.fillStyle = C_CYAN;
    for (let k = 0; k < 3; k++) {
      const ax = 770 + k * 90 + sh / 2;
      ctx.beginPath(); ctx.moveTo(ax, 516); ctx.lineTo(ax + 32, 540); ctx.lineTo(ax, 564); ctx.closePath(); ctx.fill();
    }
    drawBattery(1380, 540, 460, 215, 100 - easeOut(p) * 30, C_ORANGE);
    drawHudTag(1380, 745, "-20% TO 30% / DAY", C_ORANGE, 38);
  } else if (bid === "b53_daily_charge_cycle_loop") {
    const pct = 25 + Math.abs(Math.sin(lt * 2.5)) * 70;
    drawBattery(960, 520, 500, 230, pct, pct < 45 ? C_ORANGE : C_CYAN);
    const a = (lt * 2.1);
    ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 8;
    ctx.beginPath(); ctx.arc(960, 520, 310, a, a + 2.2); ctx.stroke();
    ctx.strokeStyle = C_CYAN;
    ctx.beginPath(); ctx.arc(960, 520, 310, a + Math.PI, a + Math.PI + 2.2); ctx.stroke();
    drawHudTag(960, 860, "EXTRA CHARGE CYCLES", C_ORANGE, 40);
  } else if (bid === "b54_lithium_cell_fracture") {
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 6;
    roundRect(420, 260, 1080, 560, 34); ctx.fill(); ctx.stroke();
    for (let k = 0; k < 16; k++) {
      const ix = 500 + (k % 8) * 120 + Math.sin(lt * 5 + k) * 18;
      const iy = 390 + Math.floor(k / 8) * 260 + Math.cos(lt * 4 + k) * 18;
      ctx.fillStyle = k < p * 18 ? C_ORANGE : C_CYAN; ctx.strokeStyle = C_WHITE; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(ix, iy, 24, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    }
    if (p > 0.3) {
      ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 10;
      ctx.beginPath(); ctx.moveTo(680, 280); ctx.lineTo(880, 520); ctx.lineTo(820, 560); ctx.lineTo(1120, 800); ctx.stroke();
    }
    drawHudTag(960, 900, "LITHIUM CHEMICAL BREAKDOWN", C_ORANGE, 38);
  } else if (bid === "b55_4yr_bar_snaps_2yr") {
    const snap = easeOut((lt - 1.2) / 0.5);
    ctx.fillStyle = C_CYAN; roundRect(360, 480, 595, 105, 18); ctx.fill();
    drawText("2 YEARS", 655, 532, 44, C_BG);
    const dx = snap * 30, dy = snap * 145;
    ctx.fillStyle = C_PANEL_ALERT; ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 5;
    roundRect(965 + dx, 480 + dy, 595, 105, 18); ctx.fill(); ctx.stroke();
    drawText("DEAD", 1260 + dx, 532 + dy, 44, C_ORANGE);
  } else if (bid === "b56_os_voltage_throttle_clock") {
    const dr = easeOut(p);
    drawBattery(560, 540, 380, 185, 76 - dr * 12, C_ORANGE);
    ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 10;
    ctx.beginPath(); ctx.moveTo(790, 540); ctx.lineTo(1030, 540); ctx.stroke();
    drawGauge(1340, 530, 220, 0.90 - dr * 0.62, C_ORANGE, `${(3.2 - dr * 2.1).toFixed(1)} GHz`, "OS THROTTLING");
  } else if (bid === "b57_slow_phone_lag_spinner") {
    drawPhone(960, 540, 360, 680, C_ORANGE);
    const sa = (Math.floor(lt * 5) * 45) * Math.PI / 180;
    ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 16; ctx.lineCap = "round";
    ctx.beginPath(); ctx.arc(960, 520, 80, sa, sa + 3.8); ctx.stroke();
    drawHudTag(960, 700, "LAG / SLOW", C_ORANGE, 40);
  } else if (bid === "b58_upgrade_conveyor_loop") {
    const cx = 960, cy = 540, R = 275;
    ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 8;
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();
    const a = lt * 1.4;
    ctx.fillStyle = C_CYAN;
    ctx.beginPath(); ctx.arc(cx + Math.cos(a) * R, cy + Math.sin(a) * R, 18, 0, Math.PI * 2); ctx.fill();
    drawHudTag(cx, cy - R, "BIG SPECS", C_CYAN, 36);
    drawHudTag(cx + R + 70, cy, "HEAT", C_ORANGE, 36);
    drawHudTag(cx, cy + R, "BATTERY DRAIN", C_ORANGE, 36);
    drawHudTag(cx - R - 75, cy, "BUY NEW", C_ORANGE, 36);
  } else if (bid === "b59_devices_specs_scanner") {
    drawPhone(520, 560, 210, 400, C_CYAN);
    ctx.fillStyle = C_PANEL; ctx.strokeStyle = C_CYAN; ctx.lineWidth = 6;
    roundRect(760, 400, 400, 250, 18); ctx.fill(); ctx.stroke();
    ctx.fillStyle = C_STROKE;
    ctx.beginPath(); ctx.moveTo(710, 660); ctx.lineTo(1210, 660); ctx.lineTo(1250, 705); ctx.lineTo(670, 705); ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle = C_PANEL; roundRect(1365, 445, 130, 170, 34); ctx.fill(); ctx.stroke();
    ctx.fillStyle = C_STROKE; ctx.fillRect(1400, 365, 60, 80); ctx.fillRect(1400, 615, 60, 80);
    const sxScan = 360 + ((lt * 340) % 1200);
    ctx.strokeStyle = C_CYAN; ctx.lineWidth = 6;
    ctx.beginPath(); ctx.moveTo(sxScan, 260); ctx.lineTo(sxScan, 820); ctx.stroke();
  } else if (bid === "b60_biology_vs_2sec_lab") {
    drawEye(560, 490, 1.15, 0, C_CYAN);
    drawHudTag(560, 710, "REAL PHYSICS", C_CYAN, 42);
    ctx.strokeStyle = C_STROKE; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(960, 220); ctx.lineTo(960, 860); ctx.stroke();
    drawRipple(1360, 490, lt, 60, C_ORANGE);
    ctx.fillStyle = C_WHITE; ctx.strokeStyle = C_ORANGE; ctx.lineWidth = 6;
    ctx.beginPath(); ctx.arc(1360, 490, 30, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    drawHudTag(1360, 710, "2 SEC LAB TEST", C_ORANGE, 42);
  } else {
    drawChip(960, 490, 310 * Math.min(1, easeBack(lt / 0.45)), 0, lt, "SILICON", "LOGIC");
    drawHudTag(960, 815, "EFFICIENT ENGINEERING", C_CYAN, 42);
  }
};
window.renderAt(0);
</script>
</body>
</html>
"""


def render_worker(args):
    wid, start_f, end_f, html_path, seg_mp4, log_path = args
    with open(log_path, "wb") as logf:
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(FPS),
            "-i", "-",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            seg_mp4,
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=logf)

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu-sandbox",
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                ],
            )
            page = browser.new_page(viewport={"width": W, "height": H})
            page.goto(f"file://{html_path}", wait_until="load")
            cdp = page.context.new_cdp_session(page)

            total = max(1, end_f - start_f)
            for idx, f in enumerate(range(start_f, end_f)):
                t = f / float(FPS)
                page.evaluate(f"window.renderAt({t:.4f})")
                shot = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 90})
                proc.stdin.write(base64.b64decode(shot["data"]))
                if idx % 300 == 0:
                    print(f"[Worker {wid}] {idx}/{total} ({100.0 * idx / total:.0f}%)", flush=True)

            browser.close()

        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"Worker {wid} ffmpeg failed with code {ret}")
    return seg_mp4


def main():
    t0 = time.time()
    total_frames = int(math.ceil(TOTAL_DUR * FPS))
    print(f"Silicon Logic V2 | {TOTAL_DUR:.2f}s ({total_frames} frames @ {FPS}fps) | Workers: {NUM_WORKERS}", flush=True)

    work_dir = tempfile.mkdtemp(prefix="sl_v2_gh_")
    html_path = os.path.join(work_dir, "scene.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(HTML_DOC)

    chunk = math.ceil(total_frames / NUM_WORKERS)
    tasks = []
    for w in range(NUM_WORKERS):
        sf = w * chunk
        ef = min(total_frames, (w + 1) * chunk)
        if sf < ef:
            tasks.append((
                w, sf, ef, html_path,
                os.path.join(work_dir, f"seg_{w}.mp4"),
                os.path.join(work_dir, f"ffmpeg_{w}.log"),
            ))

    with mp.Pool(processes=len(tasks)) as pool:
        segs = pool.map(render_worker, tasks)

    concat_txt = os.path.join(work_dir, "concat.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for s in segs:
            f.write(f"file '{s}'\n")

    concat_log = os.path.join(work_dir, "concat.log")
    with open(concat_log, "wb") as logf:
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", concat_txt,
            "-c:v", "copy", "-movflags", "+faststart",
            OUTPUT_MP4,
        ], check=True, stderr=logf)

    shutil.rmtree(work_dir, ignore_errors=True)
    dur_out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", OUTPUT_MP4,
    ]).decode().strip()
    print(f"DONE | Output: {OUTPUT_MP4} | Duration: {float(dur_out):.2f}s | Elapsed: {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
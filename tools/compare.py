#!/usr/bin/env python3
"""
Banyo golden grid — Python reference for transform() parity checks.

Usage:
  python tools/compare.py --record              # baseline (all cells)
  python tools/compare.py --check               # compare + write diff-report.md
  python tools/compare.py --record --only bw-prints
"""

from __future__ import annotations

import argparse
import json
import math
import os
from datetime import datetime, timezone
from typing import Dict, List, Tuple

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLDEN_PATH = os.path.join(ROOT, "tools", "golden", "golden.json")
DIFF_REPORT_PATH = os.path.join(ROOT, "tools", "golden", "diff-report.md")
EPS = 1e-5

STOCKS = [
    "PORTRA160", "PORTRA400", "PORTRA800", "GOLD200", "EKTAR100",
    "SUPERIA400", "PRO400H", "CINESTILL800T", "VISION3_250D", "VISION3_500T",
    "VELVIA50", "PROVIA100F", "EKTACHROME100", "KODACHROME64",
    "TRIX400", "HP5", "TMAX400",
]
BW_STOCKS = {"TRIX400", "HP5", "TMAX400"}

PRINTS = [
    "PNONE", "KODAK2383", "KODAK2393", "FUJI3513",
    "BLEACHBYPASS", "VINTAGE", "TEALORANGE",
]

REC709 = 0
PNONE = 0
KODAK2383 = 1
KODAK2393 = 2
FUJI3513 = 3
BLEACHBYPASS = 4
VINTAGE = 5
TEALORANGE = 6

# Set False after P2 (B&W uses apply_print)
LEGACY_BW_PRINT = False

# --- CST matrisleri (Banyo.dctl ile ayni sabitler) ---
M_DWG_TO_709 = np.array([[1.89861490, -0.79217618, -0.10643872],
                         [-0.16894879, 1.48897575, -0.32002697],
                         [-0.12153916, -0.31567585, 1.43721501]])
M_P3_TO_709 = np.array([[1.22494018, -0.22494018, 0.0],
                        [-0.04205695, 1.04205695, 0.0],
                        [-0.01963755, -0.07863605, 1.09827360]])
M_709_TO_DWG = np.array([[0.56276746, 0.32351659, 0.11371596],
                         [0.07775464, 0.74957735, 0.17266802],
                         [0.06466920, 0.19199869, 0.74333211]])
M_709_TO_P3 = np.array([[0.82246197, 0.17753803, 0.0],
                        [0.03319420, 0.96680580, 0.0],
                        [0.01708263, 0.07239744, 0.91051993]])
M_CAT_D60 = np.array([[1.01737572, 0.02550613, 0.00422117],
                      [-0.00121541, 0.99427774, 0.00148081],
                      [-0.00192088, -0.00681176, 0.92405095]])
M_CAT_DCI = np.array([[0.96532374, -0.08120674, 0.00194699],
                      [0.00412502, 1.04056116, 0.00386948],
                      [-0.00242921, -0.01340066, 0.87040933]])


def lin_to_dvint(L: float) -> float:
    A, B, C, M = 0.0075, 7.0, 0.07329248, 10.44426855
    LIN_CUT = 0.00262409
    if L > LIN_CUT:
        return (math.log2(L + A) + B) * C
    return L * M


def lin_to_srgb(x: float) -> float:
    x = max(0.0, x)
    if x <= 0.0031308:
        return x * 12.92
    return 1.055 * x ** (1.0 / 2.4) - 0.055


def disp_to_scene(D: float) -> float:
    # BT.2087 ters OOTF: display-linear -> scene-linear
    return rec709_to_lin(max(0.0, D) ** (1.0 / 2.4))


# %18 display luma -> modelin 0.18 sahne grisi: 0.18 / disp_to_scene(0.18)
IN_SCENE_ANCHOR = 0.72134


def encode_output(c: np.ndarray, gamut: str, gam: str, wp: str) -> np.ndarray:
    if gamut == "REC709" and gam == "G24" and wp == "D65":
        return c.copy()
    l = np.maximum(0.0, c) ** 2.4
    if wp == "D60":
        l = M_CAT_D60 @ l
    elif wp == "DCI":
        l = M_CAT_DCI @ l
    if gamut == "DWG":
        l = M_709_TO_DWG @ l
    elif gamut == "P3D65":
        l = M_709_TO_P3 @ l
    if gam == "LINEAR":
        return l
    if gam == "DVINT":
        return np.array([lin_to_dvint(max(0.0, v)) for v in l])
    if gam == "SRGB":
        return np.array([lin_to_srgb(v) for v in l])
    ig = (1.0 / 2.6) if gam == "G26" else (1.0 / 2.4)
    return np.maximum(0.0, l) ** ig


def clampf01(x: float) -> float:
    return max(0.0, min(1.0, x))


def lerpf(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def luma709(c: np.ndarray) -> float:
    return float(c[0] * 0.2126 + c[1] * 0.7152 + c[2] * 0.0722)


def rec709_to_lin(x: float) -> float:
    x = max(0.0, x)
    if x < 0.081:
        return x / 4.5
    return ((x + 0.099) / 1.099) ** (1.0 / 0.45)


def srgb_to_lin(x: float) -> float:
    x = max(0.0, x)
    if x <= 0.04045:
        return x / 12.92
    return ((x + 0.055) / 1.055) ** 2.4


def smoothstep_f(a: float, b: float, x: float) -> float:
    t = clampf01((x - a) / max(1e-6, b - a))
    return t * t * (3.0 - 2.0 * t)


def smootherstep_f(a: float, b: float, x: float) -> float:
    t = clampf01((x - a) / max(1e-6, b - a))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def naka(E: float, k: float, n: float) -> float:
    en = max(E, 0.0) ** n
    kn = max(k, 1e-6) ** n
    return en / (en + kn + 1e-8)


def contrast_pivot(x: float, c: float) -> float:
    if x < 0.5:
        return 0.5 * max(0.0, 2.0 * x) ** c
    return 1.0 - 0.5 * max(0.0, 2.0 * (1.0 - x)) ** c


def contrast_pivot_p(x: float, c: float, P: float) -> float:
    P = max(0.01, min(0.99, P))
    if x < P:
        return P * max(0.0, x / P) ** c
    return 1.0 - (1.0 - P) * max(0.0, (1.0 - x) / (1.0 - P)) ** c


def lin_to_cineon(l: float) -> float:
    b = 0.010797752
    code = 685.0 + 300.0 * math.log10(max(1e-10, l * (1.0 - b) + b))
    return code / 1023.0


def soft_shoulder(x: float, knee: float) -> float:
    if x <= knee:
        return max(0.0, x)
    r = 1.0 - knee
    return knee + r * (1.0 - math.exp(-(x - knee) / r))


def shadow_lift_v(x: float, amount: float, w: float) -> float:
    if amount <= 0.0:
        return x
    sg = 1.0 / (1.0 + amount * 0.9)
    return lerpf(x, max(0.0, x) ** sg, w)


def lgg(x: float, lift: float, gamma: float, gain: float) -> float:
    x = x + lift * (1.0 - x)
    x = x * gain
    x = max(0.0, x) ** (1.0 / max(0.01, gamma))
    return x


def chroma_rolloff(c: np.ndarray, amount: float) -> np.ndarray:
    if amount <= 0.0:
        return c.copy()
    L = luma709(c)
    dev = c - L
    m = max(abs(dev[0]), abs(dev[1]), abs(dev[2]))
    if m < 1e-5:
        return c.copy()
    reduce = amount * smoothstep_f(0.08, 0.55, m)
    scale = 1.0 - reduce * 0.85
    return np.array([L + dev[0] * scale, L + dev[1] * scale, L + dev[2] * scale])


def apply_print(c: np.ndarray, look: int, strength: float) -> np.ndarray:
    if look == PNONE or strength <= 0.0:
        return c.copy()
    pc, msat, hdes, blk = 1.22, 0.18, 0.30, 0.0
    sTint = np.array([-0.030, 0.000, 0.025])
    hTint = np.array([0.080, 0.020, -0.060])
    if look == KODAK2393:
        pc, msat, hdes = 1.35, 0.28, 0.18
        sTint = np.array([-0.020, 0.000, 0.018])
        hTint = np.array([0.070, 0.020, -0.050])
    elif look == FUJI3513:
        pc, msat, hdes = 1.20, 0.10, 0.38
        sTint = np.array([-0.020, 0.035, 0.030])
        hTint = np.array([0.020, 0.050, -0.020])
    elif look == BLEACHBYPASS:
        pc, msat, hdes = 1.55, -0.60, 0.55
        sTint = np.array([0.000, 0.000, 0.008])
        hTint = np.array([0.020, 0.020, 0.020])
    elif look == VINTAGE:
        pc, msat, hdes, blk = 0.80, -0.20, 0.25, 0.100
        sTint = np.array([0.060, 0.040, 0.000])
        hTint = np.array([0.050, 0.020, -0.040])
    elif look == TEALORANGE:
        pc, msat, hdes = 1.25, 0.14, 0.18
        sTint = np.array([-0.070, 0.000, 0.070])
        hTint = np.array([0.130, 0.040, -0.100])

    base = c.copy()
    p = blk + (1.0 - blk) * c
    L = luma709(p)
    sh = clampf01(1.0 - L * 1.4)
    hg = clampf01((L - 0.25) * 1.5)
    p = np.array([contrast_pivot(p[0], pc), contrast_pivot(p[1], pc), contrast_pivot(p[2], pc)])
    Lm = luma709(p)
    sM = 1.0 + msat
    p = np.array([Lm + (p[0] - Lm) * sM, Lm + (p[1] - Lm) * sM, Lm + (p[2] - Lm) * sM])
    p = p + sTint * sh + hTint * hg
    Lh = luma709(p)
    hd = hg * hdes
    p = np.array([p[0] + (Lh - p[0]) * hd, p[1] + (Lh - p[1]) * hd, p[2] + (Lh - p[2]) * hd])
    return np.array([lerpf(base[i], p[i], strength) for i in range(3)])


def load_stock(stock: str):
    kR = kG = kB = 0.18
    nR, nG, nB = 2.20, 2.25, 2.30
    blackTint = np.array([0.015, 0.016, 0.016])
    sat_base = 1.0
    bleach = 0.6
    isBW = 0
    bwW = np.array([0.30, 0.59, 0.11])

    params = {
        "PORTRA160": (0.165, 0.180, 0.205, 2.00, 2.05, 2.10, [0.020, 0.018, 0.018], 0.95, 0.75),
        "PORTRA400": (0.160, 0.180, 0.208, 1.95, 2.00, 2.05, [0.024, 0.019, 0.020], 0.92, 0.85),
        "PORTRA800": (0.162, 0.180, 0.206, 2.05, 2.10, 2.15, [0.026, 0.020, 0.021], 0.96, 0.70),
        "GOLD200": (0.150, 0.175, 0.220, 2.10, 2.10, 2.00, [0.028, 0.020, 0.014], 1.10, 0.55),
        "EKTAR100": (0.180, 0.180, 0.176, 2.55, 2.60, 2.65, [0.010, 0.012, 0.012], 1.18, 0.45),
        "SUPERIA400": (0.182, 0.168, 0.190, 2.30, 2.45, 2.30, [0.016, 0.022, 0.018], 1.12, 0.55),
        "PRO400H": (0.186, 0.180, 0.184, 1.92, 2.00, 2.02, [0.016, 0.021, 0.021], 0.88, 0.95),
        "CINESTILL800T": (0.175, 0.185, 0.160, 2.10, 2.15, 2.00, [0.012, 0.020, 0.022], 1.05, 0.60),
        "VISION3_250D": (0.180, 0.180, 0.180, 2.20, 2.20, 2.22, [0.016, 0.016, 0.016], 1.00, 0.60),
        "VISION3_500T": (0.174, 0.180, 0.192, 2.10, 2.15, 2.20, [0.016, 0.018, 0.020], 0.98, 0.62),
        "VELVIA50": (0.180, 0.178, 0.176, 2.80, 2.90, 3.00, [0.008, 0.008, 0.008], 1.34, 0.40),
        "PROVIA100F": (0.180, 0.180, 0.180, 2.60, 2.65, 2.70, [0.010, 0.012, 0.012], 1.16, 0.42),
        "EKTACHROME100": (0.184, 0.180, 0.170, 2.60, 2.62, 2.68, [0.008, 0.012, 0.012], 1.18, 0.40),
        "KODACHROME64": (0.162, 0.180, 0.198, 2.55, 2.62, 2.78, [0.012, 0.012, 0.012], 1.14, 0.44),
    }
    bw_params = {
        "TRIX400": ([0.28, 0.62, 0.10], 2.55, 0.18, [0.018, 0.018, 0.018], 0.40),
        "HP5": ([0.31, 0.59, 0.10], 2.25, 0.18, [0.022, 0.022, 0.022], 0.50),
        "TMAX400": ([0.30, 0.60, 0.10], 2.75, 0.18, [0.014, 0.014, 0.014], 0.35),
    }

    if stock in params:
        kR, kG, kB, nR, nG, nB, bt, sat_base, bleach = params[stock]
        blackTint = np.array(bt)
    elif stock in bw_params:
        isBW = 1
        bwW, nR, kR, bt, bleach = bw_params[stock]
        bwW = np.array(bwW)
        blackTint = np.array(bt)

    return kR, kG, kB, nR, nG, nB, blackTint, sat_base, bleach, isBW, bwW


def bw_print_legacy(v: float, print_look: int, print_strength: float) -> float:
    if print_look == PNONE or print_strength <= 0.0:
        return v
    pc, blk = 1.22, 0.0
    if print_look == KODAK2393:
        pc = 1.35
    elif print_look == FUJI3513:
        pc = 1.20
    elif print_look == BLEACHBYPASS:
        pc = 1.55
    elif print_look == VINTAGE:
        pc, blk = 0.80, 0.10
    elif print_look == TEALORANGE:
        pc = 1.25
    pv = blk + (1.0 - blk) * v
    pv = contrast_pivot(pv, pc)
    return lerpf(v, pv, print_strength)


def transform(
    rgb: np.ndarray,
    stock: str,
    print_look: int,
    filmic_map: bool,
    exposure: float = 0.0,
    temp: float = 0.0,
    tint: float = 0.0,
    contrast: float = 0.8,
    contrast_pivot_pt: float = 0.5,
    shadow_detail: float = 0.4,
    saturation: float = 1.0,
    highlight_bleach: float = 1.0,
    highlight_recovery: float = 0.0,
    chroma_protect: float = 0.0,
    print_strength: float = 0.8,
    lift: float = 0.0,
    gamma: float = 1.0,
    gain: float = 1.0,
    mix_amount: float = 1.0,
    density: float = 0.0,
    neutral_balance: float = 1.0,
    print_shadow_preserve: float = 0.0,
    print_shadow_falloff: float = 0.15,
    input_gamut: str = "REC709",
    output_gamut: str = "REC709",
    output_gamma: str = "G24",
    out_wp: str = "D65",
    input_cs: str = "REC709D24",
) -> np.ndarray:
    orig = rgb.copy()
    if input_cs == "SRGB22":
        # sRGB EOTF -> BT.2087 ters OOTF -> sahne-lineer + anchor
        sl = np.array([disp_to_scene(srgb_to_lin(rgb[i])) * IN_SCENE_ANCHOR for i in range(3)])
    elif input_cs == "REC709OETF":
        # Ham OETF tersi (kamera-native sahne-encode), OOTF/anchor yok
        sl = np.array([rec709_to_lin(rgb[0]), rec709_to_lin(rgb[1]), rec709_to_lin(rgb[2])])
    else:  # REC709D24: EOTF 2.4 + ters OOTF = OETF tersi; + anchor
        sl = np.array([rec709_to_lin(rgb[i]) * IN_SCENE_ANCHOR for i in range(3)])

    if input_gamut == "DWG":
        sl = M_DWG_TO_709 @ sl
    elif input_gamut == "P3D65":
        sl = M_P3_TO_709 @ sl

    ev = 2.0 ** exposure
    inW = IN_SCENE_ANCHOR if input_cs in ("REC709D24", "SRGB22") else 1.0
    sl = np.maximum(0.0, sl * ev)

    rG = 1.0 + temp * 0.20 + tint * 0.10
    gG = 1.0 - tint * 0.20
    bG = 1.0 - temp * 0.20 + tint * 0.10
    wbY = 0.2126 * rG + 0.7152 * gG + 0.0722 * bG
    wbI = 1.0 / max(1e-4, wbY)
    sl = np.maximum(0.0, sl * np.array([rG, gG, bG]) * wbI)

    lin = sl.copy()
    if filmic_map:
        lin = np.array([lin_to_cineon(sl[0]), lin_to_cineon(sl[1]), lin_to_cineon(sl[2])]) ** 2.4

    fl = shadow_detail * 0.010
    lin = lin + fl

    kR, kG, kB, nR, nG, nB, blackTint, sat_base, bleach, isBW, bwW = load_stock(stock)
    # Neutral Balance (printer lights): k'lari yesil referansina cek
    kR = lerpf(kR, kG, neutral_balance)
    kB = lerpf(kB, kG, neutral_balance)
    knee = lerpf(0.82, 0.97, highlight_recovery)
    hbScale = 1.0 - 0.4 * highlight_recovery

    if isBW:
        E = float(np.dot(lin, bwW))
        v = naka(E, kR, nR)
        if highlight_recovery > 0.0:
            Ew = (lin_to_cineon(inW * ev) ** 2.4 if filmic_map else inW * ev) + shadow_detail * 0.010
            wV = naka(Ew, kR, nR)
            v *= lerpf(1.0, 1.0 / max(wV, 0.5), highlight_recovery * smoothstep_f(0.55, 0.95, v))
        v = shadow_lift_v(v, shadow_detail, 1.0 - smoothstep_f(0.0, 0.45, v))
        v = blackTint[0] + (1.0 - blackTint[0]) * v
        v = contrast_pivot_p(v, contrast, contrast_pivot_pt)
        if print_look != PNONE and print_strength > 0.0:
            vpre = v
            if LEGACY_BW_PRINT:
                v = bw_print_legacy(v, print_look, print_strength)
            else:
                bw = apply_print(np.array([v, v, v]), print_look, print_strength)
                v = bw[0]
            if print_shadow_preserve > 0.0:
                keep = 1.0 - smootherstep_f(print_shadow_preserve, print_shadow_preserve + print_shadow_falloff, vpre)
                v = lerpf(v, vpre, keep)
        hb = clampf01(smoothstep_f(0.38, 0.95, v) * bleach * highlight_bleach * hbScale)
        v = lerpf(v, 1.0, hb)
        v = lgg(v, lift, gamma, gain)
        v = clampf01(soft_shoulder(v, knee))
        outv = encode_output(np.array([v, v, v]), output_gamut, output_gamma, out_wp)
        return np.array([lerpf(orig[i], outv[i], mix_amount) for i in range(3)])

    c = np.array([naka(lin[0], kR, nR), naka(lin[1], kG, nG), naka(lin[2], kB, nB)])
    if highlight_recovery > 0.0:
        Ew = (lin_to_cineon(inW * ev) ** 2.4 if filmic_map else inW * ev) + shadow_detail * 0.010
        ws = np.array([naka(Ew, kR, nR), naka(Ew, kG, nG), naka(Ew, kB, nB)])
        for i in range(3):
            c[i] *= lerpf(1.0, 1.0 / max(ws[i], 0.5), highlight_recovery * smoothstep_f(0.55, 0.95, c[i]))
    sd_w = 1.0 - smoothstep_f(0.0, 0.45, luma709(c))
    c = np.array([shadow_lift_v(c[i], shadow_detail, sd_w) for i in range(3)])
    c = blackTint + (1.0 - blackTint) * c
    c = np.array([contrast_pivot_p(c[i], contrast, contrast_pivot_pt) for i in range(3)])

    satTotal = sat_base * saturation
    luma = luma709(c)
    c = luma + (c - luma) * satTotal

    if density > 0.0:
        chroma = max(0.0, float(np.max(c)) - float(np.min(c)))
        d = density * 0.35 * smoothstep_f(0.05, 0.60, chroma)
        c = c * (1.0 - d)

    luma2 = luma709(c)
    hb = clampf01(smoothstep_f(0.38, 0.95, luma2) * bleach * highlight_bleach * hbScale)
    pw = np.array([1.000, 0.985, 0.940])
    c = c + (pw - c) * hb

    cpre = c.copy()
    c = apply_print(c, print_look, print_strength)
    chroma_amt = chroma_protect
    if print_shadow_preserve > 0.0:
        keep = 1.0 - smootherstep_f(print_shadow_preserve, print_shadow_preserve + print_shadow_falloff, luma709(cpre))
        c = np.array([lerpf(c[i], cpre[i], keep) for i in range(3)])
        chroma_amt = min(1.0, chroma_protect + print_shadow_preserve * 0.6)
    c = chroma_rolloff(c, chroma_amt)
    c = np.array([lgg(c[i], lift, gamma, gain) for i in range(3)])
    c = np.array([soft_shoulder(c[i], knee) for i in range(3)])
    c = np.clip(c, 0.0, 1.0)
    c = encode_output(c, output_gamut, output_gamma, out_wp)
    return np.array([lerpf(orig[i], c[i], mix_amount) for i in range(3)])


def test_vectors() -> List[np.ndarray]:
    vecs: List[np.ndarray] = []
    vecs.append(np.array([0.0, 0.0, 0.0]))
    for t in [0.01, 0.015, 0.02, 0.018, 0.019, 0.021, 0.025, 0.03]:
        vecs.append(np.array([t, t * 0.95, t * 1.05]))
    vecs.append(np.array([0.18, 0.18, 0.18]))
    vecs.append(np.array([0.45, 0.44, 0.43]))
    vecs.append(np.array([0.72, 0.70, 0.68]))
    vecs.append(np.array([0.85, 0.82, 0.78]))
    vecs.append(np.array([0.95, 0.93, 0.90]))
    vecs.append(np.array([1.0, 1.0, 1.0]))
    for sup in [(1.2, 1.1, 1.0), (1.5, 1.3, 1.1), (2.0, 1.8, 1.5)]:
        vecs.append(np.array(sup))
    for ch in [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0),
               (0.9, 0.05, 0.05), (0.05, 0.9, 0.05), (0.05, 0.05, 0.9)]:
        vecs.append(np.array(ch))
    for y in [0.1, 0.3, 0.5, 0.7]:
        vecs.append(np.array([y, y, y]))
    vecs.append(np.array([0.12, 0.18, 0.28]))
    vecs.append(np.array([0.35, 0.22, 0.15]))
    while len(vecs) < 50:
        i = len(vecs)
        v = 0.05 + (i % 10) * 0.09
        vecs.append(np.array([v, v * 0.9, v * 1.1]))
    return vecs[:50]


def print_to_int(name: str) -> int:
    return PRINTS.index(name)


def cell_key(stock: str, print_name: str, filmic: str) -> Tuple[str, str, str]:
    return stock, print_name, filmic


def should_update_cell(stock: str, print_name: str, only: str | None) -> bool:
    if only is None:
        return True
    if only == "bw-prints":
        return stock in BW_STOCKS and print_name != "PNONE"
    return True


def run_grid(only: str | None = None) -> Dict:
    vecs = test_vectors()
    cells: Dict = {}
    for stock in STOCKS:
        cells[stock] = {}
        for print_name in PRINTS:
            if not should_update_cell(stock, print_name, only):
                continue
            cells[stock][print_name] = {}
            for filmic_name, filmic_on in [("filmic_on", True), ("filmic_off", False)]:
                entries = []
                for v in vecs:
                    out = transform(v, stock, print_to_int(print_name), filmic_on)
                    entries.append({
                        "in": [round(float(v[i]), 6) for i in range(3)],
                        "out": [round(float(out[i]), 8) for i in range(3)],
                    })
                cells[stock][print_name][filmic_name] = entries
    return cells


def merge_cells(existing: Dict, new_partial: Dict) -> Dict:
    for stock, prints in new_partial.items():
        if stock not in existing:
            existing[stock] = {}
        for print_name, filmics in prints.items():
            if print_name not in existing[stock]:
                existing[stock][print_name] = {}
            existing[stock][print_name].update(filmics)
    return existing


def cmd_record(only: str | None) -> None:
    os.makedirs(os.path.dirname(GOLDEN_PATH), exist_ok=True)
    partial = run_grid(only)
    if only and os.path.exists(GOLDEN_PATH):
        with open(GOLDEN_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        data["cells"] = merge_cells(data.get("cells", {}), partial)
        data["meta"]["updated_at"] = datetime.now(timezone.utc).isoformat()
        if only:
            data["meta"]["partial_record"] = only
    else:
        data = {
            "meta": {
                "version": "1.4.0",
                "input_cs": "REC709D24",
                "legacy_bw_print": LEGACY_BW_PRINT,
                "recorded_at": datetime.now(timezone.utc).isoformat(),
                "vector_count": 50,
                "stocks": len(STOCKS),
                "prints": len(PRINTS),
            },
            "cells": partial,
        }
    with open(GOLDEN_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    n_cells = sum(
        len(filmics)
        for prints in data["cells"].values()
        for filmics in prints.values()
    )
    print(f"[OK] recorded {n_cells} filmic slices -> {GOLDEN_PATH}")


def cmd_check() -> int:
    if not os.path.exists(GOLDEN_PATH):
        print("[!] golden.json missing — run --record first")
        return 1

    with open(GOLDEN_PATH, "r", encoding="utf-8") as f:
        golden = json.load(f)

    vecs = test_vectors()
    failures: List[str] = []
    lines = ["# Banyo Golden Diff Report", "", f"Generated: {datetime.now(timezone.utc).isoformat()}", ""]

    for stock in STOCKS:
        for print_name in PRINTS:
            for filmic_name, filmic_on in [("filmic_on", True), ("filmic_off", False)]:
                key = f"{stock}/{print_name}/{filmic_name}"
                try:
                    expected = golden["cells"][stock][print_name][filmic_name]
                except KeyError:
                    failures.append(f"{key}: missing in golden")
                    continue
                max_delta = 0.0
                for i, entry in enumerate(expected):
                    inp = np.array(entry["in"])
                    exp = np.array(entry["out"])
                    got = transform(inp, stock, print_to_int(print_name), filmic_on)
                    delta = float(np.max(np.abs(got - exp)))
                    max_delta = max(max_delta, delta)
                if max_delta > EPS:
                    failures.append(f"{key}: max_delta={max_delta:.2e}")
                    lines.append(f"- **FAIL** `{key}` max_delta={max_delta:.2e}")

    os.makedirs(os.path.dirname(DIFF_REPORT_PATH), exist_ok=True)
    if failures:
        lines.extend(["", f"**{len(failures)} cell(s) failed** (epsilon={EPS})", ""])
        with open(DIFF_REPORT_PATH, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print(f"[!] {len(failures)} failures — see {DIFF_REPORT_PATH}")
        for f in failures[:20]:
            print(f"    {f}")
        if len(failures) > 20:
            print(f"    ... and {len(failures) - 20} more")
        return 1

    lines.append("All cells passed.")
    with open(DIFF_REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"[OK] all cells within epsilon={EPS}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Banyo golden grid")
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--only", type=str, default=None, help="e.g. bw-prints")
    args = parser.parse_args()

    if args.record:
        cmd_record(args.only)
        return 0
    if args.check:
        return cmd_check()
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
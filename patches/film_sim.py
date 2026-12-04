"""
In-Camera Hardware 9x9x9 3D LUT Film Simulation Module for GH5S V2.5 (`program`-only).

Maps 4 under-used Photo Style slots directly onto the Venus Engine's built-in hardware
9x9x9 YCbCr 3D color LUT block (`0x069c88a8` + `0x061346dc` + `0x06135fe0` +
`0x061371d4` LiveView/Video + `0x061372b2` Still Photo JPEG):

  - `Portrait`   (PhotoStyle id=6) -> Slot 27: **Kodak Portra 400**
  - `Scenery`    (PhotoStyle id=5) -> Slot 28: **Fuji Classic Chrome**
  - `Vivid`      (PhotoStyle id=1) -> Slot 29: **Kodak Kodachrome 64**
  - `Cinelike V` (PhotoStyle id=12) -> Slot 30: **CineStill 800T**

Architecture & Safety:
  - Uses 4 stock empty slots (`id = 27..30`) already allocated in Panasonic's master ISP
    3D LUT table `0x069c88a8` — leaves ALL 22 stock Creative Control filters (`1..22`),
    all 4 stock Monochrome filters (`23..26`), and Standard/Natural/Cinelike D/V-Log L/
    HLG/Like709/Monochrome/L.Monochrome/L.Monochrome D 100% untouched!
  - Single 4-byte `bl` hook at `0x061347b0` (replacing `bl 0x06136ea0`): only activates
    when no Creative Control or Monochrome filter is already active (`r0 == 0`), checks
    `PhotoStyle = [r6, #8]`, stores `id = 27..30` into `[r4, #12]`, and tail-calls stock
    `0x06136ea0` with zero stack usage and full AAPCS compliance.
  - Bakes real 3D color film emulations into SOOC JPEGs + 60fps LiveView/EVF/LCD at
    native ISO 160 while keeping 14-bit `4080x2768` `.RW2` RAW completely clean.
  - Zero `postboot1` or `postboot2` edits; 100% testable in volatile RAM via USB.
"""
from __future__ import annotations

import math
import struct
from typing import Callable

from .asm import ThumbBuilder, thumb_bl
from .common import (
    G_CUSTOM_LUT_BASE,
    G_FILM_BANK_TBL_BASE,
    G_FILM_SIM_CODE_BASE,
    G_FILM_SIM_EXT_BASE,
    G_FILM_SIM_LUT_BASE,
    PatchSet,
)

MODULE = "film_sim"

# Verified stock V2.5 `program` addresses
ADDR_LUT_SELECT_BL = 0x061347B0       # stock: `bl 0x06136ea0` (0xF002 0xFB76)
FN_LUT_GET_H10 = 0x06136EA0           # stock lookup in 0x069c88a8[id] -> h10
ADDR_MASTER_LUT_TABLE = 0x069C88A8    # 12B/entry: {u32 id, u32 desc_ptr, u8 b8, u8 b9, u16 h10}

EV = (0, 16, 32, 48)
OD = (8, 24, 40, 56)


def _clamp01(v: float) -> float:
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


def _srgb_to_lin(c: float) -> float:
    c = _clamp01(c)
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _lin_to_srgb(c: float) -> float:
    c = _clamp01(c)
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _rgb_to_ycc_norm(r: float, g: float, b: float) -> tuple[float, float, float]:
    """Rec.709 normalized Y in [0,1], Cr in [-0.5,0.5], Cb in [-0.5,0.5]."""
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    cb = (b - y) / 1.8556
    cr = (r - y) / 1.5748
    return (y, cr, cb)


def _mat3(r: float, g: float, b: float, m: tuple[tuple[float, float, float], ...]) -> tuple[float, float, float]:
    return (
        max(0.0, m[0][0] * r + m[0][1] * g + m[0][2] * b),
        max(0.0, m[1][0] * r + m[1][1] * g + m[1][2] * b),
        max(0.0, m[2][0] * r + m[2][1] * g + m[2][2] * b),
    )


def _sat(r: float, g: float, b: float, s: float) -> tuple[float, float, float]:
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return (
        _clamp01(lum + (r - lum) * s),
        _clamp01(lum + (g - lum) * s),
        _clamp01(lum + (b - lum) * s),
    )


def _tone(r: float, g: float, b: float, *, contrast: float, lift: float, hi_roll: float) -> tuple[float, float, float]:
    out = []
    for x in (r, g, b):
        x = _clamp01(x)
        if contrast != 0.0:
            x = x - contrast * math.sin(2.0 * math.pi * x) / (2.0 * math.pi)
        if hi_roll > 0.0 and x > 0.70:
            hi = (x - 0.70) / 0.30
            x = x - hi_roll * (hi * hi) * 0.08
        if lift != 0.0:
            x = lift + (1.0 - lift) * x
        out.append(_clamp01(x))
    return (out[0], out[1], out[2])


def _split(
    r: float, g: float, b: float,
    sh: tuple[float, float, float], hi: tuple[float, float, float],
    sh_amt: float, hi_amt: float,
) -> tuple[float, float, float]:
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    # Photochemical D-max toe roll-off: taper shadow tint smoothly to 0 at Y=0 pure black
    toe = _clamp01(lum / 0.10)
    w_sh = toe * (_clamp01(1.0 - lum / 0.58) ** 1.7) * sh_amt
    w_hi = (_clamp01((lum - 0.42) / 0.58) ** 1.6) * hi_amt
    return (
        _clamp01(r + w_sh * (sh[0] - 0.5) + w_hi * (hi[0] - 0.5)),
        _clamp01(g + w_sh * (sh[1] - 0.5) + w_hi * (hi[1] - 0.5)),
        _clamp01(b + w_sh * (sh[2] - 0.5) + w_hi * (hi[2] - 0.5)),
    )


def _hue_sculpt(
    r: float, g: float, b: float,
    *, red_shift: float = 0.0, green_olive: float = 0.0, blue_cyan: float = 0.0,
    skin_warm: float = 0.0, yellow_gold: float = 0.0,
) -> tuple[float, float, float]:
    maxc = max(r, g, b)
    minc = min(r, g, b)
    chroma = maxc - minc + 1e-6
    w_r = _clamp01((r - max(g, b)) / chroma) * chroma
    w_g = _clamp01((g - max(r, b)) / chroma) * chroma
    w_b = _clamp01((b - max(r, g)) / chroma) * chroma
    w_skin = _clamp01((r - b) / chroma) * _clamp01((g - b) / chroma) * chroma
    w_yel = _clamp01((min(r, g) - b) / chroma) * chroma

    r2, g2, b2 = r, g, b
    if red_shift != 0.0:
        g2 += red_shift * 0.12 * w_r
        b2 -= red_shift * 0.06 * w_r
    if green_olive != 0.0:
        lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
        t = green_olive * w_g
        r2 += t * 0.20 * (lum - r2 + 0.22)
        g2 -= t * 0.18 * (g2 - lum)
        b2 -= t * 0.08 * w_g
    if blue_cyan != 0.0:
        g2 += blue_cyan * 0.18 * w_b
        b2 -= blue_cyan * 0.12 * w_b
    if skin_warm != 0.0:
        r2 += skin_warm * 0.09 * w_skin
        g2 += skin_warm * 0.03 * w_skin
        b2 -= skin_warm * 0.09 * w_skin
    if yellow_gold != 0.0:
        r2 += yellow_gold * 0.10 * w_yel
        g2 -= yellow_gold * 0.02 * w_yel
        b2 -= yellow_gold * 0.08 * w_yel
    return (_clamp01(r2), _clamp01(g2), _clamp01(b2))


def film_portra_400(r: float, g: float, b: float) -> tuple[float, float, float]:
    """Kodak Portra 400: warm golden skin & highlights, lifted silky shadows, olive greens."""
    lr, lg, lb = _srgb_to_lin(r) * 1.06, _srgb_to_lin(g) * 1.01, _srgb_to_lin(b) * 0.91
    lr, lg, lb = _mat3(lr, lg, lb, ((1.04, 0.03, -0.07), (-0.01, 0.99, 0.02), (-0.03, 0.06, 0.97)))
    r, g, b = _lin_to_srgb(lr), _lin_to_srgb(lg), _lin_to_srgb(lb)
    r, g, b = _sat(r, g, b, 0.90)
    r, g, b = _hue_sculpt(r, g, b, red_shift=0.22, green_olive=0.85, blue_cyan=0.30, skin_warm=0.80, yellow_gold=0.45)
    r, g, b = _tone(r, g, b, contrast=-0.08, lift=0.024, hi_roll=0.60)
    return _split(r, g, b, (0.47, 0.52, 0.54), (0.68, 0.57, 0.36), 0.10, 0.16)


def film_classic_chrome(r: float, g: float, b: float) -> tuple[float, float, float]:
    """Fuji Classic Chrome: muted documentary reds, steel-cyan blues, crisp S-curve contrast."""
    lr, lg, lb = _srgb_to_lin(r) * 0.99, _srgb_to_lin(g) * 1.00, _srgb_to_lin(b) * 0.96
    lr, lg, lb = _mat3(lr, lg, lb, ((0.98, 0.04, -0.02), (0.02, 0.94, 0.04), (-0.02, 0.09, 0.93)))
    r, g, b = _lin_to_srgb(lr), _lin_to_srgb(lg), _lin_to_srgb(lb)
    r, g, b = _sat(r, g, b, 0.72)
    r, g, b = _hue_sculpt(r, g, b, red_shift=-0.45, green_olive=0.95, blue_cyan=0.85, skin_warm=0.20)
    r, g, b = _tone(r, g, b, contrast=0.28, lift=0.014, hi_roll=0.35)
    return _split(r, g, b, (0.39, 0.49, 0.57), (0.58, 0.54, 0.42), 0.12, 0.10)


def film_kodachrome_64(r: float, g: float, b: float) -> tuple[float, float, float]:
    """Kodak Kodachrome 64: punchy slide-film contrast, rich crimson reds, warm golden yellows."""
    lr, lg, lb = _srgb_to_lin(r) * 1.08, _srgb_to_lin(g) * 1.00, _srgb_to_lin(b) * 0.89
    lr, lg, lb = _mat3(lr, lg, lb, ((1.07, -0.02, -0.05), (-0.02, 1.00, 0.02), (-0.04, 0.02, 1.02)))
    r, g, b = _lin_to_srgb(lr), _lin_to_srgb(lg), _lin_to_srgb(lb)
    r, g, b = _sat(r, g, b, 0.98)
    r, g, b = _hue_sculpt(r, g, b, red_shift=-0.30, green_olive=0.75, blue_cyan=-0.18, skin_warm=0.55, yellow_gold=0.75)
    r, g, b = _tone(r, g, b, contrast=0.20, lift=0.006, hi_roll=0.32)
    return _split(r, g, b, (0.44, 0.46, 0.54), (0.68, 0.55, 0.32), 0.10, 0.14)


def film_cinestill_800t(r: float, g: float, b: float) -> tuple[float, float, float]:
    """CineStill 800T: tungsten teal/blue shadows, cyan highlights, warm amber halation peaks."""
    lr, lg, lb = _srgb_to_lin(r) * 0.78, _srgb_to_lin(g) * 1.00, _srgb_to_lin(b) * 1.36
    lr, lg, lb = _mat3(lr, lg, lb, ((1.06, -0.05, -0.01), (-0.02, 1.00, 0.02), (-0.04, 0.07, 0.97)))
    r, g, b = _lin_to_srgb(lr), _lin_to_srgb(lg), _lin_to_srgb(lb)
    r, g, b = _sat(r, g, b, 1.04)
    r, g, b = _hue_sculpt(r, g, b, red_shift=-0.32, green_olive=0.45, blue_cyan=0.80, skin_warm=0.0)
    r, g, b = _tone(r, g, b, contrast=0.14, lift=0.016, hi_roll=0.38)
    return _split(r, g, b, (0.22, 0.56, 0.78), (0.72, 0.48, 0.34), 0.20, 0.12)


def film_fuji_eterna(r: float, g: float, b: float) -> tuple[float, float, float]:
    """Fuji ETERNA Cinema: 35mm motion-picture low contrast, soft highlight roll-off, muted cinema chroma."""
    lr, lg, lb = _srgb_to_lin(r) * 0.99, _srgb_to_lin(g) * 1.00, _srgb_to_lin(b) * 0.98
    lr, lg, lb = _mat3(lr, lg, lb, ((0.99, 0.03, -0.02), (0.01, 0.96, 0.03), (-0.02, 0.06, 0.96)))
    r, g, b = _lin_to_srgb(lr), _lin_to_srgb(lg), _lin_to_srgb(lb)
    r, g, b = _sat(r, g, b, 0.76)
    r, g, b = _hue_sculpt(r, g, b, red_shift=-0.18, green_olive=0.68, blue_cyan=0.45, skin_warm=0.35, yellow_gold=0.20)
    r, g, b = _tone(r, g, b, contrast=-0.16, lift=0.022, hi_roll=0.72)
    return _split(r, g, b, (0.42, 0.51, 0.56), (0.55, 0.52, 0.46), 0.10, 0.10)


def film_fuji_classic_neg(r: float, g: float, b: float) -> tuple[float, float, float]:
    """Fuji Classic Neg. (Superia): cool cyan-emerald shadows, warm copper skin/midtones, street contrast."""
    lr, lg, lb = _srgb_to_lin(r) * 1.03, _srgb_to_lin(g) * 0.99, _srgb_to_lin(b) * 0.95
    lr, lg, lb = _mat3(lr, lg, lb, ((1.03, 0.02, -0.05), (-0.02, 0.96, 0.06), (-0.03, 0.08, 0.95)))
    r, g, b = _lin_to_srgb(lr), _lin_to_srgb(lg), _lin_to_srgb(lb)
    r, g, b = _sat(r, g, b, 0.84)
    r, g, b = _hue_sculpt(r, g, b, red_shift=0.32, green_olive=0.58, blue_cyan=0.72, skin_warm=0.65, yellow_gold=0.35)
    r, g, b = _tone(r, g, b, contrast=0.22, lift=0.012, hi_roll=0.42)
    return _split(r, g, b, (0.34, 0.53, 0.56), (0.64, 0.53, 0.40), 0.15, 0.14)


def film_fuji_nostalgic_neg(r: float, g: float, b: float) -> tuple[float, float, float]:
    """Fuji Nostalgic Neg.: American New Color amber highlights, warm golden midtones, rich deep shadows."""
    lr, lg, lb = _srgb_to_lin(r) * 1.07, _srgb_to_lin(g) * 1.01, _srgb_to_lin(b) * 0.89
    lr, lg, lb = _mat3(lr, lg, lb, ((1.04, 0.03, -0.07), (0.00, 0.98, 0.02), (-0.04, 0.07, 0.97)))
    r, g, b = _lin_to_srgb(lr), _lin_to_srgb(lg), _lin_to_srgb(lb)
    r, g, b = _sat(r, g, b, 0.92)
    r, g, b = _hue_sculpt(r, g, b, red_shift=0.18, green_olive=0.70, blue_cyan=0.38, skin_warm=0.62, yellow_gold=0.72)
    r, g, b = _tone(r, g, b, contrast=0.06, lift=0.018, hi_roll=0.56)
    return _split(r, g, b, (0.43, 0.50, 0.56), (0.70, 0.56, 0.34), 0.12, 0.17)


def film_kodak_2383(r: float, g: float, b: float) -> tuple[float, float, float]:
    """Kodak Vision3 2383 Print: classic theatrical print S-curve, teal shadows, golden-amber highlights."""
    lr, lg, lb = _srgb_to_lin(r) * 1.03, _srgb_to_lin(g) * 1.00, _srgb_to_lin(b) * 0.94
    lr, lg, lb = _mat3(lr, lg, lb, ((1.05, -0.02, -0.03), (-0.01, 0.99, 0.02), (-0.04, 0.08, 0.96)))
    r, g, b = _lin_to_srgb(lr), _lin_to_srgb(lg), _lin_to_srgb(lb)
    r, g, b = _sat(r, g, b, 0.94)
    r, g, b = _hue_sculpt(r, g, b, red_shift=-0.22, green_olive=0.60, blue_cyan=0.76, skin_warm=0.52, yellow_gold=0.55)
    r, g, b = _tone(r, g, b, contrast=0.24, lift=0.008, hi_roll=0.48)
    return _split(r, g, b, (0.35, 0.51, 0.60), (0.66, 0.56, 0.36), 0.14, 0.14)


def film_identity(r: float, g: float, b: float) -> tuple[float, float, float]:
    """Zero-drift neutral identity LUT (default placeholder for hot-reloadable SD Custom LUT slot)."""
    return (r, g, b)


# Primary 4 hardware slots mapped directly to stock PhotoStyles (27..30)
FILM_SIM_SLOTS: tuple[tuple[int, int, str, str, Callable[[float, float, float], tuple[float, float, float]]], ...] = (
    (27, 6, "Portrait",   "Kodak Portra 400",    film_portra_400),
    (28, 5, "Scenery",    "Fuji Classic Chrome", film_classic_chrome),
    (29, 1, "Vivid",      "Kodachrome 64",       film_kodachrome_64),
    (30, 12, "Cinelike V", "CineStill 800T",     film_cinestill_800t),
)

# Extended ROM bank (bank indices 4..7, dynamically routed via slot 27 by Yi Peng OS!)
FILM_SIM_EXT_BANK: tuple[tuple[str, Callable[[float, float, float], tuple[float, float, float]]], ...] = (
    ("Fuji Eterna Cinema", film_fuji_eterna),
    ("Fuji Classic Neg.",  film_fuji_classic_neg),
    ("Fuji Nostalgic Neg", film_fuji_nostalgic_neg),
    ("Kodak 2383 Print",   film_kodak_2383),
)


def _bank_coords(k: int) -> list[tuple[int, int, int]]:
    """Exact Venus Engine hardware 8-bank node order (Y, Cr, Cb) — 729/729 verified against V2.5."""
    y_odd, cb_odd, cr_odd = (k >> 2) & 1, (k >> 1) & 1, k & 1
    ys = OD if y_odd else EV
    cbs = OD if cb_odd else EV
    crs = OD if cr_odd else EV
    pts: list[tuple[int, int, int]] = []
    for y in ys:
        for cb in cbs:
            for cr in crs:
                pts.append((y, cr, cb))
    if not y_odd:
        for cb in cbs:
            for cr in crs:
                pts.append((63, cr, cb))
    if not cb_odd:
        for y in ys:
            for cr in crs:
                pts.append((y, cr, 63))
    if not cr_odd:
        for y in ys:
            for cb in cbs:
                pts.append((y, 63, cb))
    if not y_odd and not cb_odd:
        for cr in crs:
            pts.append((63, cr, 63))
    if not y_odd and not cr_odd:
        for cb in cbs:
            pts.append((63, 63, cb))
    if not cb_odd and not cr_odd:
        for y in ys:
            pts.append((y, 63, 63))
    if not y_odd and not cb_odd and not cr_odd:
        pts.append((63, 63, 63))
    return pts


def _eval_node(y: int, cr: int, cb: int, fn: Callable[[float, float, float], tuple[float, float, float]]) -> tuple[int, int, int]:
    """
    Evaluate node for Venus Engine `b8 = 15` (0b1111) SIGNED DELTA mode (exact format
    used by all 20 stock Panasonic color Creative Controls in slots 3..22):
      - Returns 6-bit two's-complement deltas (dY, dCr, dCb) in 8-bit units (x255, clamped -31..+31),
        giving 4x finer precision than 6-bit absolute mode and exact (0,0,0) zero-drift neutral!
    """
    yf = y / 63.0
    crf = (cr - 32.0) / 63.0
    cbf = (cb - 32.0) / 63.0
    r = yf + 1.5748 * crf
    b = yf + 1.8556 * cbf
    g = (yf - 0.2126 * r - 0.0722 * b) / 0.7152
    rc, gc, bc = _clamp01(r), _clamp01(g), _clamp01(b)
    ro, go, bo = fn(rc, gc, bc)
    yi, cri, cbi = _rgb_to_ycc_norm(rc, gc, bc)
    yo, cro, cbo = _rgb_to_ycc_norm(ro, go, bo)

    dy_f  = (yo - yi) * 255.0
    dcr_f = (cro - cri) * 255.0
    dcb_f = (cbo - cbi) * 255.0

    # Soft-knee luma compression above ±24 so highlights/shadows never brick-wall clip at ±31
    if abs(dy_f) > 24.0:
        dy_f = math.copysign(24.0 + 7.0 * math.tanh((abs(dy_f) - 24.0) / 10.0), dy_f)

    # Hue-angle-preserving vector soft-knee on (dCr, dCb) so saturated gamut corners never twist hue!
    c_max = max(abs(dcr_f), abs(dcb_f))
    if c_max > 24.0:
        scale = (24.0 + 7.0 * math.tanh((c_max - 24.0) / 10.0)) / c_max
        dcr_f *= scale
        dcb_f *= scale

    dy  = max(-31, min(31, int(round(dy_f))))
    dcr = max(-31, min(31, int(round(dcr_f))))
    dcb = max(-31, min(31, int(round(dcb_f))))

    # Anchor pure neutral black (Y=0) & peak white (Y=63) chroma to zero drift like stock slots 3..22
    if cr == 32 and cb == 32:
        if y == 0:
            dcr, dcb = 0, 0
        elif y == 63:
            dy, dcr, dcb = 0, 0, 0
    return (dy & 0x3F, dcr & 0x3F, dcb & 0x3F)


def pack_hw_lut_blob(base_va: int, fn: Callable[[float, float, float], tuple[float, float, float]]) -> tuple[bytes, int]:
    """
    Pack a complete 2,284-byte (0x8EC) Venus Engine 9x9x9 3D LUT blob at `base_va`.
    Returns `(blob_bytes, desc_va)` where `desc_va` points to the trailing 96-byte 8-bank descriptor.
    """
    assert base_va % 4 == 0
    buf = bytearray()
    descs: list[tuple[int, int, int]] = []
    for k in range(8):
        pts = _bank_coords(k)
        cnt = len(pts)
        ptr_a = base_va + len(buf)
        a_bytes = bytearray(cnt)
        b_u16 = bytearray(cnt * 2)
        for idx, (y, cr, cb) in enumerate(pts):
            yo, cro, cbo = _eval_node(y, cr, cb, fn)
            a_bytes[idx] = yo & 0x3F
            struct.pack_into("<H", b_u16, idx * 2, ((cbo & 0x3F) << 6) | (cro & 0x3F))
        buf.extend(a_bytes)
        if len(buf) % 2:
            buf.append(0)  # 2-byte alignment before u16 ptr_B array (matches stock bank 0: 125 -> 126 B)
        ptr_b = base_va + len(buf)
        buf.extend(b_u16)
        descs.append((cnt, ptr_a, ptr_b))
    assert len(buf) % 4 == 0, f"Unexpected LUT data length before descriptor: {len(buf)}"
    desc_va = base_va + len(buf)
    for cnt, ptr_a, ptr_b in descs:
        buf.extend(struct.pack("<III", cnt, ptr_a, ptr_b))
    assert len(buf) == 0x8EC, f"Expected 0x8EC (2284 B) LUT blob, got 0x{len(buf):x}"
    return bytes(buf), desc_va


def build_film_sim_hook(code_base: int = G_FILM_SIM_CODE_BASE) -> bytes:
    """
    Build Thumb-2 selector hook replacing `0x061347b0: bl 0x06136ea0`.
    Entry: r0 = [r4, #12] (current effect_id: 0 unless Creative Control / MonoFilter active),
           r4 = output 3D LUT struct, r6 = input ISP effect params ([r6, #8] = PhotoStyle enum).
    Clobbers only r0, r1 (AAPCS caller-saved) and tail-calls stock 0x06136ea0(r0).
    """
    tb = ThumbBuilder(code_base)
    tb.cmp_imm(0, 0)                     # Keep stock Creative Control (1..22) & MonoFilter (23..26) intact!
    tb.b("call_stock", cond="ne")
    tb.ldrb(1, 6, 8)                     # r1 = [r6, #8] (PhotoStyle enum)
    for eff_id, style_id, _sn, _fn, _tr in FILM_SIM_SLOTS:
        tb.cmp_imm(1, style_id)
        tb.b(f"set_{eff_id}", cond="eq")
    tb.b("call_stock")
    for eff_id, _style_id, _sn, _fn, _tr in FILM_SIM_SLOTS:
        tb.label(f"set_{eff_id}")
        tb.movs(0, eff_id)
        tb.b("store_id")
    tb.label("store_id")
    tb.str_(0, 4, 12)                    # [r4, #12] = eff_id (27..30)
    tb.label("call_stock")
    tb.b_w(FN_LUT_GET_H10)               # tail-call stock 0x06136ea0(r0)
    tb.align4()
    code = tb.finish()
    assert len(code) <= G_FILM_BANK_TBL_BASE - code_base, f"film_sim hook overflow: {len(code)} B"
    return code


def apply_film_sim(ps: PatchSet) -> None:
    """Install the 8 ROM hardware 9x9x9 YCbCr 3D LUT film simulations + 1 SD Custom LUT slot into `program`."""
    # 1) Stage selector hook in passive cave @ 0x06AA3000
    hook_code = build_film_sim_hook(G_FILM_SIM_CODE_BASE)
    ps.add_cave_bytes(G_FILM_SIM_CODE_BASE, hook_code, "film_sim PhotoStyle->3DLUT selector hook", MODULE)

    bank_descs: list[int] = []

    # 2) Stage primary 4 x 2,284B 9x9x9 YCbCr signed-delta LUT blobs @ 0x06AA3100..0x06AA54B0
    #    and wire empty master table slots 27..30 (b8=15: 8-bit signed delta + 1.000x unity gain)
    cur_va = G_FILM_SIM_LUT_BASE
    for eff_id, style_id, style_name, stock_name, fn in FILM_SIM_SLOTS:
        blob, desc_va = pack_hw_lut_blob(cur_va, fn)
        ps.add_cave_bytes(cur_va, blob, f"film_sim LUT slot {eff_id} ({style_name} -> {stock_name})", MODULE)
        entry_va = ADDR_MASTER_LUT_TABLE + eff_id * 12
        ps.add_u32(entry_va + 4, 0x00000000, desc_va, f"film_sim master_tbl[{eff_id}].desc_ptr", MODULE)
        ps.add_u16(entry_va + 8, 0x0007, 0x000F, f"film_sim master_tbl[{eff_id}].b8 (7->15 signed delta + unity)", MODULE)
        bank_descs.append(desc_va)
        cur_va += len(blob)

    # 3) Stage extended 4 x 2,284B Fujifilm/Cinema LUT bank @ 0x06AC8000 (Eterna, Classic Neg, Nostalgic Neg, 2383)
    ext_va = G_FILM_SIM_EXT_BASE
    for ext_idx, (ext_name, ext_fn) in enumerate(FILM_SIM_EXT_BANK, start=4):
        blob, desc_va = pack_hw_lut_blob(ext_va, ext_fn)
        ps.add_cave_bytes(ext_va, blob, f"film_sim ext bank[{ext_idx}] ({ext_name})", MODULE)
        bank_descs.append(desc_va)
        ext_va += len(blob)

    # 4) Stage neutral identity placeholder in hot-reloadable SD Custom LUT slot @ 0x06AA5500 (bank[8])
    cust_blob, cust_desc_va = pack_hw_lut_blob(G_CUSTOM_LUT_BASE, film_identity)
    ps.add_cave_bytes(G_CUSTOM_LUT_BASE, cust_blob, "film_sim hot-reloadable SD Custom LUT slot (bank[8])", MODULE)
    bank_descs.append(cust_desc_va)

    # 5) Write 9-entry descriptor VA directory @ 0x06AA3080 for Yi Peng OS dynamic bank switching
    assert len(bank_descs) == 9
    tbl_bytes = struct.pack("<9I", *bank_descs)
    ps.add_cave_bytes(G_FILM_BANK_TBL_BASE, tbl_bytes, "film_sim 9-entry hardware 3D LUT descriptor table", MODULE)

    # 6) Single 4-byte `bl` hook at 0x061347b0 (replacing `bl 0x06136ea0`)
    old_bl = thumb_bl(ADDR_LUT_SELECT_BL, FN_LUT_GET_H10)
    new_bl = thumb_bl(ADDR_LUT_SELECT_BL, G_FILM_SIM_CODE_BASE)
    ps.add_bytes(ADDR_LUT_SELECT_BL, old_bl, new_bl, "film_sim hook @ 0x061347b0 -> selector cave", MODULE)

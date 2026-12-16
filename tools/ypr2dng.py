#!/usr/bin/env python3
"""
GH5S Internal RAW Video Offline Converter (.YPR / .RW2 -> 16-bit Bayer CinemaDNG 1.4).

Converts Yi Peng RAW video streams (`.ypr`) or Panasonic Lumix DC-GH5S `.RW2` frames
(12-bit & 14-bit uncompressed Venus ISP `NOCMP` or lossless Panasonic `CMP` v4/v5)
into standard uncompressed 16-bit Bayer CinemaDNG (`.dng`) frame sequences ready for
DaVinci Resolve, Darktable, and RawTherapee.

Zero exotic Python dependencies: stdlib (`struct`, `ctypes`) + `numpy`, using system
`libraw` (`libraw.so` in-memory C API or `/usr/bin/unprocessed_raw` fallback) for
hardware `CMP` v4/v5 blocks and pure-NumPy vectorized unpacking for `NOCMP` streams.
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

YPR_MAGIC = b"YPRW"
YPR_VERSION = 1
YPR_VERSION_V2 = 2
YPR_HDR_FMT = "<4sHHIIIIHHHHHHHHIHHHH12s"  # 64 bytes
YPR_HDR_SIZE = struct.calcsize(YPR_HDR_FMT)
YPR_FRM_FMT = "<IIQ"  # frame_idx, payload_bytes, pts_us (16 bytes)
YPR_FRM_SIZE = struct.calcsize(YPR_FRM_FMT)

# .YPR codec IDs
CODEC_NOCMP_U16 = 0   # Uncompressed 16-bit little-endian Bayer
CODEC_NOCMP_C7 = 1    # Venus ISP unpacked 128-bit LSB-first (14b: 9px/16B, 12b: 10px/16B)
CODEC_NOCMP_12P = 2   # Packed 12-bit little-endian (2px/3B)
CODEC_PANA_CMP_V4 = 4 # Panasonic Raw v4 (tag 0x2d == 4) 12-bit lossless CMP (14px/16B, 16 KiB chunks)
CODEC_PANA_CMP_V5 = 5 # Panasonic Raw v5 (tag 0x2d == 5) 12-bit/14-bit RW2 (16 KiB chunks)
CODEC_PANA_CMP_V6 = 6 # Panasonic Raw v6 / C6 (tag 0x2d == 6) Venus 10 HW CMP (12b: 14px/16B, 14b: 11px/16B, linear)

# Calibrated Panasonic DC-GH5S (Sony IMX294CJK) D65 XYZ(D50 PCS) -> Camera ColorMatrix (x10000)
# Derived from LibRaw / Adobe DNG calibrated GH5S matrix (CalibrationIlluminant1 = 21 = D65).
GH5S_COLOR_MATRIX_D65 = (
    (6929, 10000), (-2355, 10000), (-708, 10000),
    (-4192, 10000), (12533, 10000), (1828, 10000),
    (-1097, 10000), (1989, 10000), (5195, 10000),
)

# Panasonic tag 0x0009 -> 2x2 DNG CFAPattern bytes (0=Red, 1=Green, 2=Blue)
PANA_CFA_MAP: dict[int, tuple[tuple[int, int], tuple[int, int]]] = {
    1: ((0, 1), (1, 2)),  # RGGB (GH5S native active origin)
    2: ((1, 0), (2, 1)),  # GRBG
    3: ((1, 2), (0, 1)),  # GBRG
    4: ((2, 1), (1, 0)),  # BGGR
}


@dataclass
class RawFrameMeta:
    sensor_w: int
    sensor_h: int
    crop_top: int
    crop_left: int
    crop_bottom: int
    crop_right: int
    bpp: int = 14
    cfa_id: int = 1
    codec: int = CODEC_PANA_CMP_V5
    fps_num: int = 24000
    fps_den: int = 1001
    iso: int = 400
    wb_r: int = 675
    wb_g: int = 256
    wb_b: int = 466
    black_r: int = 512
    black_g: int = 512
    black_b: int = 512
    white_level: int = 16383

    @property
    def active_w(self) -> int:
        return self.crop_right - self.crop_left

    @property
    def active_h(self) -> int:
        return self.crop_bottom - self.crop_top

    def cfa_pattern_bytes(self) -> bytes:
        base = PANA_CFA_MAP.get(self.cfa_id, PANA_CFA_MAP[1])
        dy = self.crop_top & 1
        dx = self.crop_left & 1
        return bytes((
            base[dy][dx],
            base[dy][dx ^ 1],
            base[dy ^ 1][dx],
            base[dy ^ 1][dx ^ 1],
        ))


def pack_ypr_header(
    m: RawFrameMeta,
    *,
    version: int = YPR_VERSION,
    data_offset: int = 0,
    n_frames: int = 0,
) -> bytes:
    assert YPR_HDR_SIZE == 64
    if version == YPR_VERSION:
        tail = struct.pack("<H10s", m.white_level, b"\x00" * 10)
    elif version == YPR_VERSION_V2:
        assert data_offset >= YPR_HDR_SIZE + n_frames * YPR_FRM_SIZE
        tail = struct.pack("<HHII", m.white_level, 0, data_offset, n_frames)
    else:
        raise ValueError(f"Unsupported .YPR version {version}")
    return struct.pack(
        YPR_HDR_FMT,
        YPR_MAGIC,
        version,
        m.codec,
        m.sensor_w,
        m.sensor_h,
        m.fps_num,
        m.fps_den,
        m.crop_top,
        m.crop_left,
        m.crop_bottom,
        m.crop_right,
        m.bpp,
        m.cfa_id,
        m.wb_r,
        m.wb_g,
        m.iso,
        m.wb_b,
        m.black_r,
        m.black_g,
        m.black_b,
        tail,
    )


def unpack_ypr_header_ext(hdr: bytes) -> tuple[RawFrameMeta, int, int, int]:
    """Unpack a 64-byte `.YPR` v1/v2 header -> `(meta, version, data_offset, n_frames)`."""
    if len(hdr) < YPR_HDR_SIZE or hdr[:4] != YPR_MAGIC:
        raise ValueError("Not a valid .YPR header (expected magic b'YPRW')")
    (
        _magic, ver, codec, sw, sh, fps_num, fps_den,
        top, left, bot, right, bpp, cfa_id, wb_r, wb_g,
        iso, wb_b, blk_r, blk_g, blk_b, tail,
    ) = struct.unpack(YPR_HDR_FMT, hdr[:YPR_HDR_SIZE])
    if ver not in (YPR_VERSION, YPR_VERSION_V2):
        raise ValueError(f"Unsupported .YPR version {ver}")
    wl, _flags, data_offset, n_frames = struct.unpack("<HHII", tail)
    wl = wl or ((1 << bpp) - 1)
    meta = RawFrameMeta(
        sensor_w=sw, sensor_h=sh,
        crop_top=top, crop_left=left, crop_bottom=bot, crop_right=right,
        bpp=bpp, cfa_id=cfa_id, codec=codec,
        fps_num=fps_num, fps_den=fps_den, iso=iso,
        wb_r=wb_r, wb_g=wb_g, wb_b=wb_b,
        black_r=blk_r, black_g=blk_g, black_b=blk_b,
        white_level=wl,
    )
    return meta, ver, (data_offset if ver == YPR_VERSION_V2 else YPR_HDR_SIZE), (n_frames if ver == YPR_VERSION_V2 else 0)


def unpack_ypr_header(hdr: bytes) -> RawFrameMeta:
    meta, _ver, _doff, _nf = unpack_ypr_header_ext(hdr)
    return meta


def parse_rw2_file(rw2_path: Path) -> tuple[RawFrameMeta, bytes]:
    """Parse Panasonic `.RW2` (`IIU\\x00`) IFD0 metadata and extract raw strip payload."""
    data = rw2_path.read_bytes()
    if len(data) < 32 or data[:4] != b"IIU\x00":
        raise ValueError(f"{rw2_path}: not a Panasonic .RW2 file")
    ifd_off = struct.unpack_from("<I", data, 4)[0]
    n_tags = struct.unpack_from("<H", data, ifd_off)[0]
    tags: dict[int, int] = {}
    for i in range(n_tags):
        off = ifd_off + 2 + i * 12
        tag, typ, _cnt, val = struct.unpack_from("<HHII", data, off)
        tags[tag] = (val & 0xFFFF) if typ == 3 else val

    sw = tags[0x0002]
    sh = tags[0x0003]
    top = tags.get(0x0004, 0)
    left = tags.get(0x0005, 0)
    bot = tags.get(0x0006, sh)
    right = tags.get(0x0007, sw)
    cfa = tags.get(0x0009, 1)
    bpp = tags.get(0x000A, 14)
    iso = tags.get(0x0017, 400)
    default_blk = 512 if bpp == 14 else 128
    blk_r = tags.get(0x001C, default_blk)
    blk_g = tags.get(0x001D, default_blk)
    blk_b = tags.get(0x001E, default_blk)
    wb_r = tags.get(0x0024, 675)
    wb_g = tags.get(0x0025, 256)
    wb_b = tags.get(0x0026, 466)
    raw_fmt = tags.get(0x002D, 5)
    strip_off = tags[0x0118]

    if raw_fmt == 4:
        codec = CODEC_PANA_CMP_V4
    elif raw_fmt == 6:
        codec = CODEC_PANA_CMP_V6
    elif raw_fmt == 7:
        codec = CODEC_NOCMP_C7
    else:
        codec = CODEC_PANA_CMP_V5
    meta = RawFrameMeta(
        sensor_w=sw, sensor_h=sh,
        crop_top=top, crop_left=left, crop_bottom=bot, crop_right=right,
        bpp=bpp, cfa_id=cfa, codec=codec,
        iso=iso, wb_r=wb_r, wb_g=wb_g, wb_b=wb_b,
        black_r=blk_r, black_g=blk_g, black_b=blk_b,
        white_level=(1 << bpp) - 1,
    )
    return meta, data[strip_off:]


def build_synthetic_rw2(meta: RawFrameMeta, payload: bytes) -> bytes:
    """Wrap a bare Venus ISP `CMP` / `C7` payload in a minimal 512-byte Panasonic `.RW2` header."""
    raw_fmt = {
        CODEC_PANA_CMP_V4: 4,
        CODEC_PANA_CMP_V5: 5,
        CODEC_PANA_CMP_V6: 6,
        CODEC_NOCMP_C7: 7,
    }.get(meta.codec, 5)
    make_b = b"Panasonic\x00"
    model_b = b"DC-GH5S\x00"
    hdr = bytearray(512)
    make_off = 320
    model_off = 336
    hdr[make_off : make_off + len(make_b)] = make_b
    hdr[model_off : model_off + len(model_b)] = model_b
    entries = [
        (0x0001, 7, 4, int.from_bytes(b"0390", "little")),
        (0x0002, 3, 1, meta.sensor_w),
        (0x0003, 3, 1, meta.sensor_h),
        (0x0004, 3, 1, meta.crop_top),
        (0x0005, 3, 1, meta.crop_left),
        (0x0006, 3, 1, meta.crop_bottom),
        (0x0007, 3, 1, meta.crop_right),
        (0x0009, 3, 1, meta.cfa_id),
        (0x000A, 3, 1, meta.bpp),
        (0x0017, 3, 1, meta.iso & 0xFFFF),
        (0x001C, 3, 1, meta.black_r),
        (0x001D, 3, 1, meta.black_g),
        (0x001E, 3, 1, meta.black_b),
        (0x0024, 3, 1, meta.wb_r),
        (0x0025, 3, 1, meta.wb_g),
        (0x0026, 3, 1, meta.wb_b),
        (0x002D, 3, 1, raw_fmt),
        (0x010F, 2, len(make_b), make_off),
        (0x0110, 2, len(model_b), model_off),
        (0x0118, 4, 1, 512),
    ]
    hdr[0:8] = b"IIU\x00\x08\x00\x00\x00"
    struct.pack_into("<H", hdr, 8, len(entries))
    for idx, (t, typ, cnt, val) in enumerate(entries):
        struct.pack_into("<HHII", hdr, 10 + idx * 12, t, typ, cnt, val)
    return bytes(hdr) + payload


# ---------------------------------------------------------------------------
# Pure-NumPy NOCMP Unpackers + In-Memory LibRaw C-API CMP Unpacker
# ---------------------------------------------------------------------------

def unpack_nocmp_c7(payload: bytes, sensor_w: int, sensor_h: int, bpp: int) -> np.ndarray:
    """Vectorized unpacker for Venus ISP `panasonicC7` 128-bit LSB-first blocks (14b: 9px/16B, 12b: 10px/16B)."""
    assert bpp in (12, 14), f"Unsupported C7 bpp: {bpp}"
    px_per_blk = 9 if bpp == 14 else 10
    if sensor_w % px_per_blk == 0:
        n_blk = (sensor_w // px_per_blk) * sensor_h
        per_row = True
    else:
        n_blk = (sensor_w * sensor_h + px_per_blk - 1) // px_per_blk
        per_row = False
    need = n_blk * 16
    if len(payload) < need:
        payload = payload + b"\x00" * (need - len(payload))
    u64 = np.frombuffer(payload, dtype="<u8", count=n_blk * 2).reshape(n_blk, 2)
    lo = u64[:, 0]
    hi = u64[:, 1]
    mask = np.uint64((1 << bpp) - 1)
    out = np.empty((n_blk, px_per_blk), dtype=np.uint16)
    for k in range(px_per_blk):
        bit = k * bpp
        if bit + bpp <= 64:
            v = (lo >> np.uint64(bit)) & mask
        elif bit >= 64:
            v = (hi >> np.uint64(bit - 64)) & mask
        else:
            rem = 64 - bit
            v = ((lo >> np.uint64(bit)) | (hi << np.uint64(rem))) & mask
        out[:, k] = v.astype(np.uint16)
    if per_row:
        return out.reshape(sensor_h, sensor_w)
    return out.ravel()[: sensor_w * sensor_h].reshape(sensor_h, sensor_w)


def pack_nocmp_c7(img: np.ndarray, bpp: int = 14) -> bytes:
    """Inverse of `unpack_nocmp_c7` for offline roundtrip tests & synthetic `.YPR` generation."""
    assert bpp in (12, 14)
    px_per_blk = 9 if bpp == 14 else 10
    h, w = img.shape
    if w % px_per_blk == 0:
        flat = img.astype(np.uint64).reshape(-1, px_per_blk)
    else:
        r = img.astype(np.uint64).ravel()
        pad = (-len(r)) % px_per_blk
        if pad:
            r = np.concatenate([r, np.zeros(pad, dtype=np.uint64)])
        flat = r.reshape(-1, px_per_blk)
    mask = np.uint64((1 << bpp) - 1)
    lo = np.zeros(len(flat), dtype=np.uint64)
    hi = np.zeros(len(flat), dtype=np.uint64)
    for k in range(px_per_blk):
        v = flat[:, k] & mask
        bit = k * bpp
        if bit + bpp <= 64:
            lo |= v << np.uint64(bit)
        elif bit >= 64:
            hi |= v << np.uint64(bit - 64)
        else:
            rem = 64 - bit
            lo |= v << np.uint64(bit)
            hi |= v >> np.uint64(rem)
    u64 = np.stack([lo, hi], axis=1)
    return u64.astype("<u8").tobytes()


def unpack_nocmp_12p(payload: bytes, sensor_w: int, sensor_h: int) -> np.ndarray:
    """Vectorized 12-bit packed little-endian unpacker (2 pixels per 3 bytes)."""
    n_px = sensor_w * sensor_h
    assert n_px % 2 == 0
    n_tri = n_px // 2
    b = np.frombuffer(payload[: n_tri * 3], dtype=np.uint8).reshape(n_tri, 3).astype(np.uint16)
    p0 = b[:, 0] | ((b[:, 1] & 0x0F) << 8)
    p1 = (b[:, 1] >> 4) | (b[:, 2] << 4)
    return np.stack([p0, p1], axis=1).reshape(sensor_h, sensor_w)


def _unpack_cmp_v6_12b_block(b: bytes | memoryview) -> list[int]:
    """Bit-exact port of LibRaw `pana_cs6_page_decoder::read_page12()` + `panasonicC6_load_raw()` (12-bit, 14 px/16 B)."""
    r = (
        (b[15] << 4) | (b[14] >> 4),
        ((b[14] & 0x0F) << 8) | b[13],
        b[12] >> 6,
        ((b[12] << 2) & 0xFF) | (b[11] >> 6),
        ((b[11] << 2) & 0xFF) | (b[10] >> 6),
        ((b[10] << 2) & 0xFF) | (b[9] >> 6),
        (b[9] >> 4) & 3,
        ((b[9] << 4) & 0xFF) | (b[8] >> 4),
        ((b[8] << 4) & 0xFF) | (b[7] >> 4),
        ((b[7] << 4) & 0xFF) | (b[6] >> 4),
        (b[6] >> 2) & 3,
        ((b[6] << 6) & 0xFF) | (b[5] >> 2),
        ((b[5] << 6) & 0xFF) | (b[4] >> 2),
        ((b[4] << 6) & 0xFF) | (b[3] >> 2),
        b[3] & 3,
        b[2],
        b[1],
        b[0],
    )
    out = [0] * 14
    pred = [0, 0]
    nonz = [0, 0]
    idx = 0
    sh = 0
    base = 0
    for i in range(14):
        if (i % 3) == 2:
            code = r[idx]
            idx += 1
            if code == 3:
                base = 0x800
                sh = 16
            else:
                base = 0x80 << code
                sh = 1 << code
        v = r[idx]
        idx += 1
        ch = i & 1
        if nonz[ch]:
            val = v * sh
            if base < 0x800 and pred[ch] > base:
                val += pred[ch] - base
            pred[ch] = val
        else:
            nonz[ch] = v
            if v != 0:
                pred[ch] = v
            val = pred[ch]
        p = val - 15
        if p < 0:
            p = 0
        elif p > 0x3FFF:
            p = 0x3FFF
        out[i] = p
    return out


def unpack_cmp_v6_12b(payload: bytes, sensor_w: int, sensor_h: int) -> np.ndarray:
    """Pure-Python bit-exact fallback decoder for Panasonic `C6` 12-bit CMP (`14 px / 16 B`, tag `0x2d = 6`)."""
    assert sensor_w % 14 == 0, f"panasonicC6 12-bit width must be a multiple of 14 (got {sensor_w})"
    n_blk = (sensor_w // 14) * sensor_h
    need = n_blk * 16
    if len(payload) < need:
        payload = payload + b"\x00" * (need - len(payload))
    mv = memoryview(payload)
    out = np.empty(n_blk * 14, dtype=np.uint16)
    pos = 0
    for off in range(0, need, 16):
        out[pos : pos + 14] = _unpack_cmp_v6_12b_block(mv[off : off + 16])
        pos += 14
    return out.reshape(sensor_h, sensor_w)


def _pack_cmp_v6_12b_block(px14: list[int] | np.ndarray) -> bytes:
    """Encode 14 12-bit pixels into one valid 16-byte Panasonic `C6` 12-bit block (for offline tests/probes)."""
    p0 = min(0xFFF, max(1, int(px14[0]) + 15))
    p1 = min(0xFFF, max(1, int(px14[1]) + 15))
    r = [p0, p1]
    pred = [p0, p1]
    for g in range(4):
        i0 = 2 + 3 * g
        best_code = 0
        best_vals = [0, 0, 0]
        best_pred = pred
        best_err = 1 << 30
        for code in (0, 1, 2, 3):
            sh = 16 if code == 3 else (1 << code)
            base = 0x800 if code == 3 else (0x80 << code)
            cur_p = [pred[0], pred[1]]
            vals = [0, 0, 0]
            max_err = 0
            for j in range(3):
                ch = (i0 + j) & 1
                target = min(0xFFF, max(0, int(px14[i0 + j]) + 15))
                off = (cur_p[ch] - base) if (base < 0x800 and cur_p[ch] > base) else 0
                v = (target - off + (sh >> 1)) // sh
                if v < 0:
                    v = 0
                elif v > 255:
                    v = 255
                rec = v * sh + off
                err = abs(rec - target)
                if err > max_err:
                    max_err = err
                cur_p[ch] = rec
                vals[j] = v
            if max_err < best_err:
                best_err = max_err
                best_code = code
                best_vals = vals
                best_pred = cur_p
                if max_err == 0:
                    break
        pred = best_pred
        r.append(best_code)
        r.extend(best_vals)

    # Pack 18 fields MSB-first into b[15] down to b[0] (exact inverse of read_page12)
    b = bytearray(16)
    b[15] = (r[0] >> 4) & 0xFF
    b[14] = ((r[0] & 0x0F) << 4) | ((r[1] >> 8) & 0x0F)
    b[13] = r[1] & 0xFF
    b[12] = ((r[2] & 3) << 6) | ((r[3] >> 2) & 0x3F)
    b[11] = ((r[3] & 3) << 6) | ((r[4] >> 2) & 0x3F)
    b[10] = ((r[4] & 3) << 6) | ((r[5] >> 2) & 0x3F)
    b[9] = ((r[5] & 3) << 6) | ((r[6] & 3) << 4) | ((r[7] >> 4) & 0x0F)
    b[8] = ((r[7] & 0x0F) << 4) | ((r[8] >> 4) & 0x0F)
    b[7] = ((r[8] & 0x0F) << 4) | ((r[9] >> 4) & 0x0F)
    b[6] = ((r[9] & 0x0F) << 4) | ((r[10] & 3) << 2) | ((r[11] >> 6) & 3)
    b[5] = ((r[11] & 0x3F) << 2) | ((r[12] >> 6) & 3)
    b[4] = ((r[12] & 0x3F) << 2) | ((r[13] >> 6) & 3)
    b[3] = ((r[13] & 0x3F) << 2) | (r[14] & 3)
    b[2] = r[15] & 0xFF
    b[1] = r[16] & 0xFF
    b[0] = r[17] & 0xFF
    return bytes(b)


def pack_cmp_v6_12b(img: np.ndarray) -> bytes:
    """Encode a `(H, W)` 12-bit Bayer array (`W % 14 == 0`) into Panasonic `C6` 12-bit blocks (14 px/16 B)."""
    h, w = img.shape
    assert w % 14 == 0, f"panasonicC6 12-bit width must be a multiple of 14 (got {w})"
    flat = np.ascontiguousarray(img, dtype=np.uint16).reshape(-1, 14)
    return b"".join(_pack_cmp_v6_12b_block(row) for row in flat.tolist())


class _LibRawFastBridge:
    """Version-independent in-memory `libraw.so` C bridge (~38 ms per 11.4 MP CMP frame)."""

    def __init__(self) -> None:
        lib_name = ctypes.util.find_library("raw") or "/usr/lib/libraw.so.25"
        self.lib = ctypes.CDLL(lib_name)
        self.lib.libraw_init.argtypes = [ctypes.c_uint]
        self.lib.libraw_init.restype = ctypes.c_void_p
        self.lib.libraw_open_buffer.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
        self.lib.libraw_open_buffer.restype = ctypes.c_int
        self.lib.libraw_unpack.argtypes = [ctypes.c_void_p]
        self.lib.libraw_unpack.restype = ctypes.c_int
        self.lib.libraw_get_raw_width.argtypes = [ctypes.c_void_p]
        self.lib.libraw_get_raw_width.restype = ctypes.c_int
        self.lib.libraw_get_raw_height.argtypes = [ctypes.c_void_p]
        self.lib.libraw_get_raw_height.restype = ctypes.c_int
        self.lib.libraw_close.argtypes = [ctypes.c_void_p]
        self.lib.libraw_close.restype = None
        self.raw_ptr_offset = self._discover_raw_image_offset()

    def _discover_raw_image_offset(self) -> int:
        """Locate `imgdata.rawdata.raw_image` across any LibRaw ABI using a 112x32 sentinel `C6` 12-bit buffer."""
        sentinel = ((np.arange(0x135, 0x135 + 112 * 32, dtype=np.uint16) % 3000) + 128).reshape(32, 112)
        meta = RawFrameMeta(112, 32, 0, 0, 32, 112, bpp=12, codec=CODEC_PANA_CMP_V6, white_level=4095)
        payload = pack_cmp_v6_12b(sentinel)
        expected = unpack_cmp_v6_12b(payload, 112, 32)
        rw2_buf = build_synthetic_rw2(meta, payload)
        h = self.lib.libraw_init(0)
        try:
            rc = self.lib.libraw_open_buffer(h, rw2_buf, len(rw2_buf))
            if rc != 0 or self.lib.libraw_unpack(h) != 0:
                raise RuntimeError(f"LibRaw probe unpack failed (rc={rc})")
            target = expected.astype("<u2").tobytes()[:32]
            maps: list[tuple[int, int]] = []
            with open("/proc/self/maps", "r", encoding="ascii") as mf:
                for line in mf:
                    rng, perms = line.split()[:2]
                    if "r" in perms:
                        a, b = (int(x, 16) for x in rng.split("-"))
                        maps.append((a, b))
            for off in range(0, 524288, 8):
                if not any(a <= h + off + 8 <= b for a, b in maps):
                    break
                ptr = struct.unpack("<Q", ctypes.string_at(h + off, 8))[0]
                if ptr and (ptr & 1) == 0 and any(a <= ptr <= ptr + 32 <= b for a, b in maps):
                    if ctypes.string_at(ptr, 32) == target:
                        return off
            raise RuntimeError("Could not locate rawdata.raw_image pointer in libraw_data_t")
        finally:
            self.lib.libraw_close(h)

    def unpack_rw2_buffer(self, rw2_bytes: bytes) -> np.ndarray:
        h = self.lib.libraw_init(0)
        try:
            rc = self.lib.libraw_open_buffer(h, rw2_bytes, len(rw2_bytes))
            if rc != 0:
                raise RuntimeError(f"libraw_open_buffer failed: rc={rc}")
            rc = self.lib.libraw_unpack(h)
            if rc != 0:
                raise RuntimeError(f"libraw_unpack failed: rc={rc}")
            rw = self.lib.libraw_get_raw_width(h)
            rh = self.lib.libraw_get_raw_height(h)
            ptr = struct.unpack("<Q", ctypes.string_at(h + self.raw_ptr_offset, 8))[0]
            raw_copy = ctypes.string_at(ptr, rw * rh * 2)
            return np.frombuffer(raw_copy, dtype="<u2").reshape(rh, rw).copy()
        finally:
            self.lib.libraw_close(h)


_LIBRAW_BRIDGE: _LibRawFastBridge | None = None


def _read_simple_tiff_u16(path: Path) -> np.ndarray:
    d = path.read_bytes()
    ifd_off = struct.unpack_from("<I", d, 4)[0]
    n = struct.unpack_from("<H", d, ifd_off)[0]
    tags = {}
    for i in range(n):
        t, typ, cnt, val = struct.unpack_from("<HHII", d, ifd_off + 2 + i * 12)
        tags[t] = (typ, cnt, val)
    w, h = tags[256][2], tags[257][2]
    _, cnt_s, off_s = tags[273]
    if cnt_s == 1:
        return np.frombuffer(d, dtype="<u2", count=w * h, offset=off_s).reshape(h, w).copy()
    offs = struct.unpack_from(f"<{cnt_s}I", d, off_s)
    bcs = struct.unpack_from(f"<{cnt_s}I", d, tags[279][2])
    buf = b"".join(d[o : o + c] for o, c in zip(offs, bcs))
    return np.frombuffer(buf, dtype="<u2", count=w * h).reshape(h, w).copy()


def decode_bayer_frame(meta: RawFrameMeta, payload: bytes, crop_active: bool = True) -> np.ndarray:
    """Decode any `.YPR` / `.RW2` Bayer frame payload to `(H, W) uint16`."""
    global _LIBRAW_BRIDGE
    if meta.codec == CODEC_NOCMP_U16:
        arr = np.frombuffer(payload, dtype="<u2", count=meta.sensor_w * meta.sensor_h).reshape(
            meta.sensor_h, meta.sensor_w
        ).copy()
    elif meta.codec == CODEC_NOCMP_C7:
        arr = unpack_nocmp_c7(payload, meta.sensor_w, meta.sensor_h, meta.bpp)
    elif meta.codec == CODEC_NOCMP_12P:
        arr = unpack_nocmp_12p(payload, meta.sensor_w, meta.sensor_h)
    elif meta.codec in (CODEC_PANA_CMP_V4, CODEC_PANA_CMP_V5, CODEC_PANA_CMP_V6):
        if meta.codec == CODEC_PANA_CMP_V6 and meta.bpp == 12 and meta.sensor_h < 32:
            arr = unpack_cmp_v6_12b(payload, meta.sensor_w, meta.sensor_h)
        else:
            rw2_meta = meta
            rw2_payload = payload
            if meta.codec == CODEC_PANA_CMP_V6 and (meta.sensor_h % 16) != 0:
                # Upstream LibRaw `panasonicC6_load_raw()` loops `row < raw_height - 15` in
                # 16-row stripes, leaving the trailing `raw_height % 16` rows (e.g. rows
                # 1072..1079 of 1920x1080) as uninitialized heap memory. Because C6 blocks
                # are strictly row-independent, pad to a 16-row boundary and slice back.
                h_pad = (meta.sensor_h + 15) & ~15
                px_per_blk = 14 if meta.bpp == 12 else 11
                row_bytes = (meta.sensor_w // px_per_blk) * 16
                pad_bytes = max(0, h_pad * row_bytes - len(payload))
                rw2_meta = replace(meta, sensor_h=h_pad)
                if pad_bytes:
                    rw2_payload = payload + b"\x00" * pad_bytes
            rw2_buf = build_synthetic_rw2(rw2_meta, rw2_payload)
            try:
                if _LIBRAW_BRIDGE is None:
                    _LIBRAW_BRIDGE = _LibRawFastBridge()
                arr = _LIBRAW_BRIDGE.unpack_rw2_buffer(rw2_buf)
            except Exception:
                unproc = shutil.which("unprocessed_raw")
                if unproc:
                    with tempfile.TemporaryDirectory() as td:
                        p = Path(td) / "frame.RW2"
                        p.write_bytes(rw2_buf)
                        subprocess.run([unproc, "-T", str(p)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        arr = _read_simple_tiff_u16(Path(str(p) + ".tiff"))
                elif meta.codec == CODEC_PANA_CMP_V6 and meta.bpp == 12:
                    arr = unpack_cmp_v6_12b(payload, meta.sensor_w, meta.sensor_h)
                else:
                    raise
            if arr.shape[0] > meta.sensor_h:
                arr = arr[: meta.sensor_h, :]
    else:
        raise ValueError(f"Unknown .YPR codec ID {meta.codec}")

    if crop_active and (
        meta.crop_top > 0 or meta.crop_left > 0
        or meta.crop_bottom < meta.sensor_h or meta.crop_right < meta.sensor_w
    ):
        arr = arr[meta.crop_top : meta.crop_bottom, meta.crop_left : meta.crop_right]
    return arr


# ---------------------------------------------------------------------------
# Baseline CinemaDNG 1.4 Uncompressed 16-Bit CFA Writer (Zero tifffile dep)
# ---------------------------------------------------------------------------

def write_cinemadng_frame(out_path: Path, bayer_u16: np.ndarray, meta: RawFrameMeta, crop_applied: bool = True) -> None:
    """Write a standards-compliant Baseline CinemaDNG 1.4 (`.dng`) 16-bit uncompressed CFA frame."""
    h, w = bayer_u16.shape
    cfa = meta.cfa_pattern_bytes() if crop_applied else bytes(
        x for row in PANA_CFA_MAP.get(meta.cfa_id, PANA_CFA_MAP[1]) for x in row
    )
    # Build 2x2 BlackLevel table matching CFA 2x2 phase (0=R, 1=G, 2=B)
    ch_blacks = {0: meta.black_r, 1: meta.black_g, 2: meta.black_b}
    blk_4 = tuple(ch_blacks[c] for c in cfa)

    # AsShotNeutral = (G/R, 1.0, G/B) from Panasonic WB levels (tags 0x24..0x26)
    wb_r = max(1, meta.wb_r)
    wb_g = max(1, meta.wb_g)
    wb_b = max(1, meta.wb_b)
    as_shot_neutral = ((wb_g * 10000, wb_r * 10000), (10000, 10000), (wb_g * 10000, wb_b * 10000))

    raw_pixels = np.ascontiguousarray(bayer_u16, dtype="<u2").tobytes()
    strip_bytes = len(raw_pixels)

    # TIFF type sizes: 1=BYTE(1), 2=ASCII(1), 3=SHORT(2), 4=LONG(4), 5=RATIONAL(8), 10=SRATIONAL(8)
    extra = bytearray()
    entries: list[tuple[int, int, int, bytes]] = []

    def add_tag(tag: int, typ: int, cnt: int, payload: bytes) -> None:
        entries.append((tag, typ, cnt, payload))

    def add_ascii(tag: int, s: str) -> None:
        b = s.encode("ascii") + b"\x00"
        add_tag(tag, 2, len(b), b)

    def add_u16(tag: int, *vals: int) -> None:
        add_tag(tag, 3, len(vals), struct.pack(f"<{len(vals)}H", *vals))

    def add_u32(tag: int, *vals: int) -> None:
        add_tag(tag, 4, len(vals), struct.pack(f"<{len(vals)}I", *vals))

    def add_urational(tag: int, pairs: tuple[tuple[int, int], ...]) -> None:
        flat = [x for p in pairs for x in p]
        add_tag(tag, 5, len(pairs), struct.pack(f"<{len(flat)}I", *flat))

    def add_srational(tag: int, pairs: tuple[tuple[int, int], ...]) -> None:
        flat = [x for p in pairs for x in p]
        add_tag(tag, 10, len(pairs), struct.pack(f"<{len(flat)}i", *flat))

    add_u32(0x00FE, 0)                          # NewSubfileType = Full-resolution raw image
    add_u32(0x0100, w)                          # ImageWidth
    add_u32(0x0101, h)                          # ImageLength
    add_u16(0x0102, 16)                         # BitsPerSample = 16-bit container (WhiteLevel = 2^bpp - 1)
    add_u16(0x0103, 1)                          # Compression = Uncompressed
    add_u16(0x0106, 32803)                      # PhotometricInterpretation = CFA (Color Filter Array)
    add_ascii(0x010F, "Panasonic")              # Make
    add_ascii(0x0110, "DC-GH5S")                # Model
    add_u32(0x0111, 0)                          # StripOffsets (patched once header size is finalized)
    add_u16(0x0112, 1)                          # Orientation = Top-Left
    add_u16(0x0115, 1)                          # SamplesPerPixel = 1 (Bayer mosaic)
    add_u32(0x0116, h)                          # RowsPerStrip = full frame single strip
    add_u32(0x0117, strip_bytes)                # StripByteCounts
    add_u16(0x011C, 1)                          # PlanarConfiguration = Chunky
    add_ascii(0x0131, "Yi Peng RAW CinemaDNG")  # Software
    add_u16(0x828D, 2, 2)                       # CFARepeatPatternDim = 2x2
    add_tag(0x828E, 1, 4, cfa)                  # CFAPattern
    add_u16(0x8827, meta.iso & 0xFFFF)          # PhotographicSensitivity (ISO)
    add_tag(0xC612, 1, 4, b"\x01\x04\x00\x00")  # DNGVersion = 1.4.0.0
    add_tag(0xC613, 1, 4, b"\x01\x01\x00\x00")  # DNGBackwardVersion = 1.1.0.0
    add_ascii(0xC614, "Panasonic DC-GH5S")      # UniqueCameraModel
    add_u16(0xC619, 2, 2)                       # BlackLevelRepeatDim = 2x2
    add_u16(0xC61A, *blk_4)                     # BlackLevel (per 2x2 CFA cell)
    add_u32(0xC61D, meta.white_level)           # WhiteLevel (4095 for 12-bit, 16383 for 14-bit)
    add_urational(0xC61E, ((1, 1), (1, 1)))     # DefaultScale = 1:1 square pixels
    add_urational(0xC61F, ((0, 1), (0, 1)))     # DefaultCropOrigin
    add_urational(0xC620, ((w, 1), (h, 1)))     # DefaultCropSize
    add_srational(0xC621, GH5S_COLOR_MATRIX_D65)# ColorMatrix1 (D65 XYZ -> Camera)
    add_urational(0xC628, as_shot_neutral)      # AsShotNeutral
    add_u16(0xC65A, 21)                         # CalibrationIlluminant1 = 21 (D65)
    add_srational(0xC764, ((meta.fps_num, meta.fps_den),))  # CinemaDNG FrameRate (e.g. 24000/1001)

    # TIFF mandates tags sorted strictly in ascending tag order
    entries.sort(key=lambda e: e[0])
    ifd_off = 8
    ifd_size = 2 + len(entries) * 12 + 4
    extra_base = ifd_off + ifd_size

    ifd_buf = bytearray()
    ifd_buf.extend(struct.pack("<H", len(entries)))
    strip_off_pos = -1
    for tag, typ, cnt, payload in entries:
        if tag == 0x0111:
            strip_off_pos = 8 + len(ifd_buf) + 8
        if len(payload) <= 4:
            val_field = payload.ljust(4, b"\x00")
        else:
            if len(extra) & 1:
                extra.append(0)
            off = extra_base + len(extra)
            extra.extend(payload)
            val_field = struct.pack("<I", off)
        ifd_buf.extend(struct.pack("<HHI", tag, typ, cnt) + val_field)
    ifd_buf.extend(struct.pack("<I", 0))  # next IFD = 0

    hdr_total = extra_base + len(extra)
    pad_len = (-hdr_total) % 16
    pixel_offset = hdr_total + pad_len
    assert strip_off_pos > 0

    out = bytearray(b"II*\x00\x08\x00\x00\x00")
    out.extend(ifd_buf)
    out.extend(extra)
    out.extend(b"\x00" * pad_len)
    struct.pack_into("<I", out, strip_off_pos, pixel_offset)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(out)
        f.write(raw_pixels)


def expected_ypr_frame_bytes(meta: RawFrameMeta) -> int:
    """Compute exact per-frame payload byte size for constant-bitrate `.YPR` streams."""
    if meta.codec == CODEC_PANA_CMP_V6:
        px_per_blk = 14 if meta.bpp == 12 else 11
        assert meta.sensor_w % px_per_blk == 0, f"CMP v6 stride {meta.sensor_w} not multiple of {px_per_blk}"
        return (meta.sensor_w // px_per_blk) * 16 * meta.sensor_h
    if meta.codec == CODEC_NOCMP_C7:
        px_per_blk = 10 if meta.bpp == 12 else 9
        assert meta.sensor_w % px_per_blk == 0, f"C7 stride {meta.sensor_w} not multiple of {px_per_blk}"
        return (meta.sensor_w // px_per_blk) * 16 * meta.sensor_h
    if meta.codec == CODEC_NOCMP_U16:
        return meta.sensor_w * 2 * meta.sensor_h
    if meta.codec == CODEC_NOCMP_12P:
        return (meta.sensor_w * meta.sensor_h * 3) // 2
    raise ValueError(f"Cannot infer constant frame size for codec={meta.codec}")


def iter_ypr_frames(ypr_path: Path):
    """Yield `(frame_idx, pts_us, meta, payload)` across `.YPR` v1, fixed v2, or streaming auto-EOF v2 (`n_frames=0`)."""
    file_size = ypr_path.stat().st_size
    with open(ypr_path, "rb") as f:
        meta, ver, data_offset, n_frames = unpack_ypr_header_ext(f.read(YPR_HDR_SIZE))
        if ver == YPR_VERSION_V2:
            if n_frames == 0:
                # Continuous streaming mode (`record-raw`): derive frame count directly from file EOF
                # so no seek-back is needed on camera and recordings remain power-loss resilient.
                if data_offset < YPR_HDR_SIZE:
                    raise ValueError(f"Invalid streaming .YPR v2 data_offset={data_offset}")
                frame_bytes = 0
                if data_offset >= YPR_HDR_SIZE + YPR_FRM_SIZE:
                    _idx0, nb0, _pts0 = struct.unpack(YPR_FRM_FMT, f.read(YPR_FRM_SIZE))
                    if nb0 > 0:
                        frame_bytes = nb0
                if frame_bytes == 0:
                    frame_bytes = expected_ypr_frame_bytes(meta)
                payload_span = max(0, file_size - data_offset)
                auto_frames = payload_span // frame_bytes
                f.seek(data_offset)
                for idx in range(auto_frames):
                    payload = f.read(frame_bytes)
                    if len(payload) < frame_bytes:
                        break
                    pts_us = int(round(idx * 1_000_000 * meta.fps_den / meta.fps_num))
                    yield idx, pts_us, meta, payload
                return
            if data_offset < YPR_HDR_SIZE + n_frames * YPR_FRM_SIZE:
                raise ValueError(f"Invalid .YPR v2 data_offset={data_offset} for {n_frames} frames")
            index_blob = f.read(n_frames * YPR_FRM_SIZE)
            if len(index_blob) < n_frames * YPR_FRM_SIZE:
                raise EOFError(f"Truncated .YPR v2 frame index in {ypr_path}")
            f.seek(data_offset)
            for i in range(n_frames):
                idx, n_bytes, pts_us = struct.unpack_from(YPR_FRM_FMT, index_blob, i * YPR_FRM_SIZE)
                payload = f.read(n_bytes)
                if len(payload) < n_bytes:
                    raise EOFError(f"Truncated .YPR v2 frame #{idx} payload ({len(payload)}/{n_bytes} B)")
                yield idx, pts_us, meta, payload
            return
        while True:
            fhdr = f.read(YPR_FRM_SIZE)
            if not fhdr:
                break
            if len(fhdr) < YPR_FRM_SIZE:
                raise EOFError(f"Truncated .YPR frame header in {ypr_path}")
            idx, n_bytes, pts_us = struct.unpack(YPR_FRM_FMT, fhdr)
            payload = f.read(n_bytes)
            if len(payload) < n_bytes:
                raise EOFError(f"Truncated .YPR frame #{idx} payload ({len(payload)}/{n_bytes} B)")
            yield idx, pts_us, meta, payload


def pack_rw2_list_to_ypr(rw2_paths: list[Path], out_ypr: Path, fps_num: int = 24000, fps_den: int = 1001) -> int:
    """Pack one or more GH5S `.RW2` files into a `.YPR` container for pipeline testing."""
    meta0, _ = parse_rw2_file(rw2_paths[0])
    meta0.fps_num = fps_num
    meta0.fps_den = fps_den
    out_ypr.parent.mkdir(parents=True, exist_ok=True)
    with open(out_ypr, "wb") as f:
        f.write(pack_ypr_header(meta0))
        for idx, p in enumerate(rw2_paths):
            m, payload = parse_rw2_file(p)
            if (m.sensor_w, m.sensor_h, m.bpp, m.codec) != (meta0.sensor_w, meta0.sensor_h, meta0.bpp, meta0.codec):
                raise ValueError(f"{p} geometry/format differs from {rw2_paths[0]}")
            pts_us = int(round(idx * 1_000_000 * fps_den / fps_num))
            f.write(struct.pack(YPR_FRM_FMT, idx, len(payload), pts_us))
            f.write(payload)
    return len(rw2_paths)


def _parse_fps(fps_str: str) -> tuple[int, int]:
    s = fps_str.strip().lower().rstrip("p")
    if s in ("23.976", "23.98"):
        return 24000, 1001
    if s in ("29.97",):
        return 30000, 1001
    if s in ("59.94",):
        return 60000, 1001
    if "/" in s:
        a, b = s.split("/", 1)
        return int(a), int(b)
    if "." in s:
        return int(round(float(s) * 1000)), 1000
    return int(s), 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Convert GH5S .YPR / .RW2 RAW streams into 16-bit Bayer CinemaDNG (.dng).")
    ap.add_argument("inputs", nargs="+", type=Path, help="Input .YPR stream, .RW2 file(s), or folder of .RW2 files")
    ap.add_argument("-o", "--out", type=Path, required=True, help="Output directory for CinemaDNG sequence (or .dng/.ypr file)")
    ap.add_argument("--fps", default="23.976", help="CinemaDNG FrameRate tag (default: 23.976)")
    ap.add_argument("--no-crop", action="store_true", help="Keep optical black / DMA padding borders uncropped")
    ap.add_argument("--pack-ypr", action="store_true", help="Pack input .RW2 file(s) into a .YPR stream at --out")
    ap.add_argument("--max-frames", type=int, default=0, help="Stop after N frames (0 = all)")
    args = ap.parse_args(argv)

    fps_num, fps_den = _parse_fps(args.fps)
    crop = not args.no_crop

    src_files: list[Path] = []
    for inp in args.inputs:
        if inp.is_dir():
            src_files.extend(sorted(inp.glob("*.RW2")) + sorted(inp.glob("*.rw2")) + sorted(inp.glob("*.ypr")))
        else:
            src_files.append(inp)
    if not src_files:
        raise SystemExit("No .YPR or .RW2 files found.")

    if args.pack_ypr:
        n = pack_rw2_list_to_ypr(src_files, args.out, fps_num=fps_num, fps_den=fps_den)
        print(f"[OK] Packed {n} .RW2 frame(s) -> {args.out} ({args.out.stat().st_size / 1e6:.2f} MB)")
        return 0

    t0 = time.monotonic()
    written = 0
    if len(src_files) == 1 and src_files[0].suffix.lower() == ".ypr":
        out_dir = args.out if args.out.suffix.lower() != ".dng" else args.out.parent
        stem = src_files[0].stem
        for idx, _pts_us, meta, payload in iter_ypr_frames(src_files[0]):
            if args.fps:
                meta.fps_num, meta.fps_den = fps_num, fps_den
            bayer = decode_bayer_frame(meta, payload, crop_active=crop)
            dst = args.out if (args.out.suffix.lower() == ".dng" and args.max_frames == 1) else (out_dir / f"{stem}_{idx:06d}.dng")
            write_cinemadng_frame(dst, bayer, meta, crop_applied=crop)
            written += 1
            if args.max_frames and written >= args.max_frames:
                break
    else:
        single_file_out = len(src_files) == 1 and args.out.suffix.lower() == ".dng"
        for idx, p in enumerate(src_files):
            meta, payload = parse_rw2_file(p)
            meta.fps_num, meta.fps_den = fps_num, fps_den
            bayer = decode_bayer_frame(meta, payload, crop_active=crop)
            dst = args.out if single_file_out else (args.out / f"{p.stem}_{idx:06d}.dng")
            write_cinemadng_frame(dst, bayer, meta, crop_applied=crop)
            written += 1
            if args.max_frames and written >= args.max_frames:
                break

    dt = max(1e-6, time.monotonic() - t0)
    print(f"[OK] Wrote {written} CinemaDNG 16-bit frame(s) to {args.out} in {dt:.2f}s ({written / dt:.1f} fps).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

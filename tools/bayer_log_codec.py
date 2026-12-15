#!/usr/bin/env python3
"""
GH5S Voie B — Compressed Cinema RAW (Bayer-Log 10-bit via GAIA H.264 10-bit 4:2:2 ALL-I).

Implements the exact bit-accurate math of the freestanding ARMv7 Cortex-A7 NEON kernel
(`osd_c/bayer_neon_kernel.c`) and the GAIA 4-plane 10-bit 4:2:2 raster layout decoded
from GH5S V2.5 `postboot2` (`0x072DECD8`):
  - Bijection of `W x H` RGGB Bayer (e.g. `4080 x 2720` Wide Open Gate) into a
    `W x (H/2)` 10-bit 4:2:2 YUV frame (`4080 x 1360` = 21,675 MB = 58.8% of H.264 L5.1):
      * `Y`  (W x H/2)   = `Gr` and `Gb` (either side-by-side `[Gr | Gb]` or interleaved `[Gr, Gb]`)
      * `Cb` (W/2 x H/2) = `R` photosites (zero chroma subsampling loss!)
      * `Cr` (W/2 x H/2) = `B` photosites (zero chroma subsampling loss!)
  - Pure-NEON branchless 12-bit linear <-> 10-bit piecewise-linear Log (`YPLG10`):
      s = max(0, 8 - clz16(x))   [0..4]
      y = (s << 7) + (x >> s) + 64   [64..831, strictly inside Legal 64..940 & Full 0..1023]
    * Bit-exact 1:1 LOSSLESS across `0..255` (covers IMX294 optical black `128` + first stop of shadows)
    * 128 codes/stop across all 4 upper stops (1.6x finer than V-Log L / ARRI LogC3)
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.ypr2dng import (
    RawFrameMeta,
    decode_bayer_frame,
    parse_rw2_file,
    write_cinemadng_frame,
)

YPLG10_OFFSET = 64
YPLG10_MAX_U = 767  # 64..831


# ---------------------------------------------------------------------------
# Exact GAIA 10-bit 4:2:2 Stride Calculator (ROM postboot2 0x072DECD8)
# ---------------------------------------------------------------------------

def gaia_stride_upper_lower(width: int) -> tuple[int, int]:
    """Exact DDR3 bank-conflict-free (stride_U, stride_L) from GH5S V2.5 `0x072DECD8`."""
    def _calc(n_bytes: int, is_wide: bool) -> int:
        if not is_wide:
            # Small width branch @ 0x072deea4
            r4 = (((n_bytes + 511) >> 12) << 3) + 4
            return (((n_bytes + 511) >> 12) << 12) + (2304 if r4 >= ((n_bytes + 511) >> 9) else 6400)
        r4 = (((n_bytes + 255) >> 12) << 3) + 4
        r0 = n_bytes + 511
        sub = 256 if n_bytes > 255 else 0
        if r4 >= ((r0 - 256) >> 9):
            return (((r0 - sub) >> 12) << 12) + 2304
        return (((r0 - sub) >> 12) << 12) + 6400

    stride_u = _calc(width, width > 255)
    stride_l = _calc(width >> 2, width >= 1024)
    return stride_u & 0xFFFF, stride_l & 0xFFFF


# ---------------------------------------------------------------------------
# Pure-NEON Branchless 12-bit <-> 10-bit Piecewise-Linear Log (`YPLG10`)
# ---------------------------------------------------------------------------

def yplg10_encode_u12(x_u12: np.ndarray) -> np.ndarray:
    """Bit-exact match with ARMv7 NEON `yplg10_enc_8px`: `x in [0..4095]` -> `y in [64..831]`."""
    x = np.clip(x_u12, 0, 4095).astype(np.uint16)
    s = np.zeros_like(x)
    s = np.where(x >= 256, 1, s)
    s = np.where(x >= 512, 2, s)
    s = np.where(x >= 1024, 3, s)
    s = np.where(x >= 2048, 4, s)
    y = (s << 7) + (x >> s) + YPLG10_OFFSET
    return y.astype(np.uint16)


def yplg10_decode_u12(y_u10: np.ndarray, midpoint: bool = True) -> np.ndarray:
    """Exact inverse of `yplg10_encode_u12`: `y in [0..1023]` -> `x in [0..4095]`."""
    u = np.clip(y_u10.astype(np.int32) - YPLG10_OFFSET, 0, YPLG10_MAX_U).astype(np.uint16)
    s = np.where(u >= 256, (u >> 7) - 1, 0).astype(np.uint16)
    mant = np.where(u >= 256, (u & 127) | 128, u).astype(np.uint16)
    half = np.where(s > 0, (1 << np.maximum(s.astype(np.int32) - 1, 0)).astype(np.uint16), np.uint16(0)) if midpoint else 0
    x = (mant << s) + half
    return np.clip(x, 0, 4095).astype(np.uint16)


# ---------------------------------------------------------------------------
# Bijection: RGGB Bayer (H, W) <-> 10-bit 4:2:2 YUV (H/2, W) + GAIA 4-Plane
# ---------------------------------------------------------------------------

def bayer12_to_yuv422p10(
    bayer_u12: np.ndarray,
    layout: str = "side_by_side",
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Pack `(H, W)` 12-bit RGGB Bayer into `(Y, Cb, Cr)` 10-bit 4:2:2 planes:
      Y:  (H/2, W)   uint16 in [64..831]
      Cb: (H/2, W/2) uint16 in [64..831]  (= Red)
      Cr: (H/2, W/2) uint16 in [64..831]  (= Blue)
    """
    h, w = bayer_u12.shape
    assert (h & 1) == 0 and (w & 1) == 0, f"Bayer dimensions must be even, got {w}x{h}"
    r = yplg10_encode_u12(bayer_u12[0::2, 0::2])
    gr = yplg10_encode_u12(bayer_u12[0::2, 1::2])
    gb = yplg10_encode_u12(bayer_u12[1::2, 0::2])
    b = yplg10_encode_u12(bayer_u12[1::2, 1::2])

    y = np.empty((h // 2, w), dtype=np.uint16)
    if layout == "side_by_side":
        y[:, : w // 2] = gr
        y[:, w // 2 :] = gb
    elif layout == "interleaved":
        y[:, 0::2] = gr
        y[:, 1::2] = gb
    else:
        raise ValueError(f"Unknown layout: {layout}")
    return y, r, b


def yuv422p10_to_bayer12(
    y: np.ndarray,
    cb: np.ndarray,
    cr: np.ndarray,
    layout: str = "side_by_side",
    midpoint: bool = True,
) -> np.ndarray:
    """Invert `bayer12_to_yuv422p10` back to `(H, W)` 12-bit RGGB Bayer."""
    hy, w = y.shape
    h = hy * 2
    if layout == "side_by_side":
        gr = y[:, : w // 2]
        gb = y[:, w // 2 :]
    elif layout == "interleaved":
        gr = y[:, 0::2]
        gb = y[:, 1::2]
    else:
        raise ValueError(f"Unknown layout: {layout}")

    out = np.empty((h, w), dtype=np.uint16)
    out[0::2, 0::2] = yplg10_decode_u12(cb, midpoint=midpoint)
    out[0::2, 1::2] = yplg10_decode_u12(gr, midpoint=midpoint)
    out[1::2, 0::2] = yplg10_decode_u12(gb, midpoint=midpoint)
    out[1::2, 1::2] = yplg10_decode_u12(cr, midpoint=midpoint)
    return out


def pack_gaia_4plane(y: np.ndarray, cb: np.ndarray, cr: np.ndarray) -> tuple[bytes, bytes, bytes, bytes, int, int]:
    """
    Pack `(Y, Cb, Cr)` 10-bit 4:2:2 into exact GH5S GAIA 4-plane format (`0x072DECD8`):
      - `YU`: 8-bit MSB of Y, stride `stride_U`
      - `CU`: 8-bit MSB of interleaved `[Cb, Cr]`, stride `stride_U`
      - `YL`: 2-bit LSB of Y (4 px/byte LSB-first), stride `stride_L`
      - `CL`: 2-bit LSB of interleaved `[Cb, Cr]` (4 samples/byte LSB-first), stride `stride_L`
    """
    hy, w = y.shape
    assert (w & 3) == 0
    stride_u, stride_l = gaia_stride_upper_lower(w)
    c_int = np.empty((hy, w), dtype=np.uint16)
    c_int[:, 0::2] = cb
    c_int[:, 1::2] = cr

    yu = np.zeros((hy, stride_u), dtype=np.uint8)
    cu = np.zeros((hy, stride_u), dtype=np.uint8)
    yl = np.zeros((hy, stride_l), dtype=np.uint8)
    cl = np.zeros((hy, stride_l), dtype=np.uint8)

    yu[:, :w] = (y >> 2).astype(np.uint8)
    cu[:, :w] = (c_int >> 2).astype(np.uint8)
    y_l = (y & 3).astype(np.uint8).reshape(hy, w // 4, 4)
    c_l = (c_int & 3).astype(np.uint8).reshape(hy, w // 4, 4)
    yl[:, : w // 4] = y_l[:, :, 0] | (y_l[:, :, 1] << 2) | (y_l[:, :, 2] << 4) | (y_l[:, :, 3] << 6)
    cl[:, : w // 4] = c_l[:, :, 0] | (c_l[:, :, 1] << 2) | (c_l[:, :, 2] << 4) | (c_l[:, :, 3] << 6)
    return yu.tobytes(), cu.tobytes(), yl.tobytes(), cl.tobytes(), stride_u, stride_l


def unpack_gaia_4plane(
    yu_b: bytes, cu_b: bytes, yl_b: bytes, cl_b: bytes, width: int, height_y: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Invert `pack_gaia_4plane` back to `(Y, Cb, Cr)` 10-bit 4:2:2."""
    stride_u, stride_l = gaia_stride_upper_lower(width)
    yu = np.frombuffer(yu_b, dtype=np.uint8).reshape(height_y, stride_u)[:, :width].astype(np.uint16)
    cu = np.frombuffer(cu_b, dtype=np.uint8).reshape(height_y, stride_u)[:, :width].astype(np.uint16)
    yl = np.frombuffer(yl_b, dtype=np.uint8).reshape(height_y, stride_l)[:, : width // 4]
    cl = np.frombuffer(cl_b, dtype=np.uint8).reshape(height_y, stride_l)[:, : width // 4]

    y_lsb = np.stack([yl & 3, (yl >> 2) & 3, (yl >> 4) & 3, (yl >> 6) & 3], axis=2).reshape(height_y, width).astype(np.uint16)
    c_lsb = np.stack([cl & 3, (cl >> 2) & 3, (cl >> 4) & 3, (cl >> 6) & 3], axis=2).reshape(height_y, width).astype(np.uint16)
    y = (yu << 2) | y_lsb
    c_int = (cu << 2) | c_lsb
    return y, c_int[:, 0::2].copy(), c_int[:, 1::2].copy()


# ---------------------------------------------------------------------------
# End-to-End H.264 10-bit 4:2:2 ALL-I Roundtrip Benchmark (Voie B Validation)
# ---------------------------------------------------------------------------

def eval_h264_roundtrip(
    rw2_path: Path,
    bitrates_mbps: tuple[int, ...] = (400, 500, 600),
    layouts: tuple[str, ...] = ("side_by_side", "interleaved"),
    out_dng: Path | None = None,
) -> list[dict[str, float | str | int]]:
    """
    Encode a real GH5S `.RW2` (quantized to 12-bit sensor mode 5) via Voie B Bayer-Log 10-bit
    through `ffmpeg libx264` 10-bit 4:2:2 ALL-I (`-g 1`) at target bitrates, decode back to
    linear 12-bit Bayer, and measure PSNR, shadow RMSE (below 512), highlight error, and real size.
    """
    ff = shutil.which("ffmpeg")
    if not ff:
        raise RuntimeError("ffmpeg is required for H.264 10-bit 4:2:2 ALL-I roundtrip benchmark.")

    meta, payload = parse_rw2_file(rw2_path)
    bayer_raw = decode_bayer_frame(meta, payload, crop_active=True)
    # Match exact 16x16 macroblock dimensions for H.264 4:2:2 (W%16==0, (H/2)%16==0 => H%32==0)
    h0, w0 = bayer_raw.shape
    w = (w0 // 16) * 16
    h = (h0 // 32) * 32
    bayer_raw = bayer_raw[:h, :w]

    # Convert 14-bit Still .RW2 to 12-bit Movie/ESHTR sensor scale (black 512 -> 128, white 16383 -> 4095)
    if meta.bpp == 14:
        bayer12 = (bayer_raw >> 2).astype(np.uint16)
        blk = meta.black_g >> 2
    else:
        bayer12 = bayer_raw.astype(np.uint16)
        blk = meta.black_g

    # Pure YPLG10 quantization baseline (before H.264 DCT)
    y0, cb0, cr0 = bayer12_to_yuv422p10(bayer12, layout="side_by_side")
    rec_q = yuv422p10_to_bayer12(y0, cb0, cr0, layout="side_by_side")
    err_q = rec_q.astype(np.float64) - bayer12.astype(np.float64)
    psnr_q = 20.0 * np.log10(4095.0 / max(1e-9, float(np.sqrt(np.mean(err_q * err_q)))))
    sh_mask = bayer12 < 256
    sh_rmse_q = float(np.sqrt(np.mean(err_q[sh_mask] ** 2))) if np.any(sh_mask) else 0.0
    print(
        f"=== Voie B Benchmark on {rw2_path.name} ({w}x{h} 12-bit, ISO {meta.iso}, black={blk}) ===\n"
        f"  GAIA 10b 4:2:2 frame   : {w}x{h // 2} ({(w // 16) * (h // 32)} MB = {(w // 16) * (h // 32) / 36864 * 100:.1f}% L5.1)\n"
        f"  YPLG10 curve alone     : PSNR={psnr_q:.2f} dB  RMSE={np.sqrt(np.mean(err_q**2)):.2f} LSB  "
        f"shadow(<256)_RMSE={sh_rmse_q:.3f} LSB (LOSSLESS!)  max_err={int(np.max(np.abs(err_q)))} LSB"
    )

    results: list[dict[str, float | str | int]] = []
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        for layout in layouts:
            y, cb, cr = bayer12_to_yuv422p10(bayer12, layout=layout)
            # Verify GAIA 4-plane pack/unpack is 100% bit-exact
            yu_b, cu_b, yl_b, cl_b, su, sl = pack_gaia_4plane(y, cb, cr)
            y_u, cb_u, cr_u = unpack_gaia_4plane(yu_b, cu_b, yl_b, cl_b, w, h // 2)
            assert np.array_equal(y, y_u) and np.array_equal(cb, cb_u) and np.array_equal(cr, cr_u)

            raw_yuv = td_p / f"in_{layout}.yuv"
            with open(raw_yuv, "wb") as f:
                f.write(np.ascontiguousarray(y, dtype="<u2").tobytes())
                f.write(np.ascontiguousarray(cb, dtype="<u2").tobytes())
                f.write(np.ascontiguousarray(cr, dtype="<u2").tobytes())

            for mbps in bitrates_mbps:
                out_mov = td_p / f"voieB_{layout}_{mbps}M.mov"
                dec_yuv = td_p / f"dec_{layout}_{mbps}M.yuv"
                # Enforce strict per-frame ALL-I VBV budget matching GH5S GAIA 23.976p CBR:
                # 1 frame = mbps * 1001 / 24 kbits (e.g. 400M -> 16.68 Mbits = 2.09 MB/frame)
                frame_kbits = max(1000, int(round(mbps * 1001 / 24.0)))
                cmd_enc = [
                    ff, "-y", "-loglevel", "error",
                    "-f", "rawvideo", "-pix_fmt", "yuv422p10le",
                    "-s:v", f"{w}x{h // 2}", "-r", "24000/1001", "-i", str(raw_yuv),
                    "-c:v", "libx264", "-profile:v", "high422", "-pix_fmt", "yuv422p10le",
                    "-g", "1", "-keyint_min", "1", "-preset", "medium",
                    "-b:v", f"{mbps}M", "-maxrate", f"{mbps}M", "-bufsize", f"{frame_kbits}k",
                    "-x264-params", "vbv-init=1.0:aq-mode=0:deblock=-2,-2:chroma-qp-offset=0:fullrange=on",
                    str(out_mov),
                ]
                subprocess.run(cmd_enc, check=True)
                mov_bytes = out_mov.stat().st_size
                eff_mbps = mov_bytes * 8 * (24000 / 1001) / 1e6

                cmd_dec = [
                    ff, "-y", "-loglevel", "error",
                    "-i", str(out_mov),
                    "-f", "rawvideo", "-pix_fmt", "yuv422p10le",
                    str(dec_yuv),
                ]
                subprocess.run(cmd_dec, check=True)
                blob = dec_yuv.read_bytes()
                hy = h // 2
                n_y = w * hy
                n_c = (w // 2) * hy
                yd = np.frombuffer(blob, dtype="<u2", count=n_y, offset=0).reshape(hy, w)
                cbd = np.frombuffer(blob, dtype="<u2", count=n_c, offset=n_y * 2).reshape(hy, w // 2)
                crd = np.frombuffer(blob, dtype="<u2", count=n_c, offset=(n_y + n_c) * 2).reshape(hy, w // 2)

                rec12 = yuv422p10_to_bayer12(yd, cbd, crd, layout=layout)
                diff = rec12.astype(np.float64) - bayer12.astype(np.float64)
                rmse = float(np.sqrt(np.mean(diff * diff)))
                psnr = 20.0 * np.log10(4095.0 / max(1e-9, rmse))
                sh_rmse = float(np.sqrt(np.mean(diff[sh_mask] ** 2))) if np.any(sh_mask) else 0.0
                # Also measure noise-std preservation in shadows (checks if DCT smears/boils grain!)
                orig_sh_std = float(np.std(bayer12[sh_mask].astype(np.float64))) if np.any(sh_mask) else 0.0
                rec_sh_std = float(np.std(rec12[sh_mask].astype(np.float64))) if np.any(sh_mask) else 0.0
                grain_ratio = (rec_sh_std / orig_sh_std * 100.0) if orig_sh_std > 0 else 100.0

                row = {
                    "layout": layout,
                    "target_mbps": mbps,
                    "actual_mbps": eff_mbps,
                    "mb_per_s": eff_mbps / 8.0,
                    "psnr_db": psnr,
                    "rmse_lsb": rmse,
                    "shadow_rmse_lsb": sh_rmse,
                    "grain_retention_pct": grain_ratio,
                }
                results.append(row)
                print(
                    f"  [{layout:12s} @ {mbps:3d}M] actual={eff_mbps:5.1f} Mbps ({eff_mbps/8:4.1f} MB/s)  "
                    f"PSNR={psnr:5.2f} dB  RMSE={rmse:5.2f} LSB  shadow_RMSE={sh_rmse:4.2f} LSB  grain={grain_ratio:5.1f}%"
                )

                if out_dng is not None and layout == layouts[0] and mbps == bitrates_mbps[-1]:
                    m_out = RawFrameMeta(
                        sensor_w=w, sensor_h=h,
                        crop_top=0, crop_left=0, crop_bottom=h, crop_right=w,
                        bpp=12, cfa_id=meta.cfa_id,
                        iso=meta.iso, wb_r=meta.wb_r, wb_g=meta.wb_g, wb_b=meta.wb_b,
                        black_r=meta.black_r >> (2 if meta.bpp == 14 else 0),
                        black_g=meta.black_g >> (2 if meta.bpp == 14 else 0),
                        black_b=meta.black_b >> (2 if meta.bpp == 14 else 0),
                        white_level=4095,
                    )
                    write_cinemadng_frame(out_dng, rec12, m_out, crop_applied=True)
                    print(f"  [OK] Wrote decoded Voie B CinemaDNG sample -> {out_dng}")
    return results


def self_test() -> int:
    """Offline bit-exact unit tests for YPLG10 curve, GAIA 0x072DECD8 strides, and 4-plane pack/unpack."""
    # 1. Exhaustive 0..4095 YPLG10 curve test
    all12 = np.arange(4096, dtype=np.uint16)
    y = yplg10_encode_u12(all12)
    assert int(y.min()) == 64 and int(y.max()) == 831
    assert np.all(np.diff(y.astype(np.int32)) >= 0), "YPLG10 not monotonic!"
    rec = yplg10_decode_u12(y, midpoint=False)
    assert np.array_equal(rec[:256], all12[:256]), "YPLG10 must be 100% lossless for 0..255!"
    max_rel = float(np.max(np.abs(rec[256:].astype(np.float64) - all12[256:]) / all12[256:]))
    assert max_rel < 0.008, f"YPLG10 relative error too high: {max_rel}"

    # 2. GAIA stride exact match with ROM 0x072DECD8
    su, sl = gaia_stride_upper_lower(4080)
    assert (su, sl) == (6400, 2304), f"Unexpected 4080 strides: {(su, sl)}"
    su2, sl2 = gaia_stride_upper_lower(3744)
    assert (su2, sl2) == (6400, 2304), f"Unexpected 3744 strides: {(su2, sl2)}"

    # 3. 4-plane pack/unpack exact roundtrip
    rng = np.random.default_rng(42)
    syn = rng.integers(0, 4096, size=(64, 128), dtype=np.uint16)
    for layout in ("side_by_side", "interleaved"):
        yy, cb, cr = bayer12_to_yuv422p10(syn, layout=layout)
        yu, cu, yl, cl, _, _ = pack_gaia_4plane(yy, cb, cr)
        yy2, cb2, cr2 = unpack_gaia_4plane(yu, cu, yl, cl, 128, 32)
        assert np.array_equal(yy, yy2) and np.array_equal(cb, cb2) and np.array_equal(cr, cr2)
        b_out = yuv422p10_to_bayer12(yy2, cb2, cr2, layout=layout, midpoint=False)
        assert np.array_equal(b_out[syn < 256], syn[syn < 256])

    print(f"[PASS] bayer_log_codec self-test: YPLG10 0..255 lossless, max_rel={max_rel*100:.2f}%, GAIA 4080 strides=({su},{sl}), 4-plane exact!")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="GH5S Voie B Bayer-Log 10-bit GAIA ALL-I Codec & Roundtrip Evaluator.")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("self-test", help="Run bit-exact offline unit tests")

    sp_eval = sub.add_parser("eval-rw2", help="Run full Voie B H.264 10-bit 4:2:2 ALL-I roundtrip on a real GH5S .RW2")
    sp_eval.add_argument("rw2", type=Path, help="Input GH5S .RW2 file")
    sp_eval.add_argument("--bitrates", default="400,500,600", help="Comma-separated Mbps values (default: 400,500,600)")
    sp_eval.add_argument("--out-dng", type=Path, default=None, help="Optional output CinemaDNG path for visual check")

    args = ap.parse_args(argv)
    cmd = args.cmd or "self-test"
    if cmd == "self-test":
        return self_test()
    if cmd == "eval-rw2":
        brs = tuple(int(x) for x in args.bitrates.split(",") if x.strip())
        eval_h264_roundtrip(args.rw2, bitrates_mbps=brs, out_dng=args.out_dng)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

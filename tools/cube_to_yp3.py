#!/usr/bin/env python3
"""
Convert any standard .cube 3D LUT (17^3 / 33^3 / 64^3 / 65^3) into a modular 2,304-byte `.YP3`
hardware 9x9x9 YCbCr signed-delta (`b8=15`) LUT file for Yi Peng OS on the Lumix DC-GH5S.

Drop generated `.YP3` files onto SD Card Slot 1 (`A:\\LUT1.YP3` .. `A:\\LUT4.YP3` or `A:\\CUSTOM.YP3`)
and hot-load them at 60fps in LiveView / Video / SOOC JPEG from Yi Peng OS (`5. SYSTEM -> SD LUT`),
with zero reflashing and zero reboot!

Binary `.YP3` layout (exact 2,304 bytes = 0x900):
  0x000..0x003 : Magic "YP3L" (0x4C335059 LE)
  0x004..0x00F : Null-padded ASCII display label (up to 11 chars + NUL, shown live in Yi Peng OS!)
  0x010..0x013 : IEEE CRC-32 of the 2,284-byte payload
  0x014..0x8FF : Exact 2,284-byte (0x8EC) Venus Engine 9x9x9 8-bank signed-delta LUT @ G_CUSTOM_LUT_BASE
"""
from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from patches.common import G_CUSTOM_LUT_BASE
from patches.film_sim import (
    FILM_SIM_EXT_BANK,
    FILM_SIM_SLOTS,
    pack_hw_lut_blob,
)

YP3_MAGIC = 0x4C335059  # "YP3L"
YP3_BLOB_LEN = 0x8EC    # 2,284 B
YP3_TOTAL_LEN = 0x900   # 2,304 B


def parse_cube_file(cube_path: Path) -> tuple[int, list[tuple[float, float, float]]]:
    """Parse an Adobe/Resolve .cube 3D LUT file (R fastest, then G, then B)."""
    size = 0
    dom_min = (0.0, 0.0, 0.0)
    dom_max = (1.0, 1.0, 1.0)
    table: list[tuple[float, float, float]] = []

    for raw_line in cube_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        up = line.upper()
        if up.startswith("TITLE"):
            continue
        if up.startswith("LUT_1D_SIZE"):
            raise ValueError("1D .cube LUTs are not supported; pass a 3D .cube LUT.")
        if up.startswith("LUT_3D_SIZE"):
            size = int(line.split()[1])
            continue
        if up.startswith("DOMAIN_MIN"):
            pts = [float(x) for x in line.split()[1:4]]
            dom_min = (pts[0], pts[1], pts[2])
            continue
        if up.startswith("DOMAIN_MAX"):
            pts = [float(x) for x in line.split()[1:4]]
            dom_max = (pts[0], pts[1], pts[2])
            continue
        if line[0] in "0123456789+-." and len(line.split()) >= 3:
            parts = line.split()
            r, g, b = float(parts[0]), float(parts[1]), float(parts[2])
            table.append((r, g, b))

    if size < 2 or len(table) != size * size * size:
        raise ValueError(f"Invalid .cube table: LUT_3D_SIZE={size}, entries={len(table)}")
    if dom_min != (0.0, 0.0, 0.0) or dom_max != (1.0, 1.0, 1.0):
        span = [max(1e-6, dom_max[i] - dom_min[i]) for i in range(3)]
        table = [
            (
                (r - dom_min[0]) / span[0],
                (g - dom_min[1]) / span[1],
                (b - dom_min[2]) / span[2],
            )
            for r, g, b in table
        ]
    return size, table


def make_trilinear_sampler(size: int, table: list[tuple[float, float, float]]):
    """Return trilinearly interpolated RGB->RGB callable over [0,1]^3 (.cube R-fastest order)."""
    n1 = size - 1
    s2 = size * size

    def sample(r: float, g: float, b: float) -> tuple[float, float, float]:
        rf = max(0.0, min(1.0, r)) * n1
        gf = max(0.0, min(1.0, g)) * n1
        bf = max(0.0, min(1.0, b)) * n1

        r0 = min(int(rf), n1 - 1)
        g0 = min(int(gf), n1 - 1)
        b0 = min(int(bf), n1 - 1)
        dr = rf - r0
        dg = gf - g0
        db = bf - b0

        c000 = table[b0 * s2 + g0 * size + r0]
        c100 = table[b0 * s2 + g0 * size + (r0 + 1)]
        c010 = table[b0 * s2 + (g0 + 1) * size + r0]
        c110 = table[b0 * s2 + (g0 + 1) * size + (r0 + 1)]
        c001 = table[(b0 + 1) * s2 + g0 * size + r0]
        c101 = table[(b0 + 1) * s2 + g0 * size + (r0 + 1)]
        c011 = table[(b0 + 1) * s2 + (g0 + 1) * size + r0]
        c111 = table[(b0 + 1) * s2 + (g0 + 1) * size + (r0 + 1)]

        out = []
        for ch in range(3):
            c00 = c000[ch] * (1.0 - dr) + c100[ch] * dr
            c10 = c010[ch] * (1.0 - dr) + c110[ch] * dr
            c01 = c001[ch] * (1.0 - dr) + c101[ch] * dr
            c11 = c011[ch] * (1.0 - dr) + c111[ch] * dr
            c0 = c00 * (1.0 - dg) + c10 * dg
            c1 = c01 * (1.0 - dg) + c11 * dg
            v = c0 * (1.0 - db) + c1 * db
            out.append(max(0.0, min(1.0, v)))
        return (out[0], out[1], out[2])

    return sample


def build_yp3_bytes(label: str, fn) -> bytes:
    """Pack a 2,304-byte `.YP3` SD LUT container with CRC-32 and 11-char ASCII name."""
    blob, desc_va = pack_hw_lut_blob(G_CUSTOM_LUT_BASE, fn)
    assert len(blob) == YP3_BLOB_LEN
    assert desc_va == G_CUSTOM_LUT_BASE + 0x88C

    clean_lbl = "".join(ch if 0x20 <= ord(ch) <= 0x7E else "_" for ch in label.strip())[:11]
    lbl_bytes = clean_lbl.encode("ascii").ljust(12, b"\x00")
    crc = zlib.crc32(blob) & 0xFFFFFFFF
    pkt = struct.pack("<I12sI", YP3_MAGIC, lbl_bytes, crc) + blob
    assert len(pkt) == YP3_TOTAL_LEN
    return pkt


def verify_yp3_bytes(data: bytes) -> tuple[str, int]:
    """Validate a 2,304-byte `.YP3` container and return `(label, crc32)`."""
    if len(data) != YP3_TOTAL_LEN:
        raise ValueError(f"Bad .YP3 length: {len(data)} != {YP3_TOTAL_LEN}")
    magic, raw_lbl, crc = struct.unpack_from("<I12sI", data, 0)
    if magic != YP3_MAGIC:
        raise ValueError(f"Bad .YP3 magic: 0x{magic:08x}")
    blob = data[0x14:]
    calc = zlib.crc32(blob) & 0xFFFFFFFF
    if calc != crc:
        raise ValueError(f"CRC-32 mismatch: header=0x{crc:08x}, computed=0x{calc:08x}")
    bank_counts = tuple(struct.unpack_from("<I", blob, 0x88C + b * 12)[0] for b in range(8))
    if bank_counts != (125, 100, 100, 80, 100, 80, 80, 64):
        raise ValueError(f"Bad Venus LUT bank counts: {bank_counts}")
    label = raw_lbl.split(b"\x00", 1)[0].decode("ascii", errors="replace")
    return label, crc


def main(argv: list[str] | None = None) -> int:
    presets = {name.lower().replace(" ", "_").replace(".", ""): (name, fn) for _, _, _, name, fn in FILM_SIM_SLOTS}
    for name, fn in FILM_SIM_EXT_BANK:
        presets[name.lower().replace(" ", "_").replace(".", "")] = (name, fn)

    ap = argparse.ArgumentParser(description="Convert .cube 3D LUT -> GH5S Yi Peng .YP3 hardware SD LUT")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("cube", nargs="?", type=Path, help="Input 3D .cube LUT file (Rec.709 / sRGB domain)")
    src.add_argument("--preset", choices=sorted(presets.keys()), help="Export a built-in Yi Peng film preset to .YP3")
    src.add_argument("--info", type=Path, help="Verify and inspect an existing .YP3 file")
    ap.add_argument("-o", "--output", type=Path, default=None, help="Output .YP3 file (e.g. LUT1.YP3)")
    ap.add_argument("--name", type=str, default=None, help="Short 11-char name displayed inside Yi Peng OS")
    args = ap.parse_args(argv)

    if args.info is not None:
        label, crc = verify_yp3_bytes(args.info.read_bytes())
        print(f"[OK] Valid .YP3: {args.info} ({YP3_TOTAL_LEN} B, label={label!r}, crc32=0x{crc:08x})")
        return 0

    if args.output is None:
        ap.error("the following arguments are required: -o/--output")

    if args.preset:
        full_name, fn = presets[args.preset]
        label = args.name or full_name[:11]
    else:
        assert args.cube is not None
        size, tbl = parse_cube_file(args.cube)
        fn = make_trilinear_sampler(size, tbl)
        label = args.name or args.cube.stem[:11]

    yp3 = build_yp3_bytes(label, fn)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(yp3)
    crc = struct.unpack_from("<I", yp3, 0x10)[0]
    shown = yp3[4:16].split(b"\x00", 1)[0].decode("ascii")
    print(f"[OK] Wrote {args.output} ({len(yp3)} B, label={shown!r}, crc32=0x{crc:08x})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

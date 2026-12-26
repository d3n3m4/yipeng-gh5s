#!/usr/bin/env python3
"""
Build script for Yi Peng Cinema OS freestanding Thumb-2 OSD engine (`osd_cinema.c`).
Compiles via clang + ld.lld + llvm-objcopy into `osd_cinema.bin` linked at 0x06AA6000,
and verifies:
  - 0 undefined symbols (pure freestanding, zero libgcc/libc)
  - Exact 8-byte entry vector table at 0x06AA6000 (+0=osd_gfx_hook, +4=osd_key_hook)
  - Size well within 136 KiB cave (0x06AA6000..0x06AC8000)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "osd_cinema.c"
LD = HERE / "osd.ld"
OBJ = HERE / "osd_cinema.o"
ELF = HERE / "osd_cinema.elf"
BIN = HERE / "osd_cinema.bin"
FONTS_BIN = HERE / "osd_fonts.bin"

RAW_SRC = HERE / "osd_raw_rec.c"
RAW_LD = HERE / "osd_raw_rec.ld"
RAW_OBJ = HERE / "osd_raw_rec.o"
RAW_ELF = HERE / "osd_raw_rec.elf"
RAW_BIN = HERE / "osd_raw_rec.bin"

WIFI_SRC = HERE / "osd_wifi_bridge.c"
WIFI_LD = HERE / "osd_wifi_bridge.ld"
WIFI_OBJ = HERE / "osd_wifi_bridge.o"
WIFI_ELF = HERE / "osd_wifi_bridge.elf"
WIFI_BIN = HERE / "osd_wifi_bridge.bin"


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        print(f"[FAIL] {' '.join(cmd)}", file=sys.stderr)
        print(p.stdout, file=sys.stderr)
        print(p.stderr, file=sys.stderr)
        sys.exit(p.returncode)
    return p.stdout


def build() -> Path:
    run([
        "clang",
        "--target=thumbv7a-none-eabi",
        "-mcpu=cortex-a9",
        "-mthumb",
        "-mfloat-abi=soft",
        "-Os",
        "-ffreestanding",
        "-fno-builtin",
        "-fno-pie",
        "-fno-stack-protector",
        "-fno-unwind-tables",
        "-fno-asynchronous-unwind-tables",
        "-ffunction-sections",
        "-fdata-sections",
        "-Wall", "-Wextra",
        "-c", str(SRC),
        "-o", str(OBJ),
    ])

    run([
        "ld.lld",
        "-T", str(LD),
        "--gc-sections",
        "-nostdlib",
        str(OBJ),
        "-o", str(ELF),
    ])

    run([
        "llvm-objcopy",
        "-O", "binary",
        "--remove-section=.pb4_rodata",
        str(ELF),
        str(BIN),
    ])

    run([
        "llvm-objcopy",
        "-O", "binary",
        "--only-section=.pb4_rodata",
        str(ELF),
        str(FONTS_BIN),
    ])

    raw = BIN.read_bytes()
    # Pad to 4-byte multiple (halfword-aligned for PatchSet.add_cave_bytes)
    if len(raw) % 4 != 0:
        raw += b"\x00" * (4 - (len(raw) % 4))
        BIN.write_bytes(raw)

    fonts_raw = FONTS_BIN.read_bytes()
    if len(fonts_raw) % 4 != 0:
        fonts_raw += b"\x00" * (4 - (len(fonts_raw) % 4))
        FONTS_BIN.write_bytes(fonts_raw)

    # Verify 5-entry vector disassembly
    dis = run([
        "llvm-objdump", "-d", "--triple=thumbv7a-none-eabi",
        "--start-address=0x06AA6000", "--stop-address=0x06AA6014", str(ELF),
    ])
    for sym in ("osd_gfx_entry", "osd_key_hook_impl", "osd_flip_entry", "osd_param_entry", "osd_flip2_entry"):
        assert sym in dis, f"Missing {sym} in entry table:\n{dis}"
    assert len(raw) <= 0x1FFE0, f"Binary too large: {len(raw)} bytes > 0x1FFE0 (131,040 B postboot3 Always-On ceiling)"
    assert 16 <= len(fonts_raw) <= 0xA800, f"osd_fonts.bin size out of bounds: {len(fonts_raw)} B (max 0xA800)"

    print(f"[OK] Built {BIN.name}: {len(raw)} bytes (0x06AA6000..0x{0x06AA6000 + len(raw):08x}, {0x1FFE0 - len(raw)} B free in PB3)")
    print(f"[OK] Built {FONTS_BIN.name}: {len(fonts_raw)} bytes (0x06ACA800..0x{0x06ACA800 + len(fonts_raw):08x}, {0xA800 - len(fonts_raw)} B free in PB4DATA)")
    for line in dis.splitlines():
        if "6aa600" in line.lower() or "6aa6010:" in line.lower():
            print("  ", line.strip())

    # Build standalone μITRON4 RAW Video SD consumer task (postboot4 @ 0x06AC6300..0x06AC7BFF)
    run([
        "clang",
        "--target=thumbv7a-none-eabi",
        "-mcpu=cortex-a7",
        "-mfpu=none",
        "-mthumb",
        "-mfloat-abi=soft",
        "-Os",
        "-ffreestanding",
        "-fno-builtin",
        "-fno-pie",
        "-fno-stack-protector",
        "-fno-unwind-tables",
        "-fno-asynchronous-unwind-tables",
        "-ffunction-sections",
        "-fdata-sections",
        "-Wall", "-Wextra",
        "-c", str(RAW_SRC),
        "-o", str(RAW_OBJ),
    ])

    run([
        "ld.lld",
        "-T", str(RAW_LD),
        "--gc-sections",
        "-nostdlib",
        str(RAW_OBJ),
        "-o", str(RAW_ELF),
    ])

    run([
        "llvm-objcopy",
        "-O", "binary",
        str(RAW_ELF),
        str(RAW_BIN),
    ])

    raw_rec = RAW_BIN.read_bytes()
    if len(raw_rec) % 4 != 0:
        raw_rec += b"\x00" * (4 - (len(raw_rec) % 4))
        RAW_BIN.write_bytes(raw_rec)

    raw_dis = run([
        "llvm-objdump", "-d", "--triple=thumbv7a-none-eabi",
        "--start-address=0x06AC6300", "--stop-address=0x06AC6314", str(RAW_ELF),
    ])
    for sym in ("raw_consumer_task_entry", "raw_rec_try_start_impl", "raw_rec_tick_100hz_impl",
                "raw_rec_request_stop_impl", "raw_rec_fmt_status_impl"):
        assert sym in raw_dis, f"Missing {sym} in osd_raw_rec entry table:\n{raw_dis}"
    assert len(raw_rec) <= 0x1900, f"osd_raw_rec.bin too large: {len(raw_rec)} B > 0x1900 (overlaps OsdHist 0x06AC7C00)"
    print(f"[OK] Built {RAW_BIN.name}: {len(raw_rec)} bytes (0x06AC6300..0x{0x06AC6300 + len(raw_rec):08x})")

    # Build standalone Always-On Wi-Fi RTOS bridge (postboot4 @ 0x06AD5000..0x06AD5FFF)
    run([
        "clang",
        "--target=thumbv7a-none-eabi",
        "-mcpu=cortex-a7",
        "-mfpu=none",
        "-mthumb",
        "-mfloat-abi=soft",
        "-Os",
        "-ffreestanding",
        "-fno-builtin",
        "-fno-pie",
        "-fno-stack-protector",
        "-fno-unwind-tables",
        "-fno-asynchronous-unwind-tables",
        "-ffunction-sections",
        "-fdata-sections",
        "-Wall", "-Wextra",
        "-c", str(WIFI_SRC),
        "-o", str(WIFI_OBJ),
    ])

    run([
        "ld.lld",
        "-T", str(WIFI_LD),
        "--gc-sections",
        "-nostdlib",
        str(WIFI_OBJ),
        "-o", str(WIFI_ELF),
    ])

    run([
        "llvm-objcopy",
        "-O", "binary",
        str(WIFI_ELF),
        str(WIFI_BIN),
    ])

    wifi_bin = WIFI_BIN.read_bytes()
    if len(wifi_bin) % 4 != 0:
        wifi_bin += b"\x00" * (4 - (len(wifi_bin) % 4))
        WIFI_BIN.write_bytes(wifi_bin)

    wifi_dis = run([
        "llvm-objdump", "-d", "--triple=thumbv7a-none-eabi",
        "--start-address=0x06AD5000", "--stop-address=0x06AD5008", str(WIFI_ELF),
    ])
    for sym in ("wifi_set_target_hook", "wifi_lens_info_hook"):
        assert sym in wifi_dis, f"Missing {sym} in osd_wifi_bridge entry table:\n{wifi_dis}"
    assert len(wifi_bin) <= 0x1000, f"osd_wifi_bridge.bin too large: {len(wifi_bin)} B > 0x1000"
    print(f"[OK] Built {WIFI_BIN.name}: {len(wifi_bin)} bytes (0x06AD5000..0x{0x06AD5000 + len(wifi_bin):08x})")
    return BIN


if __name__ == "__main__":
    build()

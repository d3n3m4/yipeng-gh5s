#!/usr/bin/env python3
"""
GH5S Phase-1 Internal RAW Video USB Service Mode Probe & Dual-UHS-II Benchmark (`04da:2370`).

100% Flash-Safe:
  - `inspect-ro` (default): strictly READ-ONLY dump of live Venus Engine ISP Bayer & `CMP`
    DMA pointers (`0x099C2CF8..0x099C2D9C`), Nakamura 128-slot ring buffer (`0x05FC8858`,
    `0x081A71D8`, `0x0856D3E4`), and Dual UHS-II controllers (`0x7C300000`, `0x7C302000`).
  - `snap-bayer-ro`: strictly READ-ONLY USB snapshot of the live uncached Bayer / `CMP`
    DMA frame directly into a `.YPR` file ready for `tools/ypr2dng.py`.
  - `bench-sd --confirm-ram-only`: volatile Task-240 sequential SD write benchmark on
    Slot 1 (`A:\\`), Slot 2 (`B:\\`), and Dual-UHS-II RAID-0 Ping-Pong (`A:\\ + B:\\`),
    reporting exact MB/s against the `187.4 MB/s/card` threshold for unlimited Full-Width
    `3:2` Open Gate `4128x2752 @ 23.976p` 12-bit RAW video. Restores all RAM hooks on exit.
  - `probe-vfe --confirm-ram-only` (Palier 1A): captures 1 hardware VFE Bayer Writer #0
    frame (`4080x2720`, 12-bit `panasonicC7`, 0% CPU) into proven `COLD_FREE` DRAM
    `PA=0x43000000` via SMP-safe VSync hook `0x0623DC38` (with `VSync N+1` double-buffer
    guard), reads back a 96 KiB slice via Normal Uncached alias `0xC3000000`, and verifies
    linear Bayer `Gr/Gb` correlation `> 0.998`.
  - `capture-burst --confirm-ram-only` (Palier 1B): captures `N=20` consecutive `4080x2720`
    12-bit RAW frames (`355 MB` in `0x43000000..0x582AC000`) via VSync hook `0x0623DC38`,
    removes the VSync hook, then streams `A:\\RAW00001.YPR` (64 B `YPRW` header +
    `N * (16 B frame hdr + 17,756,160 B)`) via Task 240 (`0x0608B904`) and
    `FN_FS_STREAM_WRITE` (AU = 8 MiB aligned staging buffer).
"""
from __future__ import annotations

import argparse
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from patches.asm import ThumbBuilder, thumb_bl
from patches.common import G_ACTIVE_A4K_W, PB5_BASE, PROG_BASE, load_decrypted_v25
from tools.ram_deployer import (
    ATOMIC_CODE_VA,
    ATOMIC_TBL_VA,
    OP80_MAX_BLOCK_BYTES,
    STUB_ADDR,
    _build_16_req,
    _open_service_mode_device,
    _send_16,
    _write_block_op80,
    _write_u16_both,
    build_atomic_hook_installer,
    read_block_1k,
    read_u16,
    read_u32,
)

# ---------------------------------------------------------------------------
# Verified GH5S V2.5 ROM / RAM / MMIO Addresses
# ---------------------------------------------------------------------------
ADDR_NAKAMURA_ARM_U16 = 0x05FC8858   # bits[7:4]=LV/Movie count, bits[3:0]=Still count
ADDR_NAKAMURA_RING_IDX = 0x081A71D8  # u32: [0x081A71CC + 0x0C] active slot index (0..127)
ADDR_NAKAMURA_RING_TBL = 0x0856D3E4  # 128 x 120-byte (0x78) ISP RAW/CMP slot descriptors

# Live Venus ISP Full-Res VFE Bayer DMA context (hardware-verified on live GH5S Still RAW)
ADDR_ISP_ACTIVE_W_U16 = 0x099C2CF4   # u16: active crop width (e.g. 4128)
ADDR_ISP_ACTIVE_H_U16 = 0x099C2CF6   # u16: active crop height (e.g. 2752)
ADDR_ISP_RAW_W = 0x099C2D30          # u32: full-res VFE Bayer sensor width (e.g. 4152)
ADDR_ISP_RAW_H = 0x099C2D34          # u32: full-res VFE Bayer sensor height (e.g. 2768)
ADDR_ISP_RAW_BYTES = 0x099C2D3C      # u32: total VFE Bayer buffer bytes (e.g. 20549632 = 7424*2768)
ADDR_ISP_RAW_DRAM_PA = 0x099C2D40    # u32: full-res VFE Bayer DRAM PA (e.g. 0x145E0000; unc = |0x80000000)
ADDR_ISP_RAW_BORDER_X = 0x099C2D48   # u16 lo=left, hi=right optical border (e.g. 12, 12)
ADDR_ISP_RAW_BORDER_Y = 0x099C2D4C   # u16 lo=top, hi=bottom optical border (e.g. 8, 8)
ADDR_ISP_RAW_PITCH = 0x099C2DAC      # u32: row byte pitch (e.g. 7424 = 58*128B for 14-bit C7 9px/16B)
ADDR_ISP_RAW_BLACK_U16 = 0x099C2DE2  # u16: black level (e.g. 512 for 14-bit)

# Live Venus 10 VFE Bayer DMA hardware context (ROM 0x0633956E -> 0x063BF448 -> 0x063AD078)
ADDR_VFE_CTX = 0x0819277C            # +0x04=mode(3=14b), +0x18=W|(H/2<<16), +0x28=even_PA, +0x2C=odd_PA, +0x38=stride/128

# Auxiliary ISP metering grid & review thumbnail (formerly misread as full-res RAW/CMP)
ADDR_ISP_AE_GRID_PA = 0x099C2D00     # 48x36 AE metering grid
ADDR_ISP_THUMB_EN = 0x099C2D88       # 520x346 preview/thumbnail enable
ADDR_ISP_THUMB_PA = 0x099C2D8C       # 520x346 preview/thumbnail PA
ADDR_ISP_THUMB_BYTES = 0x099C2D94
ADDR_ISP_THUMB_W = 0x099C2D98
ADDR_ISP_THUMB_H = 0x099C2D9C

# Dual independent UHS-II SDIO hardware controllers (ROM 0x06377484 -> 0x0653AE30)
ADDR_UHS2_SLOT1_MMIO = 0x7C300000    # Slot 1 (A:\)
ADDR_UHS2_SLOT2_MMIO = 0x7C302000    # Slot 2 (B:\)

# Task 240 UI message dispatch hook & verified RTOS filesystem functions
ADDR_MOVIE_REC_STATE = 0x0819FE7C    # u32: 4/6/8=active REC, 3/5=Standby, 0/1=Off (ROM 0x062CDE08)
ADDR_PIPE_MODE = 0x0861E78C          # u32: low byte 2=Movie LiveView, 0=Still Photo LiveView
ADDR_LV_YUV_W = 0x099C2B48           # u32: active LiveView/Video YUV output width (e.g. 3744)
ADDR_LV_YUV_H = 0x099C2B4C           # u32: active LiveView/Video YUV output height (e.g. 2496)
ADDR_LV_SENS_W = 0x099C2B58          # u32: active LiveView sensor readout width (e.g. 4080)
ADDR_LV_SENS_H = 0x099C2B5C          # u32: active LiveView sensor readout height (e.g. 2720)
ADDR_LV_YUV_Y_PA = 0x099C2B80        # u32: live YUV Y-plane PA in Pool #1
ADDR_LV_YUV_C_PA = 0x099C2B84        # u32: live YUV C-plane PA in Pool #1
ADDR_RAW_BUF_HANDLE = 0x099C2DC8     # u32: [0x099C2C10+0x1B8] / [0x099C2D30+0x98] active RAW handle
TASK240_HOOK_VA = 0x0608B904         # stock: bl 0x0608B558 (or bl 0x06AA6004 when osd_cinema active)
FN_STOCK_UI_DISPATCH = 0x0608B558
FN_FS_STREAM_WRITE = 0x060F5E9B      # fs_stream_write(fh, buf, 0, size, 0, &io_stat, &flag_out, 0, 0, 0) [RecMov CFS engine]
FN_FS_STREAM_START_REC = 0x0610EA35  # fs_stream_start_rec(vol, fh) -> SD CMD20 Video Speed Class (IOCTL 0x32/0x24)
FN_FS_WRITE = 0x06151B2D             # fs_write(fh, buf, 0, size, 0, &io_stat) [sync dir+FAT flush per write]
FN_FS_MOUNT_REL = 0x06158BBD         # fs_mount_token_release(tok)
FN_FS_CLOSE = 0x0615C5C3             # fs_close(fh, 0)
FN_FS_OPEN = 0x06161B9D              # fs_open(vol, &fh, subpath, flags) [0x2802/0x2202 for AV stream]
FN_FS_PARSE_PATH = 0x062E43A9        # fs_parse_path(path, &vol, &subpath, &drive)
FN_FS_PREP_MOUNT = 0x062E4479        # fs_prep_mount(drive, &tok, subpath)

# Ephemeral volatile cave & uncached mailbox inside 0x06AA2000..0x06AA2FFF scratch window
BENCH_CAVE_VA = 0x06AA2800           # max 1,792 bytes (0x06AA2800..0x06AA2EFF)
BENCH_CTRL_VA = 0x06AA2F00           # 256-byte control/telemetry block
BENCH_CTRL_UNC = 0x86AA2F00
BENCH_SRC_DRAM_VA = 0x06000000       # Clean aligned cached read-only ROM code slice in DRAM
BENCH_SRC_UNC_VA = 0x86000000        # Uncached DMA alias of clean ROM code slice (skips D-cache clean)

# Benchmark mailbox states at [BENCH_CTRL_UNC + 0x00]
BSTATE_IDLE = 0
BSTATE_ARMED = 1
BSTATE_RUNNING_IO = 2
BSTATE_DONE = 3
BSTATE_OPENING = 4
BSTATE_ERROR = 0xEE

# Hardware VFE Bayer Writer #0 (Voie 1: 0% CPU DMA in Movie M LiveView 4080x2720 @ 24p)
VSYNC_HOOK_VA = 0x0623DC38           # stock: bl 0x06339688 (4B-aligned & 3 == 0, unique caller of VFE_COMMIT wrapper)
VSYNC_HOOK_STOCK_U32 = 0xFD26F0FB    # little-endian u32 of stock `bl 0x06339688` @ 0x0623DC38
FN_VFE_COMMIT_WRAPPER = 0x06339688   # push {r4, lr}; bl 0x063AD3CE (VFE_COMMIT); movw r0, #2200; pop {r4, pc}
FN_VFE_COMMIT = 0x063AD3CE           # copies VFE_SHADOW (0x08191D34) -> MMIO 0x7B19B000 on every VSync
ADDR_VFE_SHADOW = 0x08191D34         # CACHED shadow struct (read cached by 0x063AD3CE on VSync core!)
VSYNC_CAVE_VA = 0x06AA2600           # volatile ultra-short VSync hook cave (< 25 insns, 0x06AA2600..0x06AA26FF)
VSYNC_CTRL_VA = 0x06AA2700           # 64-byte VSync capture mailbox (cached VA)
VSYNC_CTRL_UNC = 0x86AA2700          # 64-byte VSync capture mailbox (uncached VA)

# Proven contiguous COLD_FREE DRAM pool (NEVER touch 0x1F000000..0x3FFFFFFF DSP/RTOS pool!)
FORBIDDEN_DSP_PA_MIN = 0x1F000000
FORBIDDEN_DSP_PA_MAX = 0x40000000
RAW_DRAM_PA_MIN = 0x43000000         # start of proven COLD_FREE contiguous DRAM
RAW_DRAM_PA_MAX = 0x65000000         # end of 0x43000000..0x64FFFFFF (first 352 MiB = 0x43000000..0x58FFFFFF)
RAW_DRAM_UNC_MASK = 0x80000000       # Normal Non-Cacheable DMA alias: 0xC3000000..0xE4FFFFFF (MMU L1 0xX0011c02)

# Verified VFE Bayer Writer #0 4080x2720 12-bit panasonicC7 (10px/16B, 100% linear, zero 8 KiB swizzle)
VFE_RAW_W = 4080
VFE_RAW_H = 2720
VFE_RAW_PITCH = 6528                 # 0x1980 = 408 * 16 B = 51 * 128 B
VFE_RAW_FRAME_BYTES = 17_756_160     # 0x010EF000 = 6528 * 2720 (exact 4 KiB multiple)
VFE_SHADOW_STRIDE_128 = 102          # 102 * 128 B = 13,056 B = 2 rows (+0x008 & +0x010)
VFE_SHADOW_HALF_H_M1 = 1359          # 2720 / 2 - 1 (+0x024)
VFE_SHADOW_BURST_WH = 0x00320032     # (51 - 1) | ((51 - 1) << 16) (+0x028)
VFE_SHADOW_CTRL_ON = 0x20000019      # bit0=ENABLE, bits[4:2]=6 (12-bit C7 10px/16B) (+0x158 -> 0x7B19B008)
VFE_SHADOW_CTRL_OFF = 0x20000000     # idle/disabled (+0x158 -> 0x7B19B008)

# Verified VFE Bayer Writer #0 4080x2720 12-bit Hardware CMP (panasonicC6, 14px/16B, 112px/128B burst, 0% CPU)
# Proven from GH5S V2.5 ROM 0x063BFF40 + 0x063BF4F4 + 0x063AD078 + 0x063AD3CE:
#   ceil(4080 / 112) = 37 bursts of 128 B -> pitch = 4736 B (4144 stride px), 2-row stride = 74,
#   burst_wh = 0x00240024, ctrl_on = 0x20000009 (bit4=0 -> HW CMP, bits[4:2]=2 -> 12b CMP).
VFE_CMP12_STRIDE_PX = 4144           # 296 * 14 = 37 * 112 px (active crop 4080x2720)
VFE_CMP12_PITCH = 4736               # 0x1280 = 296 * 16 B = 37 * 128 B
VFE_CMP12_FRAME_BYTES = 12_881_920   # 0x00C49000 = 4736 * 2720 (exact 4 KiB multiple, -27.5% vs C7)
VFE_CMP12_STRIDE_128 = 74            # 74 * 128 B = 9,472 B = 2 rows (+0x008 & +0x010)
VFE_CMP12_BURST_WH = 0x00240024      # (37 - 1) | ((37 - 1) << 16) (+0x028)
VFE_SHADOW_CTRL_CMP12_ON = 0x20000009  # bit0=ENABLE, bits[4:2]=2 (12-bit HW CMP 14px/16B) (+0x158 -> 0x7B19B008)

YPR_FLUSH_CHUNK_BYTES = 0x00800000   # 8 MiB AU-aligned chunk for FN_FS_STREAM_WRITE (44.3 MB/s)
YPR_V2_DATA_OFFSET = 0x00080000      # 512 KiB aligned YPRW v2 header+index block (zero-copy direct DMA flush)
YPR_HDR_SIZE = 64
YPR_FRM_SIZE = 16
YPR_CODEC_NOCMP_C7 = 1
YPR_CODEC_PANA_CMP_V6 = 6


def decode_thumb_bl_target(pc_va: int, hw0: int, hw1: int) -> int:
    """Decode a 32-bit Thumb-2 `bl target` instruction at `pc_va` -> even target VA."""
    if (hw0 & 0xF800) != 0xF000 or (hw1 & 0xD000) != 0xD000:
        raise ValueError(f"Instruction @ 0x{pc_va:08x} (0x{hw0:04x} 0x{hw1:04x}) is not a Thumb-2 BL")
    s = (hw0 >> 10) & 1
    imm10 = hw0 & 0x3FF
    j1 = (hw1 >> 13) & 1
    j2 = (hw1 >> 11) & 1
    imm11 = hw1 & 0x7FF
    i1 = (~(j1 ^ s)) & 1
    i2 = (~(j2 ^ s)) & 1
    u = (s << 24) | (i1 << 23) | (i2 << 22) | (imm10 << 12) | (imm11 << 1)
    if s:
        u -= 1 << 25
    return (pc_va + 4 + u) & 0xFFFFFFFF


def build_sd_bench_cave(prev_target_va: int = FN_STOCK_UI_DISPATCH) -> bytes:
    """
    Build the Task-240 non-ISR Dual-SD sequential write benchmark cave @ 0x06AA2800.
    Strictly 8-byte AAPCS stack aligned (`push {r4..r10, lr}` = 32B + `sub sp, #64` = 96B).

    BENCH_CTRL_UNC (0x86AA2F00) layout:
      +0x00: u32 state       (0=IDLE, 1=ARMED, 4=OPENING, 2=RUNNING_IO, 3=DONE, 0xEE=ERROR)
      +0x04: u32 mode        (1=Slot1 A:\\, 2=Slot2 B:\\, 3=Dual Ping-Pong A:\\ + B:\\)
      +0x08: u32 chunk_bytes (e.g. 4 MiB = 0x00400000)
      +0x0C: u32 n_chunks    (total chunks written across selected mode)
      +0x10: u32 bytes_done  (live byte counter updated after every chunk)
      +0x14: u32 last_rc     (0 on OK, or failing RTOS return code)
      +0x18: u32 src_buf_va  (0x86000000 uncached DMA or 0x06000000 cached)
      +0x1C: u32 use_stream  (1=FN_FS_STREAM_WRITE 0x060F5E9B + open 0x2802/0x2202, 0=legacy FN_FS_WRITE)
      +0x20: char path_a[32] ("A:\\\\YIPENGIO.TMP\\0")
      +0x40: char path_b[32] ("B:\\\\YIPENGIO.TMP\\0")
    """
    assert (prev_target_va & 1) == 0
    tb = ThumbBuilder(BENCH_CAVE_VA)

    # Fast path when idle (< 15 ns, zero stack touch): check [0x86AA2F00] == 1 (ARMED)
    tb.mov32(12, BENCH_CTRL_UNC)
    tb.ldr(1, 12, 0)
    tb.cmp_imm(1, BSTATE_ARMED)
    tb.b("run_bench", cond="eq")
    tb.b_w(prev_target_va)

    # Slow path (runs once in Task 240 context when host arms state == 1)
    tb.label("run_bench")
    tb.movs(1, BSTATE_OPENING)
    tb.str_(1, 12, 0)                       # claim immediately so nested messages never re-enter
    tb.push([4, 5, 6, 7, 8, 9, 10], lr=True)# 8 regs = 32 bytes (8B aligned)
    tb.hw(0xB090)                           # sub sp, #64 (total frame = 96 bytes, strict 8B aligned!)

    # First let Task 240 process the live UI_Msg* in r0 normally and preserve its return value
    tb.bl(prev_target_va)
    tb.str_(0, 13, 56)                      # [sp + 56] = prev_target_va return code

    tb.mov32(4, BENCH_CTRL_UNC)             # r4 = ctrl (uncached)
    tb.ldr(5, 4, 0x04)                      # r5 = mode (1=A, 2=B, 3=A+B)
    tb.movs(6, 0)                           # r6 = fh_a
    tb.movs(7, 0)                           # r7 = fh_b
    tb.str_(6, 4, 0x10)                     # bytes_done = 0
    tb.str_(6, 4, 0x14)                     # last_rc = 0

    # Open Slot 1 ("A:\YIPENGIO.TMP") if mode == 1 or mode == 3
    tb.cmp_imm(5, 2)
    tb.b("check_open_b", cond="eq")
    tb.mov_reg(0, 4)
    tb.adds_imm8(0, 0x20)                   # r0 = &ctrl->path_a
    tb.bl("open_card_helper")
    tb.mov_reg(6, 0)
    tb.cmp_imm(6, 0)
    tb.b("fail_cleanup", cond="eq")

    # Open Slot 2 ("B:\YIPENGIO.TMP") if mode == 2 or mode == 3
    tb.label("check_open_b")
    tb.cmp_imm(5, 1)
    tb.b("start_io", cond="eq")
    tb.mov_reg(0, 4)
    tb.adds_imm8(0, 0x40)                   # r0 = &ctrl->path_b
    tb.bl("open_card_helper")
    tb.mov_reg(7, 0)
    tb.cmp_imm(7, 0)
    tb.b("fail_cleanup", cond="eq")

    # Mark state = BSTATE_RUNNING_IO (host timer starts AFTER mount/open overhead!)
    tb.label("start_io")
    tb.hw(0xF3BF, 0x8F4F)                   # dsb sy
    tb.movs(0, BSTATE_RUNNING_IO)
    tb.str_(0, 4, 0x00)
    tb.ldr(8, 4, 0x0C)                      # r8 = n_chunks remaining
    tb.mov32(9, 0)                          # r9 = chunk_idx

    tb.label("chunk_loop")
    tb.hw(0xF1B8, 0x0F00)                   # cmp.w r8, #0
    tb.b("close_ok", cond="eq")

    # Pick fh: mode 1 -> r6, mode 2 -> r7, mode 3 -> (r9 & 1) ? r7 : r6
    tb.cmp_imm(5, 1)
    tb.b("use_fha", cond="eq")
    tb.cmp_imm(5, 2)
    tb.b("use_fhb", cond="eq")
    tb.tst_imm(9, 1)
    tb.b("use_fhb", cond="ne")
    tb.label("use_fha")
    tb.mov_reg(0, 6)
    tb.b("do_write")
    tb.label("use_fhb")
    tb.mov_reg(0, 7)

    # Call either:
    #   use_stream==1: FN_FS_STREAM_WRITE(fh, buf, 0, size, 0, &io_stat, &flag_out, 0, 0, 0)
    #   use_stream==0: FN_FS_WRITE(fh, buf, 0, size, 0, &io_stat)
    # r0 holds fh and is untouched until blx r12!
    tb.label("do_write")
    tb.movs(1, 0)
    tb.str_(1, 13, 0)                       # [sp + 0]  = 0 (arg5)
    tb.str_(1, 13, 12)                      # [sp + 12] = 0 (arg8)
    tb.str_(1, 13, 16)                      # [sp + 16] = 0 (arg9 = ring_start, 0=linear)
    tb.str_(1, 13, 20)                      # [sp + 20] = 0 (arg10 = ring_size, 0=linear)
    tb.str_(1, 13, 24)                      # io_stat[0] = 0
    tb.str_(1, 13, 28)                      # io_stat[1] = 0
    tb.str_(1, 13, 32)                      # flag_out = 0
    tb.hw(0xA906)                           # add r1, sp, #24 (&io_stat)
    tb.str_(1, 13, 4)                       # [sp + 4] = &io_stat (arg6)
    tb.hw(0xA908)                           # add r1, sp, #32 (&flag_out)
    tb.str_(1, 13, 8)                       # [sp + 8] = &flag_out (arg7)
    tb.ldr(1, 4, 0x1C)                      # r1 = ctrl->use_stream
    tb.cmp_imm(1, 0)
    tb.b("pick_legacy_wr", cond="eq")
    tb.mov32(12, FN_FS_STREAM_WRITE)
    tb.b("call_wr")
    tb.label("pick_legacy_wr")
    tb.mov32(12, FN_FS_WRITE)
    tb.label("call_wr")
    tb.ldr(1, 4, 0x18)                      # r1 = src_buf_va
    tb.movs(2, 0)                           # r2 = 0
    tb.ldr(3, 4, 0x08)                      # r3 = chunk_bytes
    tb.hw(0x47E0)                           # blx r12
    tb.cmp_imm(0, 0)
    tb.b("write_err", cond="ne")
    tb.ldr(1, 13, 28)                       # r1 = io_stat[1] (actual bytes written)
    tb.ldr(2, 4, 0x08)                      # r2 = expected chunk_bytes
    tb.cmp_reg(1, 2)
    tb.b("short_write_err", cond="ne")

    # bytes_done += chunk_bytes; chunk_idx++; n_chunks--
    tb.ldr(0, 4, 0x10)
    tb.hw(0x4408)                           # add r0, r1
    tb.str_(0, 4, 0x10)
    tb.hw(0xF109, 0x0901)                   # add.w r9, r9, #1
    tb.hw(0xF1A8, 0x0801)                   # sub.w r8, r8, #1
    tb.b("chunk_loop")

    tb.label("short_write_err")
    tb.movw(0, 0xE002)
    tb.label("write_err")
    tb.str_(0, 4, 0x14)                     # last_rc
    tb.b("fail_cleanup")

    # Normal completion: flush & close handle(s) BEFORE signaling BSTATE_DONE!
    tb.label("close_ok")
    tb.bl("close_handles_helper")
    tb.hw(0xF3BF, 0x8F4F)                   # dsb sy
    tb.movs(0, BSTATE_DONE)
    tb.str_(0, 4, 0x00)
    tb.ldr(0, 13, 56)                       # restore prev_target_va return code
    tb.hw(0xB010)                           # add sp, #64
    tb.pop([4, 5, 6, 7, 8, 9, 10], pc=True)

    tb.label("fail_cleanup")
    tb.bl("close_handles_helper")
    tb.hw(0xF3BF, 0x8F4F)                   # dsb sy
    tb.movs(0, BSTATE_ERROR)
    tb.str_(0, 4, 0x00)
    tb.ldr(0, 13, 56)                       # restore prev_target_va return code
    tb.hw(0xB010)                           # add sp, #64
    tb.pop([4, 5, 6, 7, 8, 9, 10], pc=True)

    # Local helper: close r6 (fh_a) and r7 (fh_b) if non-zero. Saves LR in r10 (zero SP change!).
    tb.label("close_handles_helper")
    tb.mov_reg(10, 14)                      # r10 = lr
    tb.cmp_imm(6, 0)
    tb.b("skip_close_a", cond="eq")
    tb.mov_reg(0, 6)
    tb.movs(1, 0)
    tb.mov32(12, FN_FS_CLOSE)
    tb.hw(0x47E0)                           # blx r12
    tb.movs(6, 0)
    tb.label("skip_close_a")
    tb.cmp_imm(7, 0)
    tb.b("skip_close_b", cond="eq")
    tb.mov_reg(0, 7)
    tb.movs(1, 0)
    tb.mov32(12, FN_FS_CLOSE)
    tb.hw(0x47E0)                           # blx r12
    tb.movs(7, 0)
    tb.label("skip_close_b")
    tb.hw(0x4750)                           # bx r10

    # Local helper: open `r0 = path` for sequential write -> returns `r0 = fh` (0 on error).
    # Uses caller's 8B-aligned stack slots [sp+36..sp+55] and saves LR in r10!
    tb.label("open_card_helper")
    tb.mov_reg(10, 14)                      # r10 = lr
    tb.movs(1, 0)
    tb.str_(1, 13, 36)                      # vol = 0
    tb.str_(1, 13, 40)                      # subpath = 0
    tb.str_(1, 13, 44)                      # tok = 0
    tb.str_(1, 13, 48)                      # fh_tmp = 0
    tb.str_(1, 13, 52)                      # drive = 0
    tb.hw(0xA909)                           # add r1, sp, #36 (&vol)
    tb.hw(0xAA0A)                           # add r2, sp, #40 (&subpath)
    tb.hw(0xAB0D)                           # add r3, sp, #52 (&drive)
    tb.mov32(12, FN_FS_PARSE_PATH)
    tb.hw(0x47E0)                           # blx r12
    tb.cmp_imm(0, 0)
    tb.b("open_fail_rc", cond="ne")

    tb.ldrh(0, 13, 52)                      # r0 = drive (u16)
    tb.hw(0xA90B)                           # add r1, sp, #44 (&tok)
    tb.ldr(2, 13, 40)                       # r2 = subpath
    tb.mov32(12, FN_FS_PREP_MOUNT)
    tb.hw(0x47E0)                           # blx r12
    tb.ldr(0, 13, 44)                       # r0 = tok
    tb.cmp_imm(0, 0)
    tb.b("tok_done", cond="eq")
    tb.mov32(12, FN_FS_MOUNT_REL)
    tb.hw(0x47E0)                           # blx r12
    tb.label("tok_done")

    # Select create flags: 0x2802 (AV stream create+write) vs 0x0800 (legacy create)
    tb.ldr(0, 4, 0x1C)
    tb.cmp_imm(0, 0)
    tb.b("open_legacy_cr", cond="eq")
    tb.movw(3, 0x2802)
    tb.b("open_do_cr")
    tb.label("open_legacy_cr")
    tb.movw(3, 0x0800)
    tb.label("open_do_cr")
    tb.ldr(0, 13, 36)                       # r0 = vol
    tb.hw(0xA90C)                           # add r1, sp, #48 (&fh_tmp)
    tb.ldr(2, 13, 40)                       # r2 = subpath
    tb.mov32(12, FN_FS_OPEN)
    tb.hw(0x47E0)                           # blx r12
    tb.movw(1, 0xA405)                      # 0xA405 = file already exists -> truncate/overwrite
    tb.cmp_reg(0, 1)
    tb.b("open_check", cond="ne")
    tb.movs(1, 0)
    tb.str_(1, 13, 48)
    tb.ldr(0, 4, 0x1C)
    tb.cmp_imm(0, 0)
    tb.b("open_legacy_ow", cond="eq")
    tb.movw(3, 0x2202)                      # AV stream overwrite+write
    tb.b("open_do_ow")
    tb.label("open_legacy_ow")
    tb.movw(3, 0x0200)                      # legacy overwrite
    tb.label("open_do_ow")
    tb.ldr(0, 13, 36)
    tb.hw(0xA90C)                           # add r1, sp, #48 (&fh_tmp)
    tb.ldr(2, 13, 40)
    tb.mov32(12, FN_FS_OPEN)
    tb.hw(0x47E0)                           # blx r12

    tb.label("open_check")
    tb.cmp_imm(0, 0)
    tb.b("open_ok", cond="eq")
    # Panasonic exFAT/FAT AV-stream open (0x2802/0x2202) returns non-fatal warning 0xA414
    # when a valid handle was opened (stock wrapper 0x062D005A maps 0xA414 -> 0).
    tb.movw(1, 0xA414)
    tb.cmp_reg(0, 1)
    tb.b("open_fail_rc", cond="ne")
    tb.label("open_ok")
    # In AV-stream mode, arm SD Video Speed Class (CMD20 Start Recording) just like RecMov @ 0x060B4DF0
    tb.ldr(0, 4, 0x1C)
    tb.cmp_imm(0, 0)
    tb.b("open_ret_fh", cond="eq")
    tb.ldr(0, 13, 36)                       # r0 = vol
    tb.ldr(1, 13, 48)                       # r1 = fh_tmp
    tb.mov32(12, FN_FS_STREAM_START_REC)
    tb.hw(0x47E0)                           # blx r12
    tb.label("open_ret_fh")
    tb.ldr(0, 13, 48)                       # return fh_tmp
    tb.hw(0x4750)                           # bx r10

    tb.label("open_fail_rc")
    tb.str_(0, 4, 0x14)                     # save failing rc in ctrl->last_rc
    tb.movs(0, 0)
    tb.hw(0x4750)                           # bx r10

    tb.align4()
    code = tb.finish()
    assert BENCH_CAVE_VA + len(code) <= BENCH_CTRL_VA, f"bench cave overflow: {len(code)} B"
    return code


# ---------------------------------------------------------------------------
# Live USB Read-Only Inspection & Bayer/CMP Frame Snapshot
# ---------------------------------------------------------------------------

def read_range_fast(r, addr: int, n_bytes: int) -> bytes:
    """Read an arbitrary uncached/cached RAM range using fast 1 KiB Service Mode `0x5C` blocks."""
    start_page = addr & ~1023
    end_page = (addr + n_bytes + 1023) & ~1023
    chunks: list[bytes] = []
    total_pages = (end_page - start_page) // 1024
    t0 = time.monotonic()
    for idx, page in enumerate(range(start_page, end_page, 1024)):
        chunks.append(read_block_1k(r, page))
        if total_pages >= 64 and ((idx + 1) % 256 == 0 or idx + 1 == total_pages):
            done_mb = ((idx + 1) * 1024) / 1e6
            tot_mb = (total_pages * 1024) / 1e6
            rate = done_mb / max(1e-3, time.monotonic() - t0)
            print(f"\r  [USB 0x5C] {done_mb:6.2f} / {tot_mb:6.2f} MB ({rate:.2f} MB/s)...", end="", flush=True)
    if total_pages >= 64:
        print()
    blob = b"".join(chunks)
    off = addr - start_page
    return blob[off : off + n_bytes]


def inspect_live_isp(r) -> dict[str, int]:
    """Read-only dump of Venus Engine ISP Bayer/CMP registers, Nakamura ring, and UHS-II status."""
    ui_scr = read_u16(r, 0x08196D68)
    exp_mode = read_u16(r, 0x0836FFD8) & 0xFF
    rec_st = read_u32(r, ADDR_MOVIE_REC_STATE)
    is_rec = int(rec_st in (4, 6, 8))
    pipe_mode = read_u32(r, ADDR_PIPE_MODE) & 0xFF
    aspect = read_u16(r, 0x05FCF0D0)
    active_w = read_u32(r, G_ACTIVE_A4K_W)

    lv_yuv_w = read_u32(r, ADDR_LV_YUV_W)
    lv_yuv_h = read_u32(r, ADDR_LV_YUV_H)
    lv_sens_w = read_u32(r, ADDR_LV_SENS_W)
    lv_sens_h = read_u32(r, ADDR_LV_SENS_H)
    lv_y_pa = read_u32(r, ADDR_LV_YUV_Y_PA)
    lv_c_pa = read_u32(r, ADDR_LV_YUV_C_PA)
    raw_handle = read_u32(r, ADDR_RAW_BUF_HANDLE)

    raw_w = read_u32(r, ADDR_ISP_RAW_W)
    raw_h = read_u32(r, ADDR_ISP_RAW_H)
    raw_bytes = read_u32(r, ADDR_ISP_RAW_BYTES)
    raw_pa = read_u32(r, ADDR_ISP_RAW_DRAM_PA)
    raw_pitch = read_u32(r, ADDR_ISP_RAW_PITCH)
    act_w = read_u16(r, ADDR_ISP_ACTIVE_W_U16)
    act_h = read_u16(r, ADDR_ISP_ACTIVE_H_U16)
    crop_left = read_u16(r, ADDR_ISP_RAW_BORDER_X)
    crop_top = read_u16(r, ADDR_ISP_RAW_BORDER_Y)
    black_lvl = read_u16(r, ADDR_ISP_RAW_BLACK_U16)

    vfe_mode = read_u32(r, ADDR_VFE_CTX + 0x04)
    vfe_wh = read_u32(r, ADDR_VFE_CTX + 0x18)
    vfe_w, vfe_hh = vfe_wh & 0xFFFF, vfe_wh >> 16
    vfe_even_pa = read_u32(r, ADDR_VFE_CTX + 0x28)
    vfe_odd_pa = read_u32(r, ADDR_VFE_CTX + 0x2C)
    vfe_stride = read_u32(r, ADDR_VFE_CTX + 0x38) << 7

    thumb_en = read_u32(r, ADDR_ISP_THUMB_EN)
    thumb_pa = read_u32(r, ADDR_ISP_THUMB_PA)
    thumb_w = read_u32(r, ADDR_ISP_THUMB_W)
    thumb_h = read_u32(r, ADDR_ISP_THUMB_H)

    nak_arm = read_u16(r, ADDR_NAKAMURA_ARM_U16)
    nak_idx = read_u32(r, ADDR_NAKAMURA_RING_IDX)

    print("=== GH5S Venus Engine 10 Live RAW / VFE Telemetry (READ-ONLY) ===")
    print(
        f"  UI Screen / Dial / REC : scr=0x{ui_scr:04x} exp_mode={exp_mode} pipe={pipe_mode} "
        f"rec_st={rec_st} (is_rec={is_rec}) aspect=0x{aspect:04x} A4K_W={active_w}"
    )
    print(
        f"  LiveView YUV (061CB78C): sensor={lv_sens_w}x{lv_sens_h} -> yuv={lv_yuv_w}x{lv_yuv_h}  "
        f"Y=0x{lv_y_pa:08x} C=0x{lv_c_pa:08x}  raw_handle=0x{raw_handle:08x}"
    )
    print(
        f"  Full-Res ISP Bayer     : {raw_w}x{raw_h} (active {act_w}x{act_h} +{crop_left},{crop_top})  "
        f"pitch={raw_pitch} B  bytes={raw_bytes} ({raw_bytes / 1e6:.2f} MB)  "
        f"PA=0x{raw_pa:08x} (unc=0x{raw_pa | 0x80000000:08x})  blk={black_lvl}"
    )
    if raw_pitch and raw_h:
        nocmp_mb = (raw_pitch * raw_h) / 1e6
        print(f"                           frame={nocmp_mb:.2f} MB -> @23.976p = {nocmp_mb * 23.976:.1f} MB/s ({nocmp_mb * 23.976 / 2:.1f} MB/s/card)")
    print(
        f"  VFE DMA (0x0819277C)   : mode={vfe_mode}  {vfe_w}x{vfe_hh * 2} (2x{vfe_hh})  "
        f"even=0x{vfe_even_pa:08x} odd=0x{vfe_odd_pa:08x}  2row_stride={vfe_stride} B"
    )
    if thumb_en:
        print(f"  ISP Review Preview     : {thumb_w}x{thumb_h}  PA=0x{thumb_pa:08x}")
    if not raw_pa:
        print("  [INFO] Full-Res Bayer PA is 0 (idle LiveView). Snap 1 Still RAW shot while in Service Mode to populate 0x099C2D30.")
    print(f"  Nakamura 128-Slot Ring : arm[0x05fc8858]=0x{nak_arm:04x}  cur_idx[0x081a71d8]={nak_idx}")

    prev_slot = ((nak_idx - 1) & 127)
    slot_va = ADDR_NAKAMURA_RING_TBL + prev_slot * 120
    slot_valid = read_u32(r, slot_va)
    if slot_valid:
        s_state = read_u32(r, slot_va + 4)
        s_rw = read_u16(r, slot_va + 0x30)
        s_rh = read_u16(r, slot_va + 0x32)
        s_rva = read_u32(r, slot_va + 0x34)
        s_csz = read_u32(r, slot_va + 0x3C)
        s_cva = read_u32(r, slot_va + 0x48)
        print(f"    Last Ring Slot[{prev_slot:3d}]  : valid={slot_valid} state={s_state} raw={s_rw}x{s_rh}@0x{s_rva:08x} cmp_sz={s_csz}@0x{s_cva:08x}")

    for slot_no, mmio in ((1, ADDR_UHS2_SLOT1_MMIO), (2, ADDR_UHS2_SLOT2_MMIO)):
        try:
            w0 = read_u32(r, mmio)
            w1 = read_u32(r, mmio + 4)
            print(f"  UHS-II Slot {slot_no} MMIO     : [0x{mmio:08x}]=0x{w0:08x}  [+0x04]=0x{w1:08x}")
        except Exception as exc:
            print(f"  UHS-II Slot {slot_no} MMIO     : masked over Service Mode 0x9B ({exc})")

    return {
        "raw_w": raw_w, "raw_h": raw_h, "raw_pitch": raw_pitch, "raw_bytes": raw_bytes, "raw_pa": raw_pa,
        "act_w": act_w, "act_h": act_h, "crop_left": crop_left, "crop_top": crop_top, "black_lvl": black_lvl,
        "vfe_mode": vfe_mode, "vfe_even_pa": vfe_even_pa, "vfe_odd_pa": vfe_odd_pa,
    }


def snap_live_bayer_ro(r, out_ypr: Path, stream: str = "auto") -> int:
    """Zero-write USB snapshot of the live uncached Full-Res VFE Bayer buffer into a `.YPR` container."""
    from tools.ypr2dng import (
        CODEC_NOCMP_C7,
        CODEC_NOCMP_U16,
        YPR_FRM_FMT,
        RawFrameMeta,
        pack_ypr_header,
    )
    info = inspect_live_isp(r)
    pa = info["raw_pa"] or info["vfe_even_pa"]
    w = info["raw_w"]
    h = info["raw_h"]
    pitch = info["raw_pitch"]
    if not (pa and w and h and pitch):
        raise RuntimeError("Live Full-Res VFE Bayer DMA pointers are zero — snap 1 Still RAW shot while in Service Mode first.")
    n_bytes = info["raw_bytes"] or (pitch * h)
    if pitch >= w * 2:
        bpp, codec, w_stride = 14, CODEC_NOCMP_U16, pitch // 2
    elif abs(pitch - ((w + 8) // 9) * 16) <= 128:
        bpp, codec, w_stride = 14, CODEC_NOCMP_C7, (pitch // 16) * 9
    else:
        bpp, codec, w_stride = 12, CODEC_NOCMP_C7, (pitch // 16) * 10
    label = f"VFE Bayer NOCMP ({w}x{h}, stride_px={w_stride}, pitch={pitch} B, {bpp}-bit, codec={codec})"

    unc_va = pa | 0x80000000
    # Venus 10 VFE 14-bit Pool #1 DRAM exhibits a +16 KiB (0x4000) bank-shift on even 8 KiB blocks (k>=2);
    # pull 16 KiB extra tail and unswizzle so all active rows reach Gr/Gb corr > 0.998.
    raw_pull = read_range_fast(r, unc_va, n_bytes + 0x4000)
    n8k = len(raw_pull) // 8192
    fixed = bytearray(n_bytes)
    for k in range(n_bytes // 8192):
        src_k = (k + 2) if ((k & 1) == 0 and k >= 2 and (k + 2) < n8k) else k
        fixed[k * 8192 : (k + 1) * 8192] = raw_pull[src_k * 8192 : (src_k + 1) * 8192]
    rem = n_bytes - (n_bytes // 8192) * 8192
    if rem:
        fixed[n_bytes - rem :] = raw_pull[n_bytes - rem : n_bytes]
    payload = bytes(fixed)
    crop_l = info["crop_left"] if info["act_w"] else 0
    crop_t = info["crop_top"] if info["act_h"] else 0
    crop_r = min(w_stride, crop_l + info["act_w"]) if info["act_w"] else min(w, w_stride)
    crop_b = min(h, crop_t + info["act_h"]) if info["act_h"] else h
    blk = info["black_lvl"] or (512 if bpp == 14 else 128)
    meta = RawFrameMeta(
        sensor_w=w_stride, sensor_h=h,
        crop_top=crop_t, crop_left=crop_l, crop_bottom=crop_b, crop_right=crop_r,
        bpp=bpp, cfa_id=1, codec=codec,
        black_r=blk, black_g=blk, black_b=blk,
        white_level=(1 << bpp) - 1,
    )
    out_ypr.parent.mkdir(parents=True, exist_ok=True)
    with open(out_ypr, "wb") as f:
        f.write(pack_ypr_header(meta))
        f.write(struct.pack(YPR_FRM_FMT, 0, len(payload), 0))
        f.write(payload)
    print(f"[OK] Saved {out_ypr} ({len(payload)} B). Convert to CinemaDNG with:")
    print(f"     python3 tools/ypr2dng.py {out_ypr} -o {out_ypr.with_suffix('')}_dng/")
    return 0


# ---------------------------------------------------------------------------
# Volatile Task-240 Dual-UHS-II Sequential Write Benchmark
# ---------------------------------------------------------------------------

def _exec_atomic_u32(r, addr: int, val32: int) -> None:
    _exec_atomic_table(r, [(addr, val32)])


def _exec_atomic_table(r, entries: list[tuple[int, int]]) -> None:
    """Apply 1..N 32-bit aligned RAM writes atomically with IRQs OFF + SMP-broadcast DCCIMVAC + ICIALLUIS."""
    buf = bytearray()
    for addr, val32 in entries:
        assert (addr & 3) == 0, f"Atomic u32 address must be 4B-aligned: 0x{addr:08x}"
        buf.extend(struct.pack("<II", addr, val32 & 0xFFFFFFFF))
    buf.extend(struct.pack("<I", 0))
    assert ATOMIC_TBL_VA + len(buf) <= VSYNC_CAVE_VA, f"Atomic table overflow: {len(buf)} B"
    _write_block_op80(r, ATOMIC_TBL_VA, bytes(buf), allowed=None)
    _send_16(r, _build_16_req(0x80, 0, 0))


# ---------------------------------------------------------------------------
# Hardware VFE Bayer Writer #0 (Voie 1): Caves, Pure-Stdlib C7 Verifier & Burst Capture
# ---------------------------------------------------------------------------

def validate_cold_free_dram_range(base_pa: int, total_bytes: int) -> None:
    """Enforce the strict COLD_FREE DRAM whitelist [0x43000000 .. 0x65000000) and reject DSP/RTOS RAM."""
    if total_bytes <= 0:
        raise ValueError(f"total_bytes must be > 0 (got {total_bytes})")
    if base_pa & 0xFFF:
        raise ValueError(f"base_pa must be 4 KiB aligned (got 0x{base_pa:08x})")
    end_pa = base_pa + total_bytes
    if base_pa < FORBIDDEN_DSP_PA_MAX and end_pa > FORBIDDEN_DSP_PA_MIN:
        raise ValueError(
            f"SAFETY ABORT: DRAM range 0x{base_pa:08x}..0x{end_pa:08x} overlaps forbidden DSP/RTOS pool "
            f"0x{FORBIDDEN_DSP_PA_MIN:08x}..0x{FORBIDDEN_DSP_PA_MAX - 1:08x}!"
        )
    if base_pa < RAW_DRAM_PA_MIN or end_pa > RAW_DRAM_PA_MAX:
        raise ValueError(
            f"SAFETY ABORT: DRAM range 0x{base_pa:08x}..0x{end_pa:08x} outside proven COLD_FREE pool "
            f"0x{RAW_DRAM_PA_MIN:08x}..0x{RAW_DRAM_PA_MAX - 1:08x}!"
        )


def pack_ypr_header_raw(
    sensor_w: int = VFE_RAW_W,
    sensor_h: int = VFE_RAW_H,
    crop_top: int = 0,
    crop_left: int = 0,
    crop_bottom: int | None = None,
    crop_right: int | None = None,
    bpp: int = 12,
    cfa_id: int = 1,
    codec: int = YPR_CODEC_NOCMP_C7,
    fps_num: int = 24000,
    fps_den: int = 1001,
    iso: int = 400,
    wb_r: int = 256,
    wb_g: int = 256,
    wb_b: int = 256,
    black_r: int = 128,
    black_g: int = 128,
    black_b: int = 128,
    white_level: int | None = None,
    version: int = 1,
    data_offset: int = 0,
    n_frames: int = 0,
) -> bytes:
    """
    Pure-stdlib 64-byte `YPRW` v1/v2 file header (bit-identical to `tools.ypr2dng.pack_ypr_header`, no numpy).
    Defaults to neutral WB (256, 256, 256 -> AsShotNeutral 1:1:1) because VFE Bayer Writer #0
    in Movie M LiveView taps Bayer data post-WB-gain (hardware-verified on RAW00001.YPR).
    """
    cb = sensor_h if crop_bottom is None else crop_bottom
    cr = sensor_w if crop_right is None else crop_right
    wl = ((1 << bpp) - 1) if white_level is None else white_level
    if version == 1:
        tail = struct.pack("<H10s", wl, b"\x00" * 10)
    elif version == 2:
        assert data_offset >= YPR_HDR_SIZE + n_frames * YPR_FRM_SIZE
        tail = struct.pack("<HHII", wl, 0, data_offset, n_frames)
    else:
        raise ValueError(f"Unsupported .YPR version {version}")
    hdr = struct.pack(
        "<4sHHIIIIHHHHHHHHIHHHH12s",
        b"YPRW",
        version,
        codec,
        sensor_w,
        sensor_h,
        fps_num,
        fps_den,
        crop_top,
        crop_left,
        cb,
        cr,
        bpp,
        cfa_id,
        wb_r,
        wb_g,
        iso,
        wb_b,
        black_r,
        black_g,
        black_b,
        tail,
    )
    assert len(hdr) == YPR_HDR_SIZE
    return hdr


def unpack_c7_12b_rows_py(data: bytes, width_px: int = VFE_RAW_W) -> list[list[int]]:
    """Pure-stdlib unpacker for 12-bit `panasonicC7` (10 px / 16 B, LSB-first) into full rows."""
    assert width_px % 10 == 0, f"width_px must be a multiple of 10 (got {width_px})"
    row_blocks = width_px // 10
    row_bytes = row_blocks * 16
    n_rows = len(data) // row_bytes
    rows: list[list[int]] = []
    unpack_u64 = struct.iter_unpack("<QQ", data[: n_rows * row_bytes])
    for _ in range(n_rows):
        row = [0] * width_px
        pos = 0
        for _ in range(row_blocks):
            lo, hi = next(unpack_u64)
            row[pos] = lo & 0xFFF
            row[pos + 1] = (lo >> 12) & 0xFFF
            row[pos + 2] = (lo >> 24) & 0xFFF
            row[pos + 3] = (lo >> 36) & 0xFFF
            row[pos + 4] = (lo >> 48) & 0xFFF
            row[pos + 5] = ((lo >> 60) | ((hi & 0xFF) << 4)) & 0xFFF
            row[pos + 6] = (hi >> 8) & 0xFFF
            row[pos + 7] = (hi >> 20) & 0xFFF
            row[pos + 8] = (hi >> 32) & 0xFFF
            row[pos + 9] = (hi >> 44) & 0xFFF
            pos += 10
        rows.append(row)
    return rows


def _pearson_corr_u16(xs: list[int], ys: list[int]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    sx = sum(xs)
    sy = sum(ys)
    mx = sx / n
    my = sy / n
    num = 0.0
    vx = 0.0
    vy = 0.0
    for x, y in zip(xs, ys):
        dx = x - mx
        dy = y - my
        num += dx * dy
        vx += dx * dx
        vy += dy * dy
    denom = math.sqrt(vx * vy)
    return (num / denom) if denom > 0.0 else 0.0


def _eval_bayer_rows_linearity(
    rows: list[list[int]],
    active_w: int,
    min_corr: float = 0.998,
) -> dict[str, float | int | bool | str]:
    """Compute diagonal 2x2 Gr/Gb correlation and pixel statistics across decoded Bayer rows."""
    n_pairs = len(rows) // 2
    if n_pairs < 1:
        raise ValueError(f"Not enough rows ({len(rows)}) for even 1 Bayer row pair")

    c00: list[int] = []
    c01: list[int] = []
    c10: list[int] = []
    c11: list[int] = []
    for p in range(n_pairs):
        re = rows[2 * p][:active_w]
        ro = rows[2 * p + 1][:active_w]
        c00.extend(re[0::2])
        c01.extend(re[1::2])
        c10.extend(ro[0::2])
        c11.extend(ro[1::2])

    corr_anti = _pearson_corr_u16(c01, c10)   # Gr/Gb for RGGB & BGGR
    corr_main = _pearson_corr_u16(c00, c11)   # Gr/Gb for GRBG & GBRG
    if corr_anti >= corr_main:
        gr_gb_corr = corr_anti
        phase = "RGGB/BGGR (c01/c10)"
    else:
        gr_gb_corr = corr_main
        phase = "GRBG/GBRG (c00/c11)"

    all_px = c00 + c01 + c10 + c11
    n_px = len(all_px)
    mean_px = sum(all_px) / n_px
    var_px = sum((v - mean_px) * (v - mean_px) for v in all_px) / n_px
    std_px = math.sqrt(var_px)
    return {
        "rows_used": n_pairs * 2,
        "pairs": n_pairs,
        "pixels": n_px,
        "corr_anti": corr_anti,
        "corr_main": corr_main,
        "gr_gb_corr": gr_gb_corr,
        "phase": phase,
        "min_px": min(all_px),
        "max_px": max(all_px),
        "mean_px": mean_px,
        "std_px": std_px,
        "linear_ok": bool(gr_gb_corr > min_corr and std_px > 1.0),
    }


def verify_bayer_c7_12b_slice(
    slice_bytes: bytes,
    width_px: int = VFE_RAW_W,
    min_corr: float = 0.998,
) -> dict[str, float | int | bool | str]:
    """
    Verify linearity of a 12-bit `panasonicC7` Bayer slice (e.g. 96 KiB -> 14 rows = 7 row pairs).
    Computes both 2x2 diagonal correlations (Gr/Gb in RGGB/BGGR vs GRBG/GBRG) without numpy.
    """
    rows = unpack_c7_12b_rows_py(slice_bytes, width_px=width_px)
    if len(rows) < 2:
        raise ValueError(f"Slice too short ({len(slice_bytes)} B) for even 1 Bayer row pair at width={width_px}")
    return _eval_bayer_rows_linearity(rows, active_w=width_px, min_corr=min_corr)


def _unpack_cmp12_fields_msb(b: bytes | memoryview) -> tuple[int, ...]:
    """Extract the 18 Panasonic 12-bit CMP fields (2x12b + 4x(2b+3x8b)) from a 16-byte block MSB-first."""
    return (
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


def unpack_cmp_v6_12b_rows_py(
    data: bytes,
    stride_px: int = VFE_CMP12_STRIDE_PX,
    active_w: int = VFE_RAW_W,
) -> list[list[int]]:
    """Pure-stdlib bit-exact decoder for Panasonic `C6` 12-bit HW CMP (`14 px / 16 B`, tag `0x2d = 6`)."""
    assert stride_px % 14 == 0, f"stride_px must be a multiple of 14 (got {stride_px})"
    row_blocks = stride_px // 14
    row_bytes = row_blocks * 16
    n_rows = len(data) // row_bytes
    mv = memoryview(data)
    rows: list[list[int]] = []
    for y in range(n_rows):
        row = [0] * stride_px
        base_off = y * row_bytes
        pos = 0
        for blk in range(row_blocks):
            r = _unpack_cmp12_fields_msb(mv[base_off + blk * 16 : base_off + (blk + 1) * 16])
            pred0 = 0
            pred1 = 0
            nz0 = 0
            nz1 = 0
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
                if (i & 1) == 0:
                    if nz0:
                        val = v * sh
                        if base < 0x800 and pred0 > base:
                            val += pred0 - base
                        pred0 = val
                    else:
                        nz0 = v
                        if v:
                            pred0 = v
                        val = pred0
                else:
                    if nz1:
                        val = v * sh
                        if base < 0x800 and pred1 > base:
                            val += pred1 - base
                        pred1 = val
                    else:
                        nz1 = v
                        if v:
                            pred1 = v
                        val = pred1
                p = val - 15
                row[pos + i] = 0 if p < 0 else (0x3FFF if p > 0x3FFF else p)
            pos += 14
        rows.append(row[:active_w])
    return rows


def unpack_cmp_v4_12b_rows_py(
    data: bytes,
    stride_px: int = VFE_CMP12_STRIDE_PX,
    active_w: int = VFE_RAW_W,
) -> list[list[int]]:
    """Pure-stdlib decoder for unrotated Panasonic `v4` 12-bit CMP (`14 px / 16 B`, shift `{0,1,2,4}`, no -15 bias)."""
    assert stride_px % 14 == 0, f"stride_px must be a multiple of 14 (got {stride_px})"
    row_blocks = stride_px // 14
    row_bytes = row_blocks * 16
    n_rows = len(data) // row_bytes
    mv = memoryview(data)
    rows: list[list[int]] = []
    for y in range(n_rows):
        row = [0] * stride_px
        base_off = y * row_bytes
        pos = 0
        for blk in range(row_blocks):
            r = _unpack_cmp12_fields_msb(mv[base_off + blk * 16 : base_off + (blk + 1) * 16])
            pred = [0, 0]
            nz = [0, 0]
            idx = 0
            sh = 0
            for i in range(14):
                if (i % 3) == 2:
                    code = r[idx]
                    idx += 1
                    sh = 4 >> (3 - code)
                v = r[idx]
                idx += 1
                ch = i & 1
                if nz[ch]:
                    if sh == 4:
                        pred[ch] = (pred[ch] & 0xF) + (v << 4)
                    else:
                        d = pred[ch] - (0x80 << sh)
                        if d < 0:
                            d = pred[ch] & ((1 << sh) - 1)
                        pred[ch] = d + (v << sh)
                else:
                    nz[ch] = v
                    if v:
                        pred[ch] = v
                row[pos + i] = pred[ch] & 0xFFF
            pos += 14
        rows.append(row[:active_w])
    return rows


def verify_bayer_cmp12_slice(
    slice_bytes: bytes,
    stride_px: int = VFE_CMP12_STRIDE_PX,
    active_w: int = VFE_RAW_W,
    min_corr: float = 0.998,
) -> dict[str, float | int | bool | str]:
    """
    Verify linearity of a 12-bit VFE Hardware `CMP` Bayer slice (`14 px / 16 B`, `pitch = 4736 B` for 4080 px).
    Evaluates BOTH `panasonicC6` (tag `0x2d=6`, Venus 10 HW CMP) and unrotated `v4` (`tag 0x2d=4`) decoders
    so a single live capture unambiguously identifies the exact ASIC bitstream format.
    """
    rows_c6 = unpack_cmp_v6_12b_rows_py(slice_bytes, stride_px=stride_px, active_w=active_w)
    if len(rows_c6) < 2:
        raise ValueError(f"CMP12 slice too short ({len(slice_bytes)} B) for even 1 Bayer row pair at stride={stride_px}")
    st_c6 = _eval_bayer_rows_linearity(rows_c6, active_w=active_w, min_corr=min_corr)

    rows_v4 = unpack_cmp_v4_12b_rows_py(slice_bytes, stride_px=stride_px, active_w=active_w)
    st_v4 = _eval_bayer_rows_linearity(rows_v4, active_w=active_w, min_corr=min_corr)

    if st_c6["gr_gb_corr"] >= st_v4["gr_gb_corr"]:
        best = dict(st_c6)
        best["detected_format"] = "panasonicC6 (tag 0x2d=6)"
    else:
        best = dict(st_v4)
        best["detected_format"] = "panasonic_v4 (unrotated)"
    best["c6_corr"] = st_c6["gr_gb_corr"]
    best["v4_corr"] = st_v4["gr_gb_corr"]
    return best


def build_vsync_capture_cave() -> bytes:
    """
    Build the ultra-short SMP-safe VSync hook cave @ VSYNC_CAVE_VA (0x06AA2600),
    invoked via 4B-aligned `bl` replacement at `0x0623DC38` (unique caller of `0x06339688`
    -> `VFE_COMMIT 0x063AD3CE`).

    Design guarantees:
      - Strictly 24 Thumb-2 instructions (< 25 insns), ZERO stack touch (8B alignment intact),
        ZERO RTOS/FS calls, uses only caller-saved r0..r3, r12 (`0x06339688` reads no args).
      - Format-agnostic dynamic `row_pitch` (`6528 B` for C7 12b, `4736 B` for HW CMP 12b,
        or any future FHD/binned pitch) via 8B-aligned `ldrd r2, r3, [r0, #8]`.
      - Exact `VSync N+1` double-buffer guard via single descending counter `rem` @ `0x86AA2700`:
          * `rem == 0`       : IDLE / CAPTURE_DONE (4-insn fast-path tail call to `0x06339688`)
          * `rem >= 3` (N+2) : VSync `k` (`0 <= k < N`): program `even_PA = cur_pa`,
                               `odd_PA = cur_pa + row_pitch`, `+0x158 = ctrl_on`, `cur_pa += frame_bytes`
          * `rem == 2`       : VSync `N` (DISARM): write `even_PA = 0`, `odd_PA = 0`,
                               `+0x158 = ctrl_off`, `rem` becomes `1` (wait drain!)
          * `rem == 1`       : VSync `N+1` (DRAIN complete): `rem` becomes `0` (`CAPTURE_DONE`),
                               signaling that frame `N-1` DMA finished between VSync `N` and `N+1`.

    VSYNC_CTRL_UNC (0x86AA2700) layout (28 bytes, `cur_pa/frame_bytes` strictly 8B-aligned):
      +0x00: u32 rem           (0=IDLE/DONE, 1=WAIT_VSYNC_N+1, 2=DISARM_VSYNC_N, 3..N+2=CAPTURE)
      +0x04: u32 row_pitch     (6528 for 4080px 12b C7, 4736 for 4080px 12b HW CMP)
      +0x08: u32 cur_pa        (initial PA = 0x43000000; advances by frame_bytes on each captured frame)
      +0x0C: u32 frame_bytes   (17,756,160 for C7, 12,881,920 for HW CMP12)
      +0x10: u32 ctrl_on       (0x20000019 for C7, 0x20000009 for HW CMP12)
      +0x14: u32 ctrl_off      (0x20000000)
      +0x18: u32 vfe_shadow_va (0x08191D34, CACHED VA read by VFE_COMMIT 0x063AD3CE on same core!)
    """
    tb = ThumbBuilder(VSYNC_CAVE_VA)

    tb.mov32(0, VSYNC_CTRL_UNC)             # (1-2) r0 = 0x86AA2700 (uncached mailbox)
    tb.ldr(1, 0, 0x00)                      # (3)   r1 = rem
    tb.cbz(1, "tail")                       # (4)   rem == 0 -> IDLE/DONE fast path
    tb.subs_imm8(1, 1)                      # (5)   r1 = rem - 1
    tb.str_(1, 0, 0x00)                     # (6)   ctrl->rem = r1 (0 on VSync N+1 -> CAPTURE_DONE)
    tb.cbz(1, "tail")                       # (7)   new_rem == 0 -> VSync N+1 drain complete
    tb.ldr(12, 0, 0x18)                     # (8)   r12 = VFE_SHADOW (0x08191D34, cached)
    tb.cmp_imm(1, 1)                        # (9)   new_rem == 1 -> VSync N disarm?
    tb.b("disarm", cond="eq")               # (10)

    # Active VSync k (0 <= k < N): program slot[k] + ENABLE (C7 or HW CMP12)
    tb.hw(0xE9D0, 0x2302)                   # (11)  ldrd r2, r3, [r0, #8] (r2=cur_pa, r3=frame_bytes; 8B aligned!)
    tb.hw(0x18D3)                           # (12)  adds r3, r2, r3 (next_pa)
    tb.str_(3, 0, 0x08)                     # (13)  ctrl->cur_pa = next_pa
    tb.ldr(3, 0, 0x04)                      # (14)  r3 = row_pitch (6528 C7 or 4736 CMP12)
    tb.hw(0x18D3)                           # (15)  adds r3, r2, r3 (odd_PA = even_PA + row_pitch)
    tb.ldr(1, 0, 0x10)                      # (16)  r1 = ctrl_on (0x20000019 or 0x20000009)
    tb.b("commit_shadow")                   # (17)

    # Disarm VSync N: PA = 0 and +0x158 = 0x20000000 (frame N-1 finishes DMA before VSync N+1)
    tb.label("disarm")
    tb.movs(2, 0)                           # (18)  even_PA = 0
    tb.movs(3, 0)                           # (19)  odd_PA = 0
    tb.ldr(1, 0, 0x14)                      # (20)  r1 = ctrl_off (0x20000000)

    tb.label("commit_shadow")
    tb.str_(2, 12, 0x04)                    # (21)  VFE_SHADOW+0x004 = even_PA
    tb.str_(3, 12, 0x0C)                    # (22)  VFE_SHADOW+0x00C = odd_PA
    tb.str_(1, 12, 0x158)                   # (23)  VFE_SHADOW+0x158 = ctrl_on / ctrl_off

    tb.label("tail")
    tb.b_w(FN_VFE_COMMIT_WRAPPER)           # (24)  tail-call 0x06339688 (VFE_COMMIT wrapper)

    tb.align4()
    code = tb.finish()
    assert VSYNC_CAVE_VA + len(code) <= VSYNC_CTRL_VA, f"VSync cave overflow: {len(code)} B"
    return code


def build_ypr_flush_cave(prev_target_va: int = FN_STOCK_UI_DISPATCH) -> bytes:
    """
    Build the Task-240 non-ISR ZERO-COPY `.YPR` v2 stream writer cave @ BENCH_CAVE_VA (0x06AA2800).

    Zero-Copy AU-Aligned Layout (`YPRW` v2):
      1. Builds a 512 KiB (`data_offset = 0x00080000`) header+index block in `hdr_buf_unc`
         (`64 B YPRW v2 header + N * 16 B frame index <IIQ> + zero pad`) and writes it at `file_pos = 0`.
      2. Aligns to the exact 8 MiB AU boundary by streaming the first `chunk_bytes - data_offset`
         (`7.5 MiB = 0x00780000`) DIRECTLY from uncached `src_base_unc` (`0xC3000000`) -> `file_pos = 8 MiB`.
      3. Streams all remaining contiguous payload bytes (`355 MB`) DIRECTLY from `0xC3780000..`
         in exact 8 MiB AU chunks (plus final aligned tail) via `FN_FS_STREAM_WRITE` (0x060F5E9B):
         ZERO bytes of frame payload copied by CPU -> full ~44 MB/s SDIO UHS-II speed!

    Strictly 8-byte AAPCS stack aligned across main entry and every local helper.

    BENCH_CTRL_UNC (0x86AA2F00) layout (160 bytes):
      +0x00: u32 state          (0=IDLE, 1=ARMED, 4=OPENING, 2=RUNNING_IO, 3=DONE, 0xEE=ERROR)
      +0x04: u32 src_base_unc   (e.g. 0xC3000000, contiguous VFE DMA frames)
      +0x08: u32 frame_bytes    (0x010EF000 = 17,756,160)
      +0x0C: u32 n_frames       (e.g. 20)
      +0x10: u32 bytes_done     (live total byte counter flushed to SD)
      +0x14: u32 last_rc        (0 on OK, or failing RTOS return code)
      +0x18: u32 data_offset    (0x00080000 = 512 KiB aligned header+index block; multiple of 16)
      +0x1C: u32 hdr_buf_unc    (uncached 512 KiB scratch buffer, e.g. 0xD8300000)
      +0x20: u32 chunk_bytes    (0x00800000 = 8 MiB AU)
      +0x24: u32 frame_dt_us    (microseconds per frame, e.g. 41708)
      +0x28: u32 fallback_used  (1 if final partial tail used FN_FS_WRITE fallback)
      +0x2C: u32 total_payload  (n_frames * frame_bytes, e.g. 355,123,200)
      +0x40: char path_a[32]    ("A:\\\\RAW00001.YPR\\0")
      +0x60: u8 ypr_hdr[64]     (pre-built 64-byte YPRW v2 header)
    """
    assert (prev_target_va & 1) == 0
    tb = ThumbBuilder(BENCH_CAVE_VA)

    # Fast path when idle (< 15 ns, zero stack touch)
    tb.mov32(12, BENCH_CTRL_UNC)
    tb.ldr(1, 12, 0)
    tb.cmp_imm(1, BSTATE_ARMED)
    tb.b("run_flush", cond="eq")
    tb.b_w(prev_target_va)

    # Slow path in Task 240 context
    tb.label("run_flush")
    tb.movs(1, BSTATE_OPENING)
    tb.str_(1, 12, 0)                       # claim immediately against re-entry
    tb.push([4, 5, 6, 7, 8, 9, 10], lr=True)# 8 regs = 32 B (strict 8B aligned)
    tb.hw(0xB090)                           # sub sp, #64 (total = 96 B, strict 8B aligned)

    tb.bl(prev_target_va)                   # let Task 240 process live UI_Msg* in r0
    tb.str_(0, 13, 56)                      # [sp + 56] = prev_target_va return code

    tb.mov32(4, BENCH_CTRL_UNC)             # r4 = ctrl (uncached)
    tb.movs(5, 0)                           # r5 = fh
    tb.ldr(6, 4, 0x04)                      # r6 = src_ptr = src_base_unc (0xC3000000)
    tb.ldr(7, 4, 0x2C)                      # r7 = rem_payload = total_payload
    tb.ldr(8, 4, 0x20)                      # r8 = chunk_bytes (8 MiB AU)
    tb.ldr(9, 4, 0x18)                      # r9 = data_offset (512 KiB)
    tb.str_(5, 4, 0x10)                     # bytes_done = 0
    tb.str_(5, 4, 0x14)                     # last_rc = 0
    tb.str_(5, 4, 0x28)                     # fallback_used = 0

    # Open output .YPR on Slot 1 in AV-stream mode (0x2802 / 0x2202 + CMD20 Start Rec)
    tb.mov_reg(0, 4)
    tb.adds_imm8(0, 0x40)                   # r0 = &ctrl->path_a
    tb.bl("open_stream_helper")
    tb.mov_reg(5, 0)
    tb.cmp_imm(5, 0)
    tb.b("fail_cleanup", cond="eq")

    # Mark state = BSTATE_RUNNING_IO
    tb.hw(0xF3BF, 0x8F4F)                   # dsb sy
    tb.movs(0, BSTATE_RUNNING_IO)
    tb.str_(0, 4, 0x00)

    # 1. Build 512 KiB header+index block in hdr_buf_unc: zero-fill, copy 64B YPRW v2, fill N*16B index
    tb.ldr(0, 4, 0x1C)                      # r0 = hdr_buf_unc
    tb.hw(0xEB00, 0x0109)                   # add.w r1, r0, r9 (end = hdr_buf_unc + data_offset)
    tb.movs(2, 0)
    tb.movs(3, 0)
    tb.mov_reg(10, 2)
    tb.mov_reg(12, 2)
    tb.label("zero_hdr_loop")
    tb.hw(0xE8A0, 0x140C)                   # stm.w r0!, {r2, r3, r10, r12} (16 B zeros)
    tb.cmp_reg(0, 1)
    tb.b("zero_hdr_loop", cond="lo")

    # Copy 64-byte YPRW v2 header from [ctrl + 0x60] -> hdr_buf_unc[0..64) (4 x 16 B unrolled)
    tb.mov_reg(0, 4)
    tb.adds_imm8(0, 0x60)                   # r0 = &ctrl->ypr_hdr
    tb.ldr(1, 4, 0x1C)                      # r1 = hdr_buf_unc (advances to +64 after 4 beats!)
    for _ in range(4):
        tb.hw(0xE8B0, 0x140C)               # ldm.w r0!, {r2, r3, r10, r12}
        tb.hw(0xE8A1, 0x140C)               # stm.w r1!, {r2, r3, r10, r12}

    # Populate N x 16-byte frame index entries `<IIQ` starting at hdr_buf_unc + 64 (already in r1!)
    tb.movs(0, 0)                           # r0 = frame_idx = 0
    tb.movs(3, 0)                           # r3 = pts_lo = 0
    tb.label("idx_loop")
    tb.ldr(2, 4, 0x0C)                      # r2 = n_frames
    tb.cmp_reg(0, 2)
    tb.b("idx_done", cond="hs")
    tb.str_(0, 1, 0)                        # +0x00: frame_idx
    tb.ldr(2, 4, 0x08)                      # r2 = frame_bytes
    tb.str_(2, 1, 4)                        # +0x04: payload_bytes
    tb.str_(3, 1, 8)                        # +0x08: pts_lo
    tb.movs(2, 0)
    tb.str_(2, 1, 12)                       # +0x0C: pts_hi = 0
    tb.ldr(2, 4, 0x24)                      # r2 = frame_dt_us
    tb.hw(0x189B)                           # adds r3, r3, r2 (pts_lo += frame_dt_us)
    tb.adds_imm8(1, 16)                     # dst_ptr += 16
    tb.adds_imm8(0, 1)                      # frame_idx++
    tb.b("idx_loop")

    tb.label("idx_done")
    # Write 512 KiB aligned header+index block at file_pos = 0
    tb.ldr(0, 4, 0x1C)                      # r0 = hdr_buf_unc
    tb.mov_reg(1, 9)                        # r1 = data_offset (512 KiB)
    tb.bl("write_direct_helper")
    tb.cmp_imm(0, 0)
    tb.b("fail_cleanup", cond="ne")

    # 2. AU-alignment write: write first (chunk_bytes - data_offset) = 7.5 MiB DIRECTLY from src_base_unc
    tb.cmp_imm(7, 0)
    tb.b("close_ok", cond="eq")
    tb.hw(0xEBA8, 0x0109)                   # sub.w r1, r8, r9 (first_take = 8 MiB - 512 KiB = 7.5 MiB)
    tb.cmp_reg(7, 1)                        # if rem_payload < first_take -> clamp
    tb.b("first_do_write", cond="hs")
    tb.mov_reg(1, 7)
    tb.label("first_do_write")
    tb.mov_reg(0, 6)                        # r0 = src_ptr (0xC3000000, ZERO-COPY!)
    tb.bl("write_direct_helper")            # returns r0=err, r3=bytes_written
    tb.cmp_imm(0, 0)
    tb.b("fail_cleanup", cond="ne")
    tb.hw(0x18F6)                           # adds r6, r6, r3 (src_ptr += written)
    tb.hw(0x1AFF)                           # subs r7, r7, r3 (rem_payload -= written)

    # 3. Main ZERO-COPY loop: stream 8 MiB AU chunks + final aligned tail DIRECTLY from 0xC3780000..
    tb.label("payload_loop")
    tb.cmp_imm(7, 0)
    tb.b("close_ok", cond="eq")
    tb.mov_reg(1, 8)                        # take = chunk_bytes (8 MiB)
    tb.hw(0x4547)                           # cmp r7, r8
    tb.b("payload_do_write", cond="hs")
    tb.mov_reg(1, 7)                        # take = rem_payload (< 8 MiB tail)
    tb.label("payload_do_write")
    tb.mov_reg(0, 6)                        # r0 = src_ptr (ZERO-COPY!)
    tb.bl("write_direct_helper")            # returns r0=err, r3=bytes_written
    tb.cmp_imm(0, 0)
    tb.b("fail_cleanup", cond="ne")
    tb.hw(0x18F6)                           # adds r6, r6, r3
    tb.hw(0x1AFF)                           # subs r7, r7, r3
    tb.b("payload_loop")

    tb.label("close_ok")
    tb.bl("close_handle_helper")
    tb.hw(0xF3BF, 0x8F4F)                   # dsb sy
    tb.movs(0, BSTATE_DONE)
    tb.str_(0, 4, 0x00)
    tb.ldr(0, 13, 56)                       # restore prev_target_va return code
    tb.hw(0xB010)                           # add sp, #64
    tb.pop([4, 5, 6, 7, 8, 9, 10], pc=True)

    tb.label("fail_cleanup")
    tb.bl("close_handle_helper")
    tb.hw(0xF3BF, 0x8F4F)                   # dsb sy
    tb.movs(0, BSTATE_ERROR)
    tb.str_(0, 4, 0x00)
    tb.ldr(0, 13, 56)
    tb.hw(0xB010)                           # add sp, #64
    tb.pop([4, 5, 6, 7, 8, 9, 10], pc=True)

    # -----------------------------------------------------------------------
    # Helper 1: write_direct_helper(r0 = buf_unc, r1 = n_bytes) -> (r0 = err, r3 = n_bytes)
    # Calls FN_FS_STREAM_WRITE directly on `buf_unc`, with FN_FS_WRITE fallback on partial chunks.
    # Strictly 8B stack aligned: push {r0, r1, r10, lr} (16B) + sub sp, #48 (48B) = 64B.
    # -----------------------------------------------------------------------
    tb.label("write_direct_helper")
    tb.push([0, 1, 10], lr=True)            # 4 regs = 16 B (8B aligned); [sp+48]=buf, [sp+52]=n_bytes
    tb.hw(0xB08C)                           # sub sp, #48 (total = 64 B, 8B aligned)
    tb.hw(0xF3BF, 0x8F4F)                   # dsb sy
    tb.movs(2, 0)
    tb.str_(2, 13, 0)                       # [sp + 0]  = 0 (arg5)
    tb.str_(2, 13, 12)                      # [sp + 12] = 0 (arg8)
    tb.str_(2, 13, 16)                      # [sp + 16] = 0 (arg9 = linear)
    tb.str_(2, 13, 20)                      # [sp + 20] = 0 (arg10 = linear)
    tb.str_(2, 13, 24)                      # io_stat[0] = 0
    tb.str_(2, 13, 28)                      # io_stat[1] = 0
    tb.str_(2, 13, 32)                      # flag_out = 0
    tb.hw(0xA906)                           # add r1, sp, #24 (&io_stat)
    tb.str_(1, 13, 4)                       # [sp + 4] = &io_stat (arg6)
    tb.hw(0xA908)                           # add r1, sp, #32 (&flag_out)
    tb.str_(1, 13, 8)                       # [sp + 8] = &flag_out (arg7)
    tb.mov_reg(0, 5)                        # r0 = fh
    tb.ldr(1, 13, 48)                       # r1 = buf_unc
    tb.movs(2, 0)                           # r2 = 0
    tb.ldr(3, 13, 52)                       # r3 = n_bytes
    tb.mov32(12, FN_FS_STREAM_WRITE)
    tb.hw(0x47E0)                           # blx r12
    tb.cmp_imm(0, 0)
    tb.b("wd_check_len", cond="eq")

    # Fallback to FN_FS_WRITE ONLY if n_bytes < chunk_bytes (non-full AU tail)
    tb.ldr(1, 13, 52)
    tb.cmp_reg(1, 8)
    tb.b("wd_err", cond="hs")
    tb.movs(2, 0)
    tb.str_(2, 13, 24)
    tb.str_(2, 13, 28)
    tb.movs(2, 1)
    tb.str_(2, 4, 0x28)                     # ctrl->fallback_used = 1
    tb.mov_reg(0, 5)
    tb.ldr(1, 13, 48)
    tb.movs(2, 0)
    tb.ldr(3, 13, 52)
    tb.mov32(12, FN_FS_WRITE)
    tb.hw(0x47E0)                           # blx r12
    tb.cmp_imm(0, 0)
    tb.b("wd_err", cond="ne")

    tb.label("wd_check_len")
    tb.ldr(1, 13, 28)                       # r1 = io_stat[1] (actual bytes written)
    tb.ldr(2, 13, 52)                       # r2 = expected n_bytes
    tb.cmp_reg(1, 2)
    tb.b("wd_short", cond="ne")
    tb.ldr(0, 4, 0x10)
    tb.hw(0x1840)                           # adds r0, r0, r1 (bytes_done += actual)
    tb.str_(0, 4, 0x10)
    tb.movs(0, 0)                           # return r0 = 0 (OK)
    tb.b("wd_done")

    tb.label("wd_short")
    tb.movw(0, 0xE002)
    tb.label("wd_err")
    tb.str_(0, 4, 0x14)                     # ctrl->last_rc = r0
    tb.label("wd_done")
    tb.hw(0xB00C)                           # add sp, #48
    tb.pop([2, 3, 10], pc=True)             # preserves r0 (status); returns r3 = n_bytes!

    # -----------------------------------------------------------------------
    # Helper 2: close_handle_helper() -> closes r5 (fh) if non-zero (leaf, LR in r10)
    # -----------------------------------------------------------------------
    tb.label("close_handle_helper")
    tb.mov_reg(10, 14)
    tb.cmp_imm(5, 0)
    tb.b("skip_close_fh", cond="eq")
    tb.mov_reg(0, 5)
    tb.movs(1, 0)
    tb.mov32(12, FN_FS_CLOSE)
    tb.hw(0x47E0)                           # blx r12
    tb.movs(5, 0)
    tb.label("skip_close_fh")
    tb.hw(0x4750)                           # bx r10

    # -----------------------------------------------------------------------
    # Helper 4: open_stream_helper(r0 = path) -> returns fh in r0 (0 on err)
    # Uses caller's 8B-aligned stack slots [sp+36..sp+55] and saves LR in r10.
    # -----------------------------------------------------------------------
    tb.label("open_stream_helper")
    tb.mov_reg(10, 14)
    tb.movs(1, 0)
    tb.str_(1, 13, 36)                      # vol = 0
    tb.str_(1, 13, 40)                      # subpath = 0
    tb.str_(1, 13, 44)                      # tok = 0
    tb.str_(1, 13, 48)                      # fh_tmp = 0
    tb.str_(1, 13, 52)                      # drive = 0
    tb.hw(0xA909)                           # add r1, sp, #36 (&vol)
    tb.hw(0xAA0A)                           # add r2, sp, #40 (&subpath)
    tb.hw(0xAB0D)                           # add r3, sp, #52 (&drive)
    tb.mov32(12, FN_FS_PARSE_PATH)
    tb.hw(0x47E0)                           # blx r12
    tb.cmp_imm(0, 0)
    tb.b("os_fail_rc", cond="ne")

    tb.ldrh(0, 13, 52)                      # r0 = drive (u16)
    tb.hw(0xA90B)                           # add r1, sp, #44 (&tok)
    tb.ldr(2, 13, 40)                       # r2 = subpath
    tb.mov32(12, FN_FS_PREP_MOUNT)
    tb.hw(0x47E0)                           # blx r12
    tb.ldr(0, 13, 44)                       # r0 = tok
    tb.cmp_imm(0, 0)
    tb.b("os_tok_done", cond="eq")
    tb.mov32(12, FN_FS_MOUNT_REL)
    tb.hw(0x47E0)                           # blx r12
    tb.label("os_tok_done")

    # Create in AV-stream mode (0x2802); if file exists (0xA405), overwrite (0x2202)
    tb.ldr(0, 13, 36)                       # r0 = vol
    tb.hw(0xA90C)                           # add r1, sp, #48 (&fh_tmp)
    tb.ldr(2, 13, 40)                       # r2 = subpath
    tb.movw(3, 0x2802)
    tb.mov32(12, FN_FS_OPEN)
    tb.hw(0x47E0)                           # blx r12
    tb.movw(1, 0xA405)
    tb.cmp_reg(0, 1)
    tb.b("os_check", cond="ne")
    tb.movs(1, 0)
    tb.str_(1, 13, 48)
    tb.ldr(0, 13, 36)
    tb.hw(0xA90C)
    tb.ldr(2, 13, 40)
    tb.movw(3, 0x2202)
    tb.mov32(12, FN_FS_OPEN)
    tb.hw(0x47E0)                           # blx r12

    tb.label("os_check")
    tb.cmp_imm(0, 0)
    tb.b("os_ok", cond="eq")
    tb.movw(1, 0xA414)                      # non-fatal AV-stream warning (stock 0x062D005A maps -> 0)
    tb.cmp_reg(0, 1)
    tb.b("os_fail_rc", cond="ne")
    tb.label("os_ok")
    tb.ldr(0, 13, 36)                       # r0 = vol
    tb.ldr(1, 13, 48)                       # r1 = fh_tmp
    tb.mov32(12, FN_FS_STREAM_START_REC)    # SD CMD20 Video Speed Class (IOCTL 0x32)
    tb.hw(0x47E0)                           # blx r12
    tb.ldr(0, 13, 48)                       # return fh_tmp
    tb.hw(0x4750)                           # bx r10

    tb.label("os_fail_rc")
    tb.str_(0, 4, 0x14)
    tb.movs(0, 0)
    tb.hw(0x4750)                           # bx r10

    tb.align4()
    code = tb.finish()
    assert BENCH_CAVE_VA + len(code) <= BENCH_CTRL_VA, f"YPR flush cave overflow: {len(code)} B"
    return code


def _parse_fps_pair(fps_str: str) -> tuple[int, int]:
    s = fps_str.strip().lower().rstrip("p")
    if s in ("23.976", "23.98"):
        return 24000, 1001
    if s == "29.97":
        return 30000, 1001
    if s == "59.94":
        return 60000, 1001
    if "/" in s:
        a, b = s.split("/", 1)
        return int(a), int(b)
    if "." in s:
        return int(round(float(s) * 1000)), 1000
    return int(s), 1


def _write_unc_u32(r, unc_addr: int, val32: int) -> None:
    """Write a 32-bit word into uncached RAM via two 16-bit Service Mode `0x9C` writes."""
    ack0 = _send_16(r, _build_16_req(0x9C, unc_addr, val32 & 0xFFFF))
    assert ack0[:5] == b"\x08\x00\xff\x01\x00", f"0x9C lo write failed @ 0x{unc_addr:08x}: {ack0.hex()}"
    ack1 = _send_16(r, _build_16_req(0x9C, unc_addr + 2, (val32 >> 16) & 0xFFFF))
    assert ack1[:5] == b"\x08\x00\xff\x01\x00", f"0x9C hi write failed @ 0x{unc_addr + 2:08x}: {ack1.hex()}"


def _vfe_mode_params(cmp12: bool, width_px: int = VFE_RAW_W, height_px: int = VFE_RAW_H) -> dict[str, int | str]:
    """Return verified VFE Bayer Writer #0 geometry/register constants (ROM 0x063BFF40 + 0x063BF4F4) for C7 vs HW CMP12."""
    assert width_px >= 128 and height_px >= 64 and (height_px & 1) == 0
    if cmp12:
        bursts = (width_px + 111) // 112
        pitch = bursts * 128
        stride_px = bursts * 112
        frame_bytes = pitch * height_px
        return {
            "label": "12b HW CMP (panasonicC6, 14px/16B)",
            "width_px": width_px,
            "height_px": height_px,
            "pitch": pitch,
            "stride_px": stride_px,
            "frame_bytes": frame_bytes,
            "stride_128": bursts * 2,
            "half_h_m1": (height_px // 2) - 1,
            "burst_wh": (bursts - 1) | ((bursts - 1) << 16),
            "ctrl_on": VFE_SHADOW_CTRL_CMP12_ON,
            "codec": YPR_CODEC_PANA_CMP_V6,
            "max_frames": (RAW_DRAM_PA_MAX - RAW_DRAM_PA_MIN) // max(1, frame_bytes),
        }
    bursts = (width_px + 79) // 80
    pitch = bursts * 128
    stride_px = bursts * 80
    frame_bytes = pitch * height_px
    return {
        "label": "12b C7 (uncompressed, 10px/16B)",
        "width_px": width_px,
        "height_px": height_px,
        "pitch": pitch,
        "stride_px": stride_px,
        "frame_bytes": frame_bytes,
        "stride_128": bursts * 2,
        "half_h_m1": (height_px // 2) - 1,
        "burst_wh": (bursts - 1) | ((bursts - 1) << 16),
        "ctrl_on": VFE_SHADOW_CTRL_ON,
        "codec": YPR_CODEC_NOCMP_C7,
        "max_frames": min(30, (RAW_DRAM_PA_MAX - RAW_DRAM_PA_MIN) // max(1, frame_bytes)),
    }


def _capture_vfe_frames_to_dram(
    r,
    n_frames: int,
    base_pa: int = RAW_DRAM_PA_MIN,
    slice_row: int = 1360,
    skip_mode_check: bool = False,
    cmp12: bool = False,
    width_px: int = VFE_RAW_W,
    height_px: int = VFE_RAW_H,
) -> dict[str, float | int]:
    """
    Install the SMP-safe VSync hook @ 0x0623DC38 (`bl 0x06339688`), capture `n_frames`
    12-bit (`panasonicC7` or hardware `CMP` 14px/16B) frames into COLD_FREE DRAM
    `base_pa..` with exact `VSync N+1` double-buffer drain guard, then atomically remove
    the VSync hook and restore stock `VFE_SHADOW` geometry.

    Assumes the caller has already installed `ATOMIC_CODE_VA` and `STUB_ADDR` (op80).
    """
    if read_u32(r, ADDR_MOVIE_REC_STATE) in (4, 6, 8):
        raise RuntimeError("SAFETY ABORT: camera is currently recording video.")

    pipe_mode = read_u32(r, ADDR_PIPE_MODE) & 0xFF
    lv_w = read_u32(r, ADDR_LV_SENS_W)
    lv_h = read_u32(r, ADDR_LV_SENS_H)
    if not skip_mode_check and (pipe_mode != 2 or lv_w != width_px or lv_h != height_px):
        raise RuntimeError(
            f"SAFETY ABORT: expected Movie M LiveView {width_px}x{height_px} (pipe=2), got pipe={pipe_mode} sensor={lv_w}x{lv_h}. "
            f"Switch dial to Creative Video M (24p/23.98p) or pass --skip-mode-check."
        )

    mp = _vfe_mode_params(cmp12, width_px=width_px, height_px=height_px)
    row_pitch = int(mp["pitch"])
    frame_bytes = int(mp["frame_bytes"])
    stride_128 = int(mp["stride_128"])
    half_h_m1 = int(mp["half_h_m1"])
    burst_wh = int(mp["burst_wh"])
    ctrl_on = int(mp["ctrl_on"])
    max_frames = int(mp["max_frames"])

    assert 1 <= n_frames <= max_frames, f"n_frames out of range (1..{max_frames}): {n_frames}"
    assert slice_row % 2 == 0 and 0 <= slice_row < height_px
    total_bytes = n_frames * frame_bytes
    validate_cold_free_dram_range(base_pa, total_bytes)

    hw0 = read_u16(r, VSYNC_HOOK_VA)
    hw1 = read_u16(r, VSYNC_HOOK_VA + 2)
    orig_vsync_u32 = hw0 | (hw1 << 16)
    if orig_vsync_u32 != VSYNC_HOOK_STOCK_U32:
        raise RuntimeError(
            f"SAFETY ABORT: unexpected instruction @ 0x{VSYNC_HOOK_VA:08x}: "
            f"0x{orig_vsync_u32:08x} != expected stock 0x{VSYNC_HOOK_STOCK_U32:08x} (`bl 0x06339688`)."
        )

    # Save original VFE_SHADOW geometry fields so cleanup restores exact live state
    orig_s08 = read_u32(r, ADDR_VFE_SHADOW + 0x008)
    orig_s10 = read_u32(r, ADDR_VFE_SHADOW + 0x010)
    orig_s24 = read_u32(r, ADDR_VFE_SHADOW + 0x024)
    orig_s28 = read_u32(r, ADDR_VFE_SHADOW + 0x028)

    # Plant 0xDEADBEEF sentinels in first & last slot active slice to prove fresh hardware DMA write
    slice_off = slice_row * row_pitch
    sentinel_first_unc = (base_pa + slice_off) | RAW_DRAM_UNC_MASK
    sentinel_last_unc = (base_pa + (n_frames - 1) * frame_bytes + slice_off) | RAW_DRAM_UNC_MASK
    _write_unc_u32(r, sentinel_first_unc, 0xDEADBEEF)
    if n_frames > 1:
        _write_unc_u32(r, sentinel_last_unc, 0xDEADBEEF)

    vsync_cave = build_vsync_capture_cave()
    new_vsync_bl = thumb_bl(VSYNC_HOOK_VA, VSYNC_CAVE_VA)
    new_vsync_u32 = struct.unpack("<I", new_vsync_bl)[0]

    # Stage cave + IDLE mailbox (rem = 0) BEFORE atomically installing the VSync hook
    ctrl_init = struct.pack(
        "<7I",
        0,                         # +0x00: rem = 0 (IDLE!)
        row_pitch,                 # +0x04: row_pitch (6528 C7 or 4736 CMP12)
        base_pa,                   # +0x08: cur_pa (8B aligned for LDRD!)
        frame_bytes,               # +0x0C: frame_bytes (17,756,160 or 12,881,920)
        ctrl_on,                   # +0x10: ctrl_on (0x20000019 or 0x20000009)
        VFE_SHADOW_CTRL_OFF,       # +0x14: ctrl_off = 0x20000000
        ADDR_VFE_SHADOW,           # +0x18: vfe_shadow_va = 0x08191D34 (cached!)
    )
    _write_block_op80(r, VSYNC_CTRL_VA, ctrl_init, allowed=None)
    _write_block_op80(r, VSYNC_CAVE_VA, vsync_cave, allowed=None)

    hook_installed = False
    try:
        # Atomically write VFE_SHADOW geometry + hook 0x0623DC38 (IRQs OFF + SMP DCCIMVAC + ICIALLUIS)
        _exec_atomic_table(
            r,
            [
                (ADDR_VFE_SHADOW + 0x008, stride_128),
                (ADDR_VFE_SHADOW + 0x010, stride_128),
                (ADDR_VFE_SHADOW + 0x024, half_h_m1),
                (ADDR_VFE_SHADOW + 0x028, burst_wh),
                (VSYNC_HOOK_VA, new_vsync_u32),
            ],
        )
        hook_installed = True

        # Verify uncached mailbox visibility before arming
        rb_rem = read_u32(r, VSYNC_CTRL_UNC + 0x00)
        rb_pitch = read_u32(r, VSYNC_CTRL_UNC + 0x04)
        rb_pa = read_u32(r, VSYNC_CTRL_UNC + 0x08)
        if rb_rem != 0 or rb_pitch != row_pitch or rb_pa != base_pa:
            raise RuntimeError(
                f"VSync mailbox readback mismatch before arm: rem={rb_rem} pitch={rb_pitch} cur_pa=0x{rb_pa:08x}"
            )

        arm_val = n_frames + 2  # N capture VSyncs + VSync N disarm + VSync N+1 drain guard
        t0 = time.monotonic()
        ack = _send_16(r, _build_16_req(0x9C, VSYNC_CTRL_UNC, arm_val))
        assert ack[:5] == b"\x08\x00\xff\x01\x00", f"VSync arm write failed: {ack.hex()}"

        timeout_s = max(4.0, n_frames * 0.12 + 2.0)
        rem = arm_val
        t_first_tick: float | None = None
        rem_first_tick: int = arm_val
        while time.monotonic() - t0 < timeout_s:
            rem = read_u32(r, VSYNC_CTRL_UNC + 0x00)
            now = time.monotonic()
            if rem < arm_val and t_first_tick is None and rem > 0:
                t_first_tick = now
                rem_first_tick = rem
            if rem == 0:
                t_done = now
                break
            done_f = max(0, min(n_frames, arm_val - rem))
            phase_s = "DRAIN(N+1)" if rem == 1 else ("DISARM(N)" if rem == 2 else f"CAPTURE {done_f}/{n_frames}")
            print(f"\r  [VFE-DMA] {phase_s:18s} (rem={rem:2d})...", end="", flush=True)
            time.sleep(0.004)
        else:
            t_done = time.monotonic()
        dt = t_done - t0
        if t_first_tick is not None and rem_first_tick > 0 and t_done > t_first_tick:
            vsync_hz = rem_first_tick / (t_done - t_first_tick)
        else:
            vsync_hz = arm_val / max(1e-4, dt)
        print()

        end_pa = read_u32(r, VSYNC_CTRL_UNC + 0x08)
        expected_end_pa = base_pa + total_bytes
        if rem != 0 or end_pa != expected_end_pa:
            raise RuntimeError(
                f"VFE capture incomplete: rem={rem} cur_pa=0x{end_pa:08x} (expected 0x{expected_end_pa:08x}) after {dt:.2f}s"
            )

        # Confirm fresh hardware DMA overwrote sentinel(s)
        s0_after = read_u32(r, sentinel_first_unc)
        sn_after = read_u32(r, sentinel_last_unc)
        if s0_after == 0xDEADBEEF or sn_after == 0xDEADBEEF:
            raise RuntimeError(
                f"VFE DMA sentinel untouched (slot0=0x{s0_after:08x}, slot{n_frames - 1}=0x{sn_after:08x}) — "
                f"DMA did not write DRAM!"
            )

        return {
            "n_frames": n_frames,
            "base_pa": base_pa,
            "end_pa": end_pa,
            "capture_s": dt,
            "effective_fps": n_frames / max(1e-4, dt),
            "vsync_hz": vsync_hz,
            "vsync_ms": 1000.0 / max(1e-3, vsync_hz),
            "sentinel_first_after": s0_after,
            "sentinel_last_after": sn_after,
        }
    finally:
        if hook_installed:
            # If interrupted mid-capture, force a clean VSync-synchronous disarm + drain first!
            try:
                cur_rem = read_u32(r, VSYNC_CTRL_UNC + 0x00)
                if cur_rem > 2:
                    _send_16(r, _build_16_req(0x9C, VSYNC_CTRL_UNC, 2))
                    cur_rem = 2
                if cur_rem > 0:
                    t_drain = time.monotonic()
                    while time.monotonic() - t_drain < 0.25:
                        if read_u32(r, VSYNC_CTRL_UNC + 0x00) == 0:
                            break
                        time.sleep(0.005)
            except Exception:
                pass
            _exec_atomic_table(
                r,
                [
                    (VSYNC_HOOK_VA, orig_vsync_u32),
                    (ADDR_VFE_SHADOW + 0x004, 0),
                    (ADDR_VFE_SHADOW + 0x00C, 0),
                    (ADDR_VFE_SHADOW + 0x158, VFE_SHADOW_CTRL_OFF),
                    (ADDR_VFE_SHADOW + 0x008, orig_s08),
                    (ADDR_VFE_SHADOW + 0x010, orig_s10),
                    (ADDR_VFE_SHADOW + 0x024, orig_s24),
                    (ADDR_VFE_SHADOW + 0x028, orig_s28),
                ],
            )
            print(
                f"  [CLEANUP] Removed VSync hook @ 0x{VSYNC_HOOK_VA:08x} -> 0x{orig_vsync_u32:08x} "
                f"and restored VFE_SHADOW (idle 0x{VFE_SHADOW_CTRL_OFF:08x}).",
                flush=True,
            )


def run_vfe_probe_1a(
    fw_dir: Path,
    base_pa: int = RAW_DRAM_PA_MIN,
    slice_kb: int = 96,
    slice_row: int = -1,
    save_slice: Path | None = None,
    skip_mode_check: bool = False,
    cmp12: bool = False,
) -> int:
    """
    Palier 1A: capture 1 hardware VFE Bayer Writer #0 frame (live Movie M sensor WxH, 12-bit C7 or HW CMP12)
    into PA=0x43000000 via SMP-safe VSync hook 0x0623DC38 (with VSync N+1 drain guard), remove hook,
    read back a 96 KiB slice via 0xC3000000, and verify linear Gr/Gb correlation > 0.998.
    """
    _prog, _pb2, stock_pb5 = load_decrypted_v25(fw_dir)
    stub_atomic, atomic_code = build_atomic_hook_installer()
    orig_stub = stock_pb5[STUB_ADDR - PB5_BASE : STUB_ADDR - PB5_BASE + len(stub_atomic)]

    r = _open_service_mode_device()
    try:
        pipe_mode = read_u32(r, ADDR_PIPE_MODE) & 0xFF
        lv_w = read_u32(r, ADDR_LV_SENS_W)
        lv_h = read_u32(r, ADDR_LV_SENS_H)
        if skip_mode_check:
            cap_w = lv_w if (lv_w >= 1920 and lv_h >= 1080 and (lv_h & 1) == 0) else VFE_RAW_W
            cap_h = lv_h if (lv_w >= 1920 and lv_h >= 1080 and (lv_h & 1) == 0) else VFE_RAW_H
        else:
            if pipe_mode != 2 or lv_w < 1920 or lv_h < 1080 or (lv_h & 1) != 0:
                raise RuntimeError(
                    f"SAFETY ABORT: expected Movie M LiveView >=1920x1080 (pipe=2), got pipe={pipe_mode} sensor={lv_w}x{lv_h}. "
                    f"Switch dial to Creative Video M (24p/23.98p) or pass --skip-mode-check."
                )
            cap_w, cap_h = lv_w, lv_h

        mp = _vfe_mode_params(cmp12, width_px=cap_w, height_px=cap_h)
        row_pitch = int(mp["pitch"])
        frame_bytes = int(mp["frame_bytes"])
        validate_cold_free_dram_range(base_pa, frame_bytes)
        eff_row = (cap_h // 2) & ~1 if slice_row < 0 else slice_row
        slice_bytes_len = slice_kb * 1024
        slice_off = eff_row * row_pitch
        assert slice_off + slice_bytes_len <= frame_bytes, "Slice exceeds frame size"

        print(
            f"[PALIER-1A] Connected (04da:2370). Capturing 1 VFE Bayer frame ({cap_w}x{cap_h} {mp['label']}, "
            f"pitch={row_pitch} B, stride_px={mp['stride_px']}, {frame_bytes / 1e6:.2f} MB) -> "
            f"PA=0x{base_pa:08x} (unc=0x{base_pa | RAW_DRAM_UNC_MASK:08x})...",
            flush=True,
        )
        for off in range(0, len(atomic_code), 2):
            _write_u16_both(r, ATOMIC_CODE_VA + off, struct.unpack_from("<H", atomic_code, off)[0], allowed=None)

        try:
            for off in range(0, len(stub_atomic), 2):
                _write_u16_both(r, STUB_ADDR + off, struct.unpack_from("<H", stub_atomic, off)[0], allowed=None)

            cap = _capture_vfe_frames_to_dram(
                r,
                n_frames=1,
                base_pa=base_pa,
                slice_row=eff_row,
                skip_mode_check=skip_mode_check,
                cmp12=cmp12,
                width_px=cap_w,
                height_px=cap_h,
            )
        finally:
            for off in range(0, len(orig_stub), 2):
                _write_u16_both(r, STUB_ADDR + off, struct.unpack_from("<H", orig_stub, off)[0], allowed=None)
            print("  [CLEANUP] Restored stock postboot5 op80 stub.", flush=True)

        # Read slice via uncached Normal Non-Cacheable alias (0xC3000000 + slice_off)
        slice_unc = (base_pa + slice_off) | RAW_DRAM_UNC_MASK
        print(
            f"  [VERIFY] Reading {slice_kb} KiB slice @ 0x{slice_unc:08x} (row {eff_row}..{eff_row + slice_bytes_len // row_pitch - 1})...",
            flush=True,
        )
        raw_slice = read_range_fast(r, slice_unc, slice_bytes_len)
        if save_slice is not None:
            save_slice.parent.mkdir(parents=True, exist_ok=True)
            save_slice.write_bytes(raw_slice)
            print(f"  [SAVE] Saved raw {len(raw_slice)} B slice -> {save_slice}")

        # Quick check head & tail words of the full frame
        head_w = read_u32(r, base_pa | RAW_DRAM_UNC_MASK)
        tail_w = read_u32(r, (base_pa + frame_bytes - 4) | RAW_DRAM_UNC_MASK)
        if cmp12:
            stats = verify_bayer_cmp12_slice(
                raw_slice,
                stride_px=int(mp["stride_px"]),
                active_w=cap_w,
                min_corr=0.998,
            )
            extra_cmp = (
                f"  Raw slice[0..32]    : {raw_slice[:32].hex()}\n"
                f"  CMP12 decoders      : C6={stats['c6_corr']:+.5f}  v4={stats['v4_corr']:+.5f}  "
                f"-> {stats['detected_format']}\n"
            )
            verdict = (
                f"PASS (100% linear HW CMP12 [{stats['detected_format']}], -27.5% vs C7!)"
                if stats["linear_ok"]
                else "FAIL (low Gr/Gb corr — inspect saved raw slice!)"
            )
        else:
            stats = verify_bayer_c7_12b_slice(raw_slice, width_px=int(mp["stride_px"]), min_corr=0.998)
            extra_cmp = ""
            verdict = "PASS (100% linear, zero 8 KiB swizzle!)" if stats["linear_ok"] else "FAIL (low Gr/Gb corr or flat scene!)"
        print(
            f"\n=== Palier 1A Verdict (1 Frame {cap_w}x{cap_h} {mp['label']} @ PA=0x{base_pa:08x}, {cap['capture_s']*1000:.1f} ms incl. VSync N+1) ===\n"
            f"  Frame head/tail u32 : head=0x{head_w:08x}  tail=0x{tail_w:08x}\n"
            f"{extra_cmp}"
            f"  Slice analyzed      : {stats['rows_used']} rows ({stats['pairs']} Bayer pairs, {stats['pixels']} px)\n"
            f"  Pixel range (12-bit): min={stats['min_px']}  mean={stats['mean_px']:.1f}  max={stats['max_px']}  std={stats['std_px']:.1f}\n"
            f"  Diagonal corr       : anti(c01/c10)={stats['corr_anti']:+.5f}  main(c00/c11)={stats['corr_main']:+.5f}\n"
            f"  Gr/Gb correlation   : {stats['gr_gb_corr']:+.5f}  [{stats['phase']}]  -> {verdict}"
        )
        return 0 if stats["linear_ok"] else 2
    finally:
        r.close()


def run_capture_burst_1b(
    fw_dir: Path,
    n_frames: int = 20,
    base_pa: int = RAW_DRAM_PA_MIN,
    filename: str = "RAW00001.YPR",
    fps_str: str = "23.976",
    cfa_id: int = 1,
    chunk_mb: int = 8,
    verify_slice: bool = True,
    no_flush: bool = False,
    skip_mode_check: bool = False,
    cmp12: bool = False,
) -> int:
    """
    Palier 1B (`capture-burst --confirm-ram-only`):
      1. Capture `n_frames` (default 20) 4080x2720 12-bit (C7 or HW CMP12) frames into COLD_FREE DRAM
         via SMP-safe VSync hook `0x0623DC38` with exact `VSync N+1` double-buffer guard.
      2. Atomically remove VSync hook & restore `VFE_SHADOW`.
      3. Optional 0.2 s USB readback verification of 96 KiB from frame 0 (`Gr/Gb > 0.998`) +
         frame `N-1` freshness check.
      4. Flush `.YPR` v2 stream to `A:\\RAW00001.YPR` via Task 240 (`0x0608B904`) +
         `FN_FS_STREAM_WRITE` (AU = 8 MiB zero-copy), then restore Task 240 hook & op80 stub.
    """
    mp = _vfe_mode_params(cmp12)
    row_pitch = int(mp["pitch"])
    frame_bytes = int(mp["frame_bytes"])
    stride_px = int(mp["stride_px"])
    max_frames = int(mp["max_frames"])

    assert 1 <= n_frames <= max_frames, f"n_frames must be 1..{max_frames} (got {n_frames})"
    chunk_bytes = chunk_mb * 1024 * 1024
    data_offset = YPR_V2_DATA_OFFSET
    assert chunk_bytes >= data_offset * 2 and (chunk_bytes % data_offset) == 0

    frames_bytes = n_frames * frame_bytes
    hdr_buf_pa = (base_pa + frames_bytes + 0x000FFFFF) & ~0x000FFFFF
    total_dram_span = (hdr_buf_pa + data_offset) - base_pa
    validate_cold_free_dram_range(base_pa, frames_bytes)
    if not no_flush:
        validate_cold_free_dram_range(base_pa, total_dram_span)

    pa_path = f"A:\\{filename}".encode("ascii") + b"\x00"
    assert len(pa_path) <= 32, f"Filename too long for 8.3 SD root: {filename}"

    fps_num, fps_den = _parse_fps_pair(fps_str)
    frame_dt_us = int(round(1_000_000 * fps_den / fps_num))
    ypr_hdr = pack_ypr_header_raw(
        sensor_w=stride_px,
        sensor_h=VFE_RAW_H,
        crop_top=0,
        crop_left=0,
        crop_bottom=VFE_RAW_H,
        crop_right=VFE_RAW_W,
        bpp=12,
        cfa_id=cfa_id,
        codec=int(mp["codec"]),
        fps_num=fps_num,
        fps_den=fps_den,
        wb_r=256,
        wb_g=256,
        wb_b=256,
        black_r=128,
        black_g=128,
        black_b=128,
        white_level=4095,
        version=2,
        data_offset=data_offset,
        n_frames=n_frames,
    )
    total_ypr_bytes = data_offset + frames_bytes

    _prog, _pb2, stock_pb5 = load_decrypted_v25(fw_dir)
    stub_atomic, atomic_code = build_atomic_hook_installer()
    orig_stub = stock_pb5[STUB_ADDR - PB5_BASE : STUB_ADDR - PB5_BASE + len(stub_atomic)]

    r = _open_service_mode_device()
    try:
        print(
            f"[BURST-1B] Connected (04da:2370). Plan: {n_frames} frames x {VFE_RAW_W}x{VFE_RAW_H} {mp['label']} "
            f"({frames_bytes / 1e6:.2f} MB) -> PA=0x{base_pa:08x}..0x{base_pa + frames_bytes:08x}\n"
            f"           Output: A:\\{filename} (YPRW v2 zero-copy, {total_ypr_bytes / 1e6:.2f} MB, "
            f"{fps_num}/{fps_den} fps, WB 1:1:1, AU={chunk_mb} MiB, hdr=0x{hdr_buf_pa:08x} [{data_offset // 1024} KiB])",
            flush=True,
        )
        for off in range(0, len(atomic_code), 2):
            _write_u16_both(r, ATOMIC_CODE_VA + off, struct.unpack_from("<H", atomic_code, off)[0], allowed=None)

        t240_hook_installed = False
        orig_t240_u32 = 0
        try:
            for off in range(0, len(stub_atomic), 2):
                _write_u16_both(r, STUB_ADDR + off, struct.unpack_from("<H", stub_atomic, off)[0], allowed=None)

            # ---- Phase 1: Hardware VFE DMA burst capture (0% CPU) ----
            cap = _capture_vfe_frames_to_dram(
                r,
                n_frames=n_frames,
                base_pa=base_pa,
                slice_row=1360,
                skip_mode_check=skip_mode_check,
                cmp12=cmp12,
            )
            print(
                f"  [PHASE 1 OK] Captured {n_frames} frames ({frames_bytes / 1e6:.2f} MB) in "
                f"{cap['capture_s']:.3f}s (measured VSync = {cap['vsync_hz']:.2f} Hz / {cap['vsync_ms']:.2f} ms).",
                flush=True,
            )

            # Optional quick USB readback check (96 KiB from frame 0 + last frame freshness)
            if verify_slice:
                slice_off = 1360 * row_pitch
                f0_slice = read_range_fast(r, (base_pa + slice_off) | RAW_DRAM_UNC_MASK, 96 * 1024)
                if cmp12:
                    st0 = verify_bayer_cmp12_slice(f0_slice, stride_px=stride_px, active_w=VFE_RAW_W, min_corr=0.998)
                else:
                    st0 = verify_bayer_c7_12b_slice(f0_slice, width_px=VFE_RAW_W, min_corr=0.998)
                f_last_w = read_u32(r, (base_pa + (n_frames - 1) * frame_bytes + slice_off) | RAW_DRAM_UNC_MASK)
                f0_w = struct.unpack_from("<I", f0_slice, 0)[0]
                print(
                    f"  [VERIFY] Frame #0 Gr/Gb={st0['gr_gb_corr']:+.5f} [{st0['phase']}] "
                    f"std={st0['std_px']:.1f} ({'PASS' if st0['linear_ok'] else 'WARN'}) | "
                    f"f0[y1360]=0x{f0_w:08x} vs f{n_frames - 1}[y1360]=0x{f_last_w:08x}",
                    flush=True,
                )

            if no_flush:
                print("  [DONE] --no-flush requested; skipping SD write.")
                return 0

            # ---- Phase 2: Task 240 ZERO-COPY SD Stream Flush -> A:\RAW00001.YPR ----
            hw0 = read_u16(r, TASK240_HOOK_VA)
            hw1 = read_u16(r, TASK240_HOOK_VA + 2)
            orig_t240_u32 = hw0 | (hw1 << 16)
            prev_target = decode_thumb_bl_target(TASK240_HOOK_VA, hw0, hw1)
            flush_cave = build_ypr_flush_cave(prev_target_va=prev_target)
            new_t240_u32 = struct.unpack("<I", thumb_bl(TASK240_HOOK_VA, BENCH_CAVE_VA))[0]

            ctrl_buf = bytearray(0xA0)
            struct.pack_into(
                "<12I",
                ctrl_buf,
                0x00,
                BSTATE_IDLE,
                base_pa | RAW_DRAM_UNC_MASK,     # +0x04: src_base_unc (0xC3000000)
                frame_bytes,                     # +0x08: frame_bytes (17,756,160 or 12,881,920)
                n_frames,                        # +0x0C: n_frames
                0,                               # +0x10: bytes_done
                0,                               # +0x14: last_rc
                data_offset,                     # +0x18: data_offset (512 KiB)
                hdr_buf_pa | RAW_DRAM_UNC_MASK,  # +0x1C: hdr_buf_unc
                chunk_bytes,                     # +0x20: chunk_bytes (8 MiB AU)
                frame_dt_us,                     # +0x24: frame_dt_us
                0,                               # +0x28: fallback_used
                frames_bytes,                    # +0x2C: total_payload (n_frames * frame_bytes)
            )
            ctrl_buf[0x40 : 0x40 + len(pa_path)] = pa_path
            ctrl_buf[0x60 : 0x60 + YPR_HDR_SIZE] = ypr_hdr

            _write_block_op80(r, BENCH_CTRL_VA, bytes(ctrl_buf), allowed=None)
            for off in range(0, len(flush_cave), OP80_MAX_BLOCK_BYTES):
                _write_block_op80(r, BENCH_CAVE_VA + off, flush_cave[off : off + OP80_MAX_BLOCK_BYTES], allowed=None)

            _exec_atomic_u32(r, TASK240_HOOK_VA, new_t240_u32)
            t240_hook_installed = True

            # Verify uncached mailbox magic ("YPRW") before arming Task 240
            rb_st = read_u32(r, BENCH_CTRL_UNC + 0x00)
            rb_magic = read_u32(r, BENCH_CTRL_UNC + 0x60)
            if rb_st != BSTATE_IDLE or rb_magic != 0x57525059:
                raise RuntimeError(
                    f"Task-240 YPR mailbox readback mismatch before arm: state={rb_st} magic=0x{rb_magic:08x}"
                )

            print(
                f"\n  [PHASE 2] Zero-copy flushing {total_ypr_bytes / 1e6:.2f} MB -> A:\\{filename} "
                f"(Task 240 -> 0x{prev_target:08x}, {len(flush_cave)} B cave)...",
                flush=True,
            )
            ack = _send_16(r, _build_16_req(0x9C, BENCH_CTRL_UNC, BSTATE_ARMED))
            assert ack[:5] == b"\x08\x00\xff\x01\x00", f"Task-240 arm write failed: {ack.hex()}"

            t_arm = time.monotonic()
            t_io_start: float | None = None
            t_io_end: float | None = None
            final_state = BSTATE_ARMED
            flush_timeout = max(30.0, total_ypr_bytes / 5e6 + 15.0)
            while time.monotonic() - t_arm < flush_timeout:
                st = read_u32(r, BENCH_CTRL_UNC + 0x00)
                done_b = read_u32(r, BENCH_CTRL_UNC + 0x10)
                done_f = min(n_frames, max(0, done_b - data_offset) // frame_bytes)
                if st == BSTATE_RUNNING_IO and t_io_start is None:
                    t_io_start = time.monotonic()
                if st in (BSTATE_DONE, BSTATE_ERROR):
                    t_io_end = time.monotonic()
                    final_state = st
                    break
                if t_io_start is not None:
                    el = max(1e-3, time.monotonic() - t_io_start)
                    print(
                        f"\r     {done_b / 1e6:6.2f} / {total_ypr_bytes / 1e6:6.2f} MB "
                        f"({done_b / 1e6 / el:5.1f} MB/s)  frames={done_f}/{n_frames}...",
                        end="",
                        flush=True,
                    )
                time.sleep(0.02)
            print()

            rc = read_u32(r, BENCH_CTRL_UNC + 0x14)
            done_b = read_u32(r, BENCH_CTRL_UNC + 0x10)
            done_f = min(n_frames, max(0, done_b - data_offset) // frame_bytes)
            fb_used = read_u32(r, BENCH_CTRL_UNC + 0x28)
            if final_state != BSTATE_DONE or done_b != total_ypr_bytes:
                print(
                    f"  [ERR] SD flush failed: state=0x{final_state:x} last_rc=0x{rc:08x} "
                    f"bytes={done_b}/{total_ypr_bytes} frames={done_f}/{n_frames} fallback={fb_used}"
                )
                return 2

            dt_io = max(1e-4, (t_io_end or time.monotonic()) - (t_io_start or t_arm))
            mbs = (done_b / 1e6) / dt_io
            print(
                f"  [PHASE 2 OK] Wrote A:\\{filename} = {done_b:,} B ({done_b / 1e6:.2f} MB) in {dt_io:.2f}s "
                f"({mbs:.1f} MB/s sustained, tail_fallback={fb_used}).\n"
                f"  [NEXT] Copy {filename} from SD Slot 1 and convert to 16-bit CinemaDNG:\n"
                f"         python3 tools/ypr2dng.py {filename} -o {Path(filename).stem.lower()}_dng/"
            )
            return 0
        finally:
            if t240_hook_installed:
                _exec_atomic_u32(r, TASK240_HOOK_VA, orig_t240_u32)
                print(f"  [CLEANUP] Restored Task 240 hook @ 0x{TASK240_HOOK_VA:08x} -> 0x{orig_t240_u32:08x}.", flush=True)
            for off in range(0, len(orig_stub), 2):
                _write_u16_both(r, STUB_ADDR + off, struct.unpack_from("<H", orig_stub, off)[0], allowed=None)
            print("  [CLEANUP] Restored stock postboot5 op80 stub.", flush=True)
    finally:
        r.close()


def run_dual_sd_benchmark(
    fw_dir: Path,
    total_mb: int = 64,
    chunk_kb: int = 4096,
    modes: tuple[int, ...] = (1, 2, 3),
    engine: str = "stream",
    uncached: bool = True,
    filename: str = "YIPENGIO.TMP",
) -> int:
    """Install volatile Task-240 SD benchmark cave, run Slot 1 / Slot 2 / Dual Ping-Pong, and restore RAM."""
    _prog, _pb2, stock_pb5 = load_decrypted_v25(fw_dir)
    stub_atomic, atomic_code = build_atomic_hook_installer()
    orig_stub = stock_pb5[STUB_ADDR - PB5_BASE : STUB_ADDR - PB5_BASE + len(stub_atomic)]

    use_stream = 1 if engine == "stream" else 0
    src_va = BENCH_SRC_UNC_VA if uncached else BENCH_SRC_DRAM_VA
    chunk_bytes = chunk_kb * 1024
    n_chunks = max(2, (total_mb * 1024 * 1024) // chunk_bytes)
    if n_chunks & 1:
        n_chunks += 1  # even split across A:\ and B:\ in Ping-Pong mode

    r = _open_service_mode_device()
    try:
        if read_u32(r, ADDR_MOVIE_REC_STATE) in (4, 6, 8):
            raise RuntimeError("SAFETY ABORT: camera is currently recording video.")

        hw0 = read_u16(r, TASK240_HOOK_VA)
        hw1 = read_u16(r, TASK240_HOOK_VA + 2)
        orig_hook_u32 = hw0 | (hw1 << 16)
        prev_target = decode_thumb_bl_target(TASK240_HOOK_VA, hw0, hw1)
        cave_code = build_sd_bench_cave(prev_target_va=prev_target)
        new_bl = thumb_bl(TASK240_HOOK_VA, BENCH_CAVE_VA)
        new_hook_u32 = struct.unpack("<I", new_bl)[0]

        eng_lbl = "FN_FS_STREAM_WRITE 0x060F5E9B (open 0x2802/0x2202)" if use_stream else "legacy FN_FS_WRITE 0x06151B2D"
        print(
            f"[BENCH-SD] Connected (04da:2370). Task240 hook @ 0x{TASK240_HOOK_VA:08x} currently -> 0x{prev_target:08x}.\n"
            f"           Engine: {eng_lbl}  src=0x{src_va:08x}\n"
            f"           Staging {len(cave_code)} B volatile cave @ 0x{BENCH_CAVE_VA:08x} "
            f"({n_chunks} x {chunk_kb} KiB = {n_chunks * chunk_bytes / (1024*1024):.1f} MiB/run)...",
            flush=True,
        )

        # Install ram_deployer's atomic op80 engine @ 0x06AA2000
        for off in range(0, len(atomic_code), 2):
            _write_u16_both(r, ATOMIC_CODE_VA + off, struct.unpack_from("<H", atomic_code, off)[0], allowed=None)

        hook_installed = False
        try:
            for off in range(0, len(stub_atomic), 2):
                _write_u16_both(r, STUB_ADDR + off, struct.unpack_from("<H", stub_atomic, off)[0], allowed=None)

            # Pre-zero mailbox (state = IDLE) + stage cave code via fast 1K block op80 + atomic SMP flush/hook
            pa = f"A:\\{filename}".encode("ascii") + b"\x00"
            pb = f"B:\\{filename}".encode("ascii") + b"\x00"
            assert len(pa) <= 32 and len(pb) <= 32, f"Filename too long: {filename}"
            ctrl_init = bytearray(0x60)
            ctrl_init[0x20 : 0x20 + len(pa)] = pa
            ctrl_init[0x40 : 0x40 + len(pb)] = pb
            _write_block_op80(r, BENCH_CTRL_VA, bytes(ctrl_init), allowed=None)
            for off in range(0, len(cave_code), OP80_MAX_BLOCK_BYTES):
                _write_block_op80(r, BENCH_CAVE_VA + off, cave_code[off : off + OP80_MAX_BLOCK_BYTES], allowed=None)

            _exec_atomic_u32(r, TASK240_HOOK_VA, new_hook_u32)
            hook_installed = True

            mode_names = {
                1: f"Slot 1 Sequential (A:\\{filename})",
                2: f"Slot 2 Sequential (B:\\{filename})",
                3: f"Dual-UHS-II RAID-0 Ping-Pong (A:\\ + B:\\ {filename})",
            }
            results: dict[int, float] = {}
            for mode in modes:
                # Populate parameters in uncached mailbox while state == IDLE (0)
                hdr = struct.pack(
                    "<8I",
                    BSTATE_IDLE,
                    mode,
                    chunk_bytes,
                    n_chunks if mode != 3 else n_chunks * 2,  # full total_mb PER CARD in dual ping-pong!
                    0,
                    0,
                    src_va,
                    use_stream,
                )
                for off in range(0, len(hdr), 2):
                    _write_u16_both(r, BENCH_CTRL_VA + off, struct.unpack_from("<H", hdr, off)[0], allowed=None)
                tot_bytes = (n_chunks * 2 if mode == 3 else n_chunks) * chunk_bytes

                print(f"\n  -> Running Mode {mode}: {mode_names[mode]} ({tot_bytes / 1e6:.1f} MB)...", flush=True)
                ack = _send_16(r, _build_16_req(0x9C, BENCH_CTRL_UNC, BSTATE_ARMED))
                assert ack[:5] == b"\x08\x00\xff\x01\x00", f"Arm write failed: {ack.hex()}"

                t_arm = time.monotonic()
                t_io_start: float | None = None
                t_io_end: float | None = None
                final_state = BSTATE_ARMED
                while time.monotonic() - t_arm < 45.0:
                    st = read_u32(r, BENCH_CTRL_UNC + 0x00)
                    done_b = read_u32(r, BENCH_CTRL_UNC + 0x10)
                    if st == BSTATE_RUNNING_IO and t_io_start is None:
                        t_io_start = time.monotonic()
                    if st in (BSTATE_DONE, BSTATE_ERROR):
                        t_io_end = time.monotonic()
                        final_state = st
                        break
                    if t_io_start is not None:
                        el = max(1e-3, time.monotonic() - t_io_start)
                        print(f"\r     {done_b / 1e6:6.1f} / {tot_bytes / 1e6:6.1f} MB ({done_b / 1e6 / el:5.1f} MB/s)...", end="", flush=True)
                    time.sleep(0.004)
                print()

                rc = read_u32(r, BENCH_CTRL_UNC + 0x14)
                done_b = read_u32(r, BENCH_CTRL_UNC + 0x10)
                if final_state != BSTATE_DONE or done_b != tot_bytes:
                    print(f"     [SKIP/ERR] state=0x{final_state:x} last_rc=0x{rc:08x} bytes={done_b}/{tot_bytes} (card missing or write-protected?)")
                    continue

                dt = max(1e-4, (t_io_end or time.monotonic()) - (t_io_start or t_arm))
                mbs = (done_b / 1e6) / dt
                results[mode] = mbs
                if mode == 3:
                    print(f"     [OK] Aggregate = {mbs:.1f} MB/s ({mbs / 2:.1f} MB/s per card, {dt:.3f}s incl. FAT/exFAT close flush)")
                else:
                    print(f"     [OK] Sustained = {mbs:.1f} MB/s ({dt:.3f}s incl. FAT/exFAT close flush)")

            print("\n=== GH5S Internal RAW Video Bandwidth Verdict ===")
            if 3 in results:
                agg = results[3]
                print(f"  Dual-Card Aggregate : {agg:.1f} MB/s ({agg / 2:.1f} MB/s/card)")
                print(f"  - Voie 1 Full 3:2 OG 4128x2752 @ 23.976p 12-bit CMP (374.8 MB/s req): {'PASS (UNLIMITED!)' if agg >= 374.8 else f'SHORT by {374.8 - agg:.1f} MB/s -> ring-buffered burst (~{65 / max(1.0, 374.8 - agg) * 24:.0f} frames)'}")
                print(f"  - Voie 1 16:9 4128x2322 @ 23.976p 12-bit CMP        (316.2 MB/s req): {'PASS (UNLIMITED!)' if agg >= 316.2 else f'SHORT by {316.2 - agg:.1f} MB/s'}")
            best_single = max([results.get(1, 0.0), results.get(2, 0.0)])
            if best_single > 0:
                print(f"  - Voie 2 Cinema RAW 6:1 Log Bayer GAIA ALL-I        ( 75.0 MB/s req): {'PASS (UNLIMITED on 1 card!)' if best_single >= 75.0 else 'NEEDS V60/V90 SD'}")
        finally:
            if hook_installed:
                _exec_atomic_u32(r, TASK240_HOOK_VA, orig_hook_u32)
                print(f"  [CLEANUP] Restored Task 240 hook @ 0x{TASK240_HOOK_VA:08x} -> 0x{orig_hook_u32:08x}.", flush=True)
            for off in range(0, len(orig_stub), 2):
                _write_u16_both(r, STUB_ADDR + off, struct.unpack_from("<H", orig_stub, off)[0], allowed=None)
            print("  [CLEANUP] Restored stock postboot5 op80 stub. Temporary files A:\\YIPENGIO.TMP / B:\\YIPENGIO.TMP may be deleted.", flush=True)
        return 0
    finally:
        r.close()


# ---------------------------------------------------------------------------
# Volatile Task-240 Cortex-A7 NEON Benchmark (osd_c/bayer_neon_kernel.c)
# ---------------------------------------------------------------------------

NEON_BENCH_DST_DEFAULT = 0x1C000000  # 16 MiB untouched cached WB-WA DDR3 inside Pool #1 (0x55555555 cold-boot)

_NEON_BENCH_DRIVER_C = r"""
#include <stdint.h>

extern void bayer12_u16_to_gaia_4plane_neon32(
    const uint16_t * __restrict src_even,
    const uint16_t * __restrict src_odd,
    uint8_t * __restrict yu_dst,
    uint8_t * __restrict cu_dst,
    uint8_t * __restrict yl_dst,
    uint8_t * __restrict cl_dst,
    uint32_t width_px
);
extern void unpack_c7_12b_row(const uint8_t * __restrict src_c7, uint16_t * __restrict dst_u16, uint32_t n_blocks);

typedef uint32_t (*ui_fn_t)(uint32_t, uint32_t, uint32_t, uint32_t);

typedef struct {
    volatile uint32_t state;       /* +0x00: 0=IDLE, 1=ARMED, 2=RUNNING, 3=DONE */
    volatile uint32_t mode;        /* +0x04: 1=u16->GAIA4, 2=C7_12b->L1strip->GAIA4 */
    volatile uint32_t width_px;    /* +0x08: e.g. 4080 */
    volatile uint32_t height_px;   /* +0x0C: e.g. 2720 */
    volatile uint32_t n_frames;    /* +0x10: frames to execute */
    volatile uint32_t frames_done; /* +0x14: live completed frame counter */
    volatile uint32_t src_base;    /* +0x18: 0x06000000 (cached) or 0x86000000 (uncached) */
    volatile uint32_t dst_base;    /* +0x1C: 16 MiB scratch in Pool #1 */
    volatile uint32_t prev_target; /* +0x20: even VA of original Task 240 handler */
    volatile uint32_t checksum;    /* +0x24: verification sample word */
} neon_ctrl_t;

__attribute__((section(".text.entry"), used))
uint32_t neon_bench_hook(uint32_t r0, uint32_t r1, uint32_t r2, uint32_t r3) {
    neon_ctrl_t *c = (neon_ctrl_t *)0x86AA2F00u;
    ui_fn_t prev = (ui_fn_t)(c->prev_target | 1u);
    if (c->state != 1u) {
        return prev(r0, r1, r2, r3);
    }
    c->state = 2u;
    __asm__ volatile("dsb sy" ::: "memory");
    uint32_t ret = prev(r0, r1, r2, r3);

    uint32_t mode     = c->mode;
    uint32_t w        = c->width_px;
    uint32_t h        = c->height_px;
    uint32_t n_frames = c->n_frames;
    uint32_t src_base = c->src_base;
    uint32_t dst_base = c->dst_base;
    uint32_t n_blocks = w / 10u;
    uint32_t src_pitch = (mode == 2u) ? (n_blocks * 16u) : (w * 2u);

    uint16_t *strip_e = (uint16_t *)(dst_base + 0x00000000u);
    uint16_t *strip_o = (uint16_t *)(dst_base + 0x00004000u);
    uint8_t  *yu_base = (uint8_t  *)(dst_base + 0x00010000u);
    uint8_t  *cu_base = (uint8_t  *)(dst_base + 0x00600000u);
    uint8_t  *yl_base = (uint8_t  *)(dst_base + 0x00C00000u);
    uint8_t  *cl_base = (uint8_t  *)(dst_base + 0x00D80000u);

    c->frames_done = 0u;
    for (uint32_t f = 0u; f < n_frames; ++f) {
        uint32_t pair_idx = 0u;
        for (uint32_t y = 0u; y < h; y += 2u, ++pair_idx) {
            uint32_t off_e = (y * src_pitch) & 0x007FFFFFu;
            uint32_t off_o = ((y + 1u) * src_pitch) & 0x007FFFFFu;
            const uint8_t *pe = (const uint8_t *)(src_base + off_e);
            const uint8_t *po = (const uint8_t *)(src_base + off_o);
            uint8_t *yu = yu_base + pair_idx * 4096u;
            uint8_t *cu = cu_base + pair_idx * 4096u;
            uint8_t *yl = yl_base + pair_idx * 1024u;
            uint8_t *cl = cl_base + pair_idx * 1024u;
            if (mode == 2u) {
                unpack_c7_12b_row(pe, strip_e, n_blocks);
                unpack_c7_12b_row(po, strip_o, n_blocks);
                bayer12_u16_to_gaia_4plane_neon32(strip_e, strip_o, yu, cu, yl, cl, w);
            } else {
                bayer12_u16_to_gaia_4plane_neon32((const uint16_t *)pe, (const uint16_t *)po, yu, cu, yl, cl, w);
            }
        }
        c->frames_done = f + 1u;
        __asm__ volatile("dsb sy" ::: "memory");
    }
    c->checksum = *(volatile uint32_t *)(yu_base + 128u)
                ^ *(volatile uint32_t *)(cu_base + 128u)
                ^ *(volatile uint32_t *)(yl_base + 32u)
                ^ *(volatile uint32_t *)(cl_base + 32u);
    __asm__ volatile("dsb sy" ::: "memory");
    c->state = 3u;
    return ret;
}
"""


def build_neon_bench_cave() -> bytes:
    """Compile osd_c/bayer_neon_kernel.c + benchmark harness into a flat Thumb-2 NEON binary @ BENCH_CAVE_VA."""
    for tool in ("clang", "ld.lld", "llvm-objcopy"):
        if not shutil.which(tool):
            raise RuntimeError(f"Required toolchain binary not found: {tool}")
    kernel_c = ROOT / "osd_c" / "bayer_neon_kernel.c"
    if not kernel_c.is_file():
        raise FileNotFoundError(f"Missing NEON kernel source: {kernel_c}")

    with tempfile.TemporaryDirectory(prefix="gh5s_neon_bench_") as td:
        tdir = Path(td)
        drv_c = tdir / "driver.c"
        drv_c.write_text(_NEON_BENCH_DRIVER_C, encoding="utf-8")
        ld_s = tdir / "bench.ld"
        ld_s.write_text(
            f"ENTRY(neon_bench_hook)\nSECTIONS {{\n  . = 0x{BENCH_CAVE_VA:08x};\n"
            f"  .text : {{ *(.text.entry) *(.text*) *(.rodata*) }}\n  /DISCARD/ : {{ *(.ARM.*) *(.comment) *(.note*) }}\n}}\n",
            encoding="utf-8",
        )
        cflags = [
            "clang", "--target=thumbv7a-none-eabi", "-mcpu=cortex-a7", "-mfpu=neon-vfpv4",
            "-mfloat-abi=softfp", "-mthumb", "-O3", "-ffreestanding", "-fno-builtin",
            "-fno-pie", "-fno-stack-protector", "-fno-unwind-tables",
            "-fno-asynchronous-unwind-tables", "-Wall", "-Wextra", "-c",
        ]
        k_obj, d_obj, elf, bin_f = tdir / "kernel.o", tdir / "driver.o", tdir / "bench.elf", tdir / "bench.bin"
        subprocess.run(cflags + [str(kernel_c), "-o", str(k_obj)], check=True)
        subprocess.run(cflags + [str(drv_c), "-o", str(d_obj)], check=True)
        subprocess.run(["ld.lld", "-T", str(ld_s), "-nostdlib", str(d_obj), str(k_obj), "-o", str(elf)], check=True)
        subprocess.run(["llvm-objcopy", "-O", "binary", str(elf), str(bin_f)], check=True)
        code = bin_f.read_bytes()
        if len(code) % 4:
            code += b"\x00" * (4 - (len(code) % 4))
        max_sz = BENCH_CTRL_VA - BENCH_CAVE_VA
        assert len(code) <= max_sz, f"NEON bench cave overflow: {len(code)} B > {max_sz} B"
        return code


def run_neon_benchmark(
    fw_dir: Path,
    n_frames: int = 16,
    width_px: int = 4080,
    height_px: int = 2720,
    dst_base: int = NEON_BENCH_DST_DEFAULT,
) -> int:
    """Install volatile Cortex-A7 NEON kernel benchmark in Task 240, measure exact ms/frame, restore RAM."""
    _prog, _pb2, stock_pb5 = load_decrypted_v25(fw_dir)
    stub_atomic, atomic_code = build_atomic_hook_installer()
    orig_stub = stock_pb5[STUB_ADDR - PB5_BASE : STUB_ADDR - PB5_BASE + len(stub_atomic)]
    cave_code = build_neon_bench_cave()

    r = _open_service_mode_device()
    try:
        if read_u32(r, ADDR_MOVIE_REC_STATE) in (4, 6, 8):
            raise RuntimeError("SAFETY ABORT: camera is currently recording video.")

        # Verify 16 MiB Pool #1 scratch destination is untouched (zero or cold-boot 0x55555555/0xAAAAAAAA DDR3)
        for off in range(0, 0x01000000, 0x00100000):
            v = read_u32(r, (dst_base | 0x80000000) + off)
            if v != 0 and (v ^ 0x55555555).bit_count() > 4 and (v ^ 0xAAAAAAAA).bit_count() > 4:
                raise RuntimeError(
                    f"SAFETY ABORT: scratch dst 0x{dst_base + off:08x} looks live (0x{v:08x}) — pick a different --dst!"
                )

        hw0 = read_u16(r, TASK240_HOOK_VA)
        hw1 = read_u16(r, TASK240_HOOK_VA + 2)
        orig_hook_u32 = hw0 | (hw1 << 16)
        prev_target = decode_thumb_bl_target(TASK240_HOOK_VA, hw0, hw1)
        new_bl = thumb_bl(TASK240_HOOK_VA, BENCH_CAVE_VA)
        new_hook_u32 = struct.unpack("<I", new_bl)[0]

        print(
            f"[BENCH-NEON] Connected (04da:2370). Task240 hook @ 0x{TASK240_HOOK_VA:08x} -> 0x{prev_target:08x}.\n"
            f"             Staging {len(cave_code)} B Cortex-A7 NEON cave @ 0x{BENCH_CAVE_VA:08x} "
            f"({width_px}x{height_px}, {n_frames} frames/test, scratch dst=0x{dst_base:08x} verified zero)...",
            flush=True,
        )

        for off in range(0, len(atomic_code), 2):
            _write_u16_both(r, ATOMIC_CODE_VA + off, struct.unpack_from("<H", atomic_code, off)[0], allowed=None)

        hook_installed = False
        try:
            for off in range(0, len(stub_atomic), 2):
                _write_u16_both(r, STUB_ADDR + off, struct.unpack_from("<H", stub_atomic, off)[0], allowed=None)

            # Initialize mailbox IDLE with prev_target BEFORE installing hook!
            init_hdr = struct.pack("<10I", BSTATE_IDLE, 1, width_px, height_px, n_frames, 0, BENCH_SRC_DRAM_VA, dst_base, prev_target, 0)
            _write_block_op80(r, BENCH_CTRL_VA, init_hdr, allowed=None)
            for off in range(0, len(cave_code), OP80_MAX_BLOCK_BYTES):
                _write_block_op80(r, BENCH_CAVE_VA + off, cave_code[off : off + OP80_MAX_BLOCK_BYTES], allowed=None)

            _exec_atomic_u32(r, TASK240_HOOK_VA, new_hook_u32)
            hook_installed = True

            cases = [
                ("Pure NEON u16 -> GAIA 4-plane (cached src/dst)", 1, BENCH_SRC_DRAM_VA, dst_base),
                ("Full C7 12b -> L1 strip -> NEON GAIA 4-plane (cached src/dst)", 2, BENCH_SRC_DRAM_VA, dst_base),
                ("Full C7 12b -> L1 strip -> NEON GAIA 4-plane (uncached DMA src -> cached dst)", 2, BENCH_SRC_UNC_VA, dst_base),
            ]
            print()
            for label, mode, src_va, d_va in cases:
                hdr = struct.pack("<10I", BSTATE_IDLE, mode, width_px, height_px, n_frames, 0, src_va, d_va, prev_target, 0)
                for off in range(0, len(hdr), 2):
                    _write_u16_both(r, BENCH_CTRL_VA + off, struct.unpack_from("<H", hdr, off)[0], allowed=None)

                print(f"  -> {label}...", flush=True)
                ack = _send_16(r, _build_16_req(0x9C, BENCH_CTRL_UNC, BSTATE_ARMED))
                assert ack[:5] == b"\x08\x00\xff\x01\x00", f"Arm write failed: {ack.hex()}"

                t_arm = time.monotonic()
                t_start: float | None = None
                t_f1: float | None = None
                t_end: float | None = None
                final_st = BSTATE_ARMED
                while time.monotonic() - t_arm < 30.0:
                    st = read_u32(r, BENCH_CTRL_UNC + 0x00)
                    fd = read_u32(r, BENCH_CTRL_UNC + 0x14)
                    now = time.monotonic()
                    if st == BSTATE_RUNNING_IO and t_start is None:
                        t_start = now
                    if fd >= 1 and t_f1 is None:
                        t_f1 = now
                    if st == BSTATE_DONE:
                        t_end = now
                        final_st = st
                        break
                    time.sleep(0.002)

                fd = read_u32(r, BENCH_CTRL_UNC + 0x14)
                csum = read_u32(r, BENCH_CTRL_UNC + 0x24)
                if final_st != BSTATE_DONE or fd != n_frames:
                    print(f"     [ERR] state=0x{final_st:x} frames_done={fd}/{n_frames}")
                    continue
                dt_all = max(1e-4, (t_end or time.monotonic()) - (t_start or t_arm))
                ms_all = (dt_all * 1000.0) / n_frames
                fps_all = 1000.0 / ms_all
                budget = "PASS (< 41.67 ms @ 24p!)" if ms_all < 41.67 else f"OVER 24p budget by {ms_all - 41.67:.1f} ms"
                extra = ""
                if t_f1 is not None and n_frames > 2 and t_end is not None:
                    ms_steady = ((t_end - t_f1) * 1000.0) / (n_frames - 1)
                    extra = f" | steady={ms_steady:.2f} ms/f"
                print(f"     [OK] {ms_all:.2f} ms/frame ({fps_all:.1f} fps{extra})  csum=0x{csum:08x}  -> {budget}")
        finally:
            if hook_installed:
                _exec_atomic_u32(r, TASK240_HOOK_VA, orig_hook_u32)
                print(f"\n  [CLEANUP] Restored Task 240 hook @ 0x{TASK240_HOOK_VA:08x} -> 0x{orig_hook_u32:08x}.", flush=True)
            for off in range(0, len(orig_stub), 2):
                _write_u16_both(r, STUB_ADDR + off, struct.unpack_from("<H", orig_stub, off)[0], allowed=None)
            print("  [CLEANUP] Restored stock postboot5 op80 stub.", flush=True)
        return 0
    finally:
        r.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="GH5S Phase-1 RAW Video USB Service Mode Probe & Dual-UHS-II Benchmark.")
    sub = ap.add_subparsers(dest="cmd")

    sub.add_parser("inspect-ro", help="100% read-only dump of live Venus ISP Bayer/CMP pointers & Nakamura ring")

    sp_snap = sub.add_parser("snap-bayer-ro", help="100% read-only USB snapshot of live Bayer/CMP DMA frame -> .YPR")
    sp_snap.add_argument("-o", "--out", type=Path, required=True, help="Output .YPR path")
    sp_snap.add_argument("--stream", choices=("auto", "cmp", "raw"), default="auto")

    sp_bench = sub.add_parser("bench-sd", help="Volatile Task-240 sequential SD throughput benchmark (Slot 1, Slot 2, Dual Ping-Pong)")
    sp_bench.add_argument("--confirm-ram-only", action="store_true", help="Required safety confirmation for volatile RAM hook")
    sp_bench.add_argument("--fw-dir", type=Path, default=ROOT.parent / "firmware" / "GH5S_V25_decrypted")
    sp_bench.add_argument("--mb", type=int, default=64, help="MiB written per card per test (default: 64)")
    sp_bench.add_argument("--chunk-kb", type=int, default=4096, help="Write chunk size in KiB (default: 4096)")
    sp_bench.add_argument("--modes", default="1,2,3", help="Comma-separated modes: 1=Slot1, 2=Slot2, 3=Dual Ping-Pong")
    sp_bench.add_argument("--engine", choices=("stream", "legacy"), default="stream", help="FS engine: stream=0x060F5E9B RecMov AU writer (default) vs legacy=0x06151B2D")
    sp_bench.add_argument("--cached", action="store_true", help="Use cached 0x06000000 source buffer instead of uncached DMA 0x86000000")
    sp_bench.add_argument("--file", default="YIPENGIO.TMP", help="8.3 temporary filename on SD root (default: YIPENGIO.TMP)")

    sp_neon = sub.add_parser("bench-neon", help="Volatile Task-240 Cortex-A7 NEON benchmark of osd_c/bayer_neon_kernel.c")
    sp_neon.add_argument("--confirm-ram-only", action="store_true", help="Required safety confirmation for volatile RAM hook")
    sp_neon.add_argument("--fw-dir", type=Path, default=ROOT.parent / "firmware" / "GH5S_V25_decrypted")
    sp_neon.add_argument("--frames", type=int, default=16, help="Frames per mode (default: 16)")
    sp_neon.add_argument("--width", type=int, default=4080)
    sp_neon.add_argument("--height", type=int, default=2720)
    sp_neon.add_argument("--dst", type=lambda s: int(s, 0), default=NEON_BENCH_DST_DEFAULT, help="16 MiB scratch PA in Pool #1 (default: 0x30000000)")

    sp_vfe = sub.add_parser("probe-vfe", help="Palier 1A: capture 1 VFE Bayer frame (4080x2720 12b C7 or HW CMP12) @ 0x43000000 & verify Gr/Gb > 0.998")
    sp_vfe.add_argument("--confirm-ram-only", action="store_true", help="Required safety confirmation for volatile RAM hook")
    sp_vfe.add_argument("--fw-dir", type=Path, default=ROOT.parent / "firmware" / "GH5S_V25_decrypted")
    sp_vfe.add_argument("--base-pa", type=lambda s: int(s, 0), default=RAW_DRAM_PA_MIN, help="Target COLD_FREE DRAM PA (default: 0x43000000)")
    sp_vfe.add_argument("--slice-kb", type=int, default=96, help="USB readback slice size in KiB (default: 96)")
    sp_vfe.add_argument("--slice-row", type=int, default=-1, help="Starting even row for linearity check (default: -1 = center row)")
    sp_vfe.add_argument("--save-slice", type=Path, default=None, help="Optional output path to save raw 96 KiB slice")
    sp_vfe.add_argument("--cmp12", action="store_true", help="Use Venus 10 hardware 12-bit CMP (14px/16B, ctrl=0x20000009, 4736 B/row, -27.5%% bandwidth)")
    sp_vfe.add_argument("--skip-mode-check", action="store_true", help="Skip Movie M 4080x2720 LiveView pre-flight check")

    sp_burst = sub.add_parser("capture-burst", help="Palier 1B: capture N VFE Bayer frames (C7 or HW CMP12) -> A:\\RAW00001.YPR via Task 240")
    sp_burst.add_argument("--confirm-ram-only", action="store_true", help="Required safety confirmation for volatile RAM hooks")
    sp_burst.add_argument("--fw-dir", type=Path, default=ROOT.parent / "firmware" / "GH5S_V25_decrypted")
    sp_burst.add_argument("--frames", type=int, default=20, help="Burst frame count (default: 20 = 355 MB C7 or 258 MB CMP12)")
    sp_burst.add_argument("--base-pa", type=lambda s: int(s, 0), default=RAW_DRAM_PA_MIN, help="Start PA inside COLD_FREE DRAM (default: 0x43000000)")
    sp_burst.add_argument("--file", default="RAW00001.YPR", help="8.3 output filename on SD Slot 1 root (default: RAW00001.YPR)")
    sp_burst.add_argument("--fps", default="23.976", help="Nominal frame rate metadata for YPRW header (default: 23.976)")
    sp_burst.add_argument("--cfa-id", type=int, default=1, help="Panasonic CFA pattern ID (default: 1=RGGB)")
    sp_burst.add_argument("--chunk-mb", type=int, default=8, help="AU staging chunk size in MiB for FN_FS_STREAM_WRITE (default: 8)")
    sp_burst.add_argument("--cmp12", action="store_true", help="Capture Venus 10 hardware 12-bit CMP (14px/16B, panasonicC6, 12.88 MB/frame)")
    sp_burst.add_argument("--no-verify", action="store_true", help="Skip quick 96 KiB USB Gr/Gb readback check before SD flush")
    sp_burst.add_argument("--no-flush", action="store_true", help="Capture to DRAM only (skip Task 240 SD flush)")
    sp_burst.add_argument("--skip-mode-check", action="store_true", help="Skip Movie M 4080x2720 LiveView pre-flight check")

    sub.add_parser("self-test", help="Offline self-test of all Thumb-2 VSync, YPR flush, Dual-SD & NEON caves")

    args = ap.parse_args(argv)
    cmd = args.cmd or "inspect-ro"

    if cmd == "self-test":
        cave = build_sd_bench_cave(FN_STOCK_UI_DISPATCH)
        print(f"[OK] Built Dual-SD Task-240 benchmark cave: {len(cave)} bytes @ 0x{BENCH_CAVE_VA:08x}..0x{BENCH_CAVE_VA + len(cave):08x}")
        vsync_cave = build_vsync_capture_cave()
        print(f"[OK] Built VSync VFE capture cave:          {len(vsync_cave)} bytes @ 0x{VSYNC_CAVE_VA:08x}..0x{VSYNC_CAVE_VA + len(vsync_cave):08x}")
        ypr_cave = build_ypr_flush_cave(FN_STOCK_UI_DISPATCH)
        print(f"[OK] Built Task-240 YPR stream flush cave:  {len(ypr_cave)} bytes @ 0x{BENCH_CAVE_VA:08x}..0x{BENCH_CAVE_VA + len(ypr_cave):08x}")
        neon_cave = build_neon_bench_cave()
        print(f"[OK] Built Cortex-A7 NEON benchmark cave:   {len(neon_cave)} bytes @ 0x{BENCH_CAVE_VA:08x}..0x{BENCH_CAVE_VA + len(neon_cave):08x}")
        return 0

    if cmd == "inspect-ro":
        r = _open_service_mode_device()
        try:
            inspect_live_isp(r)
            return 0
        finally:
            r.close()

    if cmd == "snap-bayer-ro":
        r = _open_service_mode_device()
        try:
            return snap_live_bayer_ro(r, args.out, stream=args.stream)
        finally:
            r.close()

    if cmd == "bench-sd":
        if not args.confirm_ram_only:
            raise SystemExit("Refusing to install volatile Task-240 RAM hook without --confirm-ram-only.")
        modes = tuple(int(x) for x in args.modes.split(",") if x.strip())
        return run_dual_sd_benchmark(
            args.fw_dir,
            total_mb=args.mb,
            chunk_kb=args.chunk_kb,
            modes=modes,
            engine=args.engine,
            uncached=not args.cached,
            filename=args.file,
        )

    if cmd == "bench-neon":
        if not args.confirm_ram_only:
            raise SystemExit("Refusing to install volatile Task-240 RAM hook without --confirm-ram-only.")
        return run_neon_benchmark(
            args.fw_dir,
            n_frames=args.frames,
            width_px=args.width,
            height_px=args.height,
            dst_base=args.dst,
        )

    if cmd == "probe-vfe":
        if not args.confirm_ram_only:
            raise SystemExit("Refusing to install volatile VSync RAM hook without --confirm-ram-only.")
        return run_vfe_probe_1a(
            args.fw_dir,
            base_pa=args.base_pa,
            slice_kb=args.slice_kb,
            slice_row=args.slice_row,
            save_slice=args.save_slice,
            skip_mode_check=args.skip_mode_check,
            cmp12=args.cmp12,
        )

    if cmd == "capture-burst":
        if not args.confirm_ram_only:
            raise SystemExit("Refusing to install volatile VSync / Task-240 RAM hooks without --confirm-ram-only.")
        return run_capture_burst_1b(
            args.fw_dir,
            n_frames=args.frames,
            base_pa=args.base_pa,
            filename=args.file,
            fps_str=args.fps,
            cfa_id=args.cfa_id,
            chunk_mb=args.chunk_mb,
            verify_slice=not args.no_verify,
            no_flush=args.no_flush,
            skip_mode_check=args.skip_mode_check,
            cmp12=args.cmp12,
        )

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

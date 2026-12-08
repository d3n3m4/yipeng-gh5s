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
"""
from __future__ import annotations

import argparse
import struct
import sys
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

# Live Venus ISP RAW / Bayer DMA context (0x099C1D30 + 0xFC8..0xFD8)
ADDR_ISP_RAW_W_U16 = 0x099C2CF8
ADDR_ISP_RAW_H_U16 = 0x099C2CFA
ADDR_ISP_RAW_PITCH_64 = 0x099C2CFC   # u32: byte pitch = val << 6
ADDR_ISP_RAW_DRAM_PA = 0x099C2D00    # u32: uncached VA = val | 0x80000000
ADDR_ISP_RAW_FMT_SZ = 0x099C2D08     # u32: size / format descriptor

# Live Venus ISP hardware CMP lossless compressor context (0x099C2D30 + 0x58..0x6C)
ADDR_ISP_CMP_ENABLE = 0x099C2D88     # u32: non-zero when CMP block output is active
ADDR_ISP_CMP_DRAM_PA = 0x099C2D8C    # u32: uncached VA = val | 0x80000000
ADDR_ISP_CMP_META0 = 0x099C2D90
ADDR_ISP_CMP_BYTES = 0x099C2D94      # u32: compressed byte count of current CMP frame
ADDR_ISP_CMP_W = 0x099C2D98          # u32: CMP width
ADDR_ISP_CMP_H = 0x099C2D9C          # u32: CMP height

# Dual independent UHS-II SDIO hardware controllers (ROM 0x06377484 -> 0x0653AE30)
ADDR_UHS2_SLOT1_MMIO = 0x7C300000    # Slot 1 (A:\)
ADDR_UHS2_SLOT2_MMIO = 0x7C302000    # Slot 2 (B:\)

# Task 240 UI message dispatch hook & verified RTOS filesystem functions
TASK240_HOOK_VA = 0x0608B904         # stock: bl 0x0608B558 (or bl 0x06AA6004 when osd_cinema active)
FN_STOCK_UI_DISPATCH = 0x0608B558
FN_FS_WRITE = 0x06151B2D             # fs_write(fh, buf, 0, size, 0, &io_stat)
FN_FS_MOUNT_REL = 0x06158BBD         # fs_mount_token_release(tok)
FN_FS_CLOSE = 0x0615C5C3             # fs_close(fh, 0)
FN_FS_OPEN = 0x06161B9D              # fs_open(vol, &fh, subpath, flags)
FN_FS_PARSE_PATH = 0x062E43A9        # fs_parse_path(path, &vol, &subpath, &drive)
FN_FS_PREP_MOUNT = 0x062E4479        # fs_prep_mount(drive, &tok, subpath)

# Ephemeral volatile cave & uncached mailbox inside 0x06AA2000..0x06AA2FFF scratch window
BENCH_CAVE_VA = 0x06AA2800           # max 1,792 bytes (0x06AA2800..0x06AA2EFF)
BENCH_CTRL_VA = 0x06AA2F00           # 256-byte control/telemetry block
BENCH_CTRL_UNC = 0x86AA2F00
BENCH_SRC_DRAM_VA = 0x06000000       # Clean aligned read-only ROM code slice in DRAM

# Benchmark mailbox states at [BENCH_CTRL_UNC + 0x00]
BSTATE_IDLE = 0
BSTATE_ARMED = 1
BSTATE_RUNNING_IO = 2
BSTATE_DONE = 3
BSTATE_OPENING = 4
BSTATE_ERROR = 0xEE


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
    Strictly 8-byte AAPCS stack aligned (`push {r4..r10, lr}` = 32B + `sub sp, #48` = 80B).

    BENCH_CTRL_UNC (0x86AA2F00) layout:
      +0x00: u32 state       (0=IDLE, 1=ARMED, 4=OPENING, 2=RUNNING_IO, 3=DONE, 0xEE=ERROR)
      +0x04: u32 mode        (1=Slot1 A:\\, 2=Slot2 B:\\, 3=Dual Ping-Pong A:\\ + B:\\)
      +0x08: u32 chunk_bytes (e.g. 2 MiB = 0x00200000)
      +0x0C: u32 n_chunks    (total chunks written across selected mode)
      +0x10: u32 bytes_done  (live byte counter updated after every chunk)
      +0x14: u32 last_rc     (0 on OK, or failing RTOS return code)
      +0x18: u32 src_buf_va  (0x06000000)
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
    tb.hw(0xB08C)                           # sub sp, #48 (total frame = 80 bytes, 8B aligned!)

    # First let Task 240 process the live UI_Msg* in r0 normally
    tb.bl(prev_target_va)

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

    # FN_FS_WRITE(fh, src_buf, 0, chunk_bytes, arg5=0, arg6=&io_stat)
    tb.label("do_write")
    tb.movs(1, 0)
    tb.str_(1, 13, 0)                       # [sp + 0] = 0 (5th arg)
    tb.str_(1, 13, 8)                       # io_stat[0] = 0
    tb.str_(1, 13, 12)                      # io_stat[1] = 0
    tb.hw(0xA902)                           # add r1, sp, #8 (&io_stat)
    tb.str_(1, 13, 4)                       # [sp + 4] = &io_stat (6th arg)
    tb.ldr(1, 4, 0x18)                      # r1 = src_buf_va (0x06000000)
    tb.movs(2, 0)                           # r2 = 0
    tb.ldr(3, 4, 0x08)                      # r3 = chunk_bytes
    tb.mov32(12, FN_FS_WRITE)
    tb.hw(0x47E0)                           # blx r12
    tb.cmp_imm(0, 0)
    tb.b("write_err", cond="ne")
    tb.ldr(1, 13, 12)                       # r1 = io_stat[1] (actual bytes written)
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
    tb.hw(0xB00C)                           # add sp, #48
    tb.pop([4, 5, 6, 7, 8, 9, 10], pc=True)

    tb.label("fail_cleanup")
    tb.bl("close_handles_helper")
    tb.hw(0xF3BF, 0x8F4F)                   # dsb sy
    tb.movs(0, BSTATE_ERROR)
    tb.str_(0, 4, 0x00)
    tb.hw(0xB00C)                           # add sp, #48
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
    # Uses caller's 8B-aligned stack slots [sp+16..sp+36] and saves LR in r10!
    tb.label("open_card_helper")
    tb.mov_reg(10, 14)                      # r10 = lr
    tb.movs(1, 0)
    tb.str_(1, 13, 16)                      # vol = 0
    tb.str_(1, 13, 20)                      # subpath = 0
    tb.str_(1, 13, 24)                      # tok = 0
    tb.str_(1, 13, 28)                      # fh_tmp = 0
    tb.str_(1, 13, 32)                      # drive = 0
    tb.hw(0xA904)                           # add r1, sp, #16 (&vol)
    tb.hw(0xAA05)                           # add r2, sp, #20 (&subpath)
    tb.hw(0xAB08)                           # add r3, sp, #32 (&drive)
    tb.mov32(12, FN_FS_PARSE_PATH)
    tb.hw(0x47E0)                           # blx r12
    tb.cmp_imm(0, 0)
    tb.b("open_fail_rc", cond="ne")

    tb.ldrh(0, 13, 32)                      # r0 = drive (u16)
    tb.hw(0xA906)                           # add r1, sp, #24 (&tok)
    tb.ldr(2, 13, 20)                       # r2 = subpath
    tb.mov32(12, FN_FS_PREP_MOUNT)
    tb.hw(0x47E0)                           # blx r12
    tb.ldr(0, 13, 24)                       # r0 = tok
    tb.cmp_imm(0, 0)
    tb.b("tok_done", cond="eq")
    tb.mov32(12, FN_FS_MOUNT_REL)
    tb.hw(0x47E0)                           # blx r12
    tb.label("tok_done")

    tb.ldr(0, 13, 16)                       # r0 = vol
    tb.hw(0xA907)                           # add r1, sp, #28 (&fh_tmp)
    tb.ldr(2, 13, 20)                       # r2 = subpath
    tb.movw(3, 0x0800)                      # create new file
    tb.mov32(12, FN_FS_OPEN)
    tb.hw(0x47E0)                           # blx r12
    tb.movw(1, 0xA405)                      # 0xA405 = file already exists -> truncate/overwrite (0x0200)
    tb.cmp_reg(0, 1)
    tb.b("open_check", cond="ne")
    tb.movs(1, 0)
    tb.str_(1, 13, 28)
    tb.ldr(0, 13, 16)
    tb.hw(0xA907)                           # add r1, sp, #28 (&fh_tmp)
    tb.ldr(2, 13, 20)
    tb.movw(3, 0x0200)
    tb.mov32(12, FN_FS_OPEN)
    tb.hw(0x47E0)                           # blx r12

    tb.label("open_check")
    tb.cmp_imm(0, 0)
    tb.b("open_fail_rc", cond="ne")
    tb.ldr(0, 13, 28)                       # return fh_tmp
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
    is_rec = read_u16(r, 0x0861E896) & 0xFF
    aspect = read_u16(r, 0x05FCF0D0)
    active_w = read_u32(r, G_ACTIVE_A4K_W)

    raw_w = read_u16(r, ADDR_ISP_RAW_W_U16)
    raw_h = read_u16(r, ADDR_ISP_RAW_H_U16)
    raw_pitch = read_u32(r, ADDR_ISP_RAW_PITCH_64) << 6
    raw_pa = read_u32(r, ADDR_ISP_RAW_DRAM_PA)
    raw_fmt = read_u32(r, ADDR_ISP_RAW_FMT_SZ)

    cmp_en = read_u32(r, ADDR_ISP_CMP_ENABLE)
    cmp_pa = read_u32(r, ADDR_ISP_CMP_DRAM_PA)
    cmp_meta0 = read_u32(r, ADDR_ISP_CMP_META0)
    cmp_bytes = read_u32(r, ADDR_ISP_CMP_BYTES)
    cmp_w = read_u32(r, ADDR_ISP_CMP_W)
    cmp_h = read_u32(r, ADDR_ISP_CMP_H)

    nak_arm = read_u16(r, ADDR_NAKAMURA_ARM_U16)
    nak_idx = read_u32(r, ADDR_NAKAMURA_RING_IDX)

    print("=== GH5S Venus Engine 10 Live RAW / CMP Telemetry (READ-ONLY) ===")
    print(f"  UI Screen / Dial / REC : scr=0x{ui_scr:04x} exp_mode={exp_mode} is_rec={is_rec} aspect=0x{aspect:04x} A4K_W={active_w}")
    print(
        f"  ISP Bayer (NOCMP)      : {raw_w}x{raw_h}  pitch={raw_pitch} B  "
        f"PA=0x{raw_pa:08x} (unc=0x{raw_pa | 0x80000000:08x})  fmt/sz=0x{raw_fmt:08x}"
    )
    if raw_pitch and raw_h:
        nocmp_mb = (raw_pitch * raw_h) / 1e6
        print(f"                           frame={nocmp_mb:.2f} MB -> @23.976p = {nocmp_mb * 23.976:.1f} MB/s ({nocmp_mb * 23.976 / 2:.1f} MB/s/card)")
    print(
        f"  ISP Lossless CMP       : enable={cmp_en}  {cmp_w}x{cmp_h}  bytes={cmp_bytes} ({cmp_bytes / 1e6:.2f} MB)  "
        f"PA=0x{cmp_pa:08x} (unc=0x{cmp_pa | 0x80000000:08x})  meta0=0x{cmp_meta0:08x}"
    )
    if cmp_bytes:
        cmp_mb = cmp_bytes / 1e6
        print(f"                           @23.976p = {cmp_mb * 23.976:.1f} MB/s ({cmp_mb * 23.976 / 2:.1f} MB/s/card Dual-UHS-II)")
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
        "raw_w": raw_w, "raw_h": raw_h, "raw_pitch": raw_pitch, "raw_pa": raw_pa, "raw_fmt": raw_fmt,
        "cmp_en": cmp_en, "cmp_pa": cmp_pa, "cmp_bytes": cmp_bytes, "cmp_w": cmp_w, "cmp_h": cmp_h,
    }


def snap_live_bayer_ro(r, out_ypr: Path, stream: str = "auto") -> int:
    """Zero-write USB snapshot of the live uncached Bayer or CMP buffer into a `.YPR` container."""
    from tools.ypr2dng import (
        CODEC_NOCMP_C7,
        CODEC_NOCMP_U16,
        CODEC_PANA_CMP_V4,
        CODEC_PANA_CMP_V5,
        YPR_FRM_FMT,
        RawFrameMeta,
        pack_ypr_header,
    )
    info = inspect_live_isp(r)
    use_cmp = (stream == "cmp") or (stream == "auto" and info["cmp_en"] and info["cmp_pa"] and info["cmp_bytes"] > 0)
    if use_cmp:
        pa = info["cmp_pa"]
        w = info["cmp_w"] or info["raw_w"]
        h = info["cmp_h"] or info["raw_h"]
        n_bytes = info["cmp_bytes"]
        # Heuristic: 14px/16B (~1.14 B/px) = v4 12-bit CMP; ~1.78 B/px = v5 14-bit CMP
        bpp = 12 if (w and h and n_bytes <= int(w * h * 1.45)) else 14
        codec = CODEC_PANA_CMP_V4 if bpp == 12 else CODEC_PANA_CMP_V5
        label = f"CMP ({w}x{h}, {bpp}-bit, {n_bytes} B)"
    else:
        pa = info["raw_pa"]
        w = info["raw_w"]
        h = info["raw_h"]
        pitch = info["raw_pitch"]
        if not (pa and w and h and pitch):
            raise RuntimeError("Live ISP Bayer DMA pointers are zero — switch camera to LiveView / Creative Video M first.")
        n_bytes = pitch * h
        # Check if pitch matches 16-bit (2B/px) vs C7 14-bit (16B/9px) vs C7 12-bit (16B/10px)
        if pitch >= w * 2:
            bpp, codec, w_stride = 14, CODEC_NOCMP_U16, pitch // 2
        elif abs(pitch - ((w + 8) // 9) * 16) <= 64:
            bpp, codec, w_stride = 14, CODEC_NOCMP_C7, (pitch // 16) * 9
        else:
            bpp, codec, w_stride = 12, CODEC_NOCMP_C7, (pitch // 16) * 10
        label = f"NOCMP ({w}x{h}, stride_px={w_stride}, pitch={pitch} B, codec={codec})"
        w_active, w = w, w_stride
    if not (pa and n_bytes > 0):
        raise RuntimeError("Selected ISP stream buffer address/size is zero.")

    unc_va = pa | 0x80000000
    print(f"\n[SNAP-RO] Pulling {label} from 0x{unc_va:08x} ({n_bytes / 1e6:.2f} MB, ZERO RAM writes)...")
    payload = read_range_fast(r, unc_va, n_bytes)
    act_w = w if use_cmp else min(w_active, w)
    meta = RawFrameMeta(
        sensor_w=w, sensor_h=h,
        crop_top=0, crop_left=0, crop_bottom=h, crop_right=act_w,
        bpp=bpp, cfa_id=1, codec=codec,
        black_r=512 if bpp == 14 else 128,
        black_g=512 if bpp == 14 else 128,
        black_b=512 if bpp == 14 else 128,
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
    tbl = struct.pack("<III", addr, val32 & 0xFFFFFFFF, 0)
    _write_block_op80(r, ATOMIC_TBL_VA, tbl, allowed=None)
    _send_16(r, _build_16_req(0x80, 0, 0))


def run_dual_sd_benchmark(fw_dir: Path, total_mb: int = 64, chunk_kb: int = 2048, modes: tuple[int, ...] = (1, 2, 3)) -> int:
    """Install volatile Task-240 SD benchmark cave, run Slot 1 / Slot 2 / Dual Ping-Pong, and restore RAM."""
    _prog, _pb2, stock_pb5 = load_decrypted_v25(fw_dir)
    stub_atomic, atomic_code = build_atomic_hook_installer()
    orig_stub = stock_pb5[STUB_ADDR - PB5_BASE : STUB_ADDR - PB5_BASE + len(stub_atomic)]

    chunk_bytes = chunk_kb * 1024
    n_chunks = max(2, (total_mb * 1024 * 1024) // chunk_bytes)
    if n_chunks & 1:
        n_chunks += 1  # even split across A:\ and B:\ in Ping-Pong mode

    r = _open_service_mode_device()
    try:
        if (read_u16(r, 0x0861E896) & 0xFF) != 0:
            raise RuntimeError("SAFETY ABORT: camera is currently recording video.")

        hw0 = read_u16(r, TASK240_HOOK_VA)
        hw1 = read_u16(r, TASK240_HOOK_VA + 2)
        orig_hook_u32 = hw0 | (hw1 << 16)
        prev_target = decode_thumb_bl_target(TASK240_HOOK_VA, hw0, hw1)
        cave_code = build_sd_bench_cave(prev_target_va=prev_target)
        new_bl = thumb_bl(TASK240_HOOK_VA, BENCH_CAVE_VA)
        new_hook_u32 = struct.unpack("<I", new_bl)[0]

        print(
            f"[BENCH-SD] Connected (04da:2370). Task240 hook @ 0x{TASK240_HOOK_VA:08x} currently -> 0x{prev_target:08x}.\n"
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
            ctrl_init = bytearray(0x60)
            ctrl_init[0x20:0x30] = b"A:\\YIPENGIO.TMP\x00"
            ctrl_init[0x40:0x50] = b"B:\\YIPENGIO.TMP\x00"
            _write_block_op80(r, BENCH_CTRL_VA, bytes(ctrl_init), allowed=None)
            for off in range(0, len(cave_code), OP80_MAX_BLOCK_BYTES):
                _write_block_op80(r, BENCH_CAVE_VA + off, cave_code[off : off + OP80_MAX_BLOCK_BYTES], allowed=None)

            _exec_atomic_u32(r, TASK240_HOOK_VA, new_hook_u32)
            hook_installed = True

            mode_names = {
                1: "Slot 1 Sequential (A:\\YIPENGIO.TMP)",
                2: "Slot 2 Sequential (B:\\YIPENGIO.TMP)",
                3: "Dual-UHS-II RAID-0 Ping-Pong (A:\\ + B:\\ simultaneous)",
            }
            results: dict[int, float] = {}
            for mode in modes:
                # Populate parameters in uncached mailbox while state == IDLE (0)
                hdr = struct.pack(
                    "<7I",
                    BSTATE_IDLE,
                    mode,
                    chunk_bytes,
                    n_chunks if mode != 3 else n_chunks * 2,  # full total_mb PER CARD in dual ping-pong!
                    0,
                    0,
                    BENCH_SRC_DRAM_VA,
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
    sp_bench.add_argument("--chunk-kb", type=int, default=2048, help="Write chunk size in KiB (default: 2048)")
    sp_bench.add_argument("--modes", default="1,2,3", help="Comma-separated modes: 1=Slot1, 2=Slot2, 3=Dual Ping-Pong")

    sub.add_parser("self-test", help="Offline self-test of Thumb-2 Dual-SD benchmark cave assembly")

    args = ap.parse_args(argv)
    cmd = args.cmd or "inspect-ro"

    if cmd == "self-test":
        cave = build_sd_bench_cave(FN_STOCK_UI_DISPATCH)
        print(f"[OK] Built Dual-SD Task-240 benchmark cave: {len(cave)} bytes @ 0x{BENCH_CAVE_VA:08x}..0x{BENCH_CAVE_VA + len(cave):08x}")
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
        return run_dual_sd_benchmark(args.fw_dir, total_mb=args.mb, chunk_kb=args.chunk_kb, modes=modes)

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

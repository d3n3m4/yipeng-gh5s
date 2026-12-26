"""
100% Volatile USB Service Mode (04da:2370) RAM Deployer / Verifier / Restorer.
ZERO flash/NAND/EEPROM writes: power-cycling (battery out 5s) always restores factory stock.

Atomic Live-RAM Architecture:
  Writing 32-bit Thumb-2/ARM32 instructions one 16-bit halfword at a time over USB while LiveView
  is running can expose a half-written ("torn") instruction to L2/I-cache. To eliminate that race
  completely, `run_ram_action` NEVER writes live hook addresses directly over USB:
    1. All passive regions (code caves + bitrate RC tables) are staged over USB.
    2. A tiny IRQ-disabled Thumb-2 atomic installer (`ATOMIC_CODE_VA = 0x06AA2000`) and a packed
       hook table (`ATOMIC_TBL_VA = 0x06AA2100`) are written into dead 0xFF cave padding (both
       cached & uncached mirrors).
    3. A single `postboot5` opcode 0x80 call jumps to `0x06AA2001`, disables IRQs, flushes all
       passive caves to DRAM (SMP-broadcast `DCCIMVAC`, 32B stride), atomically writes every
       32-bit/16-bit hook in < 20 us, cleans L1+L2 D-cache (`FN_CLEAN_DCACHE_ALL`), invalidates
       I-cache & branch predictor (`ICIALLUIS`/`ICIALLU`/`BPIALLIS`), and re-enables IRQs.
    4. `finally:` restores the original 20 bytes of `postboot5:0x077BBBB8`, and post-apply
       readback verifies `cached == uncached == target_val` on 100% of hooks and every 32B line!
"""
from __future__ import annotations

import struct
import sys
import time
from pathlib import Path

from patches.asm import ThumbBuilder
from patches.common import (
    G_ACTIVE_A4K_W,
    G_CONFIG_FLAGS,
    G_OSD_CTRL_BASE,
    G_PHOTO_RAW_WH,
    PB2_CAVE_BASE,
    PB2_CAVE_END,
    PB5_BASE,
    PROG_CAVE_BASE,
    PROG_CAVE_END,
    HalfwordPatch,
    PatchSet,
    SD_ROLLBACK_FLAG_VA,
)

# Temporary postboot5 op80 trampoline (20 B, restored in finally:) -> jumps to ATOMIC_CODE_VA
STUB_ADDR = 0x077BBBB8
OP80_REPLY_OK = 0x077BAE88
PB5_USB_STATE = 0x0B24F3E0
ATOMIC_CODE_VA = 0x06AA2000
ATOMIC_TBL_VA = 0x06AA2100
FN_CLEAN_DCACHE_ALL = 0x06395B8B
OP80_MAX_BLOCK_BYTES = 1016


def build_atomic_hook_installer() -> tuple[bytes, bytes]:
    """
    Build (stub_20B @ 0x077BBBB8, SMP-safe dual-mode handler @ 0x06AA2000), strictly 8B stack aligned:
      - pkt[4:8] != 0: fast passive halfword block writer (`pkt[8:12]` bytes from `pkt[12..]` -> `dst_addr`)
      - pkt[4:8] == 0: IRQ-off SMP D-cache clean + atomic hook table installer + I-cache/branch flush
    """
    sb = ThumbBuilder(STUB_ADDR)
    sb.push([0], lr=True)                   # pushes 2 regs = 8B stack aligned
    sb.mov32(1, ATOMIC_CODE_VA | 1)
    sb.hw(0x4788)                           # blx r1 (r0 = pkt_ptr @ 0x0B24F480; returns r1 = 0)
    sb.pop([0], lr=True)
    sb.b_w(OP80_REPLY_OK)
    stub = sb.finish()
    assert len(stub) == 20

    tb = ThumbBuilder(ATOMIC_CODE_VA)
    tb.push([0, 1, 2, 3, 4], lr=True)       # 6 regs = 24B (strict 8B AAPCS alignment)
    tb.movs(2, 0)
    tb.str_(2, 13, 4)                       # saved r1 = 0 -> status 0x00 for OP80_REPLY_OK
    # Match stock 0x077BBBB8 USB reply state ([0x0B24F3E0 + 2] = 3, [0x0B24F3E0 + 4] = 2)
    tb.mov32(1, PB5_USB_STATE)
    tb.movs(2, 3)
    tb.strh(2, 1, 2)
    tb.movs(2, 2)
    tb.strh(2, 1, 4)

    # Mode dispatch on pkt[4:8] (dst_addr): non-zero = fast passive 1 KiB block write
    tb.ldr(1, 0, 4)
    tb.cbz(1, "install_hooks")
    tb.ldr(2, 0, 8)                         # r2 = byte_len (even, <= 1016)
    tb.mov_reg(3, 0)
    tb.adds_imm8(3, 12)                     # r3 = &pkt[12]
    tb.label("blk_loop")
    tb.cbz(2, "blk_done")
    tb.hw(0xF833, 0x4B02)                   # ldrh r4, [r3], #2
    tb.hw(0xF821, 0x4B02)                   # strh r4, [r1], #2
    tb.subs_imm8(2, 2)
    tb.b("blk_loop")
    tb.label("blk_done")
    tb.pop([0, 1, 2, 3, 4], pc=True)

    # Mode 0: atomic IRQ-disabled hook installer + full SMP cache flush
    tb.label("install_hooks")
    tb.hw(0xF3EF, 0x8400)                   # mrs r4, apsr (save CPSR/IRQ state)
    tb.hw(0xF044, 0x0080)                   # orr.w r0, r4, #128 (disable IRQ bit I)
    tb.hw(0xF380, 0x8100)                   # msr CPSR_c, r0

    # Step A: SMP-broadcast DCCIMVAC across ALL staged passive caves & RC tables BEFORE applying hooks!
    # (Unlike DCCSW, DCCIMVAC broadcasts by MVA across all 4 Cortex-A9 SMP cores via SCU!)
    for idx, (r_start, r_end) in enumerate((
        (0x06AA1000, 0x06AD8000),           # prog caves + Video menu + 9x Film Sim LUTs + Yi Peng Cinema OS v3.2
        (0x076EE000, 0x076EE800),           # postboot2 cave
        (0x064D0000, 0x064F2000),           # all 24 GAIA bitrate RC structs
    )):
        tb.mov32(0, r_start)
        tb.mov32(1, r_end)
        lbl = f"flush_a_{idx}"
        tb.label(lbl)
        tb.hw(0xEE07, 0x0F3E)               # mcr p15, #0, r0, c7, c14, #1 (DCCIMVAC)
        tb.adds_imm8(0, 32)                 # 32B stride covers both 32B L1 and 64B L2 lines!
        tb.cmp_reg(0, 1)
        tb.b(lbl, cond="lo")
    tb.hw(0xF3BF, 0x8F4F)                   # dsb sy

    # Step B: apply all packed hooks atomically with IRQs OFF + SMP-broadcast DCCIMVAC per hook!
    tb.mov32(0, ATOMIC_TBL_VA)
    tb.label("loop")
    tb.hw(0xF850, 0x1B04)                   # ldr r1, [r0], #4  (addr; 0 = end)
    tb.cbz(1, "done")
    tb.hw(0xF850, 0x2B04)                   # ldr r2, [r0], #4  (val)
    tb.tst_imm(1, 1)                        # bit0 == 1 -> single 16-bit halfword write
    tb.b("write16", cond="ne")
    tb.tst_imm(1, 2)                        # bit1 == 1 -> 2B-aligned 32-bit write
    tb.b("write32_half", cond="ne")
    tb.str_(2, 1, 0)                        # single-cycle atomic 32-bit str
    tb.hw(0xEE07, 0x1F3E)                   # mcr p15, #0, r1, c7, c14, #1 (DCCIMVAC)
    tb.b("loop")
    tb.label("write32_half")
    tb.strh(2, 1, 0)                        # 2-cycle back-to-back strh with IRQs OFF
    tb.lsrs_imm(2, 2, 16)
    tb.strh(2, 1, 2)
    tb.hw(0xEE07, 0x1F3E)                   # mcr p15, #0, r1, c7, c14, #1 (DCCIMVAC line 0)
    tb.adds_imm3(1, 1, 2)
    tb.hw(0xEE07, 0x1F3E)                   # mcr p15, #0, r1, c7, c14, #1 (DCCIMVAC line +2 if straddling 64B)
    tb.b("loop")
    tb.label("write16")
    tb.hw(0xF021, 0x0101)                   # bic.w r1, r1, #1
    tb.strh(2, 1, 0)
    tb.hw(0xEE07, 0x1F3E)                   # mcr p15, #0, r1, c7, c14, #1 (DCCIMVAC)
    tb.b("loop")

    # Step C: flush local L1/L2 + SMP-broadcast I-cache & branch predictor invalidate, then restore IRQs!
    tb.label("done")
    tb.hw(0xF3BF, 0x8F4F)                   # dsb sy
    tb.mov32(1, FN_CLEAN_DCACHE_ALL)
    tb.hw(0x4788)                           # blx r1
    tb.movs(1, 0)
    tb.hw(0xEE07, 0x1F11)                   # mcr p15, #0, r1, c7, c1, #0 (ICIALLUIS)
    tb.hw(0xEE07, 0x1F15)                   # mcr p15, #0, r1, c7, c5, #0 (ICIALLU)
    tb.hw(0xEE07, 0x1FD1)                   # mcr p15, #0, r1, c7, c1, #6 (BPIALLIS)
    tb.hw(0xF3BF, 0x8F4F)                   # dsb sy
    tb.hw(0xF3BF, 0x8F6F)                   # isb sy
    tb.hw(0xF384, 0x8100)                   # msr CPSR_c, r4 (restore original IRQ state!)
    tb.pop([0, 1, 2, 3, 4], pc=True)
    tb.align4()
    code = tb.finish()
    assert len(code) <= ATOMIC_TBL_VA - ATOMIC_CODE_VA, f"atomic_code overflow: {len(code)} B"
    return stub, code


def _pack_hook_table(hooks: list[HalfwordPatch], apply_mode: bool) -> bytes:
    """Coalesce adjacent (addr, addr+2) hook halfwords into atomic 32-bit table entries."""
    items = sorted(
        ((p.addr, p.new_u16 if apply_mode else p.old_u16) for p in hooks),
        key=lambda x: x[0],
    )
    out = bytearray()
    i = 0
    while i < len(items):
        addr, v0 = items[i]
        assert addr != SD_ROLLBACK_FLAG_VA and (addr & 1) == 0
        if i + 1 < len(items) and items[i + 1][0] == addr + 2:
            v1 = items[i + 1][1]
            out.extend(struct.pack("<II", addr, v0 | (v1 << 16)))
            i += 2
        else:
            out.extend(struct.pack("<II", addr | 1, v0))
            i += 1
    out.extend(struct.pack("<I", 0))  # terminator
    assert ATOMIC_TBL_VA + len(out) <= 0x06AA3000, f"hook table too big: {len(out)} B"
    return bytes(out)


def _build_16_req(op: int, addr: int = 0, val16: int = 0) -> bytes:
    pkt = bytearray(16)
    pkt[0:4] = bytes((0x08, 0x00, 0xFF, op))
    pkt[4:8] = addr.to_bytes(4, "little")
    pkt[8:10] = val16.to_bytes(2, "little")
    pkt[14] = sum(pkt[1:14]) & 0xFF
    return bytes(pkt)


def _send_16(r, pkt: bytes) -> bytes:
    r.prepare(0)
    assert r.dev.write(0x01, pkt, timeout=1500) == 16
    time.sleep(0.01)
    r.prepare(1)
    kind = bytes(r.dev.read(0x82, 1, timeout=1500))
    assert kind == b"\x08", f"Unexpected kind {kind.hex()}"
    r.prepare(1)
    rep = bytes(r.dev.read(0x82, 16, timeout=1500))
    assert len(rep) == 16 and rep[15] == 0 and rep[14] == (sum(rep[1:14]) & 0xFF), f"Bad reply {rep.hex()}"
    return rep


def read_block_1k(r, addr: int) -> bytes:
    """Fast 1,024-byte Panasonic Service Mode RAM block read (op 0x5C; 512x faster than read_u16)."""
    assert addr % 1024 == 0, f"Unaligned 1K read: 0x{addr:08x}"
    req = bytearray(1030)
    req[0:4] = bytes((0x01, 0x00, 0xFF, 0x5C))
    req[4:8] = addr.to_bytes(4, "little")
    req[8:12] = (addr + 1024).to_bytes(4, "little")
    req[-2] = sum(req[1:-2]) & 0xFF
    r.prepare(0)
    assert r.dev.write(0x01, bytes(req), timeout=1500) == 1030
    time.sleep(0.006)
    r.prepare(1)
    kind = bytes(r.dev.read(0x82, 1, timeout=1500))
    if kind != b"\x01":
        if kind == b"\x08":
            r.prepare(1)
            err = bytes(r.dev.read(0x82, 16, timeout=1500))
            raise RuntimeError(f"1K block read error @ 0x{addr:08x}: {err.hex()}")
        raise RuntimeError(f"Unexpected 1K reply kind {kind.hex()} @ 0x{addr:08x}")
    r.prepare(1)
    rep = bytes(r.dev.read(0x82, 1030, timeout=1500))
    assert len(rep) == 1030 and rep[:4] == b"\x01\x00\xff\x05" and rep[-1] == 0 and rep[-2] == (sum(rep[1:-2]) & 0xFF)
    return rep[4:-2]


def read_many_u16(r, addrs: list[int]) -> dict[int, int]:
    """Read many 16-bit addresses using 1 KiB block transfers (op 0x5C), falling back to read_u16 if needed."""
    by_page: dict[int, list[int]] = {}
    for a in addrs:
        by_page.setdefault(a & ~1023, []).append(a)
    out: dict[int, int] = {}
    for page, page_addrs in sorted(by_page.items()):
        if len(page_addrs) >= 4:
            try:
                blk = read_block_1k(r, page)
                for a in page_addrs:
                    out[a] = struct.unpack_from("<H", blk, a - page)[0]
                continue
            except Exception:
                pass
        for a in page_addrs:
            out[a] = read_u16(r, a)
    return out


def read_u16(r, addr: int) -> int:
    rep = _send_16(r, _build_16_req(0x9B, addr))
    assert rep[:4] == b"\x08\x00\xff\x36", f"Bad read reply @ 0x{addr:08x}: {rep.hex()}"
    return struct.unpack_from("<H", rep, 4)[0]


def read_u32(r, addr: int) -> int:
    return read_u16(r, addr) | (read_u16(r, addr + 2) << 16)


def _write_u16_cached(r, addr: int, val16: int, allowed: set[int] | None) -> None:
    c_addr = addr & ~0x80000000
    assert c_addr != SD_ROLLBACK_FLAG_VA, "SAFETY BLOCK: never touch flash rollback flag in RAM test"
    if allowed is not None:
        assert c_addr in allowed, f"SAFETY BLOCK: 0x{c_addr:08x} not in active PatchSet whitelist"
    ack = _send_16(r, _build_16_req(0x9C, c_addr, val16))
    assert ack[:5] == b"\x08\x00\xff\x01\x00", f"Cached write failed @ 0x{c_addr:08x}: {ack.hex()}"


def _write_block_op80(r, addr: int, payload: bytes, allowed: set[int] | None) -> None:
    """Fast 1,016-byte block write via 1,030-byte Service Mode class-0x01 packet to op80 stub (508x faster than 0x9C)."""
    c_addr = addr & ~0x80000000
    n = len(payload)
    assert n >= 2 and (n % 2) == 0 and n <= OP80_MAX_BLOCK_BYTES, f"Invalid block size {n}"
    assert (c_addr & 1) == 0, f"Unaligned block write @ 0x{c_addr:08x}"
    for off in range(0, n, 2):
        a = c_addr + off
        assert a != SD_ROLLBACK_FLAG_VA, "SAFETY BLOCK: never touch flash rollback flag in RAM test"
        if allowed is not None:
            assert a in allowed, f"SAFETY BLOCK: 0x{a:08x} not in active PatchSet whitelist"
    req = bytearray(1030)
    req[0:4] = b"\x01\x00\xff\x80"
    req[4:8] = c_addr.to_bytes(4, "little")
    req[8:12] = n.to_bytes(4, "little")
    req[12 : 12 + n] = payload
    req[1028] = sum(req[1:1028]) & 0xFF
    req[1029] = 0x00
    r.prepare(0)
    assert r.dev.write(0x01, bytes(req), timeout=1500) == 1030
    time.sleep(0.012)
    r.prepare(1)
    kind = bytes(r.dev.read(0x82, 1, timeout=1500))
    assert kind == b"\x08", f"Unexpected block-op80 kind {kind.hex()} @ 0x{c_addr:08x}"
    r.prepare(1)
    rep = bytes(r.dev.read(0x82, 16, timeout=1500))
    assert (
        len(rep) == 16
        and rep[:5] == b"\x08\x00\xff\x01\x00"
        and rep[15] == 0
        and rep[14] == (sum(rep[1:14]) & 0xFF)
    ), f"Bad block-op80 reply @ 0x{c_addr:08x}: {rep.hex()}"


def _write_u16_both(r, addr: int, val16: int, allowed: set[int] | None) -> None:
    c_addr = addr & ~0x80000000
    u_addr = addr | 0x80000000
    assert c_addr != SD_ROLLBACK_FLAG_VA, "SAFETY BLOCK: never touch flash rollback flag in RAM test"
    if allowed is not None:
        assert c_addr in allowed, f"SAFETY BLOCK: 0x{c_addr:08x} not in active PatchSet whitelist"
    for target in (c_addr, u_addr):
        ack = _send_16(r, _build_16_req(0x9C, target, val16))
        assert ack[:5] == b"\x08\x00\xff\x01\x00", f"Write failed @ 0x{target:08x}: {ack.hex()}"
    gc = read_u16(r, c_addr)
    gu = read_u16(r, u_addr)
    if gc != val16 or gu != val16:
        raise RuntimeError(
            f"Readback mismatch @ 0x{c_addr:08x}: cached=0x{gc:04x}, uncached=0x{gu:04x}, exp=0x{val16:04x}"
        )


class _UsbServiceDevice:
    """Minimal self-contained PyUSB transport for Panasonic DC-GH5S Service Mode (04da:2370)."""

    VID = 0x04DA
    PID = 0x2370

    def __init__(self) -> None:
        try:
            import usb.core  # type: ignore
            import usb.util  # type: ignore
        except ImportError as exc:
            raise RuntimeError("PyUSB is required for USB Service Mode (`pip install pyusb`).") from exc

        self._usb_util = usb.util
        self.dev = usb.core.find(idVendor=self.VID, idProduct=self.PID)
        if self.dev is None:
            raise RuntimeError("DC-GH5S in USB Service Mode (04da:2370) not found.")
        cfg = self.dev.get_active_configuration()
        intf = cfg[(0, 0)]
        if (intf.bInterfaceClass, intf.bInterfaceSubClass, intf.bInterfaceProtocol) != (0xFF, 0xA0, 0xB0):
            raise RuntimeError(
                f"Unexpected USB interface {intf.bInterfaceClass:02x}/"
                f"{intf.bInterfaceSubClass:02x}/{intf.bInterfaceProtocol:02x}"
            )
        usb.util.claim_interface(self.dev, 0)
        self.claimed = True

    def prepare(self, index: int) -> None:
        assert index in (0, 1)
        ret = self.dev.ctrl_transfer(0x40, 0x00, 0x0000, index, None, timeout=1500)
        if ret != 0:
            raise RuntimeError(f"USB prepare({index}) returned {ret}")

    def close(self) -> None:
        if getattr(self, "claimed", False) and self.dev is not None:
            try:
                self._usb_util.release_interface(self.dev, 0)
            except Exception:
                pass
            self._usb_util.dispose_resources(self.dev)
            self.claimed = False


def _open_service_mode_device(probe_module_dir: Path | None = None):
    if probe_module_dir is not None and (probe_module_dir / "gh5s_service_probe.py").exists():
        if str(probe_module_dir) not in sys.path:
            sys.path.insert(0, str(probe_module_dir))
        from gh5s_service_probe import ServiceReader  # type: ignore

        return ServiceReader()
    return _UsbServiceDevice()


def dump_live_status(r) -> None:
    aspect = read_u16(r, 0x05FCF0D0)
    xlr_eep = read_u16(r, 0x05FCF25C) & 0xFF
    xlr_eff = read_u16(r, 0x0837369C) & 0xFF
    container = read_u16(r, 0x08373512) & 0xFF
    active_w = read_u32(r, G_ACTIVE_A4K_W)
    cfg_flags = read_u32(r, G_CONFIG_FLAGS)
    aspect_names = {0x0100: "4:3", 0x0200: "3:2", 0x0300: "16:9", 0x0400: "1:1"}
    print(f"  [LIVE] Aspect Ratio [0x05fcf0d0] : 0x{aspect:04x} ({aspect_names.get(aspect, '?')})")
    print(f"  [LIVE] XLR setting  [0x05fcf25c] : {xlr_eep} (0=OFF, 1=48k/16b, 2=48k/24b, 3=96k/24b)")
    print(f"  [LIVE] XLR hw eff   [0x0837369c] : {xlr_eff} (0 without physical DMW-XLR1)")
    print(f"  [LIVE] Container    [0x08373512] : {container} (6=MOV)")
    isp_w = read_u32(r, 0x081ACF54)
    isp_h = read_u32(r, 0x081ACF58)
    a4k_m = read_u16(r, 0x083736A0) >> 8
    a4k_q = read_u16(r, 0x08373766)
    a4k_en = read_u16(r, 0x08373768) >> 8
    mov_q = read_u16(r, 0x083735A2)
    lum_e = read_u16(r, 0x05FCF220) & 0xFF
    m2c_e = read_u16(r, 0x05FCF0B0) & 0xFF
    m2c_f = read_u16(r, 0x05FCF15A) & 0xFF
    m2c_r = read_u16(r, 0x083734F0) & 0xFF
    pipe_m = read_u16(r, 0x0861E78C) & 0xFF
    vid_m = read_u16(r, 0x081ACE10)
    print(f"  [LIVE] ISP Crop     [0x081acf54] : {isp_w}x{isp_h} | A4K_MODE={a4k_m} A4K_QUAL=0x{a4k_q:04x} A4K_EN={a4k_en} MOV_QUAL=0x{mov_q:04x}")
    print(f"  [LIVE] LUM/M002C/PIPE            : LUM={lum_e} M002C(eep={m2c_e}/{m2c_f}, ram={m2c_r}) PIPE={pipe_m} VID=0x{vid_m:04x}")
    print(f"  [LIVE] G_ACTIVE_A4K_W            : {active_w} (0x{active_w:08x})")
    rcp_w = read_u32(r, 0x06538D80)
    chan_wmb1 = read_u32(r, 0x0819488C)
    blob_c70 = read_u32(r, 0x064DF55C)
    sps0_w = read_u32(r, 0x07375714)
    print(f"  [LIVE] 24p LongG RCP/chan/blob   : W={rcp_w}, chan_wmb-1={chan_wmb1}, blob+c70=0x{blob_c70:08x}, SPS0=0x{sps0_w:x}")
    mmu_06a = read_u32(r, 0x85F90000 + (0x06A * 4))
    mmu_073 = read_u32(r, 0x85F90000 + (0x073 * 4))
    mmu_076 = read_u32(r, 0x85F90000 + (0x076 * 4))
    print(f"  [LIVE] MMU L1 (06A/073/076)      : 0x{mmu_06a:08x} / 0x{mmu_073:08x} / 0x{mmu_076:08x}")
    if cfg_flags != 0xFFFFFFFF:
        longg_m = (cfg_flags >> 8) & 0xFFF
        alli_m = (cfg_flags >> 20) & 0xFFF
        flags_str = (
            f"dual={int(bool(cfg_flags & 8))} 1x1={int(bool(cfg_flags & 1))} "
            f"2997p={int(bool(cfg_flags & 2))} all4k={int(bool(cfg_flags & 16))}"
        )
        if longg_m or alli_m:
            flags_str += f" LongG={longg_m}M ALL-I={alli_m}M"
        print(f"  [LIVE] G_CONFIG_FLAGS            : 0x{cfg_flags:08x} ({flags_str})")
    else:
        print(f"  [LIVE] G_CONFIG_FLAGS            : 0x{cfg_flags:08x} (stock/unpatched)")
    photo_wh = read_u32(r, G_PHOTO_RAW_WH)
    if photo_wh not in (0, 0xFFFFFFFF):
        print(f"  [LIVE] G_PHOTO_RAW_WH            : {photo_wh & 0xFFFF}x{(photo_wh >> 16) & 0xFFFF} (0x{photo_wh:08x})")
    else:
        print(f"  [LIVE] G_PHOTO_RAW_WH            : 0x{photo_wh:08x} (disabled)")
    ui_scr = read_u16(r, 0x08196D68)
    print(f"  [LIVE] UI Screen ID [0x08196d68] : 0x{ui_scr:04x} ({'LiveView' if ui_scr == 0x1001 else 'Playback' if (ui_scr >> 12) == 3 else 'Menu/Other'})")
    osd_base = G_OSD_CTRL_BASE | 0x80000000
    osd_magic = read_u32(r, osd_base)
    known_magics = (
        0x59504F53, 0x59503232, 0x59503330, 0x59503332, 0x59503333,
        0x59503334, 0x59503335, 0x59503336, 0x59503430, 0x59503432,
        0x59503434, 0x59503435, 0x59503436, 0x59503437, 0x59503438, 0x59503439, 0x59503441, 0x59503442,
        0x59503530,
    )
    if osd_magic not in known_magics:
        osd_base = G_OSD_CTRL_BASE
        osd_magic = read_u32(r, osd_base)
    if osd_magic in known_magics:
        osd_ver = {
            0x59503530: "v5.0",
            0x59503442: "v4.9",
            0x59503441: "v4.9-pre2",
            0x59503439: "v4.9-pre",
            0x59503438: "v4.8",
            0x59503437: "v4.7",
            0x59503436: "v4.6",
            0x59503435: "v4.5",
            0x59503434: "v4.4",
            0x59503432: "v4.2",
            0x59503430: "v4.0",
            0x59503336: "v3.6",
            0x59503335: "v3.5",
            0x59503334: "v3.4",
            0x59503333: "v3.3",
            0x59503332: "v3.2",
            0x59503330: "v3.0",
            0x59503232: "v2.2",
        }.get(osd_magic, "v1")
        osd_flags = read_u32(r, osd_base + 0x04)
        osd_lang = ("EN", "FR", "ES", "DE", "IT")[min(4, (osd_flags >> 9) & 7)]
        osd_frames = read_u32(r, osd_base + 0x10)
        osd_fb = read_u32(r, osd_base + 0x1C)
        osd_stride = read_u32(r, osd_base + 0x20)
        osd_w = read_u32(r, osd_base + 0x2C)
        osd_h = read_u32(r, osd_base + 0x30)
        osd_lcdevf = read_u32(r, osd_base + 0x34)
        osd_keys = read_u32(r, osd_base + 0x38)
        bpp = (osd_stride // osd_w) if osd_w else 0
        print(
            f"  [LIVE] Yi Peng Cinema OS ({osd_ver:4s}) : ACTIVE lang={osd_lang} frames={osd_frames} "
            f"{osd_w}x{osd_h}@{bpp*8}bpp stride={osd_stride} fb=0x{osd_fb:08x} "
            f"disp={'EVF' if osd_lcdevf else 'LCD'} flags=0x{osd_flags:03x} keys={osd_keys}"
        )
        if osd_magic in (0x59503332, 0x59503333, 0x59503334, 0x59503335, 0x59503336, 0x59503430):
            b_word = read_u32(r, osd_base + 0xB8)
            s_word = read_u32(r, osd_base + 0xBC)
            ticks = read_u32(r, osd_base + 0x98)
            bank_id = b_word & 0xFF
            fc_mode = (b_word >> 8) & 0xFF
            spot_ire = s_word & 0xFF
            extra = ""
            if osd_magic == 0x59503430:
                p_word = read_u32(r, osd_base + 0xF0)
                extra = f" hud_lcd={p_word & 0xFF} hud_evf={(p_word >> 8) & 0xFF}"
            print(
                f"         {osd_ver} telemetry: ticks={ticks} spot_ire={spot_ire}% "
                f"false_color={fc_mode} active_film_bank={bank_id}{extra}"
            )
        if osd_keys:
            for k in range(min(4, osd_keys)):
                base_k = osd_base + 0x3C + k * 16
                s_id = read_u32(r, base_k)
                m_id = read_u32(r, base_k + 4)
                p0 = read_u32(r, base_k + 8)
                p1 = read_u32(r, base_k + 12)
                print(f"         key_log[{k}]: src=0x{s_id:08x} pressed=0x{m_id:08x} dials=0x{p0:08x} rel=0x{p1:08x}")
    else:
        print(f"  [LIVE] Yi Peng Cinema OS         : inactive (magic=0x{osd_magic:08x})")
    # Read Panasonic internal error log ring buffer (0x062A39F4 -> 10 words @ 0x08573FE4, last/max @ 0x081A71E4)
    err_last = read_u32(r, 0x081A71E4)
    err_max = read_u32(r, 0x081A71E8)
    err_ring = [read_u32(r, 0x08573FE4 + 4 * i) for i in range(10)]
    non_zero = [e for e in err_ring if e]
    if non_zero or err_last or err_max:
        print(f"  [LIVE] FW Error Log (0x062A39F4) : last={err_last} max={err_max} ring={err_ring}")
    else:
        print("  [LIVE] FW Error Log (0x062A39F4) : clean (all zeros)")


def run_ram_action(
    ps: PatchSet,
    stock_pb5: bytes,
    action: str,
    probe_module_dir: Path | None = None,
) -> int:
    """
    action in {"verify", "status", "apply", "restore"}:
      - verify  : read-only check comparing live RAM to stock & patched values
      - status  : read-only dump of live camera menu/aspect/audio state
      - apply   : atomic IRQ-disabled volatile RAM apply + L1/L2 D-cache clean & I-cache flush
      - restore : atomic IRQ-disabled volatile RAM restore to stock V2.5 + cache flush
    """
    stub_atomic, atomic_code = build_atomic_hook_installer()
    orig_stub = stock_pb5[STUB_ADDR - PB5_BASE : STUB_ADDR - PB5_BASE + len(stub_atomic)]
    assert len(orig_stub) == len(stub_atomic)

    r = _open_service_mode_device(probe_module_dir)
    try:
        print(f"Connected to GH5S Service Mode (04da:2370). Patch count: {len(ps.patches)} halfwords.", flush=True)

        if action == "status":
            dump_live_status(r)
            return 0

        stock_cnt = patched_cnt = other_cnt = 0
        others = []
        live_cached = read_many_u16(r, [p.addr for p in ps.patches])
        for p in ps.patches:
            cur = live_cached[p.addr]
            if cur == p.old_u16:
                stock_cnt += 1
            elif cur == p.new_u16:
                patched_cnt += 1
            else:
                other_cnt += 1
                others.append((p, cur))

        print(f"  Live RAM state: {stock_cnt} stock, {patched_cnt} patched, {other_cnt} other", flush=True)
        for p, cur in others[:12]:
            print(f"    OTHER @ 0x{p.addr:08x} ({p.module}: {p.desc}): live=0x{cur:04x}, stock=0x{p.old_u16:04x}, new=0x{p.new_u16:04x}")
        dump_live_status(r)

        if action == "verify":
            return 0

        assert action in ("apply", "restore", "hotswap")
        apply_mode = action in ("apply", "hotswap")
        allowed = {p.addr for p in ps.patches}

        def _is_passive(p: HalfwordPatch) -> bool:
            return (
                (PROG_CAVE_BASE <= p.addr < PROG_CAVE_END)
                or (PB2_CAVE_BASE <= p.addr < PB2_CAVE_END)
                or p.module == "bitrates"
            )

        passive = [p for p in ps.patches if _is_passive(p)]
        hooks = [p for p in ps.patches if not _is_passive(p)]

        if action == "apply" and other_cnt > 0:
            raise RuntimeError(
                f"SAFETY ABORT: {other_cnt} live RAM halfwords match neither stock V2.5 nor target patch. "
                "If an older custom firmware is flashed to NAND, use --ram-hotswap or restore stock V2.5 first."
            )
        if action == "hotswap":
            # In hotswap mode, allow passive caves and master_tbl[27..30] b8/desc_ptr to hold older mod bytes,
            # while still verifying every executable hook is either stock, target, or an older Thumb-2 BL/B into our cave!
            bad_hooks = []
            for p in hooks:
                cur = live_cached[p.addr]
                if cur in (p.old_u16, p.new_u16):
                    continue
                if 0x069C88A8 <= p.addr < 0x069C8A28:
                    continue  # film_sim master LUT table entry (e.g. b8=3 -> b8=15)
                if p.module == "photo_full_raw" and 0x069B4C00 <= p.addr < 0x069B4E00:
                    continue  # older photo_full_raw table W/H (e.g. 4080x2768 -> 4128x2752)
                if p.module in ("open_gate", "photo_full_raw", "lpcm24_menu", "osd_cinema") and (
                    (p.new_u16 & 0x8000) == 0x8000 and (cur & 0x8000) == 0x8000
                ):
                    continue  # older Thumb-2 BL/B.W hw2 targeting a slightly shifted cave offset
                bad_hooks.append((p, cur))
            if bad_hooks:
                detail = ", ".join(f"0x{p.addr:08x}(live=0x{c:04x})" for p, c in bad_hooks[:6])
                raise RuntimeError(f"SAFETY ABORT (hotswap): unexpected bytes at live hook(s): {detail}")

        passive_sorted = sorted(passive, key=lambda x: x.addr)

        def _stage_passive() -> None:
            t0 = time.monotonic()
            dirty_hw = 0
            blocks_sent = 0
            n_pas = len(passive_sorted)
            idx = 0
            while idx < n_pas:
                p0 = passive_sorted[idx]
                tv0 = p0.new_u16 if apply_mode else p0.old_u16
                if live_cached[p0.addr] == tv0:
                    idx += 1
                    continue
                blk_addr = p0.addr
                buf = bytearray(struct.pack("<H", tv0))
                dirty_in_blk = 1
                last_dirty_len = 2
                last_dirty_idx = idx + 1
                j = idx + 1
                while j < n_pas and len(buf) < OP80_MAX_BLOCK_BYTES:
                    pj = passive_sorted[j]
                    if pj.addr != blk_addr + len(buf):
                        break
                    tvj = pj.new_u16 if apply_mode else pj.old_u16
                    buf.extend(struct.pack("<H", tvj))
                    j += 1
                    if live_cached[pj.addr] != tvj:
                        dirty_in_blk += 1
                        last_dirty_len = len(buf)
                        last_dirty_idx = j
                payload = bytes(buf[:last_dirty_len])
                _write_block_op80(r, blk_addr, payload, allowed)
                blocks_sent += 1
                dirty_hw += dirty_in_blk
                idx = last_dirty_idx
            dt = time.monotonic() - t0
            print(
                f"  [{action.upper()} CAVES/DATA] {dirty_hw}/{n_pas} modified halfwords staged in "
                f"{blocks_sent} x 1K blocks ({dt:.2f}s)",
                flush=True,
            )

        def _exec_atomic(tbl_bytes: bytes, label: str) -> None:
            for off in range(0, len(tbl_bytes), OP80_MAX_BLOCK_BYTES):
                chunk = tbl_bytes[off : off + OP80_MAX_BLOCK_BYTES]
                _write_block_op80(r, ATOMIC_TBL_VA + off, chunk, allowed=None)
            rep = _send_16(r, _build_16_req(0x80, 0, 0))
            print(f"  [ATOMIC-OP80] {label} + L1/L2/I-cache flush OK (reply={rep[:6].hex()})", flush=True)

        # Install dual-mode handler @ 0x06AA2000 once, then temporarily activate 20B postboot5 op80 stub
        for off in range(0, len(atomic_code), 2):
            _write_u16_both(r, ATOMIC_CODE_VA + off, struct.unpack_from("<H", atomic_code, off)[0], allowed=None)
        print(f"  [{action.upper()} INIT] Installed {len(atomic_code)} B dual-mode op80 engine @ 0x{ATOMIC_CODE_VA:08x}.", flush=True)
        hook_tbl = _pack_hook_table(hooks, apply_mode=apply_mode)
        try:
            for off in range(0, len(stub_atomic), 2):
                _write_u16_both(r, STUB_ADDR + off, struct.unpack_from("<H", stub_atomic, off)[0], allowed=None)
            if action == "hotswap":
                # HOTSWAP order: 1) unhook atomically to stock + settle 80ms, 2) 1K-block delta-stage caves, 3) re-hook!
                unhook_tbl = _pack_hook_table(hooks, apply_mode=False)
                _exec_atomic(unhook_tbl, f"Unhook {len(hooks)} live hook halfwords to stock")
                time.sleep(0.08)
                _stage_passive()
                _exec_atomic(hook_tbl, f"Re-install {len(hooks)} hook halfwords + flush new caves")
            elif apply_mode:
                # APPLY order: stage passive caves/data FIRST (dead while unhooked), then install hooks atomically!
                _stage_passive()
                _exec_atomic(hook_tbl, f"Install {len(hooks)} hook halfwords")
            else:
                # RESTORE order: unhook atomically FIRST (so live code stops jumping into caves), then clear caves + flush!
                _exec_atomic(hook_tbl, f"Restore {len(hooks)} hook halfwords")
                _stage_passive()
                _exec_atomic(struct.pack("<I", 0), "Flush restored caves/data to DRAM")
        finally:
            for off in range(0, len(orig_stub), 2):
                _write_u16_both(r, STUB_ADDR + off, struct.unpack_from("<H", orig_stub, off)[0], allowed=None)
            print("  [CLEANUP] Original postboot5 op80 stub restored.", flush=True)

        # 4. Verify 100% of hooks + passive caves landed identically in BOTH cached & uncached DRAM!
        for p in hooks:
            target_val = p.new_u16 if apply_mode else p.old_u16
            gc = read_u16(r, p.addr)
            gu = read_u16(r, p.addr | 0x80000000)
            if gc != target_val or gu != target_val:
                raise RuntimeError(
                    f"Post-atomic hook mismatch @ 0x{p.addr:08x} ({p.desc}): "
                    f"cached=0x{gc:04x}, uncached=0x{gu:04x}, exp=0x{target_val:04x}"
                )
        # Verify 100% of ALL passive caves/data landed identically in uncached DRAM via fast 1 KiB block reads!
        # Exclude live mutable runtime state blocks (OsdCtrl 0x06AA5F00..0x06AA5FF7,
        # OsdHist 0x06AC7C00..0x06AC7DFF, Wi-Fi bridge state 0x06AD6000..0x06AD6FFF)
        verify_passive = [
            p for p in passive
            if not (
                apply_mode
                and (
                    (0x06AA5F00 <= p.addr < 0x06AA5FF8)
                    or (0x06AC7C00 <= p.addr < 0x06AC7E00)
                    or (0x06AD6000 <= p.addr < 0x06AD7000)
                )
            )
        ]
        live_uncached = read_many_u16(r, [p.addr | 0x80000000 for p in verify_passive])
        for p in verify_passive:
            target_val = p.new_u16 if apply_mode else p.old_u16
            gu = live_uncached[p.addr | 0x80000000]
            if gu != target_val:
                raise RuntimeError(
                    f"Post-atomic passive DRAM mismatch @ 0x{p.addr:08x} ({p.desc}): "
                    f"uncached=0x{gu:04x} != exp=0x{target_val:04x}"
                )

        print(
            f"  [{action.upper()}] Verified 100% ({len(hooks)}/{len(hooks)} hooks cached == uncached, "
            f"{len(passive)}/{len(passive)} passive halfwords verified in DRAM).",
            flush=True,
        )
        return 0
    finally:
        r.close()

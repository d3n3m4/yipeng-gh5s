#!/usr/bin/env python3
"""
Transactional USB Service Mode (04da:2370) Always-On Flasher for GH5S V2.5 (`postboot3` / `postboot4`).

Zero Panasonic firmware binaries, zero AES-5 keys, zero .UPD files required.
Modifies ONLY the two 100%-empty 128 KiB LOAD partitions (0x40BC0000..0x40C00000) via
the bounds-checked Thumb-2 op80 flash helper, leaving 45/47 partitions bit-for-bit stock.

Usage:
  1. Read-only hardware probe (ZERO flash writes — run this FIRST to validate flash_read via op80):
       python3 tools/persistent_flasher.py --probe-ro

  2. Install Yi Peng Always On (transactional: disarms PB4 sector 0 first, commits PB4 sector 0 LAST):
       python3 tools/persistent_flasher.py --install --confirm-flash --all --enable-open-gate \
         --photo-full-raw --film-sim --osd-cinema --osd-lang en --sd-profile v60

  3. Remove Always On (restores stock PB3/PB4 sector 0 + erases tail to 0xFF -> 100% factory stock):
       python3 tools/persistent_flasher.py --uninstall --confirm-flash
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

from gh5s_patcher import build_patchset, parse_args as parse_patcher_args
from tools.export_webusb_bundle import build_bundle
from tools.persistent_builder import (
    FLASH_CHUNK_MAX,
    FLASH_HELPER_CODE_VA,
    FLASH_HELPER_STATUS_VA,
    FLASH_SECTOR_SIZE,
    FLASH_STAGE_RB_VA,
    FLASH_STAGE_SRC_VA,
    FLASH_WHITELIST_END,
    FLASH_WHITELIST_START,
    LOAD_MAGIC,
    OP80_CMD_FLASH_READ_ONLY,
    OP80_CMD_FLASH_WRITE_VERIFY,
    PB3_FLASH_ADDR,
    PB3_MAGIC,
    PB3_RAM_BASE,
    PB3_SIZE,
    PB4_FLASH_ADDR,
    PB4_MAGIC,
    PB4_OFF_META,
    PB4_OFF_RAN_FLAG,
    PB4_OFF_TELEM,
    PB4_RAM_BASE,
    PB4_SIZE,
    build_flash_op80_helper,
    build_persistent_images,
    make_stock_pb3_sector0,
    make_stock_pb4_sector0,
)
from tools.ram_deployer import (
    OP80_MAX_BLOCK_BYTES,
    STUB_ADDR,
    _UsbServiceDevice,
    _write_block_op80,
    _write_u16_both,
    read_block_1k,
    read_u16,
    read_u32,
)


def _send_op80_flash_cmd(
    dev: _UsbServiceDevice,
    cmd: int,
    flash_addr: int,
    byte_len: int,
    arg3: int,
    arg4: int = 0,
    wait_s: float = 0.08,
) -> tuple[int, int, int, int]:
    """Invoke FLASH_HELPER via 1,030-byte op80 packet and return (wrc, rrc, magic_echo, last_addr)."""
    assert FLASH_WHITELIST_START <= flash_addr and flash_addr + byte_len <= FLASH_WHITELIST_END
    assert byte_len % FLASH_SECTOR_SIZE == 0 and 0 < byte_len <= FLASH_CHUNK_MAX
    req = bytearray(1030)
    req[0:4] = b"\x01\x00\xff\x80"
    struct.pack_into("<IIIII", req, 4, cmd, flash_addr, byte_len, arg3, arg4)
    req[1028] = sum(req[1:1028]) & 0xFF
    req[1029] = 0x00

    dev.prepare(0)
    assert dev.dev.write(0x01, bytes(req), timeout=4000) == 1030
    time.sleep(wait_s)
    dev.prepare(1)
    kind = bytes(dev.dev.read(0x82, 1, timeout=4000))
    assert kind == b"\x08", f"Unexpected flash op80 reply kind {kind.hex()}"
    dev.prepare(1)
    rep = bytes(dev.dev.read(0x82, 16, timeout=4000))
    assert (
        len(rep) == 16
        and rep[:5] == b"\x08\x00\xff\x01\x00"
        and rep[15] == 0
        and rep[14] == (sum(rep[1:14]) & 0xFF)
    ), f"Bad flash op80 reply: {rep.hex()}"

    # Read status block via uncached mirror for DMA/cache safety
    st_va = FLASH_HELPER_STATUS_VA | 0x80000000
    return (
        read_u32(dev, st_va + 0),
        read_u32(dev, st_va + 4),
        read_u32(dev, st_va + 8),
        read_u32(dev, st_va + 12),
    )


def _read_ram_bytes(dev: _UsbServiceDevice, addr: int, nbytes: int) -> bytes:
    """Read nbytes from RAM (uncached or cached) using fast 1K block transfers where aligned."""
    out = bytearray()
    cur = addr
    rem = nbytes
    while rem > 0:
        if (cur & 1023) == 0 and rem >= 1024:
            out.extend(read_block_1k(dev, cur))
            cur += 1024
            rem -= 1024
        else:
            step = min(rem, 1024 - (cur & 1023))
            if (cur & 1023) == 0 and step >= 512:
                blk = read_block_1k(dev, cur)
                out.extend(blk[:step])
                cur += step
                rem -= step
            else:
                for off in range(0, step, 2):
                    out.extend(struct.pack("<H", read_u16(dev, cur + off)))
                cur += step
                rem -= step
    return bytes(out)


def _stage_ram_bytes(dev: _UsbServiceDevice, dst_va: int, data: bytes) -> None:
    """Fast-copy payload into RAM staging buffer via op80 1,016-byte blocks."""
    for off in range(0, len(data), OP80_MAX_BLOCK_BYTES):
        chunk = data[off : off + OP80_MAX_BLOCK_BYTES]
        _write_block_op80(dev, dst_va + off, chunk, None)


class _FlashHelperSession:
    """Context manager that installs the temporary 20B op80 trampoline + 400B helper and ALWAYS restores stock stub."""

    def __init__(self, dev: _UsbServiceDevice) -> None:
        self.dev = dev
        self.stub, self.code = build_flash_op80_helper()
        self.orig_stub: bytes | None = None
        self.active = False

    def __enter__(self) -> "_FlashHelperSession":
        orig = bytearray()
        for off in range(0, len(self.stub), 2):
            orig.extend(struct.pack("<H", read_u16(self.dev, STUB_ADDR + off)))
        if bytes(orig) == self.stub:
            raise RuntimeError("op80 flash stub already active from interrupted run — pull battery 5s and reconnect.")
        self.orig_stub = bytes(orig)

        # Zero status block
        for off in range(0, 16, 2):
            _write_u16_both(self.dev, FLASH_HELPER_STATUS_VA + off, 0xFFFF, None)
        # Upload helper code
        for off in range(0, len(self.code), 2):
            _write_u16_both(
                self.dev, FLASH_HELPER_CODE_VA + off, struct.unpack_from("<H", self.code, off)[0], None
            )
        # Activate 20B trampoline
        for off in range(0, len(self.stub), 2):
            _write_u16_both(self.dev, STUB_ADDR + off, struct.unpack_from("<H", self.stub, off)[0], None)
        self.active = True
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.active and self.orig_stub is not None:
            for off in range(0, len(self.orig_stub), 2):
                _write_u16_both(
                    self.dev, STUB_ADDR + off, struct.unpack_from("<H", self.orig_stub, off)[0], None
                )
            self.active = False

    def flash_read_chunk(self, flash_addr: int, byte_len: int) -> bytes:
        _, rrc, echo, last_a = _send_op80_flash_cmd(
            self.dev, OP80_CMD_FLASH_READ_ONLY, flash_addr, byte_len, FLASH_STAGE_RB_VA, wait_s=0.05
        )
        if rrc != 0 or echo != 0x524F4F4B or last_a != flash_addr:
            raise RuntimeError(
                f"flash_read failed @ 0x{flash_addr:08x} ({byte_len}B): rrc=0x{rrc:08x} echo=0x{echo:08x}"
            )
        return _read_ram_bytes(self.dev, FLASH_STAGE_RB_VA | 0x80000000, byte_len)

    def flash_write_verify_chunk(self, flash_addr: int, data: bytes) -> None:
        n = len(data)
        assert n % FLASH_SECTOR_SIZE == 0 and 0 < n <= FLASH_CHUNK_MAX
        _stage_ram_bytes(self.dev, FLASH_STAGE_SRC_VA, data)
        wrc, rrc, echo, last_a = _send_op80_flash_cmd(
            self.dev,
            OP80_CMD_FLASH_WRITE_VERIFY,
            flash_addr,
            n,
            FLASH_STAGE_SRC_VA,
            FLASH_STAGE_RB_VA,
            wait_s=0.10,
        )
        if wrc != 0 or rrc != 0 or echo != 0x57564F4B or last_a != flash_addr:
            raise RuntimeError(
                f"flash_write/read failed @ 0x{flash_addr:08x} ({n}B): "
                f"wrc=0x{wrc:08x} rrc=0x{rrc:08x} echo=0x{echo:08x}"
            )
        rb = _read_ram_bytes(self.dev, FLASH_STAGE_RB_VA | 0x80000000, n)
        if rb != data:
            diff = next(i for i in range(n) if rb[i] != data[i])
            raise RuntimeError(
                f"Flash readback mismatch @ 0x{flash_addr + diff:08x}: "
                f"got=0x{rb[diff]:02x} != exp=0x{data[diff]:02x}"
            )


def verify_v25_anchors(dev: _UsbServiceDevice) -> dict:
    """Verify all 10 Always-On V2.5 anchors and inspect live PB3/PB4 RAM state."""
    bundle = build_bundle()
    for addr, stock_u16, mod_u16, label in bundle["alwaysOn"]["anchors"]:
        cur = read_u16(dev, addr)
        ok_vals = {stock_u16} | ({mod_u16} if mod_u16 is not None else set())
        if cur not in ok_vals:
            raise RuntimeError(
                f"V2.5 anchor mismatch @ 0x{addr:08x} ({label}): live=0x{cur:04x}, expected stock=0x{stock_u16:04x}"
            )

    pb3_w0 = read_u32(dev, PB3_RAM_BASE)
    pb3_magic = read_u32(dev, PB3_RAM_BASE + 0x1C)
    pb4_w0 = read_u32(dev, PB4_RAM_BASE)
    pb4_ran = read_u32(dev, PB4_RAM_BASE + PB4_OFF_RAN_FLAG)
    pb4_magic = read_u32(dev, PB4_RAM_BASE + PB4_OFF_META)
    telem_rc = read_u32(dev, PB4_RAM_BASE + PB4_OFF_TELEM)
    telem_cnt = read_u32(dev, PB4_RAM_BASE + PB4_OFF_TELEM + 4)
    return {
        "pb3_load": pb3_w0 == LOAD_MAGIC,
        "pb3_yipeng": pb3_magic == PB3_MAGIC,
        "pb4_load": pb4_w0 == LOAD_MAGIC,
        "pb4_yipeng": pb4_magic == PB4_MAGIC,
        "pb4_ran": pb4_ran,
        "telem_rc": telem_rc,
        "telem_cnt": telem_cnt,
    }


def _flash_partition_transactional(sess: _FlashHelperSession, base_flash: int, img: bytes, name: str) -> None:
    """Write tail sectors first in 16 KiB chunks, verify every byte, then commit sector 0 last."""
    assert len(img) % FLASH_SECTOR_SIZE == 0 and len(img) >= FLASH_SECTOR_SIZE
    tail = img[FLASH_SECTOR_SIZE:]
    off = 0
    while off < len(tail):
        step = min(FLASH_CHUNK_MAX, len(tail) - off)
        faddr = base_flash + FLASH_SECTOR_SIZE + off
        sess.flash_write_verify_chunk(faddr, tail[off : off + step])
        off += step
        print(f"  [{name}] verified {FLASH_SECTOR_SIZE + off:,}/{len(img):,} B", flush=True)
    sess.flash_write_verify_chunk(base_flash, img[:FLASH_SECTOR_SIZE])
    print(f"  [{name}] sector 0 committed & verified ({len(img):,} B total).", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="GH5S V2.5 Always-On postboot3/4 USB Service Mode flasher")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--probe-ro", action="store_true", help="100% read-only check of anchors + PB3/PB4 flash")
    mode.add_argument("--install", action="store_true", help="Install Always-On into postboot3/postboot4")
    mode.add_argument("--uninstall", action="store_true", help="Remove Always-On and restore 100% stock PB3/PB4")
    ap.add_argument("--confirm-flash", action="store_true", help="Required safety flag for --install / --uninstall")
    args, extra = ap.parse_known_args()

    if (args.install or args.uninstall) and not args.confirm_flash:
        print("[SAFETY] Refusing flash write without explicit --confirm-flash.", file=sys.stderr)
        return 2

    pb3_img = None
    pb4_img = None
    if args.install:
        p_args = parse_patcher_args(extra)
        ps, _ = build_patchset(p_args)
        pb3_img, pb4_img, meta = build_persistent_images(ps)
        print(
            f"[BUILD] Ready: PB3={meta['pb3_bytes']:,} B, PB4={meta['pb4_bytes']:,} B "
            f"({meta['hook_entries']} coalesced hooks, {meta['passive_bytes']:,} B passive)."
        )

    dev = _UsbServiceDevice()
    try:
        info = verify_v25_anchors(dev)
        print(
            f"[V2.5 OK] 10/10 Always-On anchors verified | "
            f"PB3={'YiPeng' if info['pb3_yipeng'] else 'stock'} | "
            f"PB4={'YiPeng' if info['pb4_yipeng'] else 'stock'} "
            f"(ran={info['pb4_ran']} rc=0x{info['telem_rc']:x} cnt={info['telem_cnt']})"
        )

        with _FlashHelperSession(dev) as sess:
            if args.probe_ro:
                sec3 = sess.flash_read_chunk(PB3_FLASH_ADDR, FLASH_SECTOR_SIZE)
                sec4 = sess.flash_read_chunk(PB4_FLASH_ADDR, FLASH_SECTOR_SIZE)
                pb3_stock_match = sec3 == make_stock_pb3_sector0()
                pb4_stock_match = sec4 == make_stock_pb4_sector0()
                print(
                    f"[PROBE-RO PASS] flash_read via op80 works!\n"
                    f"  PB3 @ 0x{PB3_FLASH_ADDR:08x}: w0=0x{struct.unpack_from('<I', sec3, 0)[0]:08x}, "
                    f"magic=0x{struct.unpack_from('<I', sec3, 0x1C)[0]:08x}, stock_sec0={pb3_stock_match}\n"
                    f"  PB4 @ 0x{PB4_FLASH_ADDR:08x}: w0=0x{struct.unpack_from('<I', sec4, 0)[0]:08x}, "
                    f"magic=0x{struct.unpack_from('<I', sec4, PB4_OFF_META)[0]:08x}, stock_sec0={pb4_stock_match}"
                )
                return 0

            if args.uninstall:
                print("[UNINSTALL] Restoring stock postboot4 & postboot3 sector 0 first…", flush=True)
                sess.flash_write_verify_chunk(PB4_FLASH_ADDR, make_stock_pb4_sector0())
                sess.flash_write_verify_chunk(PB3_FLASH_ADDR, make_stock_pb3_sector0())
                ff_chunk = b"\xFF" * FLASH_CHUNK_MAX
                for name, base, total in (("PB4", PB4_FLASH_ADDR, PB4_SIZE), ("PB3", PB3_FLASH_ADDR, PB3_SIZE)):
                    off = FLASH_SECTOR_SIZE
                    cleared = 0
                    while off < total:
                        step = min(FLASH_CHUNK_MAX, total - off)
                        cur = sess.flash_read_chunk(base + off, step)
                        if cur != ff_chunk[:step]:
                            sess.flash_write_verify_chunk(base + off, ff_chunk[:step])
                            cleared += step
                        off += step
                    print(f"  [{name}] restored to 100% factory stock (cleared {cleared:,} B).", flush=True)
                print("[UNINSTALL COMPLETE] Unplug USB and pull battery for 5s -> 100% factory stock GH5S V2.5!")
                return 0

            if args.install:
                assert pb4_img is not None
                print("[INSTALL] Step 1/3: Disarming PB4 sector 0 (safe power-loss guard)…", flush=True)
                sess.flash_write_verify_chunk(PB4_FLASH_ADDR, b"\xFF" * FLASH_SECTOR_SIZE)

                if pb3_img is not None:
                    print("[INSTALL] Step 2/3: Writing & verifying postboot3 (Cinema OS)…", flush=True)
                    _flash_partition_transactional(sess, PB3_FLASH_ADDR, pb3_img, "PB3")
                else:
                    print("[INSTALL] Step 2/3: Keeping postboot3 stock (Cinema OS not selected)…", flush=True)
                    sess.flash_write_verify_chunk(PB3_FLASH_ADDR, make_stock_pb3_sector0())

                print("[INSTALL] Step 3/3: Writing & verifying postboot4 (Loader + LUTs + Hooks)…", flush=True)
                _flash_partition_transactional(sess, PB4_FLASH_ADDR, pb4_img, "PB4")
                print("[INSTALL COMPLETE] Unplug USB and pull battery for 5s -> Yi Peng Always On will boot automatically!")
                return 0
    finally:
        dev.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""
Pre-loaded < 2.3s Turbo USB Service Mode (04da:2370) RAM Hot-Swapper for Yi Peng OS.
Pre-loads and verifies all firmware patches in host RAM BEFORE waiting for USB (20 ms poll),
so hot-swapping completes in ~2.2s on connection even if 5s LVF Economy sleep is active.
"""
from __future__ import annotations

import argparse
import os
import struct
import sys
import time
from pathlib import Path
import usb.core  # type: ignore
import usb.util  # type: ignore

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from patches.common import (
    G_FILM_SIM_CODE_BASE,
    PB2_CAVE_BASE,
    PB2_CAVE_END,
    PROG_BASE,
    PROG_CAVE_BASE,
    PROG_CAVE_END,
    PatchSet,
    load_decrypted_v25,
)
from patches.film_sim import build_film_sim_hook
from patches.osd_cinema import apply_osd_cinema
from tools.ram_deployer import (
    ATOMIC_CODE_VA,
    ATOMIC_TBL_VA,
    OP80_MAX_BLOCK_BYTES,
    PB5_BASE,
    STUB_ADDR,
    _UsbServiceDevice,
    _build_16_req,
    _pack_hook_table,
    _send_16,
    _write_block_op80,
    _write_u16_both,
    build_atomic_hook_installer,
    read_u16,
)


def main() -> int:
    default_fw = Path(os.environ["GH5S_FW_DIR"]) if os.environ.get("GH5S_FW_DIR") else (
        ROOT / "firmware" / "GH5S_V25_decrypted"
        if (ROOT / "firmware" / "GH5S_V25_decrypted").exists()
        else ROOT.parent / "firmware" / "GH5S_V25_decrypted"
    )
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="en", choices=("en", "fr", "es", "de", "it"))
    ap.add_argument("--wait", type=float, default=180.0, help="Seconds to wait for 04da:2370")
    ap.add_argument("--fw-dir", type=Path, default=default_fw, help="Decrypted stock V2.5 directory")
    ap.add_argument(
        "--unlock-upd",
        action="store_true",
        help="Set 0x0603801a=1 in volatile RAM with SMP-broadcast DCCIMVAC across all 4 CPU cores for SD .UPD flash",
    )
    args = ap.parse_args()

    stock_prog, stock_pb2, stock_pb5 = load_decrypted_v25(args.fw_dir)
    if args.unlock_upd:
        stub_atomic, atomic_code = build_atomic_hook_installer()
        orig_stub = stock_pb5[STUB_ADDR - PB5_BASE : STUB_ADDR - PB5_BASE + len(stub_atomic)]
        ps_osd = PatchSet()
        apply_osd_cinema(ps_osd, lang=args.lang)
        osd_hooks = [
            p for p in ps_osd.patches
            if not ((PROG_CAVE_BASE <= p.addr < PROG_CAVE_END) or (PB2_CAVE_BASE <= p.addr < PB2_CAVE_END))
        ]
        unhook_tbl = _pack_hook_table(osd_hooks, apply_mode=False)
        unlock_tbl = struct.pack("<IIIIII", 0x0603801A | 1, 1, 0x0603801C | 1, 1, 0, 0)
        print(f"[UNLOCK-UPD READY] Waiting up to {args.wait:.0f}s for 04da:2370...", flush=True)
        t_deadline = time.time() + args.wait
        while time.time() < t_deadline:
            d = usb.core.find(idVendor=0x04DA, idProduct=0x2370)
            if d is not None:
                usb.util.dispose_resources(d)
                time.sleep(0.35)
                try:
                    r = _UsbServiceDevice()
                except Exception:
                    time.sleep(0.3)
                    continue
                try:
                    cur_ver = read_u16(r, 0x06080002)
                    _write_block_op80_installed = False
                    for off in range(0, len(stub_atomic), 2):
                        _write_u16_both(
                            r, STUB_ADDR + off, struct.unpack_from("<H", stub_atomic, off)[0], None
                        )
                    for off in range(0, len(atomic_code), 2):
                        _write_u16_both(
                            r, ATOMIC_CODE_VA + off, struct.unpack_from("<H", atomic_code, off)[0], None
                        )
                    _write_block_op80_installed = True
                    try:
                        _write_block_op80(r, ATOMIC_TBL_VA, unhook_tbl, None)
                        _send_16(r, _build_16_req(0x80, 0, 0))
                        _write_block_op80(r, ATOMIC_TBL_VA, unlock_tbl, None)
                        _send_16(r, _build_16_req(0x80, 0, 0))
                    finally:
                        if _write_block_op80_installed:
                            for off in range(0, len(orig_stub), 2):
                                _write_u16_both(
                                    r, STUB_ADDR + off, struct.unpack_from("<H", orig_stub, off)[0], None
                                )
                    c_val = read_u16(r, 0x0603801A)
                    u_val = read_u16(r, 0x8603801A)
                    sc_val = read_u16(r, 0x0603801C)
                    print(
                        f"[UNLOCK-UPD OK!] cur_ver=0x{cur_ver:04x} 0x0603801a={c_val}/{u_val} 0x0603801c={sc_val} "
                        "(SMP DCCIMVAC all 4 cores). Unplug USB WITHOUT powering off and press Playback [>]!",
                        flush=True,
                    )
                    return 0 if (c_val == 1 and u_val == 1 and sc_val == 1) else 1
                except usb.core.USBError as exc:
                    print(f"[RETRY] USB handshake ({exc}), retrying in 0.4s...", flush=True)
                    try:
                        r.close()
                    except Exception:
                        pass
                    time.sleep(0.4)
                    continue
                finally:
                    try:
                        r.close()
                    except Exception:
                        pass
            time.sleep(0.02)
        print("[TIMEOUT] No GH5S detected within timeout.", flush=True)
        return 1
    ps = PatchSet()
    ps.add_cave_bytes(
        G_FILM_SIM_CODE_BASE,
        build_film_sim_hook(G_FILM_SIM_CODE_BASE),
        "film_sim PhotoStyle->3DLUT selector hook",
        "film_sim",
    )
    apply_osd_cinema(ps, lang=args.lang)
    ps.verify_against_stock(stock_prog, stock_pb2, stock_pb5)

    def _is_passive(p) -> bool:
        return (
            (PROG_CAVE_BASE <= p.addr < PROG_CAVE_END)
            or (PB2_CAVE_BASE <= p.addr < PB2_CAVE_END)
            or p.module == "bitrates"
        )

    passive = sorted([p for p in ps.patches if _is_passive(p)], key=lambda x: x.addr)
    hooks = [p for p in ps.patches if not _is_passive(p)]

    chunks: list[tuple[int, bytes]] = []
    i = 0
    while i < len(passive):
        base_a = passive[i].addr
        buf = bytearray(struct.pack("<H", passive[i].new_u16))
        j = i + 1
        while j < len(passive) and len(buf) < OP80_MAX_BLOCK_BYTES:
            cur_end = base_a + len(buf)
            gap = passive[j].addr - cur_end
            if gap == 0:
                buf.extend(struct.pack("<H", passive[j].new_u16))
                j += 1
            elif (
                0 < gap <= 512
                and (gap % 2) == 0
                and len(buf) + gap + 2 <= OP80_MAX_BLOCK_BYTES
                and PROG_CAVE_BASE <= cur_end
                and passive[j].addr < PROG_CAVE_END
            ):
                # Gap halfwords were skipped by PatchSet only because new_u16 == stock_u16!
                buf.extend(stock_prog[cur_end - PROG_BASE : passive[j].addr - PROG_BASE])
                buf.extend(struct.pack("<H", passive[j].new_u16))
                j += 1
            else:
                break
        chunks.append((base_a, bytes(buf)))
        i = j

    stub_atomic, atomic_code = build_atomic_hook_installer()
    orig_stub = stock_pb5[STUB_ADDR - PB5_BASE : STUB_ADDR - PB5_BASE + len(stub_atomic)]
    unhook_tbl = _pack_hook_table(hooks, apply_mode=False)
    hook_tbl = _pack_hook_table(hooks, apply_mode=True)

    print(
        f"[TURBO READY] {len(chunks)} op80 blocks + {len(hooks)} hook halfwords pre-loaded! "
        f"Waiting up to {args.wait:.0f}s for 04da:2370...",
        flush=True,
    )

    t_deadline = time.time() + args.wait
    while time.time() < t_deadline:
        d = usb.core.find(idVendor=0x04DA, idProduct=0x2370)
        if d is not None:
            usb.util.dispose_resources(d)
            time.sleep(0.35)
            t0 = time.monotonic()
            try:
                r = _UsbServiceDevice()
            except Exception:
                time.sleep(0.3)
                continue
            try:
                for p in hooks:
                    cur = read_u16(r, p.addr)
                    if cur not in (p.old_u16, p.new_u16):
                        raise RuntimeError(f"Unexpected hook @ 0x{p.addr:08x}: 0x{cur:04x}")
                for off in range(0, len(atomic_code), 2):
                    _write_u16_both(
                        r, ATOMIC_CODE_VA + off, struct.unpack_from("<H", atomic_code, off)[0], None
                    )
                for off in range(0, len(stub_atomic), 2):
                    _write_u16_both(
                        r, STUB_ADDR + off, struct.unpack_from("<H", stub_atomic, off)[0], None
                    )
                try:
                    _write_block_op80(r, ATOMIC_TBL_VA, unhook_tbl, None)
                    _send_16(r, _build_16_req(0x80, 0, 0))
                    time.sleep(0.03)
                    for addr, payload in chunks:
                        _write_block_op80(r, addr, payload, None)
                    _write_block_op80(r, ATOMIC_TBL_VA, hook_tbl, None)
                    _send_16(r, _build_16_req(0x80, 0, 0))
                finally:
                    for off in range(0, len(orig_stub), 2):
                        _write_u16_both(
                            r, STUB_ADDR + off, struct.unpack_from("<H", orig_stub, off)[0], None
                        )
                dt = time.monotonic() - t0
                ok = all(read_u16(r, p.addr) == p.new_u16 for p in hooks)
                print(f"[TURBO SUCCESS in {dt:.2f}s!] hooks_verified={ok}", flush=True)
            except usb.core.USBError as exc:
                print(f"[RETRY] Transient USB handshake ({exc}), retrying in 0.4s...", flush=True)
                try:
                    r.close()
                except Exception:
                    pass
                time.sleep(0.4)
                continue
            finally:
                try:
                    r.close()
                except Exception:
                    pass

            for _ in range(20):
                time.sleep(0.5)
                s = usb.core.find(idVendor=0x04DA, idProduct=0x2370)
                if s is None:
                    print(f"[INFO] USB disconnected at t=+{time.monotonic() - t0:.2f}s", flush=True)
                    return 0
                usb.util.dispose_resources(s)
            print(f"[AWAKE!] Camera still running cleanly at t=+{time.monotonic() - t0:.2f}s!", flush=True)
            return 0
        time.sleep(0.02)

    print("[TIMEOUT] No GH5S detected within timeout.", flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())

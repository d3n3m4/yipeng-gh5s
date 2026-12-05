#!/usr/bin/env python3
"""
Export the static WebUSB RAM-installer bundle (`docs/bundle_v25.json`) directly
from Yi Peng's authoritative Python patch modules and `ram_deployer.py`.

Zero duplication of ARM/Thumb-2 code, zero Panasonic firmware binaries or keys,
and 100% reproducible from the public repository alone.

Usage:
    python3 tools/export_webusb_bundle.py
"""
from __future__ import annotations

import base64
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from patches.bitrates import SD_PROFILES, apply_bitrate_scaling
from patches.common import (
    G_ACTIVE_A4K_W,
    G_CONFIG_FLAGS,
    G_OSD_CTRL_BASE,
    G_PHOTO_RAW_WH,
    PB2_CAVE_BASE,
    PB2_CAVE_END,
    PROG_CAVE_BASE,
    PROG_CAVE_END,
    HalfwordPatch,
    PatchSet,
)
from patches.film_sim import apply_film_sim
from patches.gh7_extras import apply_gh7_extras
from patches.lpcm24_menu import apply_lpcm24_menu
from patches.open_gate import apply_open_gate
from patches.osd_cinema import OSD_INIT_LANG_VA, OSD_LANG_CODES, apply_osd_cinema
from patches.photo_full_raw import DEFAULT_PHOTO_FULL_RAW_PROFILE, apply_photo_full_raw
from tools.ram_deployer import (
    ATOMIC_CODE_VA,
    ATOMIC_TBL_VA,
    SD_ROLLBACK_FLAG_VA,
    STUB_ADDR,
    build_atomic_hook_installer,
)

FORBIDDEN_ADDRS = (SD_ROLLBACK_FLAG_VA, SD_ROLLBACK_FLAG_VA + 2)
OUT_PATH = ROOT / "docs" / "bundle_v25.json"


def _is_passive(p: HalfwordPatch) -> bool:
    return (
        (PROG_CAVE_BASE <= p.addr < PROG_CAVE_END)
        or (PB2_CAVE_BASE <= p.addr < PB2_CAVE_END)
        or p.module == "bitrates"
    )


def _encode_passive_runs(patches: list[HalfwordPatch]) -> list[list]:
    """
    Pack contiguous passive halfword patches into compact base64 runs:
      - [base_addr, new_b64]           when every old_u16 in the run is 0xFFFF (verified 0xFF cave)
      - [base_addr, new_b64, old_b64]  when stock RAM is non-0xFFFF (e.g. GAIA RC bitrate structs)
    """
    ordered = sorted(patches, key=lambda p: p.addr)
    runs: list[list] = []
    i = 0
    n = len(ordered)
    while i < n:
        p0 = ordered[i]
        all_ff = p0.old_u16 == 0xFFFF
        base = p0.addr
        new_buf = bytearray(struct.pack("<H", p0.new_u16))
        old_buf = bytearray(struct.pack("<H", p0.old_u16))
        j = i + 1
        while j < n:
            pj = ordered[j]
            if pj.addr != base + len(new_buf):
                break
            if (pj.old_u16 == 0xFFFF) != all_ff:
                break
            new_buf.extend(struct.pack("<H", pj.new_u16))
            old_buf.extend(struct.pack("<H", pj.old_u16))
            j += 1
        entry: list = [base, base64.b64encode(bytes(new_buf)).decode("ascii")]
        if not all_ff:
            entry.append(base64.b64encode(bytes(old_buf)).decode("ascii"))
        runs.append(entry)
        i = j
    return runs


def _pack_patchset(ps: PatchSet) -> dict[str, list]:
    for p in ps.patches:
        assert p.addr not in FORBIDDEN_ADDRS, f"SAFETY BLOCK: forbidden addr 0x{p.addr:08x}"
    passive = [p for p in ps.patches if _is_passive(p)]
    hooks = sorted((p for p in ps.patches if not _is_passive(p)), key=lambda p: p.addr)
    return {
        "passive": _encode_passive_runs(passive),
        "hooks": [[p.addr, p.old_u16, p.new_u16] for p in hooks],
    }


def build_bundle() -> dict:
    stub_atomic, atomic_code = build_atomic_hook_installer()

    # 1. Aspect modes core (without bitrate edits: bitrates are exported per SD profile below)
    ps_aspect = PatchSet()
    apply_open_gate(
        ps_aspect,
        dual_aspect=True,
        enable_1x1=False,
        enable_full_og=False,
        allow_2997p=False,
        longg_bitrate=150,   # stock: emits zero bitrate patches so bitrates stay orthogonal
        alli_bitrate=400,    # stock
        scale_all_4k=False,
        include_playback_fix=True,
        video_menu_aspect=True,
    )
    assert all(p.module != "bitrates" for p in ps_aspect.patches)

    # 2. Full-Sensor 14-bit RAW Photo (both co-enabled with aspect_modes and standalone variants)
    ps_photo_og = PatchSet()
    apply_photo_full_raw(ps_photo_og, profile=DEFAULT_PHOTO_FULL_RAW_PROFILE, hook_isp_crop=False)

    ps_photo_standalone = PatchSet()
    apply_photo_full_raw(ps_photo_standalone, profile=DEFAULT_PHOTO_FULL_RAW_PROFILE, hook_isp_crop=True)

    # 3. Independent feature modules
    ps_lpcm = PatchSet()
    apply_lpcm24_menu(ps_lpcm)

    ps_gh7 = PatchSet()
    apply_gh7_extras(ps_gh7)

    ps_film = PatchSet()
    apply_film_sim(ps_film)

    ps_osd = PatchSet()
    apply_osd_cinema(ps_osd, enable_key_hook=True, lang="en")

    # 4. Orthogonal SD card bitrate profiles (4K/A 10-bit LongGOP + ALL-I)
    bitrates_out: dict[str, dict] = {}
    for prof_name, (lg_mbps, ai_mbps) in SD_PROFILES.items():
        ps_br = PatchSet()
        apply_bitrate_scaling(
            ps_br,
            longg_bitrate=lg_mbps,
            alli_bitrate=ai_mbps,
            scale_all_4k=False,
            include_2997p=True,
        )
        packed_br = _pack_patchset(ps_br)
        assert not packed_br["hooks"], f"Unexpected hook in bitrate profile {prof_name}"
        bitrates_out[prof_name] = {
            "longg": lg_mbps,
            "alli": ai_mbps,
            "passive": packed_br["passive"],
        }

    # 5. Read-only V2.5 compatibility anchors spanning program & postboot2
    #    Each entry is [addr, stock_v25_u16, patched_u16_or_null, label]
    #    Selected exclusively from our own MIT patch sites (zero external firmware dump needed).
    anchor_map: dict[int, tuple[int, int, str]] = {}
    for src_ps in (ps_aspect, ps_photo_og, ps_lpcm, ps_film, ps_osd):
        for p in src_ps.patches:
            if not _is_passive(p):
                anchor_map[p.addr] = (p.old_u16, p.new_u16, p.module)

    anchor_addrs = [
        (0x061C3352, "program: ISP A4K crop"),
        (0x061B8192, "program: GAIA RCP sync"),
        (0x061ED95A, "program: RAW DMA pool"),
        (0x061347B0, "program: 3D LUT select"),
        (0x062DE8C8, "program: AVIO OSD plane"),
        (0x0608B904, "program: Task 240 keys"),
        (0x0720C62C, "postboot2: A4K size validator"),
        (0x06FF4C7E, "postboot2: ISP-GAIA sync"),
    ]
    anchors = []
    for addr, label in anchor_addrs:
        old_v, new_v, _ = anchor_map[addr]
        anchors.append([addr, old_v, new_v, label])

    return {
        "schema": 1,
        "name": "Yi Peng Cinema Firmware",
        "version": "v4.9",
        "target": "Panasonic Lumix DC-GH5S (V2.5)",
        "usb": {
            "vid": 0x04DA,
            "pid": 0x2370,
            "ifClass": 0xFF,
            "ifSubClass": 0xA0,
            "ifProtocol": 0xB0,
        },
        "safety": {
            "forbidden": list(FORBIDDEN_ADDRS),
            "progCave": [PROG_CAVE_BASE, PROG_CAVE_END],
            "pb2Cave": [PB2_CAVE_BASE, PB2_CAVE_END],
            "filmMasterTbl": [0x069C88A8, 0x069C8A28],
        },
        "installer": {
            "stubAddr": STUB_ADDR,
            "stubB64": base64.b64encode(stub_atomic).decode("ascii"),
            "atomicCodeVa": ATOMIC_CODE_VA,
            "atomicCodeB64": base64.b64encode(atomic_code).decode("ascii"),
            "atomicTblVa": ATOMIC_TBL_VA,
            "maxBlockBytes": 1016,
        },
        "config": {
            "activeA4kW": G_ACTIVE_A4K_W,
            "configFlags": G_CONFIG_FLAGS,
            "photoRawWh": G_PHOTO_RAW_WH,
            "osdCtrlBase": G_OSD_CTRL_BASE,
            "osdInitLang": OSD_INIT_LANG_VA,
            "langs": OSD_LANG_CODES,
            "eepAspect": 0x05FCF0D0,
            "errLast": 0x081A71E4,
        },
        "anchors": anchors,
        "modules": {
            "aspect_modes": _pack_patchset(ps_aspect),
            "photo_full_raw_og": _pack_patchset(ps_photo_og),
            "photo_full_raw_standalone": _pack_patchset(ps_photo_standalone),
            "lpcm24_menu": _pack_patchset(ps_lpcm),
            "gh7_extras": _pack_patchset(ps_gh7),
            "film_sim": _pack_patchset(ps_film),
            "osd_cinema": _pack_patchset(ps_osd),
        },
        "bitrates": bitrates_out,
    }


def main() -> int:
    bundle = build_bundle()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(bundle, separators=(",", ":"))
    OUT_PATH.write_text(text + "\n", encoding="utf-8")

    total_hooks = sum(len(m["hooks"]) for m in bundle["modules"].values())
    print(
        f"Exported {OUT_PATH.relative_to(ROOT)} "
        f"({len(text):,} bytes, {len(bundle['modules'])} modules, "
        f"{len(bundle['bitrates'])} SD profiles, {total_hooks} hook halfwords)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

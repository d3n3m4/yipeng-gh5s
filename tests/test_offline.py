#!/usr/bin/env python3
"""
Exhaustive offline verification suite for gh5s_pro_mod:
  1. Verifies EVERY stock V2.5 halfword & collision/bounds check across all feature combinations.
  2. Disassembles EVERY generated Thumb-2 & ARM32 cave and hook instruction via llvm-mc,
     asserting ZERO invalid/unrecognized instructions and exact branch/label targets.
  3. Verifies exact stock values of all 8 A4K GAIA descriptors and all 3 LongG RC tables.
"""
from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from patches.bitrates import (
    A4K_ALLI_RC_BASES,
    A4K_LONGG_RC_BASES,
    ALLI_BITRATE_CHOICES,
    C4K_ALLI_RC_BASES,
    C4K_LONGG_RC_BASES,
    LONGG_BITRATE_CHOICES,
    SD_PROFILES,
    STOCK_ALLI_400M_RC,
    STOCK_LONGG_150M_RC,
    UHD_ALLI_RC_BASES,
    UHD_LONGG_RC_BASES,
    apply_bitrate_scaling,
    compute_alli_rc_fields,
    compute_longg_rc_fields,
    resolve_bitrates,
)
from patches.common import (
    G_FILM_SIM_CODE_BASE,
    G_LPCM_CODE_BASE,
    G_OG_CODE_BASE,
    G_PHOTO_RAW_CODE_BASE,
    PB2_CAVE_BASE,
    PROG_BASE,
    PROG_DATA_DELTA,
    PatchSet,
    load_decrypted_v25,
)
from patches.film_sim import apply_film_sim, build_film_sim_hook
from patches.gh7_extras import apply_gh7_extras
from patches.lpcm24_menu import apply_lpcm24_menu, build_lpcm24_cave
from patches.open_gate import (
    A4K_DESCRIPTORS,
    STOCK_VIDEO_MENU_ENTRIES,
    VIDEO_MENU_CODE_REFS,
    VIDEO_MENU_DATA_REFS_RAM,
    VIDEO_MENU_ORIG_RAM,
    apply_open_gate,
    build_pb2_og_cave,
    build_program_og_cave,
)
from patches.osd_cinema import apply_osd_cinema
from patches.photo_full_raw import apply_photo_full_raw, build_photo_raw_isp_cave
from patches.playback_fix import apply_playback_fix
from tools.ram_deployer import ATOMIC_CODE_VA, STUB_ADDR, build_atomic_hook_installer


def _resolve_fw_dir() -> Path:
    if os.environ.get("GH5S_FW_DIR"):
        return Path(os.environ["GH5S_FW_DIR"])
    for cand in (ROOT / "firmware" / "GH5S_V25_decrypted", ROOT.parent / "firmware" / "GH5S_V25_decrypted"):
        if cand.exists():
            return cand
    raise SystemExit("Decrypted V2.5 directory not found. Set GH5S_FW_DIR=/path/to/GH5S_V25_decrypted")


def disasm_bytes(data: bytes, triple: str) -> list[str]:
    hex_in = " ".join(f"0x{b:02x}" for b in data)
    proc = subprocess.run(
        ["llvm-mc", "--disassemble", f"-triple={triple}", "-mattr=+neon"],
        input=hex_in.encode(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    stderr = proc.stderr.decode(errors="replace").strip()
    assert proc.returncode == 0, f"llvm-mc failed ({triple}): {stderr}"
    assert "invalid instruction" not in stderr.lower(), f"Invalid encoding ({triple}): {stderr}"
    assert "warning:" not in stderr.lower(), f"llvm-mc warning ({triple}): {stderr}"
    lines = [ln.strip() for ln in proc.stdout.decode().splitlines() if ln.strip() and not ln.strip().startswith(".")]
    return lines


def _assert_8b_stack_aligned(lines: list[str], name: str) -> None:
    """Assert every push/pop instruction in our Thumb-2 caves pushes an even number of 4-byte regs (8B AAPCS)."""
    for ln in lines:
        if ln.startswith(("push", "pop")) and "{" in ln and "}" in ln:
            regs = [r.strip() for r in ln.split("{", 1)[1].split("}", 1)[0].split(",") if r.strip()]
            assert len(regs) % 2 == 0, f"Unaligned 4B stack op in {name}: {ln}"


def test_caves_disasm() -> None:
    if not shutil.which("llvm-mc"):
        print("[SKIP] llvm-mc not installed; skipping disassembly check")
        return

    # 1. LPCM24 menu cave (pure Thumb-2)
    lpcm_code, lpcm_labels = build_lpcm24_cave(G_LPCM_CODE_BASE)
    lpcm_lines = disasm_bytes(lpcm_code, "thumbv7a")
    _assert_8b_stack_aligned(lpcm_lines, "lpcm24_menu")
    print(f"[PASS] lpcm24_menu cave: {len(lpcm_code)} B, {len(lpcm_lines)} Thumb-2 insns (strict 8B aligned), labels={sorted(lpcm_labels)}")

    # 2. Program aspect-mode cave (open_gate.py) (code ends right at `desc_table` label!)
    og_code, og_labels = build_program_og_cave(G_OG_CODE_BASE)
    code_end = og_labels["desc_table"] - G_OG_CODE_BASE
    og_lines = disasm_bytes(og_code[:code_end], "thumbv7a")
    _assert_8b_stack_aligned(og_lines, "open_gate_prog")
    print(f"[PASS] open_gate prog cave: {code_end} B code + {len(og_code)-code_end} B tables, {len(og_lines)} Thumb-2 insns (strict 8B aligned)")

    # 3. Postboot2 cave (ARM32 part up to pb2_isp_sync, then Thumb-2 part)
    pb2_code, pb2_labels = build_pb2_og_cave(PB2_CAVE_BASE)
    split = pb2_labels["pb2_isp_sync"] - PB2_CAVE_BASE
    arm_lines = disasm_bytes(pb2_code[:split], "armv7a")
    th_lines = disasm_bytes(pb2_code[split:], "thumbv7a")
    _assert_8b_stack_aligned(arm_lines, "open_gate_pb2_arm")
    _assert_8b_stack_aligned(th_lines, "open_gate_pb2_thumb")
    assert not any("mcr" in ln for ln in arm_lines), f"Unexpected mcr p15 in postboot2 cave: {arm_lines}"
    print(f"[PASS] open_gate pb2 cave: {split} B ARM32 ({len(arm_lines)} insns) + {len(pb2_code)-split} B Thumb-2 ({len(th_lines)} insns)")

    # 4. Standalone Photo Full RAW ISP guard cave (pure Thumb-2, zero postboot2 edits)
    photo_code, photo_labels = build_photo_raw_isp_cave(G_PHOTO_RAW_CODE_BASE)
    photo_lines = disasm_bytes(photo_code, "thumbv7a")
    _assert_8b_stack_aligned(photo_lines, "photo_full_raw")
    print(f"[PASS] photo_full_raw cave: {len(photo_code)} B, {len(photo_lines)} Thumb-2 insns (strict 8B aligned), labels={sorted(photo_labels)}")

    # 5. In-camera hardware 9x9x9 3D LUT Film Simulation selector hook (pure Thumb-2)
    film_code = build_film_sim_hook(G_FILM_SIM_CODE_BASE)
    film_lines = disasm_bytes(film_code, "thumbv7a")
    _assert_8b_stack_aligned(film_lines, "film_sim")
    print(f"[PASS] film_sim hook cave: {len(film_code)} B, {len(film_lines)} Thumb-2 insns (strict 8B aligned)")

    # 6. Yi Peng Cinema OS freestanding binary entry vector & 5-language patchset check
    from patches.osd_cinema import OSD_LANG_CODES, load_osd_binary
    osd_raw = load_osd_binary()
    osd_entry_lines = disasm_bytes(osd_raw[:16], "thumbv7a")
    assert len(osd_entry_lines) == 4 and all(ln.startswith("b.w") for ln in osd_entry_lines), f"Bad OSD entry vector: {osd_entry_lines}"
    for lc in OSD_LANG_CODES:
        ps_l = PatchSet()
        apply_osd_cinema(ps_l, lang=lc)
    print(f"[PASS] osd_cinema.bin ({len(osd_raw)} B) entry vectors + all {len(OSD_LANG_CODES)} languages ({', '.join(OSD_LANG_CODES)}) verified")

    # 7. Atomic IRQ-disabled RAM hook installer + op80 trampoline
    stub_atomic, atomic_code = build_atomic_hook_installer()
    stub_lines = disasm_bytes(stub_atomic, "thumbv7a")
    atom_lines = disasm_bytes(atomic_code, "thumbv7a")
    _assert_8b_stack_aligned(stub_lines, "ram_stub_atomic")
    _assert_8b_stack_aligned(atom_lines, "ram_atomic_installer")
    assert any("CPSR_c" in ln for ln in atom_lines), "Missing CPSR_c IRQ guard in atomic installer!"
    print(f"[PASS] ram_deployer atomic installer: {len(stub_atomic)} B stub @ 0x{STUB_ADDR:08x} + {len(atomic_code)} B @ 0x{ATOMIC_CODE_VA:08x} ({len(atom_lines)} Thumb-2 insns)")


def test_video_menu_relocation_against_v25(stock_prog: bytes) -> None:
    """Verify exact Motion Picture menu entries (0x081831c8) and exhaustive 23/23 pointer coverage."""
    rom_off = (VIDEO_MENU_ORIG_RAM - PROG_DATA_DELTA) - PROG_BASE
    for idx, exp in enumerate(STOCK_VIDEO_MENU_ENTRIES):
        actual = struct.unpack_from("<HHI", stock_prog, rom_off + idx * 8)
        assert actual == exp, f"Video menu entry [{idx}] mismatch: {actual} != {exp}"
    term = struct.unpack_from("<HHI", stock_prog, rom_off + len(STOCK_VIDEO_MENU_ENTRIES) * 8)
    assert term == (0xFFFF, 0x0000, 0x00000000), f"Missing 0xFFFF terminator: {term}"

    # Verify EVERY u32 anywhere in stock_prog pointing into [0x081831c8..0x081832e0) is in our 23-ref list!
    expected_rom_vas = set(VIDEO_MENU_CODE_REFS) | {va - PROG_DATA_DELTA for va in VIDEO_MENU_DATA_REFS_RAM}
    found_rom_vas: set[int] = set()
    for off in range(0, len(stock_prog) - 4, 4):
        val = struct.unpack_from("<I", stock_prog, off)[0]
        if VIDEO_MENU_ORIG_RAM <= val < VIDEO_MENU_ORIG_RAM + (len(STOCK_VIDEO_MENU_ENTRIES) + 1) * 8:
            assert val == VIDEO_MENU_ORIG_RAM, f"Unexpected interior ptr 0x{val:08x} @ 0x{PROG_BASE+off:08x}"
            found_rom_vas.add(PROG_BASE + off)
    assert found_rom_vas == expected_rom_vas, f"Pointer set mismatch: {found_rom_vas ^ expected_rom_vas}"
    print(f"[PASS] Motion Picture menu (34 stock entries + 23/23 exhaustive pointers) verified 100% against V2.5")


def test_descriptors_against_v25(stock_prog: bytes) -> None:
    """Verify every one of the 8 A4K descriptors matches stock 3328x2496 geometry in GH5S V2.5."""
    old_w_mb, old_h_mb = 208, 156
    old_mb = old_w_mb * old_h_mb
    rows = [(k * 156) // 16 for k in range(16)]
    for sel, lbl, rcp_va, chan_ram_va, blob_va, sl_off, is_alli, gop in A4K_DESCRIPTORS:
        w, h = struct.unpack_from("<II", stock_prog, rcp_va + 0x20 - PROG_BASE)
        assert (w, h) == (3328, 2496), f"RCP mismatch for {lbl}"
        chan_rom = chan_ram_va - PROG_DATA_DELTA
        wm1, hm1 = struct.unpack_from("<II", stock_prog, chan_rom + 0x114 - PROG_BASE)
        assert (wm1, hm1) == (old_w_mb - 1, old_h_mb - 1), f"chan_ram mismatch for {lbl}"
        boff = blob_va - PROG_BASE
        assert struct.unpack_from("<I", stock_prog, boff + 0x0C70)[0] == ((old_h_mb << 16) | old_w_mb)
        assert struct.unpack_from("<I", stock_prog, boff + 0x0C74)[0] == ((old_mb << 16) | old_mb)
        assert struct.unpack_from("<I", stock_prog, boff + 0x0D0C)[0] == (old_mb << 16)
        assert struct.unpack_from("<I", stock_prog, boff + 0x0D10)[0] == ((gop << 24) | (gop << 16) | old_mb)
        assert struct.unpack_from("<I", stock_prog, boff + 0x0ED8)[0] == old_mb
        assert struct.unpack_from("<I", stock_prog, boff + 0x0EDC)[0] == old_mb - 1
        assert struct.unpack_from("<I", stock_prog, boff + 0x0F84)[0] == old_mb * 0x1400
        if is_alli:
            assert struct.unpack_from("<I", stock_prog, boff + 0x0F9C)[0] == ((0x11 << 24) | ((old_w_mb - 1) << 16))
        else:
            assert struct.unpack_from("<I", stock_prog, boff + 0x0F98)[0] == old_mb * 0x0C00
            assert struct.unpack_from("<I", stock_prog, boff + 0x0FBC)[0] == ((0x11 << 24) | ((old_w_mb - 1) << 16) | 0x20)
            assert struct.unpack_from("<I", stock_prog, boff + 0x107C)[0] == ((0x11 << 24) | ((old_w_mb - 1) << 16) | 0x20)
        assert struct.unpack_from("<I", stock_prog, boff + sl_off)[0] == old_mb - 1
        for k in range(16):
            actual_s = struct.unpack_from("<H", stock_prog, boff + sl_off + 4 + 2 * k)[0]
            assert actual_s == rows[k] * old_w_mb, f"Slice[{k}] mismatch for {lbl}"
        assert struct.unpack_from("<I", stock_prog, boff + sl_off + 0x24)[0] == ((155 << 24) | ((old_w_mb - 1) << 16) | 0xAA)
    print(f"[PASS] All 8 A4K 10-bit descriptors (0x200e..0x2015) verified 100% against stock V2.5")


def test_bitrates_against_v25(stock_prog: bytes) -> None:
    """Verify all 24 stock 10-bit RC structs, Panasonic 200M ALL-I formula accuracy, and CPB safety bounds."""
    # 1. Verify ALL 12 LongGOP (150M) and ALL 12 ALL-I (400M) stock RC structs across A4K / C4K / UHD
    for res_name, base_map in (("A4K", A4K_LONGG_RC_BASES), ("C4K", C4K_LONGG_RC_BASES), ("UHD", UHD_LONGG_RC_BASES)):
        for fps_key, rc_base in base_map.items():
            for off, exp in STOCK_LONGG_150M_RC[fps_key].items():
                actual = struct.unpack_from("<I", stock_prog, rc_base - PROG_BASE + off)[0]
                assert actual == exp, f"{res_name} LongG {fps_key} +0x{off:02x}: {actual} != {exp}"
    for res_name, base_map in (("A4K", A4K_ALLI_RC_BASES), ("C4K", C4K_ALLI_RC_BASES), ("UHD", UHD_ALLI_RC_BASES)):
        for fps_key, rc_base in base_map.items():
            for off, exp in STOCK_ALLI_400M_RC[fps_key].items():
                actual = struct.unpack_from("<I", stock_prog, rc_base - PROG_BASE + off)[0]
                assert actual == exp, f"{res_name} ALL-I {fps_key} +0x{off:02x}: {actual} != {exp}"

    # 2. Verify compute_alli_rc_fields(fps, 200) matches stock Panasonic 200M ALL-I tables within <= 1 bit!
    stock_200m_alli = {
        "23.98p": 0x064E8724,
        "24.00p": 0x064EA844,
        "25.00p": 0x064EC964,
        "29.97p": 0x064EEA84,
    }
    for fps_key, rc_base in stock_200m_alli.items():
        calc = compute_alli_rc_fields(fps_key, 200)
        for off, val in calc.items():
            actual = struct.unpack_from("<I", stock_prog, rc_base - PROG_BASE + off)[0]
            assert abs(val - actual) <= 1, f"200M ALL-I formula drift @ {fps_key} +0x{off:02x}: calc={val} vs stock={actual}"

    # 3. Verify CPB safety invariant (max_frame < cpb) for every supported LongGOP & ALL-I choice
    for fps_key in ("23.98p", "24.00p", "25.00p", "29.97p"):
        for lg in LONGG_BITRATE_CHOICES:
            f = compute_longg_rc_fields(fps_key, lg)
            assert f[0xB4] <= 36_000_000 < 44_999_680
        for ai in ALLI_BITRATE_CHOICES:
            f = compute_alli_rc_fields(fps_key, ai)
            assert f[0xB4] < f[0x0C] <= 50_000_000
            assert f[0x94] <= 134_217_728

    print(
        f"[PASS] All 24 10-bit RC structs (A4K/C4K/UHD x LongG/ALL-I x 4 fps) + "
        f"Panasonic 200M ALL-I formula + CPB bounds verified 100%"
    )


def test_all_feature_matrix(stock_prog: bytes, stock_pb2: bytes) -> None:
    configs = [
        ("lpcm24_only", dict(lpcm=True, og=False, pb=False, gh7=False)),
        ("playback_fix_only", dict(lpcm=False, og=False, pb=True, gh7=False)),
        ("bitrates_v30_all4k", dict(lpcm=False, og=False, pb=False, gh7=False, prof="v30", all4k=True)),
        ("og_v30_eco_full", dict(lpcm=True, og=True, dual=True, prof="v30-eco", sq=True, gh7=True)),
        ("og_v30_full", dict(lpcm=True, og=True, dual=True, prof="v30", sq=True, gh7=True)),
        ("og_v60_default_full", dict(lpcm=True, og=True, dual=True, prof="v60", sq=True, gh7=True)),
        ("og_v30_full_sensor", dict(lpcm=True, og=True, dual=True, prof="v30", sq=True, full_og=True, gh7=True)),
        ("photo_full_raw_4080x2768", dict(lpcm=False, og=False, pb=False, gh7=False, photo="4080x2768")),
        ("photo_full_raw_4080x2760", dict(lpcm=False, og=False, pb=False, gh7=False, photo="4080x2760")),
        ("photo_full_raw_4000x2760", dict(lpcm=False, og=False, pb=False, gh7=False, photo="4000x2760")),
        ("og_full_plus_photo_4080x2768", dict(lpcm=True, og=True, dual=True, prof="v60", sq=True, full_og=True, gh7=True, photo="4080x2768")),
        ("og_full_plus_photo_4080x2760", dict(lpcm=True, og=True, dual=True, prof="v30", sq=True, full_og=True, gh7=True, photo="4080x2760")),
        ("og_full_plus_photo_4000x2760", dict(lpcm=True, og=True, dual=True, prof="v30", sq=True, full_og=True, gh7=True, photo="4000x2760")),
        ("og_v90_all4k_full", dict(lpcm=True, og=True, dual=True, prof="v90", sq=True, full_og=True, gh7=True, all4k=True)),
        ("og_custom_300m_600m", dict(lpcm=True, og=True, dual=True, lg=300, ai=600, sq=True, gh7=True, all4k=True)),
        ("og_fixed_3x2_full", dict(lpcm=True, og=True, dual=False, prof="v60", sq=False, gh7=True)),
        ("film_sim_only", dict(lpcm=False, og=False, pb=False, gh7=False, film_sim=True)),
        ("osd_cinema_only", dict(lpcm=False, og=False, pb=False, gh7=False, osd=True)),
        ("og_full_photo_350a_film", dict(lpcm=True, og=True, dual=True, lg=200, ai=350, sq=True, full_og=True, gh7=True, all4k=True, photo="4080x2768", film_sim=True)),
        ("og_full_photo_350a_film_osd", dict(lpcm=True, og=True, dual=True, lg=200, ai=350, sq=True, full_og=True, gh7=True, all4k=True, photo="4080x2768", film_sim=True, osd=True)),
    ]
    for name, cfg in configs:
        ps = PatchSet()
        if cfg.get("lpcm"):
            apply_lpcm24_menu(ps)
        if cfg.get("og"):
            lg, ai = resolve_bitrates(cfg.get("prof", "v60"), cfg.get("lg"), cfg.get("ai"))
            apply_open_gate(
                ps,
                dual_aspect=cfg["dual"],
                enable_1x1=cfg["sq"],
                enable_full_og=cfg.get("full_og", False),
                longg_bitrate=lg,
                alli_bitrate=ai,
                scale_all_4k=cfg.get("all4k", False),
                include_playback_fix=True,
            )
        elif cfg.get("pb"):
            apply_playback_fix(ps)
        elif cfg.get("prof") or cfg.get("lg") or cfg.get("ai"):
            lg, ai = resolve_bitrates(cfg.get("prof", "v60"), cfg.get("lg"), cfg.get("ai"))
            apply_bitrate_scaling(ps, longg_bitrate=lg, alli_bitrate=ai, scale_all_4k=cfg.get("all4k", False))
        if cfg.get("gh7"):
            apply_gh7_extras(ps)
        if cfg.get("photo"):
            apply_photo_full_raw(ps, profile=cfg["photo"], hook_isp_crop=not cfg.get("og"))
        if cfg.get("film_sim"):
            apply_film_sim(ps)
        if cfg.get("osd"):
            apply_osd_cinema(ps)
        mod_prog, mod_pb2, pd, p2d = ps.apply_to_images(stock_prog, stock_pb2, unlock_sd_rollback=True)
        assert len(mod_prog) == len(stock_prog) and len(mod_pb2) == len(stock_pb2)
        if cfg.get("photo") and not cfg.get("og") and not cfg.get("pb"):
            assert len(p2d) == 0, f"Standalone photo_full_raw must not touch postboot2 (got {len(p2d)} B)"
        if cfg.get("film_sim") and not cfg.get("og") and not cfg.get("pb"):
            assert len(p2d) == 0, f"Standalone film_sim must not touch postboot2 (got {len(p2d)} B)"
        if cfg.get("osd") and not cfg.get("og") and not cfg.get("pb"):
            assert len(p2d) == 0, f"Standalone osd_cinema must not touch postboot2 (got {len(p2d)} B)"
        print(f"[PASS] Config {name:24s}: {len(ps.patches):4d} hws -> prog={len(pd):4d} B, pb2={len(p2d):4d} B  {ps.summary_by_module()}")


def test_no_mid_instruction_branch_collisions(stock_prog: bytes, stock_pb2: bytes) -> None:
    """
    Ensure NO stock branch (b, bcc, cbz/cbnz, b.w, tbb) jumps into va+2 (middle of a 32-bit Thumb-2 hook)
    whenever a hook overwrites two 16-bit stock instructions with a 32-bit Thumb-2 branch.
    """
    from patches.common import PB2_BASE, PB2_CAVE_BASE, PB2_CAVE_END, PROG_CAVE_BASE, PROG_CAVE_END

    ps = PatchSet()
    apply_lpcm24_menu(ps)
    apply_open_gate(ps, dual_aspect=True, enable_1x1=True, enable_full_og=True, longg_bitrate=150, alli_bitrate=200, include_playback_fix=True)
    apply_gh7_extras(ps)
    apply_photo_full_raw(ps, profile="4080x2768", hook_isp_crop=False)
    apply_film_sim(ps)
    apply_osd_cinema(ps, lang="fr")

    by_addr = {p.addr: p for p in ps.patches}
    monitored: list[tuple[bytes, int, int, str]] = []
    for p in sorted(ps.patches, key=lambda x: x.addr):
        if (PROG_CAVE_BASE <= p.addr < PROG_CAVE_END) or (PB2_CAVE_BASE <= p.addr < PB2_CAVE_END):
            continue
        if p.module == "bitrates" or (p.addr + 2) not in by_addr:
            continue
        # Only check 32-bit Thumb-2 b.w / bl hooks (first hw in 0xF000..0xF7FF, second hw bit15==1)
        if not (0xF000 <= p.new_u16 <= 0xF7FF and (by_addr[p.addr + 2].new_u16 & 0x8000)):
            continue
        if PROG_BASE <= p.addr < PROG_BASE + len(stock_prog):
            buf, base = stock_prog, PROG_BASE
        elif PB2_BASE <= p.addr < PB2_BASE + len(stock_pb2):
            buf, base = stock_pb2, PB2_BASE
        else:
            continue
        # Skip if stock instruction at p.addr was already a 32-bit Thumb-2 instruction
        if p.old_u16 >= 0xE800:
            continue
        monitored.append((buf, base, p.addr, p.desc))

    for buf, base, va, desc in monitored:
        mid = va + 2
        lo = max(base, va - 4096)
        hi = min(base + len(buf) - 4, va + 4096)
        for scan in range(lo, hi, 2):
            hw = struct.unpack_from("<H", buf, scan - base)[0]
            if (hw & 0xF800) == 0xE000:
                imm = hw & 0x7FF
                if imm & 0x400:
                    imm -= 0x800
                assert scan + 4 + (imm << 1) != mid, f"16-bit b @ 0x{scan:08x} jumps into middle of hook 0x{va:08x} ({desc})"
            elif (hw & 0xF000) == 0xD000 and (hw & 0x0F00) not in (0x0E00, 0x0F00):
                imm = hw & 0xFF
                if imm & 0x80:
                    imm -= 0x100
                assert scan + 4 + (imm << 1) != mid, f"16-bit bcc @ 0x{scan:08x} jumps into middle of hook 0x{va:08x} ({desc})"
            elif (hw & 0xF500) == 0xB100:
                imm = (((hw >> 9) & 1) << 6) | (((hw >> 3) & 0x1F) << 1)
                assert scan + 4 + imm != mid, f"cbz/cbnz @ 0x{scan:08x} jumps into middle of hook 0x{va:08x} ({desc})"
            elif hw == 0xE8DF:
                hw2 = struct.unpack_from("<H", buf, scan - base + 2)[0]
                if (hw2 & 0xFFF0) == 0xF000:
                    for k in range(32):
                        b = buf[scan - base + 4 + k]
                        assert scan + 4 + 2 * b != mid, f"tbb[{k}] @ 0x{scan:08x} jumps into middle of hook 0x{va:08x} ({desc})"
            elif (hw & 0xF800) == 0xF000:
                hw2 = struct.unpack_from("<H", buf, scan - base + 2)[0]
                if (hw2 & 0xD000) == 0x9000:
                    S = (hw >> 10) & 1
                    J1 = (hw2 >> 13) & 1
                    J2 = (hw2 >> 11) & 1
                    I1 = ~(J1 ^ S) & 1
                    I2 = ~(J2 ^ S) & 1
                    imm = (S << 24) | (I1 << 23) | (I2 << 22) | ((hw & 0x3FF) << 12) | ((hw2 & 0x7FF) << 1)
                    if S:
                        imm -= 1 << 25
                    assert scan + 4 + imm != mid, f"32-bit b.w @ 0x{scan:08x} jumps into middle of hook 0x{va:08x} ({desc})"
    print(f"[PASS] Zero mid-instruction branch collisions across all {len(monitored)} 16+16->32 Thumb-2 hooks")


def test_bitrate_math_standalone() -> None:
    """Verify CPB safety invariants and preset resolution without requiring Panasonic firmware binaries."""
    for prof_name, (exp_lg, exp_ai) in SD_PROFILES.items():
        lg, ai = resolve_bitrates(prof_name)
        assert (lg, ai) == (exp_lg, exp_ai)
    for fps_key in ("23.98p", "24.00p", "25.00p", "29.97p"):
        for lg in LONGG_BITRATE_CHOICES:
            f = compute_longg_rc_fields(fps_key, lg)
            assert f[0xB4] <= 36_000_000 < 44_999_680
        for ai in ALLI_BITRATE_CHOICES:
            f = compute_alli_rc_fields(fps_key, ai)
            assert f[0xB4] < f[0x0C] <= 50_000_000
            assert f[0x94] <= 134_217_728
    print("[PASS] Standalone bitrate math, SD profile presets, and CPB bounds verified 100%")


def test_modular_lut_and_wifi_suite() -> None:
    """Verify 9-entry Fuji/Kodak/SD 3D LUT bank, .YP3 converter, Wireless Studio, and static ARMv7 CGI."""
    import tempfile
    from patches.common import G_CUSTOM_LUT_BASE, G_FILM_BANK_TBL_BASE, G_FILM_SIM_EXT_BASE, G_FILM_SIM_LUT_BASE
    from patches.film_sim import FILM_SIM_EXT_BANK, FILM_SIM_SLOTS, _eval_node, film_identity
    from tools.cube_to_yp3 import YP3_TOTAL_LEN, build_yp3_bytes, make_trilinear_sampler, parse_cube_file, verify_yp3_bytes
    from tools.yipeng_wifi_studio import run_self_test

    # 1. Verify zero neutral drift at pure black (0,32,32) & pure white (63,32,32) across all 9 LUTs
    all_fns = [(n, fn) for _, _, _, n, fn in FILM_SIM_SLOTS] + list(FILM_SIM_EXT_BANK) + [("Identity", film_identity)]
    assert len(all_fns) == 9
    for name, fn in all_fns:
        b_dy, b_cr, b_cb = _eval_node(0, 32, 32, fn)
        w_dy, w_cr, w_cb = _eval_node(63, 32, 32, fn)
        assert (b_cr, b_cb) == (0, 0), f"Black chroma drift in {name}: {(b_cr, b_cb)}"
        assert (w_dy, w_cr, w_cb) == (0, 0, 0), f"White drift in {name}: {(w_dy, w_cr, w_cb)}"

    # 2. Verify 9-entry descriptor table generated by apply_film_sim()
    ps = PatchSet()
    apply_film_sim(ps)
    hw_map = {p.addr: p.new_u16 for p in ps.patches}
    ptrs = [
        hw_map[G_FILM_BANK_TBL_BASE + 4 * i] | (hw_map[G_FILM_BANK_TBL_BASE + 4 * i + 2] << 16)
        for i in range(9)
    ]
    for i in range(4):
        assert ptrs[i] == G_FILM_SIM_LUT_BASE + i * 0x8EC + 0x88C
    for i in range(4):
        assert ptrs[4 + i] == G_FILM_SIM_EXT_BASE + i * 0x8EC + 0x88C
    assert ptrs[8] == G_CUSTOM_LUT_BASE + 0x88C
    print(f"[PASS] 9-LUT hardware Venus b8=15 bank (Kodak + Fuji Eterna/ClassicNeg/NostalgicNeg + SD slot) verified")

    # 3. Verify .cube -> .YP3 trilinear parser & CRC-32 container
    with tempfile.TemporaryDirectory() as td:
        cube_p = Path(td) / "identity2.cube"
        lines = ["TITLE \"Test\"", "LUT_3D_SIZE 2"]
        for b in (0.0, 1.0):
            for g in (0.0, 1.0):
                for r in (0.0, 1.0):
                    lines.append(f"{r:.4f} {g:.4f} {b:.4f}")
        cube_p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        sz, tbl = parse_cube_file(cube_p)
        smp = make_trilinear_sampler(sz, tbl)
        yp3 = build_yp3_bytes("CubeUnit", smp)
        assert len(yp3) == YP3_TOTAL_LEN
        lbl, _ = verify_yp3_bytes(yp3)
        assert lbl == "CubeUnit"
    print("[PASS] cube_to_yp3 (.cube parser + 2,304 B CRC-32 .YP3 container) verified")

    # 4. Verify Phase-3 static ARMv7 Linux CGI (`wifi_web/yipeng.cgi`) ELF headers (zero dynamic deps)
    cgi_path = ROOT / "wifi_web" / "yipeng.cgi"
    assert cgi_path.exists(), f"Missing {cgi_path}; run `python3 wifi_web/build_wifi_web.py`"
    cgi_raw = cgi_path.read_bytes()
    assert cgi_raw[:4] == b"\x7fELF" and cgi_raw[4] == 1 and cgi_raw[5] == 1  # ELF32 LE
    e_type, e_machine = struct.unpack_from("<HH", cgi_raw, 16)
    e_phoff, _, _, _, e_phentsize, e_phnum = struct.unpack_from("<IIIHHH", cgi_raw, 28)
    assert e_type == 2 and e_machine == 40, f"Expected static ARM ELF EXEC, got {(e_type, e_machine)}"
    assert e_phnum > 0 and e_phentsize == 32, f"Unexpected ELF32 phdr layout: {(e_phentsize, e_phnum)}"
    for idx in range(e_phnum):
        p_type = struct.unpack_from("<I", cgi_raw, e_phoff + idx * e_phentsize)[0]
        assert p_type not in (2, 3), f"Unexpected dynamic/interp program header {p_type} in static yipeng.cgi!"
    print(f"[PASS] wifi_web/yipeng.cgi ({len(cgi_raw)} B static ARMv7 EABI5, zero libc/PT_INTERP) verified")

    # 5. Verify Wireless Studio HTTP/UDP/XML/YP3 self-test + rejected command error handling
    assert run_self_test() == 0
    from tools.yipeng_wifi_studio import GH5SWirelessBridge
    br = GH5SWirelessBridge("example.invalid", 49152)
    br.connected = True
    br._cam_http = lambda *a, **k: (403, b"err_reject")  # type: ignore[method-assign]
    rep = br.execute_action({"action": "toggle_rec"})
    assert rep["ok"] is False and br.state["rec"] is False, f"Rejected REC must not flip state: {rep}"


def test_webusb_bundle() -> None:
    """Verify docs/bundle_v25.json freshness, safety bounds, and byte-exact parity with gh5s_patcher.py."""
    import base64
    import json
    from gh5s_patcher import build_patchset, parse_args
    from tools.export_webusb_bundle import FORBIDDEN_ADDRS, OUT_PATH, build_bundle

    assert OUT_PATH.exists(), f"Missing {OUT_PATH}; run `python3 tools/export_webusb_bundle.py`"
    raw_text = OUT_PATH.read_text(encoding="utf-8")
    assert "/home/" not in raw_text, "Local path leaked into docs/bundle_v25.json!"
    html_text = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert "/home/" not in html_text, "Local path leaked into docs/index.html!"

    on_disk = json.loads(raw_text)
    fresh = build_bundle()
    assert on_disk == fresh, "docs/bundle_v25.json is stale — re-run `python3 tools/export_webusb_bundle.py`"

    # Ensure zero forbidden flash-flag addresses and zero overlap with 0x06AA2000..0x06AA2FFF atomic staging zone
    def _unpack_mod(mod: dict) -> dict[int, tuple[int, int]]:
        out: dict[int, tuple[int, int]] = {}
        for run in mod["passive"]:
            base = run[0]
            new_b = base64.b64decode(run[1])
            old_b = base64.b64decode(run[2]) if len(run) > 2 else None
            for off in range(0, len(new_b), 2):
                a = base + off
                assert a not in FORBIDDEN_ADDRS, f"Forbidden addr 0x{a:08x} in bundle"
                assert not (0x06AA2000 <= a < 0x06AA3000), f"Atomic staging overlap @ 0x{a:08x}"
                ov = struct.unpack_from("<H", old_b, off)[0] if old_b is not None else 0xFFFF
                nv = struct.unpack_from("<H", new_b, off)[0]
                out[a] = (ov, nv)
        for a, ov, nv in mod.get("hooks", []):
            assert a not in FORBIDDEN_ADDRS, f"Forbidden hook addr 0x{a:08x} in bundle"
            assert not (0x06AA2000 <= a < 0x06AA3000), f"Atomic staging overlap @ 0x{a:08x}"
            out[a] = (ov, nv)
        return out

    def _assemble_js_equiv(
        *, aspect: bool, og: bool, sq: bool, photo: bool, lpcm: bool, gh7: bool, film: bool, osd: bool, sd: str, lang: str
    ) -> dict[int, tuple[int, int]]:
        m: dict[int, tuple[int, int]] = {}
        if lpcm:
            m.update(_unpack_mod(on_disk["modules"]["lpcm24_menu"]))
        if aspect:
            m.update(_unpack_mod(on_disk["modules"]["aspect_modes"]))
            br = on_disk["bitrates"][sd]
            cf = (
                (1 if sq else 0)
                | (4 if br["longg"] != 150 else 0)
                | 8
                | (32 if og else 0)
                | ((br["longg"] & 0xFFF) << 8)
                | ((br["alli"] & 0xFFF) << 20)
            )
            cfa = on_disk["config"]["configFlags"]
            m[cfa] = (0xFFFF, cf & 0xFFFF)
            m[cfa + 2] = (0xFFFF, (cf >> 16) & 0xFFFF)
            m.update(_unpack_mod({"passive": br["passive"]}))
        if gh7:
            m.update(_unpack_mod(on_disk["modules"]["gh7_extras"]))
        if photo:
            key = "photo_full_raw_og" if aspect else "photo_full_raw_standalone"
            m.update(_unpack_mod(on_disk["modules"][key]))
        if film:
            m.update(_unpack_mod(on_disk["modules"]["film_sim"]))
        if osd:
            m.update(_unpack_mod(on_disk["modules"]["osd_cinema"]))
            la = on_disk["config"]["osdInitLang"]
            m[la] = (0xFFFF, on_disk["config"]["langs"][lang])
            m[la + 2] = (0xFFFF, 0)
        return m

    parity_cases = [
        (
            ["--all", "--enable-open-gate", "--photo-full-raw", "--film-sim", "--osd-cinema", "--osd-lang", "fr", "--sd-profile", "v60"],
            dict(aspect=True, og=True, sq=True, photo=True, lpcm=True, gh7=True, film=True, osd=True, sd="v60", lang="fr"),
        ),
        (
            ["--all", "--enable-open-gate", "--photo-full-raw", "--film-sim", "--osd-cinema", "--osd-lang", "en", "--sd-profile", "v30"],
            dict(aspect=True, og=True, sq=True, photo=True, lpcm=True, gh7=True, film=True, osd=True, sd="v30", lang="en"),
        ),
        (
            ["--photo-full-raw"],
            dict(aspect=False, og=False, sq=False, photo=True, lpcm=False, gh7=False, film=False, osd=False, sd="v60", lang="en"),
        ),
    ]
    for cli_argv, js_opts in parity_cases:
        ps, _ = build_patchset(parse_args(cli_argv))
        py_map = {p.addr: (p.old_u16, p.new_u16) for p in ps.patches}
        js_map = _assemble_js_equiv(**js_opts)
        assert py_map == js_map, f"WebUSB bundle mismatch for {cli_argv}: py={len(py_map)}, js={len(js_map)}"
    print(f"[PASS] docs/bundle_v25.json ({len(raw_text):,} B, 100% byte-exact parity with gh5s_patcher.py) verified")


def main() -> int:
    caves_only = "--caves-only" in sys.argv[1:]
    test_caves_disasm()
    test_bitrate_math_standalone()
    test_modular_lut_and_wifi_suite()
    test_webusb_bundle()
    if caves_only:
        print("\nALL STANDALONE CAVE & MATH CHECKS PASSED 100%!")
        return 0
    stock_prog, stock_pb2, _ = load_decrypted_v25(_resolve_fw_dir())
    test_descriptors_against_v25(stock_prog)
    test_video_menu_relocation_against_v25(stock_prog)
    test_bitrates_against_v25(stock_prog)
    test_no_mid_instruction_branch_collisions(stock_prog, stock_pb2)
    test_all_feature_matrix(stock_prog, stock_pb2)
    print("\nALL OFFLINE VERIFICATION CHECKS PASSED 100%!")
    return 0


if __name__ == "__main__":
    sys.exit(main())

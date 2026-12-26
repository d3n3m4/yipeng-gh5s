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
    G_ISP_ORGANIC_CODE_BASE,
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
from patches.isp_organic import ISP_ORGANIC_MODES, apply_isp_organic, build_isp_organic_cave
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
from tools.persistent_builder import (
    BOOT_HOOK_STOCK_W0,
    BOOT_HOOK_STOCK_W1,
    BOOT_HOOK_VA,
    FLASH_CHUNK_MAX,
    FLASH_HELPER_CODE_VA,
    FLASH_SECTOR_SIZE,
    FLASH_STAGE_RB_VA,
    FLASH_STAGE_SRC_VA,
    LOAD_MAGIC,
    PASSIVE_LEN_ZERO_BIT,
    PB3_MAGIC,
    PB3_RAM_BASE,
    PB3_SIZE,
    PB4_LOADER_VA,
    PB4_MAGIC,
    PB4_OFF_LOADER,
    PB4_OFF_META,
    PB4_OFF_TABLES,
    PB4_OFF_TRAMPOLINE,
    PB4_RAM_BASE,
    PB4_SIZE,
    build_flash_op80_helper,
    build_pb4_boot_loader,
    build_persistent_images,
    djb2_xor_words,
    make_stock_pb3_sector0,
    make_stock_pb4_sector0,
)
from tools.ram_deployer import ATOMIC_CODE_VA, STUB_ADDR, build_atomic_hook_installer
from tools.raw_video_probe import (
    BENCH_CAVE_VA,
    BENCH_CTRL_VA,
    FN_STOCK_UI_DISPATCH,
    FN_VFE_COMMIT_WRAPPER,
    RAW_DRAM_PA_MIN,
    TASK240_HOOK_VA,
    VFE_CMP12_BURST_WH,
    VFE_CMP12_FRAME_BYTES,
    VFE_CMP12_PITCH,
    VFE_CMP12_STRIDE_128,
    VFE_CMP12_STRIDE_PX,
    VFE_RAW_FRAME_BYTES,
    VFE_RAW_H,
    VFE_RAW_PITCH,
    VFE_RAW_W,
    VFE_SHADOW_CTRL_CMP12_ON,
    VSYNC_CAVE_VA,
    VSYNC_CTRL_VA,
    VSYNC_HOOK_STOCK_U32,
    VSYNC_HOOK_VA,
    YPR_CODEC_PANA_CMP_V6,
    YPR_FLUSH_CHUNK_BYTES,
    YPR_V2_DATA_OFFSET,
    build_sd_bench_cave,
    build_vsync_capture_cave,
    build_ypr_flush_cave,
    decode_thumb_bl_target,
    pack_ypr_header_raw,
    unpack_c7_12b_rows_py,
    unpack_cmp_v6_12b_rows_py,
    validate_cold_free_dram_range,
    verify_bayer_c7_12b_slice,
    verify_bayer_cmp12_slice,
)
from tools.ypr2dng import (
    CODEC_NOCMP_C7,
    CODEC_PANA_CMP_V6,
    YPR_FRM_FMT,
    RawFrameMeta,
    decode_bayer_frame,
    iter_ypr_frames,
    pack_cmp_v6_12b,
    pack_nocmp_c7,
    pack_ypr_header,
    unpack_cmp_v6_12b,
    write_cinemadng_frame,
)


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

    # 5b. Live Venus Engine ISP Digital Sharpness & Forced NR hardware bypass hook (pure Thumb-2)
    isp_code, isp_labels = build_isp_organic_cave(G_ISP_ORGANIC_CODE_BASE)
    isp_lines = disasm_bytes(isp_code, "thumbv7a")
    _assert_8b_stack_aligned(isp_lines, "isp_organic")
    print(f"[PASS] isp_organic cave: {len(isp_code)} B, {len(isp_lines)} Thumb-2 insns (strict 8B aligned), labels={sorted(isp_labels)}")

    # 6. Yi Peng Cinema OS freestanding binary entry vector & 5-language patchset check
    from patches.osd_cinema import (
        OSD_FONTS_MAX_SIZE,
        OSD_FONTS_VA,
        OSD_LANG_CODES,
        OSD_RAW_REC_CODE_VA,
        OSD_RAW_REC_MAX_SIZE,
        OSD_VSYNC_CAVE_VA,
        OSD_VSYNC_CTRL_VA,
        OSD_VSYNC_HOOK_VA,
        OSD_VSYNC_STOCK_BL,
        OSD_WIFI_CODE_VA,
        OSD_WIFI_LENS_HOOK_VA,
        OSD_WIFI_LENS_STOCK_BL,
        OSD_WIFI_MAX_SIZE,
        OSD_WIFI_SET_HOOK_VA,
        OSD_WIFI_SET_STOCK_BL,
        build_osd_vsync_ring_cave,
        load_osd_binary,
        load_osd_fonts_binary,
        load_osd_raw_rec_binary,
        load_osd_wifi_binary,
    )
    osd_raw = load_osd_binary()
    assert len(osd_raw) <= PB3_SIZE - 0x20, f"osd_cinema.bin ({len(osd_raw)} B) exceeds single-partition postboot3 limit ({PB3_SIZE - 0x20} B)!"
    osd_fonts = load_osd_fonts_binary()
    assert 16 <= len(osd_fonts) <= OSD_FONTS_MAX_SIZE
    assert OSD_FONTS_VA >= 0x06ACA400 and OSD_FONTS_VA + len(osd_fonts) <= OSD_WIFI_CODE_VA, "osd_fonts.bin overlaps Wi-Fi bridge!"
    osd_entry_lines = disasm_bytes(osd_raw[:20], "thumbv7a")
    assert len(osd_entry_lines) == 5 and all(ln.startswith("b.w") for ln in osd_entry_lines), f"Bad OSD entry vector: {osd_entry_lines}"

    # 6c. Always-On Bidirectional Wi-Fi RTOS Bridge (postboot4 @ 0x06AD5000..0x06AD5FFF)
    osd_wifi = load_osd_wifi_binary()
    assert len(osd_wifi) <= OSD_WIFI_MAX_SIZE
    assert len(OSD_WIFI_SET_STOCK_BL) == 4 and len(OSD_WIFI_LENS_STOCK_BL) == 4
    wifi_entry_lines = disasm_bytes(osd_wifi[:8], "thumbv7a")
    assert len(wifi_entry_lines) == 2 and all(ln.startswith("b.w") for ln in wifi_entry_lines), (
        f"Bad osd_wifi_bridge entry vector: {wifi_entry_lines}"
    )

    # 6b. Autonomous FHD 12-bit RAW Video engine (postboot4 @ 0x06AC6000..0x06AC7BFF below OsdHist)
    osd_vsync_cave = build_osd_vsync_ring_cave()
    assert OSD_VSYNC_CAVE_VA + len(osd_vsync_cave) <= OSD_VSYNC_CTRL_VA
    assert (OSD_VSYNC_HOOK_VA & 3) == 0 and len(OSD_VSYNC_STOCK_BL) == 4
    osd_vsync_lines = disasm_bytes(osd_vsync_cave, "thumbv7a")
    assert not any(ln.startswith(("push", "pop")) for ln in osd_vsync_lines), f"OSD VSync cave touches stack: {osd_vsync_lines}"
    assert not any(ln.startswith(("bl\t", "blx")) for ln in osd_vsync_lines), f"OSD VSync cave calls RTOS/FS: {osd_vsync_lines}"
    assert any("ldrd" in ln and "#8" in ln for ln in osd_vsync_lines), f"OSD VSync cave missing 8B-aligned ldrd: {osd_vsync_lines}"
    osd_vsync_real = [ln for ln in osd_vsync_lines if ln != "nop"]
    assert osd_vsync_real[-1].startswith("b.w\t"), f"OSD VSync cave must tail-call via b.w: {osd_vsync_real[-1]}"

    osd_raw_rec = load_osd_raw_rec_binary()
    assert len(osd_raw_rec) <= OSD_RAW_REC_MAX_SIZE
    assert OSD_RAW_REC_CODE_VA + len(osd_raw_rec) <= 0x06AC7C00, "osd_raw_rec.bin overlaps OsdHist (0x06AC7C00)!"
    raw_rec_entry_lines = disasm_bytes(osd_raw_rec[:20], "thumbv7a")
    assert len(raw_rec_entry_lines) == 5 and all(ln.startswith("b.w") for ln in raw_rec_entry_lines), (
        f"Bad osd_raw_rec entry vector: {raw_rec_entry_lines}"
    )

    for lc in OSD_LANG_CODES:
        ps_l = PatchSet()
        apply_osd_cinema(ps_l, lang=lc)
    print(
        f"[PASS] osd_cinema.bin ({len(osd_raw)} B) + osd_fonts.bin ({len(osd_fonts)} B @ 0x{OSD_FONTS_VA:08x}) + "
        f"RAW engine ({len(osd_vsync_cave)} B VSync cave + {len(osd_raw_rec)} B @ 0x{OSD_RAW_REC_CODE_VA:08x}) + "
        f"Wi-Fi RTOS bridge ({len(osd_wifi)} B @ 0x{OSD_WIFI_CODE_VA:08x}) + all {len(OSD_LANG_CODES)} languages verified"
    )

    # 7. Atomic IRQ-disabled RAM hook installer + op80 trampoline
    stub_atomic, atomic_code = build_atomic_hook_installer()
    stub_lines = disasm_bytes(stub_atomic, "thumbv7a")
    atom_lines = disasm_bytes(atomic_code, "thumbv7a")
    _assert_8b_stack_aligned(stub_lines, "ram_stub_atomic")
    _assert_8b_stack_aligned(atom_lines, "ram_atomic_installer")
    assert any("CPSR_c" in ln for ln in atom_lines), "Missing CPSR_c IRQ guard in atomic installer!"
    print(f"[PASS] ram_deployer atomic installer: {len(stub_atomic)} B stub @ 0x{STUB_ADDR:08x} + {len(atomic_code)} B @ 0x{ATOMIC_CODE_VA:08x} ({len(atom_lines)} Thumb-2 insns)")

    # 8. Always-On postboot4 cold-boot loader & bounds-checked op80 flash helper
    pb4_ldr = build_pb4_boot_loader()
    pb4_ldr_lines = disasm_bytes(pb4_ldr[:-4], "thumbv7a")  # last 4B is literal BOOT_HOOK_VA|1
    _assert_8b_stack_aligned(pb4_ldr_lines, "pb4_boot_loader")
    assert any("CPSR_c" in ln for ln in pb4_ldr_lines), "Missing CPSR_c IRQ guard in PB4_LOADER!"
    assert pb4_ldr_lines[-1].startswith("ldr.w\tpc"), f"Expected ldr.w pc return tail, got {pb4_ldr_lines[-1]}"
    assert struct.unpack_from("<I", pb4_ldr, len(pb4_ldr) - 4)[0] == (BOOT_HOOK_VA | 1)

    fl_stub, fl_helper = build_flash_op80_helper()
    fl_stub_lines = disasm_bytes(fl_stub, "thumbv7a")
    fl_hlp_lines = disasm_bytes(fl_helper, "thumbv7a")
    _assert_8b_stack_aligned(fl_stub_lines, "flash_op80_stub")
    _assert_8b_stack_aligned(fl_hlp_lines, "flash_op80_helper")
    print(
        f"[PASS] persistent_builder: PB4_LOADER {len(pb4_ldr)} B @ 0x{PB4_LOADER_VA:08x} ({len(pb4_ldr_lines)} insns) + "
        f"FLASH_HELPER {len(fl_helper)} B @ 0x{FLASH_HELPER_CODE_VA:08x} ({len(fl_hlp_lines)} insns)"
    )

    # 9. Phase-1 RAW Video Task-240 Dual-UHS-II benchmark cave (pure Thumb-2, strict 8B stack alignment)
    from patches.asm import thumb_bl
    for tgt in (FN_STOCK_UI_DISPATCH, 0x06AA6004):
        hw0, hw1 = struct.unpack("<HH", thumb_bl(TASK240_HOOK_VA, tgt))
        assert decode_thumb_bl_target(TASK240_HOOK_VA, hw0, hw1) == tgt
    sd_bench_cave = build_sd_bench_cave(FN_STOCK_UI_DISPATCH)
    assert BENCH_CAVE_VA + len(sd_bench_cave) <= BENCH_CTRL_VA
    sd_bench_lines = disasm_bytes(sd_bench_cave, "thumbv7a")
    _assert_8b_stack_aligned(sd_bench_lines, "raw_video_sd_bench_cave")
    for ln in sd_bench_lines:
        if ln.startswith(("sub\tsp,", "add\tsp,")):
            imm_sp = int(ln.split("#", 1)[1], 0)
            assert imm_sp % 8 == 0, f"Unaligned SP adjust in raw_video_sd_bench_cave: {ln}"
    print(f"[PASS] raw_video_probe Dual-SD cave: {len(sd_bench_cave)} B @ 0x{BENCH_CAVE_VA:08x} ({len(sd_bench_lines)} Thumb-2 insns, strict 8B aligned)")

    # 9b. Hardware VFE VSync capture cave (Voie 1: 4B-aligned 0x0623DC38 hook, < 25 insns, zero stack/RTOS)
    assert (VSYNC_HOOK_VA & 3) == 0, f"VSYNC_HOOK_VA must be 4B-aligned: 0x{VSYNC_HOOK_VA:08x}"
    assert decode_thumb_bl_target(VSYNC_HOOK_VA, VSYNC_HOOK_STOCK_U32 & 0xFFFF, VSYNC_HOOK_STOCK_U32 >> 16) == FN_VFE_COMMIT_WRAPPER
    vsync_cave = build_vsync_capture_cave()
    assert VSYNC_CAVE_VA + len(vsync_cave) <= VSYNC_CTRL_VA
    vsync_lines = disasm_bytes(vsync_cave, "thumbv7a")
    assert len(vsync_lines) < 25, f"VSync cave exceeds 25-insn hard cap: {len(vsync_lines)} insns"
    assert not any(ln.startswith(("push", "pop")) for ln in vsync_lines), f"VSync cave must not touch stack: {vsync_lines}"
    assert not any(ln.startswith(("bl\t", "blx")) for ln in vsync_lines), f"VSync cave must not call RTOS/FS: {vsync_lines}"
    assert any("ldrd" in ln and "#8" in ln for ln in vsync_lines), f"VSync cave must load 8B-aligned cur_pa/frame_bytes via ldrd: {vsync_lines}"
    assert vsync_lines[-1].startswith("b.w\t"), f"VSync cave must tail-call via b.w: {vsync_lines[-1]}"
    print(f"[PASS] raw_video_probe VSync VFE cave: {len(vsync_cave)} B @ 0x{VSYNC_CAVE_VA:08x} ({len(vsync_lines)} Thumb-2 insns < 25, 0 stack, 0 RTOS, dynamic pitch)")

    # 9c. Task-240 .YPR 8 MiB AU stream flush cave (strict 8B stack aligned across all helpers)
    ypr_cave = build_ypr_flush_cave(FN_STOCK_UI_DISPATCH)
    assert BENCH_CAVE_VA + len(ypr_cave) <= BENCH_CTRL_VA
    ypr_lines = disasm_bytes(ypr_cave, "thumbv7a")
    _assert_8b_stack_aligned(ypr_lines, "raw_video_ypr_flush_cave")
    for ln in ypr_lines:
        if ln.startswith(("sub\tsp,", "add\tsp,")):
            imm_sp = int(ln.split("#", 1)[1], 0)
            assert imm_sp % 8 == 0, f"Unaligned SP adjust in raw_video_ypr_flush_cave: {ln}"
    print(f"[PASS] raw_video_probe YPR flush cave: {len(ypr_cave)} B @ 0x{BENCH_CAVE_VA:08x} ({len(ypr_lines)} Thumb-2 insns, strict 8B aligned)")


def test_persistent_always_on_standalone() -> None:
    """Simulate Panasonic LOAD scatter-copy + PB4_LOADER interpreter + negative safety checks."""
    from gh5s_patcher import build_patchset, parse_args

    cases = [
        (["--all", "--enable-open-gate", "--photo-full-raw", "--film-sim", "--osd-cinema", "--osd-lang", "fr", "--sd-profile", "v60"], True),
        (["--all", "--enable-open-gate", "--wide-open-gate", "--photo-full-raw", "--photo-3x2-og", "--film-sim", "--organic-isp", "--osd-cinema", "--osd-lang", "fr", "--sd-profile", "v60"], True),
        (["--all", "--enable-open-gate", "--photo-full-raw", "--film-sim", "--organic-isp", "pure", "--osd-cinema", "--osd-lang", "en", "--sd-profile", "v30"], True),
        (["--aspect-modes", "--sd-profile", "v60"], False),
        (["--organic-isp"], False),
        (["--photo-full-raw"], False),
    ]

    for argv, expect_pb3 in cases:
        ps, _ = build_patchset(parse_args(argv))
        pb3_img, pb4_img, meta = build_persistent_images(ps)

        if expect_pb3:
            assert pb3_img is not None
            assert len(pb3_img) <= PB3_SIZE and len(pb3_img) % FLASH_SECTOR_SIZE == 0
            w0, _, _, dst3, _, src3_s, src3_e = struct.unpack_from("<7I", pb3_img, 0)
            assert w0 == LOAD_MAGIC and dst3 == 0x06AA6000 and src3_s == PB3_RAM_BASE + 0x20
            assert struct.unpack_from("<I", pb3_img, 0x1C)[0] == PB3_MAGIC
        else:
            assert pb3_img is None

        assert len(pb4_img) <= PB4_SIZE and len(pb4_img) % FLASH_SECTOR_SIZE == 0
        w0, _, _, dst4, _, src4_s, src4_e = struct.unpack_from("<7I", pb4_img, 0)
        assert w0 == LOAD_MAGIC and dst4 == BOOT_HOOK_VA
        assert src4_s == PB4_RAM_BASE + PB4_OFF_TRAMPOLINE and src4_e == src4_s + 8
        tramp_hw0, tramp_hw1, tramp_dst = struct.unpack_from("<HHI", pb4_img, PB4_OFF_TRAMPOLINE)
        assert (tramp_hw0, tramp_hw1, tramp_dst) == (0xF8DF, 0xF000, PB4_LOADER_VA | 1)

        magic, flags, end_va, pb4_dig, pb3_end, pb3_dig = struct.unpack_from("<6I", pb4_img, PB4_OFF_META)
        assert magic == PB4_MAGIC
        assert djb2_xor_words(pb4_img[PB4_OFF_LOADER : end_va - PB4_RAM_BASE], seed=PB4_MAGIC) == pb4_dig
        # Negative digest test: flipping 1 bit must fail digest check
        corrupt4 = bytearray(pb4_img[PB4_OFF_LOADER : end_va - PB4_RAM_BASE])
        corrupt4[-1] ^= 0x01
        assert djb2_xor_words(bytes(corrupt4), seed=PB4_MAGIC) != pb4_dig

        # Simulate RAM state after Panasonic LOAD + PB4_LOADER execution
        ram: dict[int, int] = {p.addr: p.old_u16 for p in ps.patches}
        if pb3_img is not None:
            osd_len = pb3_end - (PB3_RAM_BASE + 0x20)
            osd_slice = pb3_img[0x20 : 0x20 + osd_len]
            assert djb2_xor_words(osd_slice, seed=PB3_MAGIC) == pb3_dig
            corrupt3 = bytearray(osd_slice)
            corrupt3[0] ^= 0x80
            assert djb2_xor_words(bytes(corrupt3), seed=PB3_MAGIC) != pb3_dig
            for off in range(0, osd_len, 2):
                a = 0x06AA6000 + off
                val = struct.unpack_from("<H", osd_slice, off)[0]
                if a in ram or val != 0xFFFF:
                    ram[a] = val

        # Walk hook table (pre-flight check)
        cur = PB4_OFF_TABLES
        hook_entries: list[tuple[int, int, int]] = []
        while True:
            addr_tag = struct.unpack_from("<I", pb4_img, cur)[0]
            cur += 4
            if addr_tag == 0:
                break
            old_v, new_v = struct.unpack_from("<II", pb4_img, cur)
            cur += 8
            hook_entries.append((addr_tag, old_v, new_v))
            if addr_tag & 1:
                assert ram[addr_tag & ~1] == old_v
            else:
                assert (ram[addr_tag] | (ram[addr_tag + 2] << 16)) == old_v

        # Walk passive table (copy + zero-fill)
        while True:
            dst = struct.unpack_from("<I", pb4_img, cur)[0]
            cur += 4
            if dst == 0:
                break
            lf = struct.unpack_from("<I", pb4_img, cur)[0]
            cur += 4
            if lf & PASSIVE_LEN_ZERO_BIT:
                nbytes = lf & 0x7FFFFFFF
                for off in range(0, nbytes, 2):
                    ram[dst + off] = 0
            else:
                for off in range(0, lf, 2):
                    ram[dst + off] = struct.unpack_from("<H", pb4_img, cur + off)[0]
                cur += (lf + 3) & ~3
        assert PB4_RAM_BASE + cur == end_va

        # Apply hooks
        for addr_tag, _, new_v in hook_entries:
            if addr_tag & 1:
                ram[addr_tag & ~1] = new_v & 0xFFFF
            else:
                ram[addr_tag] = new_v & 0xFFFF
                ram[addr_tag + 2] = (new_v >> 16) & 0xFFFF

        # Verify 100% bit-for-bit parity with PatchSet!
        expected_ram = {p.addr: p.new_u16 for p in ps.patches}
        for a, exp_v in expected_ram.items():
            assert ram[a] == exp_v, f"Always-On simulation mismatch @ 0x{a:08x}: got 0x{ram[a]:04x} != 0x{exp_v:04x}"

    print(f"[PASS] Always-On postboot3/postboot4 simulation ({len(cases)} configs, digest & pre-flight checks) verified 100%")


def test_persistent_always_on_against_v25(fw_dir: Path, stock_prog: bytes) -> None:
    """Verify Always-On anchors and stock postboot3/postboot4 sector 0 against decrypted GH5S V2.5."""
    from tools.export_webusb_bundle import build_bundle

    bundle = build_bundle()
    for addr, stock_u16, _, label in bundle["alwaysOn"]["anchors"]:
        actual = struct.unpack_from("<H", stock_prog, addr - PROG_BASE)[0]
        assert actual == stock_u16, f"Always-On anchor mismatch @ 0x{addr:08x} ({label}): 0x{actual:04x} != 0x{stock_u16:04x}"

    pb3_stock = (fw_dir / "postboot3.plaintext.bin").read_bytes()
    pb4_stock = (fw_dir / "postboot4.plaintext.bin").read_bytes()
    assert len(pb3_stock) == PB3_SIZE and len(pb4_stock) == PB4_SIZE
    assert pb3_stock[:FLASH_SECTOR_SIZE] == make_stock_pb3_sector0(), "stock postboot3 sector 0 mismatch!"
    assert pb4_stock[:FLASH_SECTOR_SIZE] == make_stock_pb4_sector0(), "stock postboot4 sector 0 mismatch!"
    assert pb3_stock[FLASH_SECTOR_SIZE:] == b"\xFF" * (PB3_SIZE - FLASH_SECTOR_SIZE), "postboot3 tail not 0xFF!"
    assert pb4_stock[FLASH_SECTOR_SIZE:] == b"\xFF" * (PB4_SIZE - FLASH_SECTOR_SIZE), "postboot4 tail not 0xFF!"

    # Verify 32 KiB flash write/readback staging area (0x06B00000..0x06B08000) is 100% dead 0xFF above PROG_CAVE_END
    assert FLASH_STAGE_SRC_VA >= 0x06AD8000 and FLASH_STAGE_RB_VA == FLASH_STAGE_SRC_VA + FLASH_CHUNK_MAX
    stage_slice = stock_prog[FLASH_STAGE_SRC_VA - PROG_BASE : FLASH_STAGE_RB_VA + FLASH_CHUNK_MAX - PROG_BASE]
    assert stage_slice == b"\xFF" * (2 * FLASH_CHUNK_MAX), "Flash staging buffer not 100% 0xFF in stock program!"
    print("[PASS] Always-On V2.5 anchors (10/10) + 32 KiB staging cave + bit-exact stock postboot3/postboot4 verified")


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


def test_all_feature_matrix(stock_prog: bytes, stock_pb2: bytes, stock_pb5: bytes | None = None) -> None:
    configs = [
        ("lpcm24_only", dict(lpcm=True, og=False, pb=False, gh7=False)),
        ("playback_fix_only", dict(lpcm=False, og=False, pb=True, gh7=False)),
        ("bitrates_v30_all4k", dict(lpcm=False, og=False, pb=False, gh7=False, prof="v30", all4k=True)),
        ("og_v30_eco_full", dict(lpcm=True, og=True, dual=True, prof="v30-eco", sq=True, gh7=True)),
        ("og_v30_full", dict(lpcm=True, og=True, dual=True, prof="v30", sq=True, gh7=True)),
        ("og_v60_default_full", dict(lpcm=True, og=True, dual=True, prof="v60", sq=True, gh7=True)),
        ("og_v30_full_sensor", dict(lpcm=True, og=True, dual=True, prof="v30", sq=True, full_og=True, gh7=True)),
        ("photo_full_raw_4080x2768", dict(lpcm=False, og=False, pb=False, gh7=False, photo="4080x2768")),
        ("photo_full_raw_4128x2752", dict(lpcm=False, og=False, pb=False, gh7=False, photo="4128x2752")),
        ("photo_full_raw_4144x2768", dict(lpcm=False, og=False, pb=False, gh7=False, photo="4144x2768", photo_3x2=True)),
        ("photo_full_raw_4080x2760", dict(lpcm=False, og=False, pb=False, gh7=False, photo="4080x2760")),
        ("photo_full_raw_4000x2760", dict(lpcm=False, og=False, pb=False, gh7=False, photo="4000x2760")),
        ("og_full_plus_photo_4080x2768", dict(lpcm=True, og=True, dual=True, prof="v60", sq=True, full_og=True, gh7=True, photo="4080x2768")),
        ("og_wide_3x2_plus_photo_4128", dict(lpcm=True, og=True, dual=True, prof="v60", sq=True, full_og=True, wide_og=True, gh7=True, photo="4128x2752", photo_3x2=True, film_sim=True, osd=True)),
        ("og_full_plus_photo_4080x2760", dict(lpcm=True, og=True, dual=True, prof="v30", sq=True, full_og=True, gh7=True, photo="4080x2760")),
        ("og_full_plus_photo_4000x2760", dict(lpcm=True, og=True, dual=True, prof="v30", sq=True, full_og=True, gh7=True, photo="4000x2760")),
        ("og_v90_all4k_full", dict(lpcm=True, og=True, dual=True, prof="v90", sq=True, full_og=True, gh7=True, all4k=True)),
        ("og_custom_300m_600m", dict(lpcm=True, og=True, dual=True, lg=300, ai=600, sq=True, gh7=True, all4k=True)),
        ("og_fixed_3x2_full", dict(lpcm=True, og=True, dual=False, prof="v60", sq=False, gh7=True)),
        ("film_sim_only", dict(lpcm=False, og=False, pb=False, gh7=False, film_sim=True)),
        ("isp_organic_only", dict(lpcm=False, og=False, pb=False, gh7=False, isp_organic="organic")),
        ("isp_pure_only", dict(lpcm=False, og=False, pb=False, gh7=False, isp_organic="pure")),
        ("osd_cinema_only", dict(lpcm=False, og=False, pb=False, gh7=False, osd=True)),
        ("og_full_photo_350a_film", dict(lpcm=True, og=True, dual=True, lg=200, ai=350, sq=True, full_og=True, gh7=True, all4k=True, photo="4080x2768", film_sim=True)),
        ("og_full_photo_350a_film_osd", dict(lpcm=True, og=True, dual=True, lg=200, ai=350, sq=True, full_og=True, gh7=True, all4k=True, photo="4080x2768", film_sim=True, isp_organic="organic", osd=True)),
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
                wide_open_gate=cfg.get("wide_og", False),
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
            apply_photo_full_raw(
                ps,
                profile=cfg["photo"],
                hook_isp_crop=not cfg.get("og"),
                widen_3x2_slot=cfg.get("photo_3x2", False),
            )
        if cfg.get("film_sim"):
            apply_film_sim(ps)
        if cfg.get("isp_organic"):
            apply_isp_organic(ps, mode=cfg["isp_organic"])
        if cfg.get("osd"):
            apply_osd_cinema(ps)
        mod_prog, mod_pb2, pd, p2d = ps.apply_to_images(
            stock_prog, stock_pb2, unlock_sd_rollback=True, stock_pb5=stock_pb5
        )
        assert len(mod_prog) == len(stock_prog) and len(mod_pb2) == len(stock_pb2)
        p5d_len = 0
        if stock_pb5 is not None:
            mod_pb5, p5d = ps.apply_to_pb5(stock_pb5)
            assert len(mod_pb5) == len(stock_pb5)
            p5d_len = len(p5d)
        if cfg.get("photo") and not cfg.get("og") and not cfg.get("pb"):
            assert len(p2d) == 0, f"Standalone photo_full_raw must not touch postboot2 (got {len(p2d)} B)"
        if cfg.get("film_sim") and not cfg.get("og") and not cfg.get("pb"):
            assert len(p2d) == 0, f"Standalone film_sim must not touch postboot2 (got {len(p2d)} B)"
        if cfg.get("isp_organic") and not cfg.get("og") and not cfg.get("pb"):
            assert len(p2d) == 0, f"Standalone isp_organic must not touch postboot2 (got {len(p2d)} B)"
        if cfg.get("osd") and not cfg.get("og") and not cfg.get("pb"):
            assert len(p2d) == 0, f"Standalone osd_cinema must not touch postboot2 (got {len(p2d)} B)"
        print(f"[PASS] Config {name:24s}: {len(ps.patches):4d} hws -> prog={len(pd):4d} B, pb2={len(p2d):4d} B, pb5={p5d_len:2d} B  {ps.summary_by_module()}")


def test_no_mid_instruction_branch_collisions(stock_prog: bytes, stock_pb2: bytes, stock_pb5: bytes | None = None) -> None:
    """
    Ensure NO stock branch (b, bcc, cbz/cbnz, b.w, tbb) jumps into va+2 (middle of a 32-bit Thumb-2 hook)
    whenever a hook overwrites two 16-bit stock instructions with a 32-bit Thumb-2 branch.
    """
    from patches.common import PB2_BASE, PB2_CAVE_BASE, PB2_CAVE_END, PB5_BASE, PROG_CAVE_BASE, PROG_CAVE_END

    ps = PatchSet()
    apply_lpcm24_menu(ps)
    apply_open_gate(ps, dual_aspect=True, enable_1x1=True, enable_full_og=True, wide_open_gate=True, longg_bitrate=150, alli_bitrate=200, include_playback_fix=True)
    apply_gh7_extras(ps)
    apply_photo_full_raw(ps, profile="4128x2752", hook_isp_crop=False, widen_3x2_slot=True)
    apply_film_sim(ps)
    apply_isp_organic(ps, mode="organic")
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
        elif stock_pb5 is not None and PB5_BASE <= p.addr < PB5_BASE + len(stock_pb5):
            buf, base = stock_pb5, PB5_BASE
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
    br = GH5SWirelessBridge("example.invalid", udp_port=49152)
    br.connected = True
    br._cam_http = lambda *a, **k: (403, b"err_reject")  # type: ignore[method-assign]
    rep = br.execute_action({"action": "toggle_rec"})
    assert rep["ok"] is False and br.state["rec"] is False, f"Rejected REC must not flip state: {rep}"

    # 6. Verify Handheld Super-Resolution engine (.RW2 SensorBorders parser + sub-pixel FFT + 16-bit TIFF)
    try:
        import numpy as np
        from tools.superres_rw2 import (
            _apply_rw2_border_crop,
            _phase_corr_subpixel,
            _sample_bicubic_rgb,
            _warp_affine_fast_rgb,
            parse_rw2_active_crop,
            save_linear_tiff16,
        )
    except ImportError:
        np = None  # optional companion deps (numpy/Pillow)

    if np is not None:
        with tempfile.TemporaryDirectory() as td_sr:
            for sw, sh, aw, ah in ((4104, 2784, 4080, 2768), (4176, 2768, 4128, 2752), (4176, 2784, 4144, 2768)):
                fake_rw2 = Path(td_sr) / f"test_{aw}x{ah}.RW2"
                entries = [
                    (2, 3, 1, sw),
                    (3, 3, 1, sh),
                    (4, 3, 1, 8),
                    (5, 3, 1, 12),
                    (6, 3, 1, 8 + ah),
                    (7, 3, 1, 12 + aw),
                    (0x17, 3, 1, 2500),
                ]
                blob = bytearray(struct.pack("<4sIH", b"IIU\x00", 8, len(entries)))
                for tag, typ, cnt, val in entries:
                    blob.extend(struct.pack("<HHII", tag, typ, cnt, val))
                blob.extend(struct.pack("<I", 0))
                fake_rw2.write_bytes(bytes(blob))
                parsed = parse_rw2_active_crop(fake_rw2)
                assert parsed == (sw, sh, 8, 12, 8 + ah, 12 + aw, 2500), f"Bad RW2 crop parse: {parsed}"
                # Verify LibRaw w = sw - 24 crop for Wide 3:2 OG, Full 4:3 OG, and 4144 OG (zero skip / zero double-crop)
                dcraw_w = sw - 24
                dummy = np.empty((sh, dcraw_w, 1), dtype=np.uint8)
                cropped = _apply_rw2_border_crop(dummy, parsed)
                exp_h = min(8 + ah, sh) - 8
                exp_w = min(12 + aw, dcraw_w) - 12
                assert cropped.shape[:2] == (exp_h, exp_w), f"Bad LibRaw crop {cropped.shape[:2]} vs {(exp_h, exp_w)}"

            rng = np.random.default_rng(42)
            pat_ref = rng.standard_normal((128, 128)).astype(np.float32)
            true_dx, true_dy = 1.37, -0.64
            fy = np.fft.fftfreq(128)[:, None]
            fx = np.fft.rfftfreq(128)[None, :]
            # Shift mov by (-true_dy, -true_dx) so shifting mov by (+true_dy, +true_dx) aligns onto ref
            phase = np.exp(2j * np.pi * (fx * true_dx + fy * true_dy))
            pat_mov = np.fft.irfft2(np.fft.rfft2(pat_ref) * phase, s=(128, 128)).astype(np.float32)
            est_dy, est_dx, conf = _phase_corr_subpixel(pat_ref, pat_mov, max_shift=16)
            assert abs(est_dx - true_dx) < 0.16 and abs(est_dy - true_dy) < 0.16 and conf > 0.2, (
                f"Sub-pixel phase corr drift: got ({est_dx:.3f}, {est_dy:.3f}) vs ({true_dx}, {true_dy})"
            )
            # Verify fast PIL 2x-Catmull-Rom + BILINEAR affine warp matches exact 16-tap Catmull-Rom (<0.005 MAE, 0 px shift)
            sm_h, sm_w = 48, 64
            gx_r = np.linspace(0.05, 0.95, sm_w, dtype=np.float32)
            gy_r = np.linspace(0.05, 0.95, sm_h, dtype=np.float32)
            ramp_rgb = np.stack(
                [
                    np.broadcast_to(gx_r[None, :], (sm_h, sm_w)),
                    np.broadcast_to(gy_r[:, None], (sm_h, sm_w)),
                    0.5 + 0.3 * np.sin(gx_r[None, :] * 12.0) * np.cos(gy_r[:, None] * 9.0),
                ],
                axis=2,
            ).astype(np.float32)
            M_t = np.array([[1.001, -0.003, 2.37], [0.002, 0.999, -1.64]], dtype=np.float64)
            ow_t, oh_t = int(round(sm_w * 1.5)), int(round(sm_h * 1.5))
            fast_w = _warp_affine_fast_rgb(ramp_rgb, M_t, 1.5, ow_t, oh_t)
            inv_t = np.float32(1.0 / 1.5)
            gxt = (np.arange(ow_t, dtype=np.float32) + 0.5) * inv_t - 0.5
            gyt = (np.arange(oh_t, dtype=np.float32) + 0.5) * inv_t - 0.5
            xm_t = (M_t[0, 0] * gxt[None, :] + M_t[0, 1] * gyt[:, None] + M_t[0, 2]).astype(np.float32)
            ym_t = (M_t[1, 0] * gxt[None, :] + M_t[1, 1] * gyt[:, None] + M_t[1, 2]).astype(np.float32)
            exact_w, _ = _sample_bicubic_rgb(ramp_rgb, ym_t, xm_t)
            m_in = (xm_t >= 4) & (xm_t < sm_w - 4) & (ym_t >= 4) & (ym_t < sm_h - 4)
            mae_w = float(np.abs(fast_w[m_in] - exact_w[m_in]).mean())
            assert mae_w < 0.002, f"Fast PIL warp drift vs exact Catmull-Rom: MAE={mae_w:.5f}"
            tiff_p = Path(td_sr) / "sr.tiff"
            save_linear_tiff16(tiff_p, np.full((16, 24, 3), 0.5, dtype=np.float32), iso=2500, frames=8)
            tb_raw = tiff_p.read_bytes()
            assert b"Panasonic\x00DC-GH5S\x00" in tb_raw and len(tb_raw) > 16 * 24 * 6
        print("[PASS] superres_rw2 (.RW2 4080/4128/4144 SensorBorders crop + sub-pixel FFT + fast PIL warp + 16-bit TIFF) verified")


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
        *, aspect: bool, og: bool, wide_og: bool = False, sq: bool, photo: bool, lpcm: bool, gh7: bool, film: bool, organic: bool = False, osd: bool, sd: str, lang: str
    ) -> dict[int, tuple[int, int]]:
        m: dict[int, tuple[int, int]] = {}
        if lpcm:
            m.update(_unpack_mod(on_disk["modules"]["lpcm24_menu"]))
        if aspect:
            m.update(_unpack_mod(on_disk["modules"]["aspect_modes"]))
            if wide_og:
                m.update(_unpack_mod(on_disk["modules"]["wide_sensor_env"]))
            br = on_disk["bitrates"][sd]
            cf = (
                (1 if sq else 0)
                | (4 if br["longg"] != 150 else 0)
                | 8
                | (32 if (og or wide_og) else 0)
                | (64 if wide_og else 0)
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
            if wide_og:
                key = "photo_full_raw_wide_og" if aspect else "photo_full_raw_wide_standalone"
            else:
                key = "photo_full_raw_og" if aspect else "photo_full_raw_standalone"
            m.update(_unpack_mod(on_disk["modules"][key]))
        if film:
            m.update(_unpack_mod(on_disk["modules"]["film_sim"]))
        isp_mode = "organic" if organic else ("stock" if osd else None)
        if isp_mode is not None:
            m.update(_unpack_mod(on_disk["modules"]["isp_organic"]))
            ia = on_disk["config"]["ispOrganicMode"]
            m[ia] = (0xFFFF, on_disk["config"]["ispOrganicModes"][isp_mode])
            m[ia + 2] = (0xFFFF, 0)
        if osd:
            m.update(_unpack_mod(on_disk["modules"]["osd_cinema"]))
            la = on_disk["config"]["osdInitLang"]
            m[la] = (0xFFFF, on_disk["config"]["langs"][lang])
            m[la + 2] = (0xFFFF, 0)
        return m

    parity_cases = [
        (
            ["--all", "--enable-open-gate", "--photo-full-raw", "--film-sim", "--osd-cinema", "--osd-lang", "fr", "--sd-profile", "v60"],
            dict(aspect=True, og=True, wide_og=False, sq=True, photo=True, lpcm=True, gh7=True, film=True, organic=False, osd=True, sd="v60", lang="fr"),
        ),
        (
            ["--all", "--enable-open-gate", "--wide-open-gate", "--photo-full-raw", "--film-sim", "--organic-isp", "--osd-cinema", "--osd-lang", "fr", "--sd-profile", "v60"],
            dict(aspect=True, og=True, wide_og=True, sq=True, photo=True, lpcm=True, gh7=True, film=True, organic=True, osd=True, sd="v60", lang="fr"),
        ),
        (
            ["--all", "--enable-open-gate", "--photo-full-raw", "--film-sim", "--osd-cinema", "--osd-lang", "en", "--sd-profile", "v30"],
            dict(aspect=True, og=True, wide_og=False, sq=True, photo=True, lpcm=True, gh7=True, film=True, organic=False, osd=True, sd="v30", lang="en"),
        ),
        (
            ["--organic-isp"],
            dict(aspect=False, og=False, wide_og=False, sq=False, photo=False, lpcm=False, gh7=False, film=False, organic=True, osd=False, sd="v60", lang="en"),
        ),
        (
            ["--photo-full-raw"],
            dict(aspect=False, og=False, wide_og=False, sq=False, photo=True, lpcm=False, gh7=False, film=False, organic=False, osd=False, sd="v60", lang="en"),
        ),
        (
            ["--photo-full-raw", "4128x2752"],
            dict(aspect=False, og=False, wide_og=True, sq=False, photo=True, lpcm=False, gh7=False, film=False, organic=False, osd=False, sd="v60", lang="en"),
        ),
    ]
    for cli_argv, js_opts in parity_cases:
        ps, _ = build_patchset(parse_args(cli_argv))
        py_map = {p.addr: (p.old_u16, p.new_u16) for p in ps.patches}
        js_map = _assemble_js_equiv(**js_opts)
        assert py_map == js_map, f"WebUSB bundle mismatch for {cli_argv}: py={len(py_map)}, js={len(js_map)}"
    print(f"[PASS] docs/bundle_v25.json ({len(raw_text):,} B, 100% byte-exact parity with gh5s_patcher.py) verified")

    # Verify docs/index.html JavaScript syntax & 100% byte-exact PB3/PB4 Always-On image parity via Node.js
    if shutil.which("node"):
        import hashlib

        html_text = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        js_body = html_text.split("<script>", 1)[1].rsplit("</script>", 1)[0]
        # 1) Compile the entire <script> block in Node to catch any JS syntax error immediately
        # 2) Extract pure builder helpers and compare SHA-256 of PB3/PB4 images against Python!
        start_marker = "// --- Base64 & binary helpers ---"
        end_marker = "// --- WebUSB Transport"
        pure_helpers = js_body.split(start_marker, 1)[1].split(end_marker, 1)[0]
        node_driver = (
            'const fs = require("fs");\n'
            'const crypto = require("crypto");\n'
            "const fullScript = fs.readFileSync(0, 'utf8');\n"
            "const [fullJs, pureJs, bundlePath, casesJson] = JSON.parse(fullScript);\n"
            "new Function(fullJs);\n"  # syntax check entire <script>!
            "const BUNDLE = JSON.parse(fs.readFileSync(bundlePath, 'utf8'));\n"
            "const HARD_FORBIDDEN = new Set([0x0603801A, 0x0603801C]);\n"
            "const hex = (n, w = 8) => '0x' + (n >>> 0).toString(16).padStart(w, '0');\n"
            "const fn = new Function('BUNDLE', 'HARD_FORBIDDEN', 'hex', 'atob', "
            "  pureJs + '\\nreturn (opts) => buildPersistentImagesJS(BUNDLE, opts);');\n"
            "const builder = fn(BUNDLE, HARD_FORBIDDEN, hex, (s) => Buffer.from(s, 'base64').toString('binary'));\n"
            "const sha = (u8) => u8 ? crypto.createHash('sha256').update(Buffer.from(u8)).digest('hex') : null;\n"
            "const out = JSON.parse(casesJson).map((o) => { const r = builder(o); return [sha(r.pb3Img), sha(r.pb4Img), r.meta]; });\n"
            "process.stdout.write(JSON.stringify(out));\n"
        )
        node_cases = [
            dict(
                aspect=c[1]["aspect"],
                openGate=c[1]["og"],
                wideOg=c[1]["wide_og"],
                enable1x1=c[1]["sq"],
                photoRaw=c[1]["photo"],
                lpcm=c[1]["lpcm"],
                gh7=c[1]["gh7"],
                filmSim=c[1]["film"],
                organic=c[1]["organic"],
                osd=c[1]["osd"],
                sdProfile=c[1]["sd"],
                lang=c[1]["lang"],
            )
            for c in parity_cases
        ]
        import json as _json

        payload = _json.dumps([js_body, pure_helpers, str(ROOT / "docs" / "bundle_v25.json"), _json.dumps(node_cases)])
        proc = subprocess.run(["node", "-e", node_driver], input=payload, text=True, capture_output=True, check=False)
        assert proc.returncode == 0, f"docs/index.html Node.js check failed:\n{proc.stderr}"
        js_results = _json.loads(proc.stdout)
        for idx, (cli_argv, _) in enumerate(parity_cases):
            ps, _ = build_patchset(parse_args(cli_argv))
            pb3_py, pb4_py, _ = build_persistent_images(ps)
            exp_sha3 = hashlib.sha256(pb3_py).hexdigest() if pb3_py is not None else None
            exp_sha4 = hashlib.sha256(pb4_py).hexdigest()
            got_sha3, got_sha4, got_meta = js_results[idx]
            assert got_sha3 == exp_sha3, f"JS vs Python PB3 SHA-256 mismatch on case {idx}: {got_sha3} != {exp_sha3}"
            assert got_sha4 == exp_sha4, f"JS vs Python PB4 SHA-256 mismatch on case {idx}: {got_sha4} != {exp_sha4} ({got_meta})"
        print(f"[PASS] docs/index.html JS syntax + 100% SHA-256 byte-exact PB3/PB4 parity with Python ({len(parity_cases)} configs)")


def test_raw_video_phase1_offline() -> None:
    import tempfile
    import numpy as np

    rng = np.random.default_rng(571)
    for bpp, sw, sh, top, left, bot, right in (
        (14, 90, 32, 2, 3, 30, 87),   # odd crop origin -> tests CFA phase shift!
        (12, 100, 24, 0, 0, 24, 96),  # 12-bit 10px/16B C7 + trailing DMA stride crop
    ):
        max_adu = (1 << bpp) - 1
        img = rng.integers(128, max_adu + 1, size=(sh, sw), dtype=np.uint16)
        packed = pack_nocmp_c7(img, bpp=bpp)
        meta = RawFrameMeta(
            sensor_w=sw, sensor_h=sh,
            crop_top=top, crop_left=left, crop_bottom=bot, crop_right=right,
            bpp=bpp, cfa_id=1, codec=CODEC_NOCMP_C7,
            black_r=512 if bpp == 14 else 128,
            black_g=512 if bpp == 14 else 128,
            black_b=512 if bpp == 14 else 128,
            white_level=max_adu,
        )
        with tempfile.TemporaryDirectory() as td:
            ypr_p = Path(td) / "test.ypr"
            with open(ypr_p, "wb") as f:
                f.write(pack_ypr_header(meta))
                for f_idx in range(2):
                    f.write(struct.pack(YPR_FRM_FMT, f_idx, len(packed), f_idx * 41708))
                    f.write(packed)
            frames = list(iter_ypr_frames(ypr_p))
            assert len(frames) == 2 and frames[1][1] == 41708
            dec = decode_bayer_frame(frames[0][2], frames[0][3], crop_active=True)
            assert np.array_equal(dec, img[top:bot, left:right]), f"C7 {bpp}b roundtrip mismatch"

            dng_p = Path(td) / "frame_000000.dng"
            write_cinemadng_frame(dng_p, dec, meta, crop_applied=True)
            dng_b = dng_p.read_bytes()
            assert dng_b[:8] == b"II*\x00\x08\x00\x00\x00"
            n_tags = struct.unpack_from("<H", dng_b, 8)[0]
            tag_ids = [struct.unpack_from("<H", dng_b, 10 + 12 * i)[0] for i in range(n_tags)]
            assert tag_ids == sorted(tag_ids) and 0xC612 in tag_ids and 0xC764 in tag_ids
            strip_off = next(
                struct.unpack_from("<I", dng_b, 10 + 12 * i + 8)[0]
                for i in range(n_tags)
                if tag_ids[i] == 0x0111
            )
            dng_px = np.frombuffer(dng_b, dtype="<u2", count=dec.size, offset=strip_off).reshape(dec.shape)
            assert np.array_equal(dng_px, dec), "CinemaDNG pixel strip mismatch"
    from tools.bayer_log_codec import self_test as bayer_log_self_test
    assert bayer_log_self_test() == 0

    # Pure-stdlib YPRW v1 & v2 header parity with ypr2dng.pack_ypr_header (neutral WB 256/256/256 for VFE)
    meta_vfe = RawFrameMeta(
        sensor_w=VFE_RAW_W, sensor_h=VFE_RAW_H,
        crop_top=0, crop_left=0, crop_bottom=VFE_RAW_H, crop_right=VFE_RAW_W,
        bpp=12, cfa_id=1, codec=CODEC_NOCMP_C7,
        fps_num=24000, fps_den=1001,
        wb_r=256, wb_g=256, wb_b=256,
        black_r=128, black_g=128, black_b=128, white_level=4095,
    )
    assert pack_ypr_header_raw() == pack_ypr_header(meta_vfe), "pack_ypr_header_raw v1 mismatch vs ypr2dng!"
    assert pack_ypr_header_raw(version=2, data_offset=YPR_V2_DATA_OFFSET, n_frames=20) == pack_ypr_header(
        meta_vfe, version=2, data_offset=YPR_V2_DATA_OFFSET, n_frames=20
    ), "pack_ypr_header_raw v2 mismatch vs ypr2dng!"

    # Zero-copy .YPR v2 container roundtrip (512 KiB aligned header+index + contiguous payloads)
    img_v2_a = rng.integers(128, 4096, size=(16, 100), dtype=np.uint16)
    img_v2_b = rng.integers(128, 4096, size=(16, 100), dtype=np.uint16)
    p_a = pack_nocmp_c7(img_v2_a, bpp=12)
    p_b = pack_nocmp_c7(img_v2_b, bpp=12)
    meta_v2 = RawFrameMeta(
        sensor_w=100, sensor_h=16, crop_top=0, crop_left=0, crop_bottom=16, crop_right=100,
        bpp=12, cfa_id=1, codec=CODEC_NOCMP_C7, wb_r=256, wb_g=256, wb_b=256,
        black_r=128, black_g=128, black_b=128, white_level=4095,
    )
    with tempfile.TemporaryDirectory() as td:
        ypr2_p = Path(td) / "test_v2.ypr"
        hdr_blk = bytearray(4096)
        hdr_blk[0:64] = pack_ypr_header(meta_v2, version=2, data_offset=4096, n_frames=2)
        struct.pack_into(YPR_FRM_FMT, hdr_blk, 64, 0, len(p_a), 0)
        struct.pack_into(YPR_FRM_FMT, hdr_blk, 80, 1, len(p_b), 41708)
        ypr2_p.write_bytes(bytes(hdr_blk) + p_a + p_b)
        v2_frames = list(iter_ypr_frames(ypr2_p))
        assert len(v2_frames) == 2 and v2_frames[0][0] == 0 and v2_frames[1][1] == 41708
        assert np.array_equal(decode_bayer_frame(v2_frames[0][2], v2_frames[0][3], crop_active=False), img_v2_a)
        assert np.array_equal(decode_bayer_frame(v2_frames[1][2], v2_frames[1][3], crop_active=False), img_v2_b)

    # COLD_FREE DRAM safety whitelist tests (must reject 0x1F000000..0x3FFFFFFF DSP/RTOS pool!)
    validate_cold_free_dram_range(RAW_DRAM_PA_MIN, VFE_RAW_FRAME_BYTES)
    hdr_20 = (RAW_DRAM_PA_MIN + 20 * VFE_RAW_FRAME_BYTES + 0x000FFFFF) & ~0x000FFFFF
    validate_cold_free_dram_range(RAW_DRAM_PA_MIN, (hdr_20 + YPR_V2_DATA_OFFSET) - RAW_DRAM_PA_MIN)
    for bad_pa, bad_sz in (
        (0x1F000000, VFE_RAW_FRAME_BYTES),
        (0x30000000, VFE_RAW_FRAME_BYTES),
        (0x3FFF0000, 0x01000000),
        (0x42000000, VFE_RAW_FRAME_BYTES),
        (0x64F00000, 0x00200000),
        (0x43000100, VFE_RAW_FRAME_BYTES),
    ):
        try:
            validate_cold_free_dram_range(bad_pa, bad_sz)
            raise AssertionError(f"Expected COLD_FREE guard failure for 0x{bad_pa:08x}+{bad_sz:#x}")
        except ValueError:
            pass

    # Pure-stdlib 12-bit C7 unpacker & Gr/Gb linearity verifier (96 KiB slice -> 14 rows x 4080 px)
    x_grad = np.linspace(200.0, 3600.0, VFE_RAW_W, dtype=np.float64)
    y_grad = np.linspace(0.0, 400.0, 14, dtype=np.float64)[:, None]
    synth = np.clip(x_grad[None, :] + y_grad + rng.normal(0.0, 4.0, size=(14, VFE_RAW_W)), 0, 4095).astype(np.uint16)
    synth_c7 = pack_nocmp_c7(synth, bpp=12)
    assert len(synth_c7) == 14 * VFE_RAW_PITCH
    rows_py = unpack_c7_12b_rows_py(synth_c7, width_px=VFE_RAW_W)
    assert np.array_equal(np.asarray(rows_py, dtype=np.uint16), synth), "Pure-stdlib 12b C7 unpacker mismatch!"
    st_lin = verify_bayer_c7_12b_slice(synth_c7, width_px=VFE_RAW_W, min_corr=0.998)
    assert st_lin["linear_ok"] and st_lin["gr_gb_corr"] > 0.998, f"Linear slice check failed: {st_lin}"

    # Inject artificial 8 KiB bank-shift swizzle and assert linearity verifier rejects it
    swiz = bytearray(synth_c7)
    for k in range(0, len(swiz) // 8192 - 2, 2):
        a0, a1 = k * 8192, (k + 1) * 8192
        b0, b1 = (k + 2) * 8192, (k + 3) * 8192
        swiz[a0:a1], swiz[b0:b1] = swiz[b0:b1], swiz[a0:a1]
    st_swiz = verify_bayer_c7_12b_slice(bytes(swiz), width_px=VFE_RAW_W, min_corr=0.998)
    assert not st_swiz["linear_ok"], f"Verifier failed to reject 8 KiB swizzled slice: {st_swiz}"

    # VFE Hardware 12-bit CMP (panasonicC6, 14px/16B, ctrl=0x20000009, 4736 B/row) geometry, LibRaw & verifier tests
    assert VFE_CMP12_PITCH == 4736 and VFE_CMP12_STRIDE_PX == 4144
    assert VFE_CMP12_STRIDE_128 == 74 and VFE_CMP12_BURST_WH == 0x00240024
    assert VFE_CMP12_FRAME_BYTES == 4736 * 2720 and (VFE_CMP12_FRAME_BYTES & 0xFFF) == 0
    assert VFE_SHADOW_CTRL_CMP12_ON == 0x20000009
    validate_cold_free_dram_range(RAW_DRAM_PA_MIN, 42 * VFE_CMP12_FRAME_BYTES)

    # Pure-stdlib YPRW v2 header parity for CMP12 (sensor_w=4144, crop_right=4080, codec=6)
    meta_cmp12 = RawFrameMeta(
        sensor_w=VFE_CMP12_STRIDE_PX, sensor_h=VFE_RAW_H,
        crop_top=0, crop_left=0, crop_bottom=VFE_RAW_H, crop_right=VFE_RAW_W,
        bpp=12, cfa_id=1, codec=CODEC_PANA_CMP_V6,
        fps_num=24000, fps_den=1001,
        wb_r=256, wb_g=256, wb_b=256,
        black_r=128, black_g=128, black_b=128, white_level=4095,
    )
    assert pack_ypr_header_raw(
        sensor_w=VFE_CMP12_STRIDE_PX, crop_right=VFE_RAW_W, codec=YPR_CODEC_PANA_CMP_V6,
        version=2, data_offset=YPR_V2_DATA_OFFSET, n_frames=20,
    ) == pack_ypr_header(meta_cmp12, version=2, data_offset=YPR_V2_DATA_OFFSET, n_frames=20)

    # C6 12-bit roundtrip: smooth 12b gradient -> pack_cmp_v6_12b -> LibRaw (_LibRawFastBridge, h=32) & pure-Python (h=20)
    gx_32 = np.linspace(200.0, 3400.0, 112, dtype=np.float64)
    gy_32 = np.linspace(0.0, 300.0, 32, dtype=np.float64)[:, None]
    img_c6 = np.clip(gx_32[None, :] + gy_32 + rng.normal(0.0, 3.0, size=(32, 112)), 128, 3900).astype(np.uint16)
    c6_bytes = pack_cmp_v6_12b(img_c6)
    assert len(c6_bytes) == (112 // 14) * 32 * 16
    dec_c6_py = unpack_cmp_v6_12b(c6_bytes, 112, 32)
    assert np.array_equal(dec_c6_py, img_c6), "Pure-Python panasonicC6 12-bit lossless roundtrip mismatch!"
    meta_c6_32 = RawFrameMeta(
        sensor_w=112, sensor_h=32, crop_top=0, crop_left=0, crop_bottom=32, crop_right=108,
        bpp=12, cfa_id=1, codec=CODEC_PANA_CMP_V6, wb_r=256, wb_g=256, wb_b=256,
        black_r=128, black_g=128, black_b=128, white_level=4095,
    )
    dec_c6_lr = decode_bayer_frame(meta_c6_32, c6_bytes, crop_active=True)
    assert np.array_equal(dec_c6_lr, img_c6[:, :108]), "LibRaw panasonicC6 12-bit decode mismatch vs Python!"
    # Regression guard for upstream LibRaw `panasonicC6_load_raw()` (`row < raw_height - 15` bug):
    # heights not divisible by 16 (such as 1080 = 67*16 + 8) must still decode bit-exact across multiple frames.
    for h_unaligned in (34, 40):
        img_u = rng.integers(128, 3900, size=(h_unaligned, 112), dtype=np.uint16)
        b_u = pack_cmp_v6_12b(img_u)
        py_u = unpack_cmp_v6_12b(b_u, 112, h_unaligned)
        meta_u = RawFrameMeta(
            sensor_w=112, sensor_h=h_unaligned, crop_top=0, crop_left=0, crop_bottom=h_unaligned, crop_right=108,
            bpp=12, cfa_id=1, codec=CODEC_PANA_CMP_V6, wb_r=256, wb_g=256, wb_b=256,
            black_r=128, black_g=128, black_b=128, white_level=4095,
        )
        for _ in range(2):
            lr_u = decode_bayer_frame(meta_u, b_u, crop_active=True)
            assert lr_u.shape == (h_unaligned, 108) and np.array_equal(lr_u, py_u[:, :108]), (
                f"LibRaw C6 trailing-row mismatch at h={h_unaligned} (h % 16 = {h_unaligned % 16})"
            )
    # Also exercise < 32 row fallback path in decode_bayer_frame
    meta_c6_16 = RawFrameMeta(
        sensor_w=112, sensor_h=16, crop_top=0, crop_left=0, crop_bottom=16, crop_right=112,
        bpp=12, cfa_id=1, codec=CODEC_PANA_CMP_V6, wb_r=256, wb_g=256, wb_b=256,
        black_r=128, black_g=128, black_b=128, white_level=4095,
    )
    assert np.array_equal(decode_bayer_frame(meta_c6_16, c6_bytes[: len(c6_bytes) // 2], crop_active=False), img_c6[:16])

    # Pure-stdlib CMP12 slice linearity verifier (20 rows x 4144 stride px = 94,720 B, active 4080 px)
    x_cmp = np.linspace(200.0, 3500.0, VFE_CMP12_STRIDE_PX, dtype=np.float64)
    y_cmp = np.linspace(0.0, 350.0, 20, dtype=np.float64)[:, None]
    synth_cmp = np.clip(x_cmp[None, :] + y_cmp + rng.normal(0.0, 4.0, size=(20, VFE_CMP12_STRIDE_PX)), 128, 3950).astype(np.uint16)
    synth_cmp_b = pack_cmp_v6_12b(synth_cmp)
    assert len(synth_cmp_b) == 20 * VFE_CMP12_PITCH
    rows_cmp_py = unpack_cmp_v6_12b_rows_py(synth_cmp_b, stride_px=VFE_CMP12_STRIDE_PX, active_w=VFE_RAW_W)
    assert np.array_equal(np.asarray(rows_cmp_py, dtype=np.uint16), synth_cmp[:, :VFE_RAW_W])
    st_cmp = verify_bayer_cmp12_slice(synth_cmp_b, stride_px=VFE_CMP12_STRIDE_PX, active_w=VFE_RAW_W, min_corr=0.998)
    assert st_cmp["linear_ok"] and st_cmp["gr_gb_corr"] > 0.998 and "panasonicC6" in str(st_cmp["detected_format"]), f"CMP12 verifier failed: {st_cmp}"
    swiz_cmp = bytearray(synth_cmp_b)
    for k in range(0, len(swiz_cmp) // 8192 - 2, 2):
        a0, a1 = k * 8192, (k + 1) * 8192
        b0, b1 = (k + 2) * 8192, (k + 3) * 8192
        swiz_cmp[a0:a1], swiz_cmp[b0:b1] = swiz_cmp[b0:b1], swiz_cmp[a0:a1]
    st_cmp_swiz = verify_bayer_cmp12_slice(bytes(swiz_cmp), stride_px=VFE_CMP12_STRIDE_PX, active_w=VFE_RAW_W, min_corr=0.998)
    assert not st_cmp_swiz["linear_ok"], f"CMP12 verifier failed to reject 8 KiB swizzled slice: {st_cmp_swiz}"

    # Palier 2B continuous FHD RAW caves & streaming auto-EOF YPRW v2 (n_frames = 0) roundtrip
    from tools.raw_video_probe import (
        BENCH_CTRL_VA,
        RING_DRAM_LIMIT_PA,
        VSYNC_CTRL_VA,
        build_raw_recorder_cave,
        build_vsync_ring_cave,
    )
    from tools.ypr2dng import expected_ypr_frame_bytes

    vsync_ring = build_vsync_ring_cave()
    assert VSYNC_CAVE_VA + len(vsync_ring) <= VSYNC_CTRL_VA and len(vsync_ring) <= 160
    rec_cave = build_raw_recorder_cave()
    assert BENCH_CAVE_VA + len(rec_cave) <= BENCH_CTRL_VA and len(rec_cave) > 256
    assert expected_ypr_frame_bytes(meta_c6_32) == len(c6_bytes)
    assert (RING_DRAM_LIMIT_PA - RAW_DRAM_PA_MIN) // (2304 * 1080) >= 220

    with tempfile.TemporaryDirectory(prefix="gh5s_ypr_stream_") as td:
        stream_ypr = Path(td) / "stream_eof.ypr"
        doff = 4096
        hdr_s = pack_ypr_header(meta_c6_32, version=2, data_offset=doff, n_frames=0)
        e0 = struct.pack(YPR_FRM_FMT, 0, len(c6_bytes), 0)
        with open(stream_ypr, "wb") as f:
            f.write(hdr_s)
            f.write(e0)
            f.write(b"\x00" * (doff - len(hdr_s) - len(e0)))
            f.write(c6_bytes * 3)
        frames = list(iter_ypr_frames(stream_ypr))
        assert len(frames) == 3, f"Expected 3 auto-EOF frames, got {len(frames)}"
        for idx_f, (fi, _pts, m_f, pl) in enumerate(frames):
            assert fi == idx_f and len(pl) == len(c6_bytes)
            assert np.array_equal(decode_bayer_frame(m_f, pl, crop_active=True), img_c6[:, :108])

    print("[PASS] RAW Video Phase-1/2B offline kit (.YPR 12b/14b C7 + HW CMP12 C6 + Palier 2B ring/μITRON4 + streaming auto-EOF + Voie B YPLG10) verified")


def main() -> int:
    caves_only = "--caves-only" in sys.argv[1:]
    test_caves_disasm()
    test_bitrate_math_standalone()
    test_modular_lut_and_wifi_suite()
    test_persistent_always_on_standalone()
    test_webusb_bundle()
    test_raw_video_phase1_offline()
    if caves_only:
        print("\nALL STANDALONE CAVE & MATH CHECKS PASSED 100%!")
        return 0
    fw_dir = _resolve_fw_dir()
    stock_prog, stock_pb2, stock_pb5 = load_decrypted_v25(fw_dir)
    actual_vsync_u32 = struct.unpack_from("<I", stock_prog, VSYNC_HOOK_VA - PROG_BASE)[0]
    assert actual_vsync_u32 == VSYNC_HOOK_STOCK_U32, (
        f"Stock V2.5 VSync hook mismatch @ 0x{VSYNC_HOOK_VA:08x}: "
        f"0x{actual_vsync_u32:08x} != 0x{VSYNC_HOOK_STOCK_U32:08x}"
    )
    test_descriptors_against_v25(stock_prog)
    test_video_menu_relocation_against_v25(stock_prog)
    test_bitrates_against_v25(stock_prog)
    test_no_mid_instruction_branch_collisions(stock_prog, stock_pb2, stock_pb5)
    test_all_feature_matrix(stock_prog, stock_pb2, stock_pb5)
    test_persistent_always_on_against_v25(fw_dir, stock_prog)
    print("\nALL OFFLINE VERIFICATION CHECKS PASSED 100%!")
    return 0


if __name__ == "__main__":
    sys.exit(main())

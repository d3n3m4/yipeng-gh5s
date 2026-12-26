"""
Yi Peng Cinema OS — Full-Screen Custom Cinema Menu & LiveView Cinema/Audio HUD.

Installs the freestanding Thumb-2 C engine (`osd_c/osd_cinema.bin`) into the
verified 0xFF cave at 0x06AA6000..0x06AAE000, and installs two clean 4-byte
single-instruction Thumb-2 `bl` hooks in `program`:

  1. 0x062DE8C8 (AVIO_PLANE_SetGfxDisplaySource):
     Stock:  bl 0x0617E256 (0xf69f 0xfcc5) — normalizes src->fb_addr bit 31
     Hooked: bl 0x06AA6000 (osd_gfx_hook)  — draws HUD / 4-card full-screen menu
             directly onto LCD/EVF uncached framebuffer (HDMI output != 0 untouched),
             logs live geometry into G_OSD_CTRL (0x06AA5F00), then runs stock bit-31 strip.

  2. 0x0608B904 (Task 240 main UI message handler):
     Stock:  bl 0x0608B558 (0xf7ff 0xfe28) — dispatches UI_Msg*
     Hooked: bl 0x06AA6004 (osd_key_hook)  — toggles full-screen menu on Fn4/Delete,
             handles menu navigation (UP/DOWN/LEFT/RIGHT/CENTER/DISP), swallows
             events while menu is open (except Shutter/REC which exit & shoot!),
             and tail-calls stock 0x0608B559 otherwise.

Zero postboot1 / postboot2 / osddata edits. 100% compatible with --aspect-modes,
--enable-open-gate, --lpcm24-menu, --photo-full-raw, and --film-sim.
"""
from __future__ import annotations

from pathlib import Path

from .asm import ThumbBuilder, thumb_bl
from .common import G_OSD_CODE_BASE, G_OSD_CTRL_BASE, PatchSet

# Verified stock V2.5 hook sites in `program`
OSD_GFX_HOOK_VA = 0x062DE8C8
OSD_GFX_STOCK_BL = thumb_bl(OSD_GFX_HOOK_VA, 0x0617E256)    # 0xf69f, 0xfcc5
OSD_GFX_ENTRY_VA = G_OSD_CODE_BASE + 0x00                   # 0x06AA6000

OSD_KEY_HOOK_VA = 0x0608B904
OSD_KEY_STOCK_BL = thumb_bl(OSD_KEY_HOOK_VA, 0x0608B558)    # 0xf7ff, 0xfe28
OSD_KEY_ENTRY_VA = G_OSD_CODE_BASE + 0x04                   # 0x06AA6004

OSD_FLIP_HOOK_VA = 0x062DE844                               # AVIO_PLANE_ChangeGfxDisplayAddress (60Hz flip!)
OSD_FLIP_STOCK_BL = thumb_bl(OSD_FLIP_HOOK_VA, 0x0617E256)  # 0xf69f, 0xfd07
OSD_FLIP_ENTRY_VA = G_OSD_CODE_BASE + 0x08                  # 0x06AA6008

OSD_PARAM_HOOK_VA = 0x062DE63C                              # AVIO_PLANE_SetGfxDisplayParam (fast plane update)
OSD_PARAM_STOCK_BL = thumb_bl(OSD_PARAM_HOOK_VA, 0x0617E256)# 0xf69f, 0xfe0b
OSD_PARAM_ENTRY_VA = G_OSD_CODE_BASE + 0x0C                 # 0x06AA600C

OSD_FLIP2_HOOK_VA = 0x062DEBFE                              # AVIO_PLANE_ChangeGfxDisplayAddress2 (real 60Hz postboot1 GUI flip!)
OSD_FLIP2_STOCK_BL = thumb_bl(OSD_FLIP2_HOOK_VA, 0x0617E256)# 0xf69f, 0xfb2a
OSD_FLIP2_ENTRY_VA = G_OSD_CODE_BASE + 0x10                 # 0x06AA6010

OSD_INIT_LANG_VA = G_OSD_CTRL_BASE + 0xF8                 # 0x06AA5FF8 (0=EN, 1=FR, 2=ES, 3=DE, 4=IT)
OSD_LANG_CODES = {"en": 0, "fr": 1, "es": 2, "de": 3, "it": 4}

# Autonomous FHD 12-bit RAW Video engine (postboot4 cave 0x06AC6000..0x06AC7BFF below OsdHist)
OSD_VSYNC_HOOK_VA = 0x0623DC38                              # unique `bl 0x06339688` (VFE_COMMIT wrapper)
OSD_VSYNC_STOCK_BL = thumb_bl(OSD_VSYNC_HOOK_VA, 0x06339688)
OSD_VSYNC_CAVE_VA = 0x06AC6000                              # 108B lock-free VSync ring producer
OSD_VSYNC_CTRL_VA = 0x06AC6100                              # 64B VSyncRingCtrl (uncached @ 0x86AC6100)
OSD_VSYNC_CTRL_UNC = 0x86AC6100
OSD_RAW_REC_CTRL_VA = 0x06AC6200                            # 256B RawRecCtrl (uncached @ 0x86AC6200)
OSD_RAW_REC_CODE_VA = 0x06AC6300                            # <= 6,400B μITRON4 SD consumer task
OSD_RAW_REC_MAX_SIZE = 0x1900

# Offloaded static Noto Sans AA font bitmaps in postboot4 cave above G_FILM_SIM_EXT (0x06AC8000..0x06ACA3B0)
OSD_FONTS_VA = 0x06ACA800
OSD_FONTS_MAX_SIZE = 0xA800

# Always-On Bidirectional Wi-Fi RTOS Bridge in postboot4 cave (0x06AD5000..0x06AD6FFF; 0 rootfs1 edits!)
OSD_WIFI_CODE_VA = 0x06AD5000
OSD_WIFI_MAX_SIZE = 0x1000
OSD_WIFI_STATE_VA = 0x06AD6000
OSD_WIFI_STATE_SIZE = 0x1000
OSD_WIFI_SET_HOOK_VA = 0x07783D42                           # postboot5: bl netmw_set_target_name (0x07780DAA)
OSD_WIFI_SET_STOCK_BL = thumb_bl(OSD_WIFI_SET_HOOK_VA, 0x07780DAA)
OSD_WIFI_LENS_HOOK_VA = 0x07781CF0                          # postboot5: bl lens_info_fmt (0x0779D41E)
OSD_WIFI_LENS_STOCK_BL = thumb_bl(OSD_WIFI_LENS_HOOK_VA, 0x0779D41E)

OSD_BIN_PATH = Path(__file__).resolve().parent.parent / "osd_c" / "osd_cinema.bin"
OSD_FONTS_BIN_PATH = Path(__file__).resolve().parent.parent / "osd_c" / "osd_fonts.bin"
OSD_RAW_REC_BIN_PATH = Path(__file__).resolve().parent.parent / "osd_c" / "osd_raw_rec.bin"
OSD_WIFI_BIN_PATH = Path(__file__).resolve().parent.parent / "osd_c" / "osd_wifi_bridge.bin"


def build_osd_vsync_ring_cave() -> bytes:
    """
    Build the resident lock-free VSync ring-buffer producer cave @ 0x06AC6000 (postboot4).
    Strictly ZERO stack touch, ZERO RTOS/FS calls, uses only caller-saved r0..r3, r12.
    When VSyncRingCtrl.state == IDLE (0), executes 6 instructions (< 15 ns) and tail-calls 0x06339688.
    """
    tb = ThumbBuilder(OSD_VSYNC_CAVE_VA)

    tb.mov32(0, OSD_VSYNC_CTRL_UNC)         # r0 = 0x86AC6100 (uncached VSyncRingCtrl)
    tb.ldr(1, 0, 0x00)                      # r1 = state
    tb.cmp_imm(1, 1)                        # VSTATE_RECORDING
    tb.b("check_rec", cond="eq")
    tb.cmp_imm(1, 2)                        # VSTATE_DISARMING
    tb.b("tail", cond="ne")                 # IDLE (0) or STOPPED (3) -> fast-path tail!

    # VSync N+1 drain complete: frame (prod_frames - 1) DMA has finished!
    tb.movs(1, 3)                           # VSTATE_STOPPED
    tb.str_(1, 0, 0x00)
    tb.b("tail")

    tb.label("check_rec")
    tb.ldr(12, 0, 0x24)                     # r12 = VFE_SHADOW (0x08191D34, cached)
    tb.ldr(1, 0, 0x04)                      # r1 = stop_req
    tb.cmp_imm(1, 0)
    tb.b("do_disarm", cond="ne")
    tb.ldr(1, 0, 0x2C)                      # r1 = prod_frames
    tb.ldr(2, 0, 0x30)                      # r2 = cons_frames
    tb.hw(0x1A8A)                           # subs r2, r1, r2 (used = prod - cons)
    tb.ldr(3, 0, 0x28)                      # r3 = ring_max_used (ring_frames - 2)
    tb.cmp_reg(2, 3)
    tb.b("do_capture", cond="lo")
    tb.movs(2, 1)
    tb.str_(2, 0, 0x34)                     # overflow_flag = 1
    tb.b("do_disarm")

    tb.label("do_capture")
    tb.adds_imm8(1, 1)                      # prod_frames + 1
    tb.str_(1, 0, 0x2C)
    tb.hw(0xE9D0, 0x2302)                   # ldrd r2, r3, [r0, #8] (cur_pa, frame_bytes; 8B aligned!)
    tb.hw(0x18D3)                           # adds r3, r2, r3 (next_pa)
    tb.ldr(1, 0, 0x14)                      # r1 = ring_end_pa
    tb.cmp_reg(3, 1)
    tb.b("store_next", cond="lo")
    tb.ldr(3, 0, 0x10)                      # wrap -> ring_base_pa
    tb.label("store_next")
    tb.str_(3, 0, 0x08)                     # cur_pa = next_pa
    tb.ldr(3, 0, 0x18)                      # r3 = row_pitch
    tb.hw(0x18D3)                           # adds r3, r2, r3 (odd_PA = even_PA + row_pitch)
    tb.ldr(1, 0, 0x1C)                      # r1 = ctrl_on
    tb.b("commit_shadow")

    tb.label("do_disarm")
    tb.movs(1, 2)                           # VSTATE_DISARMING
    tb.str_(1, 0, 0x00)
    tb.movs(2, 0)
    tb.movs(3, 0)
    tb.ldr(1, 0, 0x20)                      # ctrl_off = 0x20000000

    tb.label("commit_shadow")
    tb.str_(2, 12, 0x04)                    # VFE_SHADOW+0x004 = even_PA
    tb.str_(3, 12, 0x0C)                    # VFE_SHADOW+0x00C = odd_PA
    tb.str_(1, 12, 0x158)                   # VFE_SHADOW+0x158 = ctrl_on / ctrl_off

    tb.label("tail")
    tb.b_w(0x06339688)                      # tail-call stock VFE_COMMIT wrapper

    tb.align4()
    code = tb.finish()
    assert OSD_VSYNC_CAVE_VA + len(code) <= OSD_VSYNC_CTRL_VA, f"OSD VSync cave overflow: {len(code)} B"
    return code


def load_osd_raw_rec_binary() -> bytes:
    if not OSD_RAW_REC_BIN_PATH.exists():
        raise FileNotFoundError(
            f"Compiled RAW recorder binary not found at {OSD_RAW_REC_BIN_PATH}. "
            "Run `python3 osd_c/build_osd.py` first."
        )
    raw = OSD_RAW_REC_BIN_PATH.read_bytes()
    assert len(raw) >= 16 and len(raw) % 2 == 0, f"Invalid osd_raw_rec.bin size: {len(raw)}"
    assert len(raw) <= OSD_RAW_REC_MAX_SIZE, f"osd_raw_rec.bin exceeds {OSD_RAW_REC_MAX_SIZE} B ({len(raw)} B)"
    return raw


def load_osd_fonts_binary() -> bytes:
    if not OSD_FONTS_BIN_PATH.exists():
        raise FileNotFoundError(
            f"Compiled OSD fonts binary not found at {OSD_FONTS_BIN_PATH}. "
            "Run `python3 osd_c/build_osd.py` first."
        )
    raw = OSD_FONTS_BIN_PATH.read_bytes()
    assert len(raw) >= 16 and len(raw) % 2 == 0, f"Invalid osd_fonts.bin size: {len(raw)}"
    assert len(raw) <= OSD_FONTS_MAX_SIZE, f"osd_fonts.bin exceeds {OSD_FONTS_MAX_SIZE} B ({len(raw)} B)"
    return raw


def load_osd_wifi_binary() -> bytes:
    if not OSD_WIFI_BIN_PATH.exists():
        raise FileNotFoundError(
            f"Compiled Wi-Fi bridge binary not found at {OSD_WIFI_BIN_PATH}. "
            "Run `python3 osd_c/build_osd.py` first."
        )
    raw = OSD_WIFI_BIN_PATH.read_bytes()
    assert len(raw) >= 8 and len(raw) % 2 == 0, f"Invalid osd_wifi_bridge.bin size: {len(raw)}"
    assert len(raw) <= OSD_WIFI_MAX_SIZE, f"osd_wifi_bridge.bin exceeds {OSD_WIFI_MAX_SIZE} B ({len(raw)} B)"
    return raw


def load_osd_binary() -> bytes:
    if not OSD_BIN_PATH.exists():
        raise FileNotFoundError(
            f"Compiled OSD binary not found at {OSD_BIN_PATH}. "
            "Run `python3 osd_c/build_osd.py` first."
        )
    raw = OSD_BIN_PATH.read_bytes()
    assert len(raw) >= 16 and len(raw) % 2 == 0, f"Invalid osd_cinema.bin size: {len(raw)}"
    assert len(raw) <= 0x22000, f"osd_cinema.bin exceeds 136 KiB cave ({len(raw)} bytes)"
    return raw


def apply_osd_cinema(ps: PatchSet, enable_key_hook: bool = True, lang: str = "en") -> None:
    """Install Yi Peng Cinema OS freestanding binary and AVIO/Task240 hooks."""
    mod = "osd_cinema"
    payload = load_osd_binary()

    # 0. Pre-zero OsdCtrl (0x06AA5F00..0x06AA5FF7) & OsdHist (0x06AC7C00..0x06AC7DFF) in NAND/RAM
    #    so cold-boot never observes 0xFFFFFFFF (all flags=1) before get_ctrl() completes on SMP!
    ps.add_cave_bytes(G_OSD_CTRL_BASE, b"\x00" * 0xF8, "Yi Peng OS pre-zeroed OsdCtrl block (248B)", mod)
    ps.add_cave_bytes(0x06AC7C00, b"\x00" * 0x200, "Yi Peng OS pre-zeroed OsdHist block (512B)", mod)

    # 0b. Boot language flag in control cave (0x06AA5FF8: 0=EN, 1=FR, 2=ES, 3=DE, 4=IT)
    #     Always emitted (even for 0=EN) so `--ram-hotswap --osd-lang en` cleanly resets prior non-EN state.
    lang_code = OSD_LANG_CODES[lang.lower()]
    ps.add_u32(OSD_INIT_LANG_VA, 0xFFFFFFFF, lang_code, f"Yi Peng OS default boot language ({lang.upper()})", mod)

    # 1. Place compiled freestanding Thumb-2 binary in verified 0xFF cave @ 0x06AA6000 (postboot3)
    ps.add_cave_bytes(
        G_OSD_CODE_BASE,
        payload,
        f"Yi Peng Cinema OS Thumb-2 engine ({len(payload)}B @ 0x{G_OSD_CODE_BASE:08x})",
        mod,
    )

    # 1a. Place offloaded Noto Sans AA font bitmaps in postboot4 cave @ 0x06ACA800
    fonts_bin = load_osd_fonts_binary()
    ps.add_cave_bytes(
        OSD_FONTS_VA,
        fonts_bin,
        f"Yi Peng OS Noto Sans AA fonts ({len(fonts_bin)}B @ 0x{OSD_FONTS_VA:08x})",
        mod,
    )

    # 1b. Place autonomous FHD 12-bit RAW Video engine in postboot4 cave (0x06AC6000..0x06AC7BFF)
    vsync_cave = build_osd_vsync_ring_cave()
    raw_rec_bin = load_osd_raw_rec_binary()
    ps.add_cave_bytes(
        OSD_VSYNC_CAVE_VA,
        vsync_cave,
        f"Yi Peng OS VSync RAW ring producer cave ({len(vsync_cave)}B @ 0x{OSD_VSYNC_CAVE_VA:08x})",
        mod,
    )
    ps.add_cave_bytes(OSD_VSYNC_CTRL_VA, b"\x00" * 0x40, "Yi Peng OS pre-zeroed VSyncRingCtrl (64B)", mod)
    ps.add_cave_bytes(OSD_RAW_REC_CTRL_VA, b"\x00" * 0x100, "Yi Peng OS pre-zeroed RawRecCtrl (256B)", mod)
    ps.add_cave_bytes(
        OSD_RAW_REC_CODE_VA,
        raw_rec_bin,
        f"Yi Peng OS μITRON4 RAW SD consumer ({len(raw_rec_bin)}B @ 0x{OSD_RAW_REC_CODE_VA:08x})",
        mod,
    )

    # 1c. Hook VSync VFE_COMMIT wrapper @ 0x0623DC38 (0 stack, <15ns IDLE fast-path)
    ps.add_bytes(
        OSD_VSYNC_HOOK_VA,
        OSD_VSYNC_STOCK_BL,
        thumb_bl(OSD_VSYNC_HOOK_VA, OSD_VSYNC_CAVE_VA),
        "VSync VFE_COMMIT RAW ring hook (0x0623DC38 -> 0x06AC6000)",
        mod,
    )

    # 1d. Place Always-On Bidirectional Wi-Fi RTOS Bridge in postboot4 cave (0x06AD5000..0x06AD6FFF)
    #     and hook postboot5 `netmw_set_target_name` & `lens_info_fmt` call sites (0 rootfs1 writes!)
    wifi_bin = load_osd_wifi_binary()
    ps.add_cave_bytes(
        OSD_WIFI_CODE_VA,
        wifi_bin,
        f"Yi Peng Always-On Wi-Fi RTOS bridge ({len(wifi_bin)}B @ 0x{OSD_WIFI_CODE_VA:08x})",
        mod,
    )
    ps.add_cave_bytes(
        OSD_WIFI_STATE_VA,
        b"\x00" * OSD_WIFI_STATE_SIZE,
        "Yi Peng Wi-Fi RTOS bridge state & .YP3 staging (4096B pre-zeroed)",
        mod,
    )
    ps.add_bytes(
        OSD_WIFI_SET_HOOK_VA,
        OSD_WIFI_SET_STOCK_BL,
        thumb_bl(OSD_WIFI_SET_HOOK_VA, OSD_WIFI_CODE_VA + 0x00),
        "Wi-Fi Always-On control tunnel (postboot5 0x07783D42 -> 0x06AD5000)",
        mod,
    )
    ps.add_bytes(
        OSD_WIFI_LENS_HOOK_VA,
        OSD_WIFI_LENS_STOCK_BL,
        thumb_bl(OSD_WIFI_LENS_HOOK_VA, OSD_WIFI_CODE_VA + 0x04),
        "Wi-Fi Always-On telemetry tunnel (postboot5 0x07781CF0 -> 0x06AD5004)",
        mod,
    )

    # 2. Hook all 3 LCD/EVF VOU0 OSD plane setup & 60Hz VSync page-flip sites (HDMI output != 0 untouched!)
    ps.add_bytes(
        OSD_GFX_HOOK_VA,
        OSD_GFX_STOCK_BL,
        thumb_bl(OSD_GFX_HOOK_VA, OSD_GFX_ENTRY_VA),
        "OSD plane setup hook (AVIO_PLANE_SetGfxDisplaySource -> 0x06AA6000)",
        mod,
    )
    ps.add_bytes(
        OSD_FLIP_HOOK_VA,
        OSD_FLIP_STOCK_BL,
        thumb_bl(OSD_FLIP_HOOK_VA, OSD_FLIP_ENTRY_VA),
        "OSD 60Hz VSync page-flip hook (AVIO_PLANE_ChangeGfxDisplayAddress -> 0x06AA6008)",
        mod,
    )
    ps.add_bytes(
        OSD_PARAM_HOOK_VA,
        OSD_PARAM_STOCK_BL,
        thumb_bl(OSD_PARAM_HOOK_VA, OSD_PARAM_ENTRY_VA),
        "OSD fast plane update hook (AVIO_PLANE_SetGfxDisplayParam -> 0x06AA600C)",
        mod,
    )
    ps.add_bytes(
        OSD_FLIP2_HOOK_VA,
        OSD_FLIP2_STOCK_BL,
        thumb_bl(OSD_FLIP2_HOOK_VA, OSD_FLIP2_ENTRY_VA),
        "OSD 60Hz postboot1 GUI page-flip hook (AVIO_PLANE_ChangeGfxDisplayAddress2 -> 0x06AA6010)",
        mod,
    )

    # 3. Hook Task 240 UI message dispatcher @ 0x0608B904 (physical buttons & consume)
    if enable_key_hook:
        new_key_bl = thumb_bl(OSD_KEY_HOOK_VA, OSD_KEY_ENTRY_VA)
        ps.add_bytes(
            OSD_KEY_HOOK_VA,
            OSD_KEY_STOCK_BL,
            new_key_bl,
            "UI key event hook (Task 240 dispatch -> 0x06AA6004)",
            mod,
        )

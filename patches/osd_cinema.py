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

from .asm import thumb_bl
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

OSD_BIN_PATH = Path(__file__).resolve().parent.parent / "osd_c" / "osd_cinema.bin"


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

    # 1. Place compiled freestanding Thumb-2 binary in verified 0xFF cave @ 0x06AA6000
    ps.add_cave_bytes(
        G_OSD_CODE_BASE,
        payload,
        f"Yi Peng Cinema OS Thumb-2 engine ({len(payload)}B @ 0x{G_OSD_CODE_BASE:08x})",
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

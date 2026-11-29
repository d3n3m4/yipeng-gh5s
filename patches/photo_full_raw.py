"""
Full-Sensor Still Photo RAW (`.RW2` 14-bit / 12-bit) patch module for GH5S V2.5.

Overrides the 4:3 Still Photo active sensor crop (`3680x2760`) to capture the full multi-aspect
Sony IMX294CJK sensor envelope (sensor table 0x069B67B8 / 0x069B68AC already reads out `4096x2778`
active pixels inside `4176x2840` raw total):

  - `4016x2760` (Target A, default): 11.08 MP (+12.7% vs 3:2, +9.1% vs 4:3). Native dims
    already present in Panasonic's own Row 1 of `0x069B4C60` (`0x069B4C88`, modes 0x1005/0x1006),
    generous Bayer margin (40 px H / 9 px V), 19.01 MiB 14-bit v5 RAW, even 8-px-aligned `x=168`
    crop for embedded `JpgFromRaw` (`0x062EE32C`).
  - `4080x2760` (Target B-safe): 11.26 MP (99.0% sensor width, exact stock 4:3 height `2760`),
    even 8-px-aligned `x=200` crop in `0x062EE32C`, identical vertical margins to stock 4:3.
  - `4080x2768` (Target B-max): 11.29 MP (99.2% of active sensor, 16x16 aligned, 8 px H / 5 px V
    Bayer margin, ~19.7 MiB 14-bit v5 RAW; note `0x062EE32C` JpgFromRaw crop X is odd `x=195`).

Architecture (zero postboot2 edits; 100% isolated from `open_gate.py`):
  - `postboot2` RW2 IFD0 writer (`0x073E2758` / `0x07017428`) is 100% data-driven from `program`.
  - RAW DMA allocator (`0x061ED8EE`) uses `Pool #2` (`class 17 = 0x11`, Group 1 variable-size
    arena — NO 18 MiB fixed-block limit; Group 3's 18 MiB block is unused by all 19 pools).
  - Writes `(H << 16) | W` to `G_PHOTO_RAW_WH` (`0x06AA1008`) and patches ONLY the Still RAW
    sensor crop tables (`0x069B4C60` Row 0[0] & `0x069B4D00` Row 4[0]), the `.RW2` IFD0
    `SensorBorders` call (`0x061C4AD6` inside `0x061C4A86`), and the LiveView ISP crop (`0x061C3382`,
    guarded to Still Photo mode via `is_video_mode()`).
  - INTENTIONALLY DOES NOT PATCH `0x061C2C3C` (`0x061C2A2E(286)` global Picture-Size-ID 4:3 L)
    or `0x061C401A` (`0x061C4016` global 4:3 default):
      * Patching `0x061C2C3C` breaks every exact cross-multiplication aspect classifier
        (`0x061D4AB0` returns `0` invalid aspect instead of `1` for 4:3 -> corrupts `[r5+279]` in
        the hardware ISP RAW->YC driver `0x060BE256`/`0x060BD2E2`; `0x061D4B00` returns 3:2
        `1620x1080` instead of 4:3 `1440x1080`; `0x0629E222` skips `[r4+96]`).
      * Patching `0x061C401A` causes an unsigned underflow at `0x0633E32C` (`3680 - 4016 =
        0xFFFFFEB0 -> lsrs #1 -> 2,147,483,480`).
    Keeping both stock lets `JpgFromRaw` (1920x1440), Quick Review (1440x1080), and the entire
    hardware RAW->YC ISP pipeline run 100% stock 4:3 while `.RW2` records full-sensor Bayer RAW
    and full-sensor `SensorBorders`!
"""
from __future__ import annotations

import struct

from .asm import ThumbBuilder, thumb_b_w, thumb_bl, thumb_movw
from .common import G_PHOTO_RAW_CODE_BASE, G_PHOTO_RAW_WH, PatchSet

MODULE = "photo_full_raw"

# Verified stock V2.5 zero-arg video-mode helpers:
#   0x061F76BA: 1 in Creative Video M / Video framing, 0 in Still Photo
#   0x0613B7A2: 1 while Movie REC is active
FN_IS_CREATIVE_VIDEO = 0x061F76BA
FN_IS_MOVIE_REC = 0x0613B7A2
FN_RAW_INFO_ASPECT_WH = 0x0629DED4  # Called at 0x061C4AD6 inside 0x061C4A86 (RW2 raw_info filler)

PHOTO_FULL_RAW_PROFILES: dict[str, tuple[int, int]] = {
    "4016x2760": (4016, 2760),  # Target A (default): 11.08 MP, native 0x069B4C88, 19.01 MiB 14-bit v5 RAW
    "4080x2760": (4080, 2760),  # Target B-safe: 11.26 MP, exact stock 4:3 H=2760, even x=200 JpgFromRaw crop
    "4080x2768": (4080, 2768),  # Target B-max: 11.29 MP, 16x16 aligned, ~19.7 MiB 14-bit v5 RAW
}
DEFAULT_PHOTO_FULL_RAW_PROFILE = "4016x2760"


def build_photo_raw_isp_cave(base_va: int = G_PHOTO_RAW_CODE_BASE) -> tuple[bytes, dict[str, int]]:
    """
    Thumb-2 code cave for Still Photo Full RAW (`0x06AA1A00..0x06AA1F00`):
      1. `photo_raw_borders_hook` (ALWAYS hooked at `0x061C4AD6` inside `0x061C4A86`):
         Calls stock `0x0629DED4(out_ptr, wh_packed)`. When it returns 4:3 L (`3680x2760`) and
         the captured RAW sensor frame in `raw_info` (`[r4+40]-[r4+32]`, `[r4+44]-[r4+36]`) is
         large enough for `G_PHOTO_RAW_WH`, replaces `[out_ptr]` with `(target_W, target_H)` so
         `.RW2` IFD0 `SensorBorders` expose the full sensor without touching global `0x061C2A2E`!
      2. `photo_isp_crop_4x3` + `photo_clamp_x_4488` + `photo_clamp_y_449a` (hooked only when
         `--photo-full-raw` is applied WITHOUT `--aspect-modes`; `open_gate.py` provides both
         when co-enabled).

    Preserves strict 8-byte AAPCS stack alignment everywhere.
    """
    tb = ThumbBuilder(base_va)

    # -----------------------------------------------------------------------
    # 1. RW2 IFD0 SensorBorders hook (`bl` @ 0x061C4AD6 inside 0x061C4A86)
    #    r0 = sp+12 (out [w, h]), r1 = [r5+236], r4 = raw_info* (preserved!)
    # -----------------------------------------------------------------------
    tb.align4()
    tb.label("photo_raw_borders_hook")
    tb.push([0], lr=True)               # save out_ptr (r0) & lr (2 regs = 8B aligned!)
    tb.bl(FN_RAW_INFO_ASPECT_WH)        # stock 0x0629DED4(out_ptr, packed_wh)
    tb.pop([0], lr=True)                # restore out_ptr (r0) & lr
    tb.ldr(1, 0, 0)                     # r1 = stock W
    tb.movw(2, 3680)
    tb.cmp_reg(1, 2)
    tb.b("photo_borders_done", cond="ne")
    tb.ldr(1, 0, 4)                     # r1 = stock H
    tb.movw(2, 2760)
    tb.cmp_reg(1, 2)
    tb.b("photo_borders_done", cond="ne")
    tb.mov32(1, G_PHOTO_RAW_WH)
    tb.ldrh(2, 1, 0)                    # r2 = target_W
    tb.movw(3, 0xFFFF)
    tb.cmp_reg(2, 3)
    tb.b("photo_borders_done", cond="eq")
    tb.cbz(2, "photo_borders_done")
    tb.ldrh(3, 1, 2)                    # r3 = target_H
    # Bounds guard against unsigned underflow at 0x061C4AE8 (sensor_w - target_W)
    # and 0x061C4AF6 (sensor_h - target_H): require actual captured RAW >= target!
    tb.ldr(1, 4, 40)                    # r1  = [r4+40] = sensor_right
    tb.ldr(12, 4, 32)                   # r12 = [r4+32] = sensor_left
    tb.hw(0xEBA1, 0x010C)               # sub.w r1, r1, r12  (actual captured RAW width)
    tb.cmp_reg(1, 2)
    tb.b("photo_borders_done", cond="lo")
    tb.ldr(1, 4, 44)                    # r1  = [r4+44] = sensor_bottom
    tb.ldr(12, 4, 36)                   # r12 = [r4+36] = sensor_top
    tb.hw(0xEBA1, 0x010C)               # sub.w r1, r1, r12  (actual captured RAW height)
    tb.cmp_reg(1, 3)
    tb.b("photo_borders_done", cond="lo")
    tb.str_(2, 0, 0)                    # [sp+12] = target_W
    tb.str_(3, 0, 4)                    # [sp+16] = target_H
    tb.label("photo_borders_done")
    tb.bx_lr()

    # -----------------------------------------------------------------------
    # 2. Standalone ISP crop guard (`b.w` @ 0x061C3382; only hooked if !open_gate)
    # -----------------------------------------------------------------------
    tb.align4()
    tb.label("photo_isp_crop_4x3")
    tb.bl(FN_IS_CREATIVE_VIDEO)         # r0 = 1 if Creative Video M, 0 if Still Photo (r4 preserved!)
    tb.cmp_imm(0, 0)
    tb.b("photo_crop_video_stock", cond="ne")
    tb.bl(FN_IS_MOVIE_REC)              # r0 = 1 if Movie REC active
    tb.cmp_imm(0, 0)
    tb.b("photo_crop_video_stock", cond="ne")
    tb.mov32(1, 0x0861E78C)             # [0x0861E684 + 264]: 2 == Movie pipeline
    tb.ldrb(0, 1, 0)
    tb.cmp_imm(0, 2)
    tb.b("photo_crop_video_stock", cond="eq")
    tb.mov32(1, G_PHOTO_RAW_WH)
    tb.ldrh(0, 1, 0)                    # r0 = W (4016 or 4080)
    tb.str_(0, 4, 0)                    # [r4] = W
    tb.ldrh(0, 1, 2)                    # r0 = H (2760 or 2768)
    tb.b_w(0x061C33CE)
    tb.label("photo_crop_video_stock")
    tb.movw(0, 3680)                    # Keep Video 4K/A 4:3 exact stock!
    tb.str_(0, 4, 0)
    tb.movw(0, 2760)
    tb.b_w(0x061C33CE)

    # Saturating unsigned-underflow guards for 0x061c4424 when standalone profile > 4016x2760
    tb.align4()
    tb.label("photo_clamp_x_4488")
    tb.cmp_reg(12, 4)
    tb.b("photo_clamp_x_zero", cond="lo")
    tb.hw(0xEBAC, 0x0104)               # sub.w r1, r12, r4
    tb.b_w(0x061C448C)
    tb.label("photo_clamp_x_zero")
    tb.movs(1, 0)
    tb.b_w(0x061C448C)

    tb.align4()
    tb.label("photo_clamp_y_449a")
    tb.lsls_imm(5, 5, 1)                # lsls r5, r5, #1
    tb.cmp_reg(7, 3)
    tb.b("photo_clamp_y_zero", cond="lo")
    tb.hw(0x1AF9)                       # subs r1, r7, r3
    tb.b_w(0x061C449E)
    tb.label("photo_clamp_y_zero")
    tb.movs(1, 0)
    tb.b_w(0x061C449E)

    tb.align4()
    code = tb.finish()
    assert base_va + len(code) <= 0x06AA1F00, f"photo_full_raw cave overflow: {len(code)} B"
    return code, dict(tb.labels)


def apply_photo_full_raw(
    ps: PatchSet,
    *,
    profile: str = DEFAULT_PHOTO_FULL_RAW_PROFILE,
    hook_isp_crop: bool = True,
) -> tuple[int, int]:
    """
    Apply Full-Sensor Still Photo RAW (`4:3` slot -> `4016x2760`, `4080x2760`, or `4080x2768`).

    Pass `hook_isp_crop=False` when `--aspect-modes` is also enabled in the same PatchSet:
    `open_gate.py`'s `0x061C3382` hook already reads `G_PHOTO_RAW_WH` for Still Photo mode
    while preserving exact `3680x2760` for Video 4K/A 4:3.
    """
    assert profile in PHOTO_FULL_RAW_PROFILES, (
        f"Unsupported photo_full_raw profile {profile!r}; choose from {tuple(PHOTO_FULL_RAW_PROFILES)}"
    )
    w, h = PHOTO_FULL_RAW_PROFILES[profile]

    # 0. Publish active photo RAW (W, H) at G_PHOTO_RAW_WH (0x06AA1008) + emit code cave
    ps.add_cave_bytes(
        G_PHOTO_RAW_WH,
        struct.pack("<HH", w, h),
        f"Photo Full RAW active (W={w}, H={h})",
        MODULE,
    )
    code, labels = build_photo_raw_isp_cave(G_PHOTO_RAW_CODE_BASE)
    ps.add_cave_bytes(G_PHOTO_RAW_CODE_BASE, code, "Photo Full RAW SensorBorders & ISP guard cave", MODULE)

    # 1. Still RAW active crop tables @ 0x069B4C60 (Row 0[0]) & 0x069B4D00 (Row 4[0], when [0x0861e7cc]!=0)
    ps.add_u32(0x069B4C60, 3680, w, f"Still RAW crop table Row0 4:3 W (3680->{w})", MODULE)
    ps.add_u32(0x069B4D00, 3680, w, f"Still RAW crop table Row4 4:3 W (3680->{w})", MODULE)
    if h != 2760:
        ps.add_u32(0x069B4C64, 2760, h, f"Still RAW crop table Row0 4:3 H (2760->{h})", MODULE)
        ps.add_u32(0x069B4D04, 2760, h, f"Still RAW crop table Row4 4:3 H (2760->{h})", MODULE)

    # 2. Surgical `.RW2` IFD0 SensorBorders override @ 0x061C4AD6 (inside 0x061C4A86 `raw_info` filler).
    #    Leaves global 0x061C2A2E(286) and 0x061C4016 100% stock 3680x2760 so ISP aspect classifiers
    #    (0x061D4AB0 / 0x061D4B00 / 0x0629E222), JpgFromRaw, Quick Review, and 0x0633E32C never break!
    ps.add_bytes(
        0x061C4AD6,
        thumb_bl(0x061C4AD6, FN_RAW_INFO_ASPECT_WH),
        thumb_bl(0x061C4AD6, labels["photo_raw_borders_hook"]),
        f"RW2 raw_info SensorBorders 4:3 -> Full RAW ({w}x{h}) guarded hook",
        MODULE,
    )

    # 3. Shared ISP crop 4:3 @ 0x061C3382 + 0x061C4424 clamp (standalone only; open_gate provides both when co-enabled)
    if hook_isp_crop:
        ps.add_bytes(
            0x061C3382,
            thumb_movw(0, 3680),
            thumb_b_w(0x061C3382, labels["photo_isp_crop_4x3"]),
            f"ISP crop 4:3 -> Photo Full RAW ({w}x{h}) / Video stock guard",
            MODULE,
        )
        if w > 4016 or h > 2760:
            ps.add_bytes(
                0x061C4488,
                bytes.fromhex("aceb0401"),
                thumb_b_w(0x061C4488, labels["photo_clamp_x_4488"]),
                "ISP 0x061c4424 saturating X-offset clamp (4016 - W)",
                MODULE,
            )
            ps.add_bytes(
                0x061C449A,
                bytes.fromhex("f91a6d00"),
                thumb_b_w(0x061C449A, labels["photo_clamp_y_449a"]),
                "ISP 0x061c4424 saturating Y-offset clamp (2760 - H)",
                MODULE,
            )

    return w, h

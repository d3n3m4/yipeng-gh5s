"""
Full-Sensor Still Photo RAW (`.RW2` 14-bit / 12-bit) patch module for GH5S V2.5.

Overrides the 4:3 Still Photo active sensor crop (`3680x2760`, 10.16 MP) to capture the full
multi-aspect Sony IMX294CJK sensor envelope (`4096x2778` active pixels inside `4176x2840` raw
total, sensor tables `0x069B67B8` / `0x069B68AC`):

  - `4080x2768` (default, hardware-verified): 11.29 MP (99.3% of active sensor, exact Open Gate
    match to `--enable-open-gate` video, 16x16 aligned). Writes `Sensor=4104x2784` /
    `Active=4080x2768` (`19.72 MiB` 14-bit v5 `.RW2`, `4080x2784` in Darktable, `4104x2784` in
    LibRaw). Verified on hardware across 11 consecutive captures (14-bit RAW, RAW+JPEG
    `3680x2760`, 12-bit Electronic Shutter, and burst) with zero Optical Black borders.
  - `4080x2760` (hardware-verified): 11.26 MP (`Sensor=4104x2776`, exact stock 4:3 height).
  - `4000x2760` (hardware-verified): 11.04 MP (`Sensor=4032x2776`, `tag_0x002f=8` exact stock).
  - `4016x2760` (optional): 11.08 MP (matches Panasonic's internal Row 1 `0x069B4C88` entry).

Architecture (zero postboot2 edits; 100% isolated from `open_gate.py`):
  - **Breaking the 18.00 MiB single-chunk DRAM limit (`0x061ED95A` / `0x061ED956`):**
    At boot (`0x0618EBC8` / `0x0618EBFC`), Panasonic slices the free DRAM pool
    (`0x0F500000..0x7EDE0000`) into `18.00 MiB` (`0x01200000`) chunks. Single-shot Still Photo
    RAW DMA (`0x061ED8EE`) allocates from `Pool #2` (`class 0x11`, Group 1, `can_coalesce = 0`),
    which returns NULL for any allocation > `18.00 MiB` (causing a capture freeze for > ~10.3 MP).
    Redirecting `0x061ED95A` (`movs r0, #2 -> #1`) and `0x061ED956` (`movs r0, #18 -> #1`) uses
    `Pool #1` (`class 0x42`, Group 4, `can_coalesce = 1`, already used inside `0x061ED8EE` up to
    `64.00 MiB` with the exact same `0x08307a54` context & free path).
  - **Automatic `.RW2` IFD0 metadata:** Panasonic's `postboot2` RW2 writer (`0x073E2758`)
    automatically computes `SensorWidth` (`align_up(W + 24, 72)`), `SensorHeight` (`H + 16`),
    and `SensorBorders` (`L=12, R=W+12, T=8, B=H+8`) directly from `0x069B4C60` / `0x069B4D00`.
    No `0x061C2C3C`, `0x061C401A`, or `0x061C4AD6` hooks are needed, keeping `JpgFromRaw`
    (`1920x1440`), `RAW+JPEG` (`3680x2760`), Quick Review, and ISP aspect classifiers 100% stock.
  - **LiveView framing:** Publishes `(H << 16) | W` at `G_PHOTO_RAW_WH` (`0x06AA1008`) so
    `open_gate.py`'s `0x061C3382` hook (or our standalone cave when `--aspect-modes` is not used)
    widens 4:3 Still Photo LiveView while preserving stock 4:3 Video `4K/A`.
"""
from __future__ import annotations

import struct

from .asm import ThumbBuilder, thumb_b_w, thumb_movw
from .common import G_PHOTO_RAW_CODE_BASE, G_PHOTO_RAW_WH, PatchSet

MODULE = "photo_full_raw"

# Verified stock V2.5 zero-arg video-mode helpers:
#   0x061F76BA: 1 in Creative Video M / Video framing, 0 in Still Photo
#   0x0613B7A2: 1 while Movie REC is active
FN_IS_CREATIVE_VIDEO = 0x061F76BA
FN_IS_MOVIE_REC = 0x0613B7A2

# Still Photo RAW DMA pool selectors inside 0x061ED8EE:
#   0x061ED95A: `movs r0, #0x2`  (0x2002, Pool #2, Group 1, 18.00 MiB single-chunk cap) -> Pool #1 (0x2001)
#   0x061ED956: `movs r0, #0x12` (0x2012, Pool #18, alt/burst path)                     -> Pool #1 (0x2001)
ADDR_RAW_DMA_POOL2 = 0x061ED95A
ADDR_RAW_DMA_POOL18 = 0x061ED956

PHOTO_FULL_RAW_PROFILES: dict[str, tuple[int, int]] = {
    "4080x2768": (4080, 2768),  # Default (HW-verified): 11.29 MP, 99.3% active 4096x2778, 16x16, 19.72 MiB 14b RW2
    "4128x2752": (4128, 2752),  # Full-Width 3:2 Open Gate: 11.36 MP, exact 1.500:1, 16x16, SensorWidth=4176
    "4144x2768": (4144, 2768),  # Max-Envelope 4176-bus test: 11.47 MP, 1.497:1, 16x16, SensorWidth=4176
    "4080x2760": (4080, 2760),  # HW-verified: 11.26 MP, exact stock 4:3 H=2760, 19.63 MiB 14b RW2
    "4000x2760": (4000, 2760),  # HW-verified: 11.04 MP, SensorWidth=4032, tag_0x002f=8 exact stock, 19.35 MiB
    "4016x2760": (4016, 2760),  # Optional: 11.08 MP, Panasonic Row 1 (0x069B4C88) dims
}
DEFAULT_PHOTO_FULL_RAW_PROFILE = "4080x2768"
WIDE_3X2_OG_PROFILE = "4128x2752"

# Full-width IMX294CJK sensor mode descriptors in `program` (all clock total_w = 4176 columns;
# stock margins are left=36, right=44, active_w=4096 -> 36 + 4096 + 44 = 4176):
IMX294_FULL_WIDTH_MODES: tuple[tuple[int, str], ...] = (
    (0x069B67B8, "IMX294 mode 0 (14-bit Still RAW)"),
    (0x069B68AC, "IMX294 mode 1/2 (12-bit ESHTR & 10-bit 4K/A 24/25p)"),
    (0x069B74E0, "IMX294 mode 5 (12-bit Video)"),
    (0x069B77C8, "IMX294 mode 10 (10-bit Video)"),
)


def apply_wide_sensor_envelope(ps: PatchSet, active_w: int = 4128, module: str = MODULE) -> None:
    """
    Widen the software `active_w` window inside Panasonic's 4176-column IMX294CJK sensor modes
    (`36 + 4096 + 44 = 4176` stock) without altering sensor bus clocking (`1044 x 4 = 4176`):
      - `active_w = 4128`: `left = 34, right = 14` (`34 >= 32` proven OB-free; `.RW2` +12 -> `4173 < 4176`)
      - `active_w = 4144`: `left = 20, right = 12` (`.RW2` +12 -> `4176 <= 4176`, max 16-aligned width)
    Idempotent across co-enabled `open_gate` and `photo_full_raw`.
    """
    if active_w <= 4096:
        return
    assert active_w in (4128, 4144), f"Unsupported wide active_w={active_w}"
    left_m = 34 if active_w == 4128 else 20
    right_m = 4176 - left_m - active_w
    assert left_m >= 16 and right_m >= 0 and left_m + active_w + right_m == 4176
    for desc_va, label in IMX294_FULL_WIDTH_MODES:
        if (desc_va + 0x36) in ps._seen:
            continue
        ps.add_u16(desc_va + 0x30, 36, left_m, f"{label} left margin (36->{left_m})", module)
        ps.add_u16(desc_va + 0x32, 44, right_m, f"{label} right margin (44->{right_m})", module)
        ps.add_u16(desc_va + 0x36, 4096, active_w, f"{label} active_w (4096->{active_w})", module)


def build_photo_raw_isp_cave(base_va: int = G_PHOTO_RAW_CODE_BASE) -> tuple[bytes, dict[str, int]]:
    """
    Standalone Thumb-2 code cave (`0x06AA1A00..0x06AA1F00`) used ONLY when `--photo-full-raw`
    is applied WITHOUT `--aspect-modes` (`open_gate.py` already provides both when co-enabled):
      - `photo_isp_crop_4x3` (hooked at `0x061C3382`): widens 4:3 Still Photo LiveView while
        preserving exact stock `3680x2760` for Video `4K/A 4:3`.
      - `photo_clamp_x_4488` + `photo_clamp_y_449a`: saturating unsigned-underflow guards in
        `0x061C4424` for sensor crop dimensions exceeding `4016x2760`.
    """
    tb = ThumbBuilder(base_va)

    # Standalone ISP crop guard (`b.w` @ 0x061C3382; only hooked if !open_gate)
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
    tb.ldrh(0, 1, 0)                    # r0 = W
    tb.str_(0, 4, 0)                    # [r4] = W
    tb.ldrh(0, 1, 2)                    # r0 = H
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

    # Optional Still Photo 3:2 slot LiveView framing guard (`b.w` @ 0x061C33A2 -> 4128x2752)
    tb.align4()
    tb.label("photo_isp_crop_3x2")
    tb.bl(FN_IS_CREATIVE_VIDEO)
    tb.cmp_imm(0, 0)
    tb.b("photo_crop_3x2_stock", cond="ne")
    tb.bl(FN_IS_MOVIE_REC)
    tb.cmp_imm(0, 0)
    tb.b("photo_crop_3x2_stock", cond="ne")
    tb.mov32(1, 0x0861E78C)
    tb.ldrb(0, 1, 0)
    tb.cmp_imm(0, 2)
    tb.b("photo_crop_3x2_stock", cond="eq")
    tb.movw(0, 4128)
    tb.str_(0, 4, 0)
    tb.movw(0, 2752)
    tb.b_w(0x061C33CE)
    tb.label("photo_crop_3x2_stock")
    tb.hw(0xE9C4, 0x8B00)               # strd r8, r11, [r4] (stock 3840x2560)
    tb.b_w(0x061C33D0)

    tb.align4()
    code = tb.finish()
    assert base_va + len(code) <= 0x06AA1F00, f"photo_full_raw cave overflow: {len(code)} B"
    return code, dict(tb.labels)


def apply_photo_full_raw(
    ps: PatchSet,
    *,
    profile: str = DEFAULT_PHOTO_FULL_RAW_PROFILE,
    hook_isp_crop: bool = True,
    widen_3x2_slot: bool = False,
) -> tuple[int, int]:
    """
    Apply Full-Sensor Still Photo RAW (`4:3` slot -> `4080x2768` default, `4128x2752` Full-Width
    3:2 Open Gate, `4144x2768`, `4080x2760`, `4000x2760`, or `4016x2760`).

    When `widen_3x2_slot=True`, also overrides Still Photo's `3:2` (`0x0200`) slot from stock
    `3840x2560` (MFT circle) to `4128x2752` (11.36 MP Full-Width 3:2 Open Gate RAW).
    """
    assert profile in PHOTO_FULL_RAW_PROFILES, (
        f"Unsupported photo_full_raw profile {profile!r}; choose from {tuple(PHOTO_FULL_RAW_PROFILES)}"
    )
    w, h = PHOTO_FULL_RAW_PROFILES[profile]
    need_wide_env = max(w, 4128 if widen_3x2_slot else 0)
    if need_wide_env > 4096:
        apply_wide_sensor_envelope(ps, active_w=need_wide_env, module=MODULE)

    # 0. Publish active photo RAW (W, H) at G_PHOTO_RAW_WH (0x06AA1008) for LiveView framing
    ps.add_cave_bytes(
        G_PHOTO_RAW_WH,
        struct.pack("<HH", w, h),
        f"Photo Full RAW active (W={w}, H={h})",
        MODULE,
    )

    # 1. Still RAW active crop tables @ 0x069B4C60 (Row 0[0]) & 0x069B4D00 (Row 4[0])
    #    Panasonic's RW2 IFD0 writer automatically computes SensorWidth, SensorHeight, and
    #    SensorBorders from these tables without touching global 0x061C2C3C or 0x061C401A.
    ps.add_u32(0x069B4C60, 3680, w, f"Still RAW crop table Row0 4:3 W (3680->{w})", MODULE)
    ps.add_u32(0x069B4D00, 3680, w, f"Still RAW crop table Row4 4:3 W (3680->{w})", MODULE)
    if h != 2760:
        ps.add_u32(0x069B4C64, 2760, h, f"Still RAW crop table Row0 4:3 H (2760->{h})", MODULE)
        ps.add_u32(0x069B4D04, 2760, h, f"Still RAW crop table Row4 4:3 H (2760->{h})", MODULE)

    if widen_3x2_slot:
        ps.add_u32(0x069B4C68, 3840, 4128, "Still RAW crop table Row0 3:2 W (3840->4128)", MODULE)
        ps.add_u32(0x069B4C6C, 2560, 2752, "Still RAW crop table Row0 3:2 H (2560->2752)", MODULE)
        ps.add_u32(0x069B4D08, 3840, 4128, "Still RAW crop table Row4 3:2 W (3840->4128)", MODULE)
        ps.add_u32(0x069B4D0C, 2560, 2752, "Still RAW crop table Row4 3:2 H (2560->2752)", MODULE)

    # 2. Redirect Still RAW DMA allocator (0x061ED8EE) from Pool #2/#18 (Group 1, 18.00 MiB
    #    non-coalescing single-chunk cap) to Pool #1 (Group 4, coalescing up to 64.00 MiB).
    ps.add_u16(
        ADDR_RAW_DMA_POOL2,
        0x2002,
        0x2001,
        "Still RAW DMA Pool #2 -> Pool #1 (lift 18 MiB single-chunk cap)",
        MODULE,
    )
    ps.add_u16(
        ADDR_RAW_DMA_POOL18,
        0x2012,
        0x2001,
        "Still RAW DMA Pool #18 -> Pool #1 (burst/alt path > 18 MiB)",
        MODULE,
    )

    # 3. Standalone ISP LiveView crop guard @ 0x061C3382 + 0x061C4424 clamps (+ optional 3:2 LiveView)
    if hook_isp_crop or widen_3x2_slot:
        code, labels = build_photo_raw_isp_cave(G_PHOTO_RAW_CODE_BASE)
        ps.add_cave_bytes(G_PHOTO_RAW_CODE_BASE, code, "Photo Full RAW standalone ISP guard cave", MODULE)
        if widen_3x2_slot:
            ps.add_bytes(
                0x061C33A2,
                bytes.fromhex("c4e9008b"),
                thumb_b_w(0x061C33A2, labels["photo_isp_crop_3x2"]),
                "ISP crop 3:2 Still Photo -> Full-Width 3:2 Open Gate (4128x2752)",
                MODULE,
            )
    if hook_isp_crop:
        ps.add_bytes(
            0x061C3382,
            thumb_movw(0, 3680),
            thumb_b_w(0x061C3382, labels["photo_isp_crop_4x3"]),
            f"ISP crop 4:3 -> Photo Full RAW ({w}x{h}) / Video stock guard",
            MODULE,
        )
        if w > 4016 or h > 2760 or widen_3x2_slot:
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

"""
Full-Sensor Still Photo RAW (`.RW2` 14-bit / 12-bit) patch module for GH5S V2.5.

Overrides the 4:3 Still Photo active crop (`3680x2760`) to capture the full multi-aspect
Sony IMX294 sensor envelope (sensor table 0x069B9BA8 already reads out `4096x2778` active
pixels inside `4176x2840` raw total):

  - `4016x2760` (Target A, default): 11.08 MP (+12.7% vs 3:2, +9.1% vs 4:3). Native dims
    already present in 0x069B4C88, generous Bayer margin (40 px H / 9 px V), 19.01 MiB 14-bit v5 RAW.
  - `4080x2768` (Target B, max safe): 11.29 MP (99.2% of active sensor, 16x16 aligned,
    8 px H / 5 px V Bayer margin, ~19.7 MiB 14-bit v5 RAW). Avoids `4096x2778` (2778 % 4 == 2
    and optical-center margins would encroach on Optical Black borders).

Architecture (zero postboot2 edits; 100% isolated from `open_gate.py`):
  - postboot2 RW2 IFD0 writer (0x073E2758 / 0x07017428) is 100% data-driven from `program`.
  - RAW DMA allocator (0x061ED8EE) dynamically coalesces 18 MiB blocks from the 1785 MiB DRAM arena.
  - Writes `(H << 16) | W` to `G_PHOTO_RAW_WH` (`0x06AA1008`) and patches the 3 Still-Photo-only
    sites in `program` (`0x069B4C60`, `0x061C401A`, `0x061C2C3C`).
  - At the shared ISP crop 4:3 site (`0x061C3382`), guards via stock `FN_IS_VIDEO_MODE` (`0x061C3B40`)
    so Video 4K/A 4:3 ALWAYS stays exact `3680x2760`. When combined with `--aspect-modes`, `open_gate.py`'s
    existing `0x061C3382` hook reads `G_PHOTO_RAW_WH` directly (`hook_isp_crop=False`) -> zero collision!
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

PHOTO_FULL_RAW_PROFILES: dict[str, tuple[int, int]] = {
    "4016x2760": (4016, 2760),  # Target A (default): 11.08 MP, native 0x069B4C88, 19.01 MiB 14-bit v5 RAW
    "4080x2768": (4080, 2768),  # Target B (max safe): 11.29 MP, 16x16 aligned, ~19.7 MiB 14-bit v5 RAW
}
DEFAULT_PHOTO_FULL_RAW_PROFILE = "4016x2760"


def build_photo_raw_isp_cave(base_va: int = G_PHOTO_RAW_CODE_BASE) -> tuple[bytes, dict[str, int]]:
    """
    Standalone Thumb-2 ISP crop guard for `0x061C3382` (used when `--photo-full-raw` is applied
    WITHOUT `--aspect-modes`). Preserves strict 8-byte AAPCS stack alignment (zero stack ops).

    Returns stock `3680x2760` in Video mode (`FN_IS_CREATIVE_VIDEO` or `FN_IS_MOVIE_REC` or
    `[0x0861E78C] == 2`), or `(W, H)` from `G_PHOTO_RAW_WH` in Still Photo mode, then jumps to `0x061C33CE`.
    """
    tb = ThumbBuilder(base_va)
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

    # Saturating unsigned-underflow guards for 0x061c4424 when standalone profile > 4016x2760 (4080x2768)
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
    Apply Full-Sensor Still Photo RAW (`4:3` slot -> `4016x2760` or `4080x2768`).

    Pass `hook_isp_crop=False` when `--aspect-modes` is also enabled in the same PatchSet:
    `open_gate.py`'s `0x061C3382` hook already reads `G_PHOTO_RAW_WH` for Still Photo mode
    while preserving exact `3680x2760` for Video 4K/A 4:3.
    """
    assert profile in PHOTO_FULL_RAW_PROFILES, (
        f"Unsupported photo_full_raw profile {profile!r}; choose from {tuple(PHOTO_FULL_RAW_PROFILES)}"
    )
    w, h = PHOTO_FULL_RAW_PROFILES[profile]

    # 0. Publish active photo RAW (W, H) at G_PHOTO_RAW_WH (0x06AA1008)
    ps.add_cave_bytes(
        G_PHOTO_RAW_WH,
        struct.pack("<HH", w, h),
        f"Photo Full RAW active (W={w}, H={h})",
        MODULE,
    )

    # 1. Still RAW active crop tables @ 0x069B4C60 (Row 0[0]) & 0x069B4D00 (Row 4[0], when [0x0861e7cc]!=0)
    ps.add_u32(0x069B4C60, 3680, w, f"Still RAW crop table Row0 4:3 W (3680->{w})", MODULE)
    ps.add_u32(0x069B4D00, 3680, w, f"Still RAW crop table Row4 4:3 W (3680->{w})", MODULE)
    if h != 2760:
        ps.add_u32(0x069B4C64, 2760, h, f"Still RAW crop table Row0 4:3 H (2760->{h})", MODULE)
        ps.add_u32(0x069B4D04, 2760, h, f"Still RAW crop table Row4 4:3 H (2760->{h})", MODULE)

    # 2. RAW file-size / remaining-shots estimator @ 0x061C4016 (4:3 default path)
    ps.add_bytes(0x061C401A, thumb_movw(3, 3680), thumb_movw(3, w), f"RAW size estimator 4:3 W (3680->{w})", MODULE)
    if h != 2760:
        ps.add_bytes(0x061C4022, thumb_movw(2, 2760), thumb_movw(2, h), f"RAW size estimator 4:3 H (2760->{h})", MODULE)

    # 3. Picture-Size-ID lookup 4:3 L @ 0x061C2C3C (used by RAW+JPEG / EXIF)
    ps.add_bytes(0x061C2C3C, thumb_movw(0, 3680), thumb_movw(0, w), f"Picture-Size-ID 4:3 L W (3680->{w})", MODULE)
    if h != 2760:
        ps.add_bytes(0x061C2C40, thumb_movw(2, 2760), thumb_movw(2, h), f"Picture-Size-ID 4:3 L H (2760->{h})", MODULE)

    # 4. Shared ISP crop 4:3 @ 0x061C3382 + 0x061C4424 clamp (standalone only; open_gate provides both when co-enabled)
    if hook_isp_crop:
        code, labels = build_photo_raw_isp_cave(G_PHOTO_RAW_CODE_BASE)
        ps.add_cave_bytes(G_PHOTO_RAW_CODE_BASE, code, "Standalone Photo Full RAW ISP crop guard cave", MODULE)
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

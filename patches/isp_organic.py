"""
Live Venus Engine Hardware Digital Sharpness & Forced NR Bypass (`program`-only).

Eliminates artificial digital edge-convolution halos (including Panasonic's hardcoded
`0xDD0E` digital sharpening preset locked ON in `V-Log L` at `0x061E29C8`!) and, in
`pure` mode, also bypasses Panasonic's forced 68.8%-100% Spatial/Temporal NR floor
(`0x0602FF38` `{88..168}/128` via `0x061328AC`) for an organic, OLPF-like cinema negative
(comparable to LUMIX S1H / Raw264).

Architecture (100% ROM-native hardware bypass helpers from `0x061BBBEC`, zero `postboot2` edits):
  - Single 4-byte `bl` hook at `0x061CF33C` (replacing `bl 0x061E0AC8`), right after
    `0x061CF332: bl 0x061BB9E4(sp, r4)` while `r4` (main 8.5 KiB Venus YC ISP staging struct)
    and `r6` (`r2`, 2nd Venus Bayer Pre-NR staging struct) are both live in registers.
  - Runs stock `0x061E0AC8(r0, r1, r2)` first so 100% of Color Matrices (`+0x1248`), 9x9x9 3D
    LUTs (`+0x1570`), Gamma / V-Log L / HLG curves (`+0x155C`), White Balance, and Black Level
    remain bit-identical to Panasonic factory science.
  - Reads live runtime mode `G_ISP_ORGANIC_MODE` (`0x06AA100C` / uncached `0x86AA100C`,
    switchable live at 60fps from Yi Peng Cinema OS `2. COLOR -> ISP Detail` even during REC):
      * `0 = stock`   : 100% factory stock Panasonic sharpening & NR.
      * `1 = organic` : Zero Digital Sharpening (calls Panasonic's own `0x061BBBEC` bypass
                        helpers on all 6 edge/aperture/halo sharpening blocks in `r4`:
                        `+0xBDC` PhotoStyle/V-Log L Sharpness, `+0xD1C` Aperture Peaking A,
                        `+0xBB8` HF Detail Booster B, `+0x116C` Texture Enhancer C,
                        `+0x1120` Edge Gain / Halo Limiter D, `+0x11BC` Micro-Contrast Coring E).
      * `2 = pure`    : Zero Digital Sharpening + Zero Spatial/Temporal NR (adds Panasonic's
                        own `0x061BBBEC` NR bypass helpers on `+0xE04`, `+0xD88`, `+0xB24`,
                        `+0xD70`, `+0xDB4` in `r4`, plus clears the 3 Bayer Pre-NR / forced
                        `{88..168}/128` NR enable words `[r6+0x4C]`, `[r6+0x58]`, `[r6+0x5C]`).
  - Still Photo `.RW2` RAW files are captured upstream of `0x061BB9E4` and stay 100% untouched.
"""
from __future__ import annotations

from .asm import ThumbBuilder, thumb_bl
from .common import G_ISP_ORGANIC_CODE_BASE, G_ISP_ORGANIC_MODE, PatchSet

MODULE = "isp_organic"

ISP_ORGANIC_MODES: dict[str, int] = {
    "stock": 0,
    "organic": 1,  # Default for --organic-isp: 0-Sharp (S1H / OLPF natural roll-off, keeps stock NR)
    "pure": 2,     # Raw264 / Pure: 0-Sharp + 0-NR (unfiltered organic sensor grain)
}

# Verified stock V2.5 `program` addresses
ADDR_ISP_STAGE2_BL = 0x061CF33C      # stock: `bl 0x061e0ac8` (0xF011 0xFBC4)
FN_ISP_BUILD_STAGE2 = 0x061E0AC8     # stock 2nd-stage ISP builder (r0=sp, r1=ch, r2=r6)

# Panasonic's own `void disable_block(void *sub_struct)` helpers verified in `0x061BBBEC`:
SHARPNESS_BYPASS_BLOCKS: tuple[tuple[int, int, str], ...] = (
    (0x0BDC, 0x061E2BEE, "Main PhotoStyle & V-Log L 0xDD0E 2D Edge Sharpness"),
    (0x0D1C, 0x061E1864, "2D Aperture Peaking Filter A"),
    (0x0BB8, 0x061E1952, "2D High-Frequency Detail Booster B"),
    (0x116C, 0x061E1C2A, "2D Diagonal / Fine Texture Enhancer C"),
    (0x1120, 0x061E2E6E, "Edge Gain & Overshoot Halo Limiter D"),
    (0x11BC, 0x061E15BE, "Fine Micro-Contrast / Coring Filter E"),
)

NR_BYPASS_BLOCKS: tuple[tuple[int, int, str], ...] = (
    (0x0E04, 0x06133C2C, "ISO-Adaptive 2D Spatial NR"),
    (0x0D88, 0x0613466A, "2D Luma/Chroma Spatial NR"),
    (0x0B24, 0x06133022, "Temporal-Spatial NR Block A"),
    (0x0D70, 0x061331E0, "Temporal-Spatial NR Block B"),
    (0x0DB4, 0x061E1D72, "Chroma/Luma Impulse NR"),
)


def build_isp_organic_cave(base_va: int = G_ISP_ORGANIC_CODE_BASE) -> tuple[bytes, dict[str, int]]:
    """
    Assemble the AAPCS-compliant Thumb-2 Venus ISP bypass hook at `0x06AA1F00` (<= 256 B).
    Stack frame: `push {r4, r5, r6, lr}` = 16 bytes (strict 8-byte alignment).
    """
    tb = ThumbBuilder(base_va)
    tb.align4()
    tb.label("isp_organic_hook")

    # Save r4 (main YC ISP struct), r5 (scratch mode), r6 (Bayer NR struct), lr (16B = 8B-aligned)
    tb.push([4, 5, 6], lr=True)

    # 1. Run 100% of stock Panasonic 2nd-stage ISP builder `0x061E0AC8(r0=sp, r1=ch, r2=r6)`
    tb.bl(FN_ISP_BUILD_STAGE2)

    # 2. Read live mode from uncached shared header `0x86AA100C` (0=stock, 1=organic, 2=pure)
    tb.mov32(0, G_ISP_ORGANIC_MODE | 0x80000000)
    tb.ldr(5, 0, 0)
    tb.cmp_imm(5, 1)
    tb.b("isp_organic_done", cond="lo")   # mode == 0 -> 100% factory stock!
    tb.cmp_imm(5, 2)
    tb.b("isp_organic_done", cond="hi")   # guard uninitialized 0xFFFFFFFF -> stock!
    tb.cmp_imm(4, 0)
    tb.b("isp_organic_done", cond="eq")   # null-pointer guard on r4

    # 3. Modes 1 (`organic`) & 2 (`pure`): bypass all 6 digital sharpening & halo blocks in r4
    for struct_off, fn_disable, _ in SHARPNESS_BYPASS_BLOCKS:
        tb.movw(0, struct_off)
        tb.hw(0x4420)                     # `add r0, r4` (exact encoding used at 0x061BBC14)
        tb.bl(fn_disable)

    # 4. Mode 2 (`pure`) only: also bypass all 5 YC NR blocks in r4 + forced Bayer NR in r6
    tb.cmp_imm(5, 2)
    tb.b("isp_organic_done", cond="ne")

    for struct_off, fn_disable, _ in NR_BYPASS_BLOCKS:
        tb.movw(0, struct_off)
        tb.hw(0x4420)                     # `add r0, r4`
        tb.bl(fn_disable)

    tb.cmp_imm(6, 0)
    tb.b("isp_organic_done", cond="eq")
    tb.movs(0, 0)
    tb.str_(0, 6, 0x4C)                   # bypass 0x061328AC forced {88..168}/128 Bayer NR
    tb.str_(0, 6, 0x58)                   # bypass 0x061DF3E0 Bayer pre-NR A
    tb.str_(0, 6, 0x5C)                   # bypass 0x061325D4 Bayer pre-NR B

    tb.label("isp_organic_done")
    tb.pop([4, 5, 6], pc=True)

    tb.align4()
    code = tb.finish()
    assert base_va + len(code) <= 0x06AA2000, f"isp_organic cave overflow: {len(code)} B > 256 B"
    return code, dict(tb.labels)


def apply_isp_organic(ps: PatchSet, mode: str = "organic") -> None:
    """
    Install the live Venus Engine Digital Sharpness & NR hardware bypass into `ps`.
    Safe to install with `mode='stock'` (`0`) when `--osd-cinema` is active so the operator
    can toggle `Stock <-> Organic <-> Pure` live at 60fps from Yi Peng Cinema OS.
    """
    if mode not in ISP_ORGANIC_MODES:
        raise ValueError(f"Unknown ISP organic mode {mode!r}; expected one of {tuple(ISP_ORGANIC_MODES)}")
    if G_ISP_ORGANIC_MODE in ps._seen:
        return

    mode_val = ISP_ORGANIC_MODES[mode]
    cave_code, labels = build_isp_organic_cave(G_ISP_ORGANIC_CODE_BASE)

    # 1. Initialize shared runtime mode word at G_ISP_ORGANIC_MODE (0x06AA100C)
    ps.add_u32(
        G_ISP_ORGANIC_MODE,
        0xFFFFFFFF,
        mode_val,
        f"Venus ISP Organic Bypass boot default ({mode}={mode_val})",
        MODULE,
    )

    # 2. Stage 16-byte-aligned Thumb-2 hook in verified 0xFF cave @ 0x06AA1F00..0x06AA1FFF
    ps.add_cave_bytes(
        G_ISP_ORGANIC_CODE_BASE,
        cave_code,
        f"Venus ISP Organic Bypass Thumb-2 hook ({len(cave_code)}B @ 0x{G_ISP_ORGANIC_CODE_BASE:08x})",
        MODULE,
    )

    # 3. Single 4-byte Thumb-2 `bl` hook at 0x061CF33C (stock: `bl 0x061E0AC8`)
    ps.add_bytes(
        ADDR_ISP_STAGE2_BL,
        thumb_bl(ADDR_ISP_STAGE2_BL, FN_ISP_BUILD_STAGE2),
        thumb_bl(ADDR_ISP_STAGE2_BL, labels["isp_organic_hook"]),
        "Hook LiveView/Movie Venus ISP Stage-2 builder -> isp_organic_hook",
        MODULE,
    )

#!/usr/bin/env python3
"""
Generate `fonts_noto.h` — 3 smooth 2-bit anti-aliased proportional Noto Sans bitmap fonts
for Yi Peng Cinema OS v4.4 (freestanding Thumb-2 C, zero libc, zero division).

Covers all 123 OSD codepoints:
  - 0..94   : ASCII 0x20..0x7E
  - 95..122 : Extended 0x80..0x9B (é è ê à ç É ° × ◄ ► ● · ô î û ▲ ▼ á í ó ú ñ ä ö ü ß ì ò)

2-bit anti-aliasing (4 levels: 0=bg, 1=33%, 2=67%, 3=100%) with tight per-glyph bounding
boxes packs all 3 TrueType sizes (`23px`, `19px`, `15px`) into just ~15 KiB of ROM!
"""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT_H = HERE / "fonts_noto.h"

EXT_CHARS = [
    "é", "è", "ê", "à", "ç", "É", "°", "×",
    "◄", "►", "●", "·", "ô", "î", "û", "▲",
    "▼", "á", "í", "ó", "ú", "ñ", "ä", "ö",
    "ü", "ß", "ì", "ò",
]
assert len(EXT_CHARS) == 28
ALL_CHARS = [chr(c) for c in range(0x20, 0x7F)] + EXT_CHARS
assert len(ALL_CHARS) == 123

# Special geometric glyphs rendered via 4x supersampled vector shapes so they NEVER fall back to tofu!
GEOM_CHARS = {"◄", "►", "●", "·", "▲", "▼"}


def pick_ttf(cands: list[str], size: int) -> ImageFont.FreeTypeFont:
    for p in cands:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    raise FileNotFoundError(cands)


def render_geom(ch: str, bake_h: int, cap_cy: float, px_size: int) -> tuple[Image.Image, int]:
    """Render razor-sharp 4x supersampled geometric UI glyphs aligned to cap-center."""
    ss = 4
    w = max(8, int(round(px_size * (0.58 if ch in ("◄", "►", "▲", "▼") else (0.50 if ch == "●" else 0.36)))))
    img = Image.new("L", (w * ss, bake_h * ss), 0)
    d = ImageDraw.Draw(img)
    cx = (w * ss) // 2
    cy = int(round(cap_cy * ss))
    r = max(2, int(round(px_size * 0.23 * ss)))

    if ch == "◄":
        d.polygon([(cx + r, cy - r), (cx - r, cy), (cx + r, cy + r)], fill=255)
    elif ch == "►":
        d.polygon([(cx - r, cy - r), (cx + r, cy), (cx - r, cy + r)], fill=255)
    elif ch == "▲":
        d.polygon([(cx - r, cy + r // 2 + 2), (cx, cy - r), (cx + r, cy + r // 2 + 2)], fill=255)
    elif ch == "▼":
        d.polygon([(cx - r, cy - r // 2 - 2), (cx, cy + r), (cx + r, cy - r // 2 - 2)], fill=255)
    elif ch == "●":
        rr = max(2, int(round(px_size * 0.20 * ss)))
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)
    elif ch == "·":
        rr = max(2, int(round(px_size * 0.10 * ss)))
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)

    small = img.resize((w, bake_h), Image.Resampling.LANCZOS)
    return small, w


def quantize_2bit(v: int) -> int:
    """Gamma-aware 4-level quantization for dark-UI crispness."""
    if v < 36:
        return 0
    if v < 112:
        return 1
    if v < 192:
        return 2
    return 3


def bake_font(name: str, ttf_paths: list[str], px_size: int, line_h: int) -> tuple[str, int]:
    font = pick_ttf(ttf_paths, px_size)
    ascent, descent = font.getmetrics()
    # Generous vertical bake canvas so descenders (g, j, p, q, y, ç) NEVER clip!
    bake_h = max(line_h + 12, ascent + descent + 12)
    baseline = 4 + ascent

    # Measure exact cap-center from 'A' so geometric glyphs align to the half-pixel!
    cap_img = Image.new("L", (px_size * 2, bake_h), 0)
    ImageDraw.Draw(cap_img).text((4, baseline), "A", font=font, fill=255, anchor="ls")
    cap_box = cap_img.getbbox()
    cap_cy = ((cap_box[1] + cap_box[3]) / 2.0) if cap_box else (baseline - px_size * 0.36)

    # Measure tabular digit width so numerals (0-9) stay rock-steady in live counters / HUD!
    digit_adv = max(int(round(font.getlength(str(d)))) for d in range(10))

    descs = []
    blob = bytearray()

    for idx, ch in enumerate(ALL_CHARS):
        if ch == " ":
            adv = max(4, int(round(font.getlength(" "))))
            descs.append((0, 0, 0, 0, adv, 0))
            continue

        if ch in GEOM_CHARS:
            canvas, adv = render_geom(ch, bake_h, cap_cy, px_size)
        else:
            adv = digit_adv if ch.isdigit() else max(3, int(round(font.getlength(ch))))
            cw = max(adv + 12, px_size + 12)
            canvas = Image.new("L", (cw, bake_h), 0)
            d = ImageDraw.Draw(canvas)
            # Center tabular digits inside digit_adv
            ox = 4
            if ch.isdigit():
                gw = font.getlength(ch)
                ox = 4 + int(round((digit_adv - gw) / 2.0))
            d.text((ox, baseline), ch, font=font, fill=255, anchor="ls")

        # Quantize entire canvas to 2-bit levels and find tight bounding box
        W, H = canvas.size
        pix = canvas.load()
        q = [[quantize_2bit(pix[x, y]) for x in range(W)] for y in range(H)]
        xs = [x for y in range(H) for x in range(W) if q[y][x] != 0]
        ys = [y for y in range(H) for x in range(W) if q[y][x] != 0]
        if not xs:
            descs.append((0, 0, 0, 0, adv, 0))
            continue

        x0, x1 = min(xs), max(xs) + 1
        y0, y1 = min(ys), max(ys) + 1
        gw, gh = x1 - x0, y1 - y0
        xoff = (x0 - 4) if ch not in GEOM_CHARS else x0
        yoff = y0

        data_off = len(blob)
        # Pack row-major 2 bits per pixel, MSB first (4 pixels per byte, padded per glyph)
        bit_buf = 0
        bit_cnt = 0
        for yy in range(y0, y1):
            for xx in range(x0, x1):
                bit_buf = (bit_buf << 2) | q[yy][xx]
                bit_cnt += 2
                if bit_cnt == 8:
                    blob.append(bit_buf)
                    bit_buf = 0
                    bit_cnt = 0
        if bit_cnt > 0:
            blob.append(bit_buf << (8 - bit_cnt))

        descs.append((gw, gh, xoff, yoff, adv, data_off))

    total_bytes = len(descs) * 8 + len(blob)
    lines = []
    lines.append(f"/* {name}: px={px_size}, line_h={line_h}, glyphs=123, data={len(blob)} B, total={total_bytes} B */")
    lines.append(f"static const AaGlyph {name}_GLYPHS[123] OSD_PB4_RODATA = {{")
    for idx, (gw, gh, xoff, yoff, adv, doff) in enumerate(descs):
        ch = ALL_CHARS[idx]
        code = (0x20 + idx) if idx < 95 else (0x80 + (idx - 95))
        lines.append(f"    {{{gw:2d}, {gh:2d}, {xoff:3d}, {yoff:2d}, {adv:2d}, {doff:5d}u}}, /* 0x{code:02X} */")
    lines.append("};")
    lines.append(f"static const uint8_t {name}_DATA[{len(blob)}] OSD_PB4_RODATA = {{")
    for i in range(0, len(blob), 16):
        chunk = ",".join(f"0x{b:02x}" for b in blob[i:i+16])
        lines.append(f"    {chunk},")
    lines.append("};")
    lines.append(f"static const AaFont {name} OSD_PB4_RODATA = {{ {line_h}u, {name}_GLYPHS, {name}_DATA }};")
    lines.append("")
    return "\n".join(lines), total_bytes


def main() -> None:
    SEMI = ["/usr/share/fonts/noto/NotoSans-SemiBold.ttf", "/usr/share/fonts/noto/NotoSans-Bold.ttf"]
    BOLD = ["/usr/share/fonts/noto/NotoSans-Bold.ttf", "/usr/share/fonts/liberation/LiberationSans-Bold.ttf"]
    MED  = ["/usr/share/fonts/noto/NotoSans-Medium.ttf", "/usr/share/fonts/noto/NotoSans-Regular.ttf"]

    hdr = [
        "#ifndef YIPENG_FONTS_NOTO_H",
        "#define YIPENG_FONTS_NOTO_H",
        "#include <stdint.h>",
        "",
        "#define OSD_PB4_RODATA __attribute__((section(\".pb4_rodata\")))",
        "",
        "/* Smooth 2-bit Anti-Aliased Proportional Noto Sans Font Engine (auto-generated by gen_fonts.py) */",
        "typedef struct {",
        "    uint8_t  w;",
        "    uint8_t  h;",
        "    int8_t   xoff;",
        "    int8_t   yoff;",
        "    uint8_t  adv;",
        "    uint16_t off;",
        "} AaGlyph;",
        "",
        "typedef struct {",
        "    uint8_t        line_h;",
        "    const AaGlyph *glyphs;",
        "    const uint8_t *data;",
        "} AaFont;",
        "",
    ]
    tot = 0
    for name, paths, px, lh in [
        ("FONT_LG", SEMI, 32, 38),  # XL Cinema Menu titles, bold values, LiveView big readouts!
        ("FONT_MD", MED,  26, 32),  # XL Tabs, dense 26px Medium DISP. sheet & long values!
        ("FONT_SM", BOLD, 20, 26),  # XL Footer keycaps, HUD badges, VU labels!
    ]:
        code, sz = bake_font(name, paths, px, lh)
        hdr.append(code)
        tot += sz
        print(f"  [FONT] {name:7s}: {sz:5d} B (px={px}, line_h={lh})")

    hdr.append("#endif /* YIPENG_FONTS_NOTO_H */")
    OUT_H.write_text("\n".join(hdr) + "\n", encoding="utf-8")
    print(f"[OK] Wrote {OUT_H} ({tot} B total across 3 smooth 2-bit Noto Sans fonts!)")


if __name__ == "__main__":
    main()

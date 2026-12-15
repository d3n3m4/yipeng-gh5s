/*
 * GH5S Voie B — Freestanding ARMv7-A Cortex-A7 NEON Kernel (100% Pure NEON, ZERO ARM<->NEON vmov stalls):
 *   Venus 10 12-bit Bayer (panasonicC7 10px/16B or u16) -> GAIA 10-bit 4:2:2 4-Plane
 *   (YU / CU 8-bit MSB + YL / CL 2-bit LSB, side-by-side [Gr | Gb], Cb=R, Cr=B).
 *
 * Pure NEON VFPv4 branchless YPLG10 curve (0 scalar LUT, 0 branches, 7 vector insns/8px):
 *   s = vqsubq_u16(8, vclzq_u16(x))          // s in {0..4}; 0 for x < 256 (100% lossless!)
 *   y = (s << 7) + (x >> s) + 64             // y in [64..831] (Legal + Full Range safe)
 *
 * Processes 32 Bayer columns (16 quads = 64 photosites across even+odd rows) per iteration:
 *   - Produces 16B Gr_hi + 16B Gb_hi -> YU (vst1q)
 *   - Produces 32B [R_hi, B_hi]      -> CU (vst2q)
 *   - Produces  4B Gr_lo +  4B Gb_lo -> YL (pure NEON vuzp+vsli, 0 scalar vmov!)
 *   - Produces  8B [R_lo, B_lo]      -> CL (pure NEON vuzp+vsli, 0 scalar vmov!)
 */

#include <stdint.h>
#include <arm_neon.h>

static inline __attribute__((always_inline)) uint16x8_t yplg10_enc_8px(uint16x8_t x) {
    const uint16x8_t v8  = vdupq_n_u16(8u);
    const uint16x8_t v64 = vdupq_n_u16(64u);
    uint16x8_t clz  = vclzq_u16(x);
    uint16x8_t s    = vqsubq_u16(v8, clz);
    int16x8_t  ns   = vnegq_s16(vreinterpretq_s16_u16(s));
    uint16x8_t mant = vshlq_u16(x, ns);
    uint16x8_t base = vshlq_n_u16(s, 7);
    return vaddq_u16(vaddq_u16(base, mant), v64);
}

/*
 * Pure-NEON 32-pixel -> 8-byte 2-bit LSB packer (ZERO ARM<->NEON vmov stalls!).
 * Input: `a` = pixels 0..15 (low 2 bits valid), `b` = pixels 16..31 (low 2 bits valid).
 * Output: 8 bytes (4 px/byte LSB-first: byte k = p[4k] | p[4k+1]<<2 | p[4k+2]<<4 | p[4k+3]<<6).
 */
static inline __attribute__((always_inline)) uint8x8_t pack32_2bit_neon(uint8x16_t a, uint8x16_t b) {
    const uint8x16_t m3 = vdupq_n_u8(3u);
    a = vandq_u8(a, m3);
    b = vandq_u8(b, m3);
    /* Step 1: deinterleave even/odd bytes across 32 pixels -> 16 pairs of 2-bit nibbles */
    uint8x16x2_t p1 = vuzpq_u8(a, b);
    uint8x16_t nib = vsliq_n_u8(p1.val[0], p1.val[1], 2);  /* bits [3:0] = p[2k] | p[2k+1]<<2 */
    /* Step 2: deinterleave even/odd nibbles -> 8 packed bytes */
    uint8x8x2_t p2 = vuzp_u8(vget_low_u8(nib), vget_high_u8(nib));
    return vsli_n_u8(p2.val[0], p2.val[1], 4);
}

/*
 * Main pure-NEON kernel: processes 32 Bayer columns (16 quads = 64 photosites) per iteration.
 * `width_px` must be a multiple of 32 (e.g. 4080 = 127.5*32 -> 4064 + 16 tail, or 4096 = 128*32).
 * For 4080 (multiple of 16, not 32), caller processes 4064 px in this loop + 16 px tail (or 4096 padded).
 */
void bayer12_u16_to_gaia_4plane_neon32(
    const uint16_t * __restrict src_even,
    const uint16_t * __restrict src_odd,
    uint8_t * __restrict yu_dst,
    uint8_t * __restrict cu_dst,
    uint8_t * __restrict yl_dst,
    uint8_t * __restrict cl_dst,
    uint32_t width_px
) {
    const uint32_t half_w = width_px >> 1;   /* 2040 for W=4080 */
    const uint32_t eighth = width_px >> 3;   /*  510 for W=4080 */
    uint8_t * __restrict yu_gr = yu_dst;
    uint8_t * __restrict yu_gb = yu_dst + half_w;
    uint8_t * __restrict yl_gr = yl_dst;
    uint8_t * __restrict yl_gb = yl_dst + eighth;

    for (uint32_t c = 0; c + 16u <= half_w; c += 16u) {
        /* 1. Load & deinterleave 32 Bayer cols (16 R, 16 Gr, 16 Gb, 16 B) */
        uint16x8x2_t ev0 = vld2q_u16(src_even + (c << 1));
        uint16x8x2_t ev1 = vld2q_u16(src_even + (c << 1) + 16u);
        uint16x8x2_t od0 = vld2q_u16(src_odd  + (c << 1));
        uint16x8x2_t od1 = vld2q_u16(src_odd  + (c << 1) + 16u);

        /* 2. Pure-NEON 7-insn YPLG10 12b -> 10b Log on all 64 photosites */
        uint16x8_t r0  = yplg10_enc_8px(ev0.val[0]);
        uint16x8_t gr0 = yplg10_enc_8px(ev0.val[1]);
        uint16x8_t r1  = yplg10_enc_8px(ev1.val[0]);
        uint16x8_t gr1 = yplg10_enc_8px(ev1.val[1]);

        uint16x8_t gb0 = yplg10_enc_8px(od0.val[0]);
        uint16x8_t b0  = yplg10_enc_8px(od0.val[1]);
        uint16x8_t gb1 = yplg10_enc_8px(od1.val[0]);
        uint16x8_t b1  = yplg10_enc_8px(od1.val[1]);

        /* 3. Store 8-bit MSB planes (YU side-by-side [Gr|Gb], CU interleaved [R,B]) */
        uint8x16_t gr_hi = vcombine_u8(vshrn_n_u16(gr0, 2), vshrn_n_u16(gr1, 2));
        uint8x16_t gb_hi = vcombine_u8(vshrn_n_u16(gb0, 2), vshrn_n_u16(gb1, 2));
        uint8x16_t r_hi  = vcombine_u8(vshrn_n_u16(r0,  2), vshrn_n_u16(r1,  2));
        uint8x16_t b_hi  = vcombine_u8(vshrn_n_u16(b0,  2), vshrn_n_u16(b1,  2));

        vst1q_u8(yu_gr + c, gr_hi);
        vst1q_u8(yu_gb + c, gb_hi);
        uint8x16x2_t rb_hi = { { r_hi, b_hi } };
        vst2q_u8(cu_dst + (c << 1), rb_hi);

        /* 4. Pack 2-bit LSB planes 100% inside NEON (ZERO scalar vmov!) */
        uint8x16_t gr_lo = vcombine_u8(vmovn_u16(gr0), vmovn_u16(gr1));
        uint8x16_t gb_lo = vcombine_u8(vmovn_u16(gb0), vmovn_u16(gb1));
        uint8x8_t  yl_pk = pack32_2bit_neon(gr_lo, gb_lo);
        /* Low 4 bytes = 16 Gr LSBs, high 4 bytes = 16 Gb LSBs.
         * Use 16-bit lane stores (no `:32` align qualifier): for width_px=4080,
         * eighth=510 is 2-byte aligned (510 % 4 == 2), where `vst1.32 [rX:32]`
         * triggers a hardware ARMv7 Alignment Fault! */
        uint16x4_t yl_u16 = vreinterpret_u16_u8(yl_pk);
        uint16_t *gr_p = (uint16_t *)(yl_gr + (c >> 2));
        uint16_t *gb_p = (uint16_t *)(yl_gb + (c >> 2));
        vst1_lane_u16(gr_p + 0, yl_u16, 0);
        vst1_lane_u16(gr_p + 1, yl_u16, 1);
        vst1_lane_u16(gb_p + 0, yl_u16, 2);
        vst1_lane_u16(gb_p + 1, yl_u16, 3);

        uint8x16_t r_lo = vcombine_u8(vmovn_u16(r0), vmovn_u16(r1));
        uint8x16_t b_lo = vcombine_u8(vmovn_u16(b0), vmovn_u16(b1));
        uint8x16x2_t rb_lo = vzipq_u8(r_lo, b_lo);
        uint8x8_t  cl_pk = pack32_2bit_neon(rb_lo.val[0], rb_lo.val[1]);
        vst1_u8(cl_dst + (c >> 1), cl_pk);
    }
}

/*
 * Direct Venus 10 `panasonicC7` 12-bit (10 pixels per 16-byte block) -> u16 row unpacker.
 * Unpacks 10 pixels (120 bits) per 16B block into a tiny L1-hot 8 KiB strip buffer (4080*2B).
 */
void unpack_c7_12b_row(const uint8_t * __restrict src_c7, uint16_t * __restrict dst_u16, uint32_t n_blocks) {
    const uint64_t * __restrict s64 = (const uint64_t *)src_c7;
    for (uint32_t i = 0; i < n_blocks; ++i) {
        uint64_t lo = s64[2 * i];
        uint64_t hi = s64[2 * i + 1];
        uint16_t *d = dst_u16 + i * 10u;
        d[0] = (uint16_t)(lo & 0xFFFu);
        d[1] = (uint16_t)((lo >> 12) & 0xFFFu);
        d[2] = (uint16_t)((lo >> 24) & 0xFFFu);
        d[3] = (uint16_t)((lo >> 36) & 0xFFFu);
        d[4] = (uint16_t)((lo >> 48) & 0xFFFu);
        d[5] = (uint16_t)(((lo >> 60) | (hi << 4)) & 0xFFFu);
        d[6] = (uint16_t)((hi >> 8) & 0xFFFu);
        d[7] = (uint16_t)((hi >> 20) & 0xFFFu);
        d[8] = (uint16_t)((hi >> 32) & 0xFFFu);
        d[9] = (uint16_t)((hi >> 44) & 0xFFFu);
    }
}

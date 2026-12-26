/*
 * Yi Peng Cinema OS — Autonomous FHD 12-bit RAW Video Engine (postboot4 @ 0x06AC6300)
 *
 * Linked standalone at 0x06AC6300..0x06AC7BFF (6,400 B strictly below OsdHist 0x06AC7C00).
 * Fixed 20-byte Thumb-2 entry vector table at 0x06AC6300:
 *   +0x00 (0x06AC6300): b.w raw_consumer_task_entry (μITRON4 SD consumer, prio 0x69/0x6A)
 *   +0x04 (0x06AC6304): b.w raw_rec_try_start_impl  (Task 240 pre-flight + VFE/crop_sub_A + spawn)
 *   +0x08 (0x06AC6308): b.w raw_rec_tick_100hz_impl (Task 240 100Hz watchdog + VSync N+1 cleanup)
 *   +0x0C (0x06AC630C): b.w raw_rec_request_stop_impl
 *   +0x10 (0x06AC6310): b.w raw_rec_fmt_status_impl (HUD pill / ring gauge / EN+FR toast formatter)
 *
 * Guarantees:
 *   - 0 libgcc / 0 libc / 0 global .data/.bss (pure freestanding Thumb-2)
 *   - Pre-open exFAT check (`u16[vol + 0xEF4] == 0x10`) BEFORE `FN_FS_OPEN` (0 empty file on FAT32)
 *   - Exclusive `0x2802` auto-naming `RAW0001.YPR..RAW9999.YPR` (skips `0xA405`, never overwrites)
 *   - Dedicated Venus 10 Writer #0 hardware sub-cropper A (`0x7B1979A0..A8`) for centered 800p Scope
 *   - Zero-copy 8 MiB AU streaming (`FN_FS_STREAM_WRITE` + `CMD20`) with 2-frame tear-free DMA lag
 */

#include <stdint.h>
#include "osd_raw_rec.h"

typedef int32_t  (*dly_tsk_fn_t)(uint32_t);
typedef int32_t  (*acre_tsk_fn_t)(const void *);
typedef int32_t  (*sta_tsk_fn_t)(int32_t, uint32_t);
typedef int32_t  (*del_tsk_fn_t)(int32_t);
typedef uint16_t (*get_mqual_fn_t)(uint32_t);
typedef uint32_t (*fs_parse_fn_t)(const char *, uint32_t *, uint32_t *, uint32_t *);
typedef uint32_t (*fs_prep_fn_t)(uint32_t, uint32_t *, uint32_t);
typedef uint32_t (*fs_mrel_fn_t)(uint32_t);
typedef uint32_t (*fs_open_fn_t)(uint32_t, uint32_t *, uint32_t, uint32_t);
typedef uint32_t (*fs_srec_fn_t)(uint32_t, uint32_t);
typedef uint32_t (*fs_close_fn_t)(uint32_t, uint32_t);
typedef uint32_t (*fs_swr_fn_t)(
    uint32_t, uint32_t, uint32_t, uint32_t, uint32_t,
    uint32_t *, uint32_t *, uint32_t, uint32_t, uint32_t
);
typedef uint32_t (*fs_wr_fn_t)(
    uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t *
);

typedef struct {
    uint32_t tskatr;
    uint32_t exinf;
    uint32_t task;
    uint32_t itskpri;
    uint32_t stksz;
    uint32_t stk;
} RawTskCtsk;

#define ADDR_MOVIE_REC_STATE_R  0x0819FE7Cu
#define ADDR_STILL_CAP_BASE_R   0x081A270Cu
#define ADDR_CAP_LOCKOUT_R      0x08370034u
#define ADDR_MODE_SW_BUSY_R     0x0819F5BCu
#define ADDR_PIPE_MODE_R        0x0861E78Cu
#define FN_GET_MOVIE_QUAL_R     0x062B7507u
#define FN_FS_WRITE_RAW         0x06151B2Du
#define FN_FS_MOUNT_REL_RAW     0x06158BBDu
#define FN_FS_CLOSE_RAW         0x0615C5C3u
#define FN_FS_OPEN_RAW          0x06161B9Du
#define FN_FS_PARSE_RAW         0x062E43A9u
#define FN_FS_PREP_RAW          0x062E4479u

void raw_consumer_task_entry(uint32_t exinf);
uint32_t raw_rec_try_start_impl(uint32_t mode);
uint32_t raw_rec_tick_100hz_impl(void);
void raw_rec_request_stop_impl(void);
uint32_t raw_rec_fmt_status_impl(uint32_t mode, uint32_t fr, char *pill, char *toast, uint32_t out_meta[4]);

__attribute__((section(".text.entry"), naked, used))
void raw_rec_entry_table(void) {
    __asm__ volatile (
        "b.w raw_consumer_task_entry\n"
        "b.w raw_rec_try_start_impl\n"
        "b.w raw_rec_tick_100hz_impl\n"
        "b.w raw_rec_request_stop_impl\n"
        "b.w raw_rec_fmt_status_impl\n"
    );
}

static uint32_t div_u32_r(uint32_t num, uint32_t den) {
    if (den == 0u) return 0u;
    uint32_t q = 0u, r = 0u;
    for (int i = 31; i >= 0; i--) {
        r = (r << 1) | ((num >> (uint32_t)i) & 1u);
        if (r >= den) {
            r -= den;
            q |= (1u << (uint32_t)i);
        }
    }
    return q;
}

static void clean_dcache_r(uint32_t start_va, uint32_t byte_len) {
    uint32_t va  = start_va & ~31u;
    uint32_t end = (start_va + byte_len + 31u) & ~31u;
    __asm__ volatile("dmb sy" ::: "memory");
    for (; va < end; va += 32u) {
        __asm__ volatile("mcr p15, 0, %0, c7, c10, 1" :: "r"(va) : "memory");
    }
    __asm__ volatile("dsb sy" ::: "memory");
}

static void copy_str_r(char *dst, const char *src, uint32_t max_len) {
    uint32_t i = 0u;
    while (i + 1u < max_len && src[i]) {
        dst[i] = src[i];
        i++;
    }
    dst[i] = '\0';
}

static void fmt_u2_r(uint32_t v, char *out) {
    uint32_t d10 = 0u;
    while (v >= 100u) v -= 100u;
    while (v >= 10u) { v -= 10u; d10++; }
    out[0] = (char)('0' + d10);
    out[1] = (char)('0' + v);
}

static void fmt_u4_r(uint32_t v, char *out) {
    uint32_t d1000 = 0u, d100 = 0u, d10 = 0u;
    while (v >= 1000u) { v -= 1000u; d1000++; }
    while (v >= 100u)  { v -= 100u;  d100++; }
    while (v >= 10u)   { v -= 10u;   d10++; }
    out[0] = (char)('0' + d1000);
    out[1] = (char)('0' + d100);
    out[2] = (char)('0' + d10);
    out[3] = (char)('0' + v);
}

static uint32_t fmt_uint_r(uint32_t v, char *out) {
    uint32_t n = 0u, d100 = 0u, d10 = 0u;
    while (v >= 100u) { v -= 100u; d100++; }
    while (v >= 10u)  { v -= 10u;  d10++; }
    if (d100) out[n++] = (char)('0' + d100);
    if (d100 || d10) out[n++] = (char)('0' + d10);
    out[n++] = (char)('0' + v);
    out[n] = '\0';
    return n;
}

static volatile RawRecCtrl *get_raw_ctrl_r(void) {
    volatile RawRecCtrl *rc = RAW_REC_PTR;
    if (rc->magic != RAW_REC_MAGIC) {
        volatile uint32_t *w = (volatile uint32_t *)(volatile void *)rc;
        for (uint32_t i = 0u; i < (sizeof(RawRecCtrl) >> 2); i++) w[i] = 0u;
        rc->next_clip_idx = 1u;
        __asm__ volatile("dmb sy" ::: "memory");
        rc->magic = RAW_REC_MAGIC;
    }
    return rc;
}

static int is_movie_rec_r(void) {
    uint32_t st = *(volatile uint32_t *)ADDR_MOVIE_REC_STATE_R;
    return (st == 4u || st == 6u || st == 8u);
}

static int is_still_busy_r(void) {
    if (*(volatile uint32_t *)(ADDR_STILL_CAP_BASE_R + 0x14u) != 0u) return 1;
    if (*(volatile uint32_t *)(ADDR_STILL_CAP_BASE_R + 0x18u) != 0u) return 1;
    if (*(volatile uint32_t *)(ADDR_STILL_CAP_BASE_R + 0x20u) != 0u) return 1;
    if (*(volatile uint16_t *)(ADDR_STILL_CAP_BASE_R + 0x0Au) != 0u) return 1;
    if ((*(volatile uint16_t *)(ADDR_STILL_CAP_BASE_R + 0x0Eu) & 0x0100u) != 0u) return 1;
    if (*(volatile uint8_t *)ADDR_CAP_LOCKOUT_R != 0u) return 1;
    return 0;
}

static int is_etc_ready_r(void) {
    return (*(volatile uint8_t *)ADDR_PIPE_MODE_R == 2u)
        && (*(volatile uint32_t *)ADDR_LV_SENS_W == 1920u)
        && (*(volatile uint32_t *)ADDR_LV_SENS_H == 1080u);
}

static uint8_t detect_sd_slot_r(void) {
    uint16_t fs1 = *(const volatile uint16_t *)ADDR_FS_VOL_A_TYPE;
    if (fs1 == 0x10u) return SD_SLOT_1_EXFAT;
    uint16_t fs2 = *(const volatile uint16_t *)ADDR_FS_VOL_B_TYPE;
    if (fs2 == 0x10u) return SD_SLOT_2_EXFAT;
    if (fs1 == 7u || fs2 == 7u) return SD_SLOT_FAT32_ONLY;
    return SD_SLOT_NONE;
}

static uint32_t get_ring_pct_r(volatile RawRecCtrl *rc) {
    uint32_t rf = rc->ring_frames;
    if (rf == 0u) return 0u;
    volatile VSyncRingCtrl *v = VSYNC_RING_PTR;
    uint32_t prod = v->prod_frames;
    uint32_t cons = v->cons_frames;
    uint32_t used = (prod > cons) ? (prod - cons) : 0u;
    if (used > rf) used = rf;
    return div_u32_r(used * 100u, rf);
}

static void set_toast_r(volatile RawRecCtrl *rc, uint8_t kind, uint8_t err, uint16_t ticks) {
    rc->toast_kind  = kind;
    rc->toast_err   = err;
    rc->toast_timer = ticks;
}

static int resolve_raw_fps_r(uint16_t mq, uint32_t *fps_num, uint32_t *fps_den) {
    uint16_t c15 = mq & 0x7FFFu;
    int is_pal = ((mq & 0x8000u) != 0u);
    switch (c15) {
        case 0xA4u: case 0xA5u: case 0xA6u:
        case 0x53u: case 0x54u: case 0x55u:
        case 0x99u: case 0x9Au: case 0x8Eu: case 0x8Fu: case 0x82u: case 0x80u:
        case 0x48u: case 0x49u: case 0x3Du: case 0x3Eu: case 0x31u: case 0x2Fu:
            *fps_num = 24000u; *fps_den = 1001u; return 1;
        case 0xA7u: case 0xA8u:
        case 0x56u: case 0x57u:
        case 0x9Cu: case 0x9Du: case 0x91u: case 0x92u: case 0x87u: case 0x88u:
        case 0x4Bu: case 0x4Cu: case 0x40u: case 0x41u: case 0x34u: case 0x35u:
            *fps_num = 24u; *fps_den = 1u; return 1;
        case 0xA1u: case 0xA2u: case 0xA3u:
        case 0x50u: case 0x51u: case 0x52u:
        case 0x96u: case 0x97u: case 0x8Au: case 0x8Bu: case 0x84u: case 0x86u:
        case 0x45u: case 0x46u: case 0x3Au: case 0x3Bu: case 0x2Eu: case 0x33u:
            if (is_pal) { *fps_num = 25u; *fps_den = 1u; }
            else        { *fps_num = 30000u; *fps_den = 1001u; }
            return 1;
        default:
            return 0;
    }
}

static void restore_vfe_r(volatile RawRecCtrl *rc) {
    if (!rc->vfe_saved) return;
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x004u) = 0u;
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x00Cu) = 0u;
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x158u) = VFE_CTRL_OFF;
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x008u) = rc->orig_vfe[0];
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x010u) = rc->orig_vfe[1];
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x024u) = rc->orig_vfe[2];
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x028u) = rc->orig_vfe[3];
    clean_dcache_r(ADDR_VFE_SHADOW, 0x180u);
    if (rc->crop_a_active) {
        *(volatile uint32_t *)ADDR_VFE_CROPA_SHAD_X  = rc->orig_crop_a[1];
        *(volatile uint32_t *)ADDR_VFE_CROPA_SHAD_Y  = rc->orig_crop_a[2];
        *(volatile uint32_t *)ADDR_VFE_CROPA_SHAD_EN = rc->orig_crop_a[0];
        clean_dcache_r(ADDR_VFE_CROPA_SHAD_EN, 0x20u);
        *(volatile uint32_t *)MMIO_VFE_CROPA_X  = rc->orig_crop_a[1];
        *(volatile uint32_t *)MMIO_VFE_CROPA_Y  = rc->orig_crop_a[2];
        *(volatile uint32_t *)MMIO_VFE_CROPA_EN = rc->orig_crop_a[0];
        rc->crop_a_active = 0u;
    }
    __asm__ volatile("dsb sy" ::: "memory");
    rc->vfe_saved = 0u;
}

void raw_rec_request_stop_impl(void) {
    volatile RawRecCtrl *rc = RAW_REC_PTR;
    VSYNC_RING_PTR->stop_req = 1u;
    __asm__ volatile("dsb sy" ::: "memory");
    if (rc->magic == RAW_REC_MAGIC && rc->ui_state == RAW_ST_RECORDING) {
        rc->ui_state = RAW_ST_DRAINING;
    }
}

uint32_t raw_rec_try_start_impl(uint32_t mode) {
    volatile RawRecCtrl *rc = get_raw_ctrl_r();
    volatile VSyncRingCtrl *v = VSYNC_RING_PTR;

    if (rc->ui_state != RAW_ST_IDLE || is_movie_rec_r() || is_still_busy_r()
        || *(volatile uint8_t *)ADDR_MODE_SW_BUSY_R != 0u) {
        set_toast_r(rc, RAW_TOAST_ERR, RAW_ERR_BUSY, 250u);
        return 1u;
    }
    if (!is_etc_ready_r()) {
        set_toast_r(rc, RAW_TOAST_ERR, RAW_ERR_ETC_OFF, 250u);
        return 1u;
    }
    uint32_t fps_num = 24000u, fps_den = 1001u;
    uint16_t mq = ((get_mqual_fn_t)FN_GET_MOVIE_QUAL_R)(0u);
    if (!resolve_raw_fps_r(mq, &fps_num, &fps_den)) {
        set_toast_r(rc, RAW_TOAST_ERR, RAW_ERR_FPS, 250u);
        return 1u;
    }
    uint8_t slot = detect_sd_slot_r();
    if (slot == SD_SLOT_NONE) {
        set_toast_r(rc, RAW_TOAST_ERR, RAW_ERR_NO_SD, 250u);
        return 1u;
    }
    if (slot == SD_SLOT_FAT32_ONLY) {
        set_toast_r(rc, RAW_TOAST_ERR, RAW_ERR_FAT32, 250u);
        return 1u;
    }

    int is_scope = (mode == RAW_MODE_800P_SCOPE);
    uint32_t cap_w = 1920u;
    uint32_t cap_h = is_scope ? 800u : 1080u;
    uint32_t row_pitch = 2304u;
    uint32_t frame_bytes = row_pitch * cap_h;
    uint32_t ring_frames = div_u32_r(RAW_RING_LIMIT_PA - RAW_DRAM_PA_MIN, frame_bytes);
    uint32_t ring_bytes  = ring_frames * frame_bytes;
    uint32_t half_h_m1   = (cap_h >> 1) - 1u;

    rc->orig_vfe[0]    = *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x008u);
    rc->orig_vfe[1]    = *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x010u);
    rc->orig_vfe[2]    = *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x024u);
    rc->orig_vfe[3]    = *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x028u);
    rc->orig_crop_a[0] = *(volatile uint32_t *)ADDR_VFE_CROPA_SHAD_EN;
    rc->orig_crop_a[1] = *(volatile uint32_t *)ADDR_VFE_CROPA_SHAD_X;
    rc->orig_crop_a[2] = *(volatile uint32_t *)ADDR_VFE_CROPA_SHAD_Y;
    rc->vfe_saved      = 1u;
    rc->crop_a_active  = 0u;

    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x004u) = 0u;
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x00Cu) = 0u;
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x158u) = VFE_CTRL_OFF;
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x008u) = 36u;
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x010u) = 36u;
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x024u) = half_h_m1;
    *(volatile uint32_t *)(ADDR_VFE_SHADOW + 0x028u) = 0x00110011u;
    clean_dcache_r(ADDR_VFE_SHADOW, 0x180u);

    if (is_scope) {
        uint32_t cx = (cap_w - 1u) << 16;
        uint32_t cy = 140u | (939u << 16);
        *(volatile uint32_t *)ADDR_VFE_CROPA_SHAD_X  = cx;
        *(volatile uint32_t *)ADDR_VFE_CROPA_SHAD_Y  = cy;
        *(volatile uint32_t *)ADDR_VFE_CROPA_SHAD_EN = 0u;
        clean_dcache_r(ADDR_VFE_CROPA_SHAD_EN, 0x20u);
        *(volatile uint32_t *)MMIO_VFE_CROPA_X  = cx;
        *(volatile uint32_t *)MMIO_VFE_CROPA_Y  = cy;
        *(volatile uint32_t *)MMIO_VFE_CROPA_EN = 0u;
        rc->crop_a_active = 1u;
    }

    v->state         = VSTATE_IDLE;
    v->stop_req      = 0u;
    v->cur_pa        = RAW_DRAM_PA_MIN;
    v->frame_bytes   = frame_bytes;
    v->ring_base_pa  = RAW_DRAM_PA_MIN;
    v->ring_end_pa   = RAW_DRAM_PA_MIN + ring_bytes;
    v->row_pitch     = row_pitch;
    v->ctrl_on       = VFE_CTRL_CMP12_ON;
    v->ctrl_off      = VFE_CTRL_OFF;
    v->vfe_shadow_va = ADDR_VFE_SHADOW;
    v->ring_max_used = ring_frames - 2u;
    v->prod_frames   = 0u;
    v->cons_frames   = 0u;
    v->overflow_flag = 0u;

    rc->task_state      = RTASK_IDLE;
    rc->task_done       = 0u;
    rc->tskid           = 0;
    rc->task_prio       = (slot == 1u) ? 0x69u : 0x6Au;
    rc->drive_slot      = slot;
    rc->ring_base_unc   = RAW_DRAM_PA_MIN | RAW_DRAM_UNC_MASK;
    rc->ring_bytes      = ring_bytes;
    rc->frame_bytes     = frame_bytes;
    rc->ring_frames     = ring_frames;
    rc->bounce_unc      = RAW_BOUNCE_PA | RAW_DRAM_UNC_MASK;
    rc->hdr_buf_unc     = RAW_HDR_PA | RAW_DRAM_UNC_MASK;
    rc->data_offset     = RAW_YPR_DATA_OFFSET;
    rc->chunk_bytes     = RAW_AU_CHUNK_BYTES;
    rc->err_code        = RAW_ERR_NONE;
    rc->toast_timer     = 0u;
    rc->toast_kind      = RAW_TOAST_NONE;
    rc->raw_mode_active = (uint8_t)mode;
    rc->rec_min         = 0u;
    rc->rec_sec         = 0u;
    rc->rec_sub100      = 0u;

    /* Read ROM-verified live AE ISO (0x0626AC80) & live ISP WB R/G/B gains (0x062034E6+0x200) */
    uint32_t live_iso = (uint32_t)(*(volatile uint16_t *)ADDR_LIVE_ISO_DIV5) * 5u;
    if (live_iso < 80u || live_iso > 204800u) live_iso = 400u;
    uint32_t wb_r = 256u, wb_g = 256u, wb_b = 256u;
    uint32_t raw_r = *(volatile uint16_t *)(ADDR_LIVE_WB_RGB + 0u);
    uint32_t raw_g = *(volatile uint16_t *)(ADDR_LIVE_WB_RGB + 2u);
    uint32_t raw_b = *(volatile uint16_t *)(ADDR_LIVE_WB_RGB + 4u);
    if (raw_g >= 64u && raw_g <= 16384u && raw_r >= 64u && raw_r <= 16384u && raw_b >= 64u && raw_b <= 16384u) {
        uint32_t nr = (raw_r * 256u + (raw_g >> 1)) / raw_g;
        uint32_t nb = (raw_b * 256u + (raw_g >> 1)) / raw_g;
        if (nr >= 64u && nr <= 2048u && nb >= 64u && nb <= 2048u) {
            wb_r = nr;
            wb_b = nb;
        }
    }

    /* Pack 64-byte YPRW v2 header directly as 16 x u32 words (strict-aliasing safe @ -Os!) */
    volatile uint32_t *hd = (volatile uint32_t *)(volatile void *)&rc->ypr_hdr;
    hd[0]  = 0x57525059u;                       /* "YPRW" */
    hd[1]  = 2u | (6u << 16);                   /* version=2, codec=6 (panasonicC6 12b HW CMP) */
    hd[2]  = 2016u;                             /* sensor_w (18 * 112 stride_px) */
    hd[3]  = cap_h;                             /* sensor_h (1080 or 800) */
    hd[4]  = fps_num;                           /* fps_num */
    hd[5]  = fps_den;                           /* fps_den */
    hd[6]  = 0u;                                /* crop_top=0, crop_left=0 */
    hd[7]  = cap_h | (cap_w << 16);             /* crop_bottom=cap_h, crop_right=1920 */
    hd[8]  = 12u | (1u << 16);                  /* bpp=12, cfa_id=1 (RGGB) */
    hd[9]  = (wb_r & 0xFFFFu) | ((wb_g & 0xFFFFu) << 16);
    hd[10] = live_iso;                          /* live AE ISO (80..204800) */
    hd[11] = (wb_b & 0xFFFFu) | (128u << 16);   /* wb_b, black_r=128 */
    hd[12] = 128u | (128u << 16);               /* black_g=128, black_b=128 */
    hd[13] = 4095u;                             /* white_level=4095, pad_tail=0 */
    hd[14] = RAW_YPR_DATA_OFFSET;               /* data_offset=0x00080000 (512 KiB) */
    hd[15] = 0u;                                /* n_frames=0 (streaming auto-EOF sentinel) */

    __asm__ volatile("dsb sy" ::: "memory");

    RawTskCtsk ct;
    ct.tskatr  = 0u;
    ct.exinf   = 0u;
    ct.task    = FN_RAW_TASK_ENTRY;
    ct.itskpri = rc->task_prio;
    ct.stksz   = RAW_TASK_STACK_SIZE;
    ct.stk     = RAW_TASK_STACK_VA;
    int32_t tid = ((acre_tsk_fn_t)FN_RTOS_ACRE_TSK)(&ct);
    if (tid <= 0) {
        restore_vfe_r(rc);
        set_toast_r(rc, RAW_TOAST_ERR, RAW_ERR_TASK, 250u);
        return 1u;
    }
    rc->tskid = tid;
    int32_t src = ((sta_tsk_fn_t)FN_RTOS_STA_TSK)(tid, 0u);
    if (src != 0) {
        ((del_tsk_fn_t)FN_RTOS_DEL_TSK)(tid);
        rc->tskid = 0;
        restore_vfe_r(rc);
        set_toast_r(rc, RAW_TOAST_ERR, RAW_ERR_TASK, 250u);
        return 1u;
    }
    rc->ui_state = RAW_ST_OPENING;
    return 1u;
}

/* Returns: 0=no UI action, 1=invalidate HUD fb, 2=wake_ui_frame(1) */
uint32_t raw_rec_tick_100hz_impl(void) {
    volatile RawRecCtrl *rc = RAW_REC_PTR;
    if (rc->magic != RAW_REC_MAGIC) return 0u;

    uint32_t act = 0u;
    if (rc->toast_timer > 0u) {
        rc->toast_timer--;
        if (rc->toast_timer == 0u) {
            rc->toast_kind = RAW_TOAST_NONE;
            act = 1u;
        }
    }

    uint32_t st = rc->ui_state;
    if (st == RAW_ST_IDLE) return act;

    volatile VSyncRingCtrl *v = VSYNC_RING_PTR;
    if (*(volatile uint8_t *)ADDR_MODE_SW_BUSY_R != 0u || *(volatile uint8_t *)ADDR_PIPE_MODE_R != 2u) {
        raw_rec_request_stop_impl();
    }

    if (st == RAW_ST_OPENING) {
        if (rc->task_state == RTASK_RUNNING_IO) {
            rc->ui_state = RAW_ST_RECORDING;
            return 1u;
        } else if (rc->task_done != 0u) {
            rc->ui_state = RAW_ST_CLEANUP;
            rc->cleanup_wait = 6u;
        }
    } else if (st == RAW_ST_RECORDING) {
        uint32_t fnum = rc->ypr_hdr.fps_num;
        uint32_t fden = rc->ypr_hdr.fps_den;
        if (fnum > 0u) {
            uint32_t tot_s = div_u32_r(v->prod_frames * fden, fnum);
            uint32_t mins  = div_u32_r(tot_s, 60u);
            rc->rec_min = (uint8_t)((mins <= 99u) ? mins : 99u);
            rc->rec_sec = (uint8_t)(tot_s - mins * 60u);
        }
        if (v->state == VSTATE_DISARMING || v->state == VSTATE_STOPPED || v->overflow_flag != 0u) {
            rc->ui_state = RAW_ST_DRAINING;
            act = 1u;
        }
        if (rc->task_done != 0u) {
            rc->ui_state = RAW_ST_CLEANUP;
            rc->cleanup_wait = 6u;
        }
    } else if (st == RAW_ST_DRAINING) {
        if (rc->task_done != 0u) {
            rc->ui_state = RAW_ST_CLEANUP;
            rc->cleanup_wait = 6u;
        }
    } else if (st == RAW_ST_CLEANUP) {
        if (rc->cleanup_wait > 0u) {
            rc->cleanup_wait--;
            return act;
        }
        uint32_t vst = v->state;
        if (vst != VSTATE_IDLE && vst != VSTATE_STOPPED) {
            v->stop_req = 1u;
            return act;
        }
        restore_vfe_r(rc);
        v->state = VSTATE_IDLE;
        v->stop_req = 0u;
        if (rc->tskid > 0) {
            ((del_tsk_fn_t)FN_RTOS_DEL_TSK)(rc->tskid);
            rc->tskid = 0;
        }
        rc->ui_state = RAW_ST_IDLE;
        if (rc->task_state == RTASK_ERROR || rc->err_code != RAW_ERR_NONE) {
            set_toast_r(rc, RAW_TOAST_ERR, (uint8_t)rc->err_code, 250u);
        } else if (v->overflow_flag != 0u) {
            set_toast_r(rc, RAW_TOAST_RING_FULL, 0u, 220u);
        } else if (v->prod_frames > 0u) {
            set_toast_r(rc, RAW_TOAST_SAVED, 0u, 180u);
        }
        return 2u;
    }
    return act;
}

uint32_t raw_rec_fmt_status_impl(uint32_t mode, uint32_t fr, char *pill, char *toast, uint32_t out_meta[4]) {
    volatile RawRecCtrl *rc = RAW_REC_PTR;
    int valid = (rc->magic == RAW_REC_MAGIC);
    int active = valid && (rc->ui_state != RAW_ST_IDLE);
    int has_toast = valid && (rc->toast_timer > 0u) && (rc->toast_kind != RAW_TOAST_NONE);

    uint32_t flags = 0u;
    uint32_t pkind = 0u;
    uint32_t pct = valid ? get_ring_pct_r(rc) : 0u;
    uint32_t tkind = has_toast ? (uint32_t)rc->toast_kind : 0u;
    pill[0] = '\0';
    toast[0] = '\0';

    if (active) {
        flags |= RAW_UI_F_PILL;
        uint32_t st = rc->ui_state;
        if (st == RAW_ST_OPENING) {
            copy_str_r(pill, "RAW INIT...", 24u);
            pkind = 5u;
        } else if (st == RAW_ST_RECORDING) {
            flags |= RAW_UI_F_RING | RAW_UI_F_BORDER;
            pkind = 4u;
            pill[0] = '\x8A'; pill[1] = ' ';
            pill[2] = 'R'; pill[3] = 'A'; pill[4] = 'W';
            fmt_u4_r(rc->active_clip_idx, &pill[5]);
            pill[9] = ' ';
            fmt_u2_r(rc->rec_min, &pill[10]);
            pill[12] = ':';
            fmt_u2_r(rc->rec_sec, &pill[13]);
            pill[15] = '\0';
        } else {
            flags |= RAW_UI_F_RING;
            pkind = 5u;
            copy_str_r(pill, "DRAIN ", 24u);
            uint32_t n = fmt_uint_r(pct, &pill[6]);
            pill[6u + n] = '%';
            pill[7u + n] = '\0';
        }
    } else if (mode != RAW_MODE_OFF) {
        flags |= RAW_UI_F_PILL;
        int etc_ok = is_etc_ready_r();
        uint8_t sd = detect_sd_slot_r();
        if (!etc_ok) {
            copy_str_r(pill, "RAW: ETC OFF", 24u);
            pkind = 2u;
        } else if (sd == SD_SLOT_NONE) {
            copy_str_r(pill, "RAW: NO SD", 24u);
            pkind = 3u;
        } else if (sd == SD_SLOT_FAT32_ONLY) {
            copy_str_r(pill, "RAW: FAT32!", 24u);
            pkind = 3u;
        } else if (mode == RAW_MODE_800P_SCOPE) {
            copy_str_r(pill, (sd == SD_SLOT_2_EXFAT) ? "RAW 800p 2.40 [B:]" : "RAW 800p 2.40 [A:]", 24u);
            pkind = 1u;
        } else {
            copy_str_r(pill, (sd == SD_SLOT_2_EXFAT) ? "RAW 1080p 12b [B:]" : "RAW 1080p 12b [A:]", 24u);
            pkind = 0u;
        }
    }

    if (has_toast) {
        flags |= RAW_UI_F_TOAST;
        if (tkind == RAW_TOAST_SAVED || tkind == RAW_TOAST_RING_FULL) {
            const char *pfx = (tkind == RAW_TOAST_RING_FULL)
                ? (fr ? "RING PLEIN - " : "RING FULL - ")
                : (fr ? "ENREG. " : "SAVED ");
            uint32_t p = 0u;
            while (pfx[p] && p < 20u) { toast[p] = pfx[p]; p++; }
            for (uint32_t i = 0u; i < 16u && rc->clip_path[i]; i++) toast[p++] = rc->clip_path[i];
            toast[p] = '\0';
        } else {
            const char *em;
            switch (rc->toast_err) {
                case RAW_ERR_ETC_OFF: em = fr ? "ACTIVER EX. TELE CONV. (FHD)" : "ENABLE EX. TELE CONV. (FHD)"; break;
                case RAW_ERR_FPS:     em = fr ? "24P/25P/30P MOV/MP4 REQUIS"   : "24P/25P/30P MOV/MP4 REQUIRED"; break;
                case RAW_ERR_NO_SD:   em = fr ? "CARTE SD ABSENTE"             : "NO SD CARD MOUNTED"; break;
                case RAW_ERR_FAT32:   em = fr ? "CARTE FAT32 : EXFAT REQUIS"   : "FAT32 CARD: EXFAT REQUIRED"; break;
                case RAW_ERR_WRITE:   em = fr ? "ERREUR ECRITURE SD / PLEINE"  : "SD WRITE ERROR / CARD FULL"; break;
                case RAW_ERR_BUSY:    em = fr ? "BOITIER OCCUPE"               : "CAMERA BUSY"; break;
                default:              em = fr ? "ERREUR DEMARRAGE RAW"         : "RAW START ERROR"; break;
            }
            copy_str_r(toast, em, 44u);
        }
    }

    out_meta[0] = flags;
    out_meta[1] = pkind;
    out_meta[2] = pct;
    out_meta[3] = tkind;
    return flags;
}

static void copy_16b_unc(uint32_t dst_va, uint32_t src_va, uint32_t n_bytes) {
    uint32_t *d = (uint32_t *)dst_va;
    const uint32_t *s = (const uint32_t *)src_va;
    uint32_t words = n_bytes >> 2;
    for (uint32_t i = 0u; i < words; i += 4u) {
        uint32_t a = s[i + 0u];
        uint32_t b = s[i + 1u];
        uint32_t c = s[i + 2u];
        uint32_t e = s[i + 3u];
        d[i + 0u] = a;
        d[i + 1u] = b;
        d[i + 2u] = c;
        d[i + 3u] = e;
        __asm__ volatile("" ::: "memory");
    }
}

static void fmt_clip_path(char out[20], char drive_ch, uint32_t idx) {
    out[0]  = drive_ch;
    out[1]  = ':';
    out[2]  = '\\';
    out[3]  = 'R';
    out[4]  = 'A';
    out[5]  = 'W';
    fmt_u4_r(idx, &out[6]);
    out[10] = '.';
    out[11] = 'Y';
    out[12] = 'P';
    out[13] = 'R';
    out[14] = '\0';
}

static uint32_t write_chunk_direct(volatile RawRecCtrl *c, uint32_t fh, uint32_t buf_unc, uint32_t n_bytes) {
    uint32_t io_stat[2];
    uint32_t flag_out = 0u;
    io_stat[0] = 0u;
    io_stat[1] = 0u;
    __asm__ volatile("dsb sy" ::: "memory");
    uint32_t rc = ((fs_swr_fn_t)FN_FS_STREAM_WRITE)(
        fh, buf_unc, 0u, n_bytes, 0u, io_stat, &flag_out, 0u, 0u, 0u
    );
    if (rc != 0u && n_bytes < c->chunk_bytes) {
        io_stat[0] = 0u;
        io_stat[1] = 0u;
        c->fallback_used = 1u;
        rc = ((fs_wr_fn_t)FN_FS_WRITE_RAW)(fh, buf_unc, 0u, n_bytes, 0u, io_stat);
    }
    if (rc != 0u) {
        c->last_rc = rc;
        c->err_code = RAW_ERR_WRITE;
        return rc;
    }
    if (io_stat[1] != n_bytes) {
        c->last_rc = 0xE002u;
        c->err_code = RAW_ERR_WRITE;
        return 0xE002u;
    }
    return 0u;
}

static uint32_t open_next_clip_exfat(volatile RawRecCtrl *c, uint32_t *fh_out) {
    char pbuf[20];
    char drive_ch = (c->drive_slot == 2u) ? 'B' : 'A';
    uint32_t start_idx = c->next_clip_idx;
    if (start_idx < 1u || start_idx > 9999u) {
        start_idx = 1u;
    }

    uint32_t vol = 0u, subpath = 0u, drive = 0u, tok = 0u;
    fmt_clip_path(pbuf, drive_ch, start_idx);
    uint32_t rc = ((fs_parse_fn_t)FN_FS_PARSE_RAW)(pbuf, &vol, &subpath, &drive);
    if (rc != 0u || vol == 0u) {
        c->last_rc = rc ? rc : 0xE003u;
        c->err_code = RAW_ERR_NO_SD;
        return c->last_rc;
    }

    ((fs_prep_fn_t)FN_FS_PREP_RAW)(drive & 0xFFFFu, &tok, subpath);
    if (tok != 0u) {
        ((fs_mrel_fn_t)FN_FS_MOUNT_REL_RAW)(tok);
    }

    /* Enforce exFAT (0x10) BEFORE FN_FS_OPEN so FAT32 (7) never creates an empty file! */
    uint32_t fs_type = *(const volatile uint16_t *)(vol + 0xEF4u);
    uint32_t media_t = *(const volatile uint16_t *)(vol + 0xED8u);
    c->vol_info = fs_type | (media_t << 16);
    if (fs_type != 0x10u) {
        c->last_rc = fs_type;
        c->err_code = RAW_ERR_FAT32;
        return 0xE004u;
    }

    /* Probe with O_RDONLY (0x0001) to never overwrite existing clips, then create AV stream (0x2202) */
    uint32_t idx = start_idx;
    for (uint32_t tries = 0u; tries < 9999u; ++tries) {
        fmt_clip_path(pbuf, drive_ch, idx);
        vol = 0u;
        subpath = 0u;
        drive = 0u;
        rc = ((fs_parse_fn_t)FN_FS_PARSE_RAW)(pbuf, &vol, &subpath, &drive);
        if (rc != 0u || vol == 0u) {
            c->last_rc = rc ? rc : 0xE003u;
            c->err_code = RAW_ERR_OPEN;
            return c->last_rc;
        }
        uint32_t probe_fh = 0u;
        uint32_t prc = ((fs_open_fn_t)FN_FS_OPEN_RAW)(vol, &probe_fh, subpath, 0x0001u);
        if (prc == 0u && probe_fh != 0u) {
            ((fs_close_fn_t)FN_FS_CLOSE_RAW)(probe_fh, 0u);
            idx = (idx < 9999u) ? (idx + 1u) : 1u;
            continue;
        }
        uint32_t fh = 0u;
        rc = ((fs_open_fn_t)FN_FS_OPEN_RAW)(vol, &fh, subpath, 0x2202u);
        if (rc != 0u && rc != 0xA414u) {
            c->last_rc = rc;
            c->err_code = RAW_ERR_OPEN;
            return rc;
        }
        for (uint32_t k = 0u; k < 15u; ++k) {
            c->clip_path[k] = pbuf[k];
        }
        c->clip_path[15] = '\0';
        c->active_clip_idx = idx;
        c->next_clip_idx = (idx < 9999u) ? (idx + 1u) : 1u;
        c->startrec_rc = ((fs_srec_fn_t)FN_FS_STREAM_START_REC)(vol, fh);
        *fh_out = fh;
        return 0u;
    }

    c->last_rc = 0xA405u;
    c->err_code = RAW_ERR_FULL_IDX;
    return 0xA405u;
}

void raw_consumer_task_entry(uint32_t exinf) {
    (void)exinf;
    volatile RawRecCtrl *c = RAW_REC_PTR;
    volatile VSyncRingCtrl *v = VSYNC_RING_PTR;
    dly_tsk_fn_t dly_tsk = (dly_tsk_fn_t)FN_RTOS_DLY_TSK;
    uint32_t fh = 0u;
    uint32_t err = 0u;

    c->task_state = RTASK_OPENING;
    c->bytes_lo = 0u;
    c->bytes_hi = 0u;
    c->chunks_done = 0u;
    c->wrap_count = 0u;
    c->peak_used = 0u;
    c->last_rc = 0u;
    c->err_code = RAW_ERR_NONE;
    c->fallback_used = 0u;

    if (open_next_clip_exfat(c, &fh) != 0u) {
        c->task_state = RTASK_ERROR;
        __asm__ volatile("dsb sy" ::: "memory");
        c->task_done = 1u;
        return;
    }

    uint32_t hdr_va = c->hdr_buf_unc;
    uint32_t data_off = c->data_offset;
    uint32_t frame_bytes = c->frame_bytes;
    volatile uint32_t *hp = (volatile uint32_t *)hdr_va;
    uint32_t hdr_words = data_off >> 2;
    for (uint32_t i = 0u; i < hdr_words; ++i) {
        hp[i] = 0u;
    }
    const volatile uint32_t *src_h = (const volatile uint32_t *)(const volatile void *)&c->ypr_hdr;
    for (uint32_t i = 0u; i < 16u; ++i) {
        hp[i] = src_h[i];
    }
    hp[16] = 0u;
    hp[17] = frame_bytes;
    hp[18] = 0u;
    hp[19] = 0u;

    if (write_chunk_direct(c, fh, hdr_va, data_off) != 0u) {
        ((fs_close_fn_t)FN_FS_CLOSE_RAW)(fh, 0u);
        c->task_state = RTASK_ERROR;
        __asm__ volatile("dsb sy" ::: "memory");
        c->task_done = 1u;
        return;
    }

    __asm__ volatile("dsb sy" ::: "memory");
    if (v->stop_req != 0u) {
        v->state = VSTATE_STOPPED;
        c->task_state = RTASK_CLOSING;
        ((fs_close_fn_t)FN_FS_CLOSE_RAW)(fh, 0u);
        __asm__ volatile("dsb sy" ::: "memory");
        c->task_state = RTASK_DONE;
        c->task_done = 1u;
        return;
    }
    v->state = VSTATE_RECORDING;
    c->task_state = RTASK_RUNNING_IO;

    uint32_t ring_base = c->ring_base_unc;
    uint32_t ring_bytes = c->ring_bytes;
    uint32_t bounce = c->bounce_unc;
    uint32_t chunk_sz = c->chunk_bytes;
    uint64_t bytes_flushed = 0u;
    uint32_t ring_off = 0u;
    uint32_t cons_frames = 0u;
    uint32_t cons_rem = 0u;
    uint32_t peak = 0u;
    uint32_t is_first = 1u;

    for (;;) {
        uint32_t vst = v->state;
        uint32_t prod = v->prod_frames;
        uint32_t safe = (vst == VSTATE_STOPPED) ? prod : ((prod >= 2u) ? (prod - 2u) : 0u);
        uint64_t prod_bytes = (uint64_t)safe * (uint64_t)frame_bytes;
        uint64_t avail = (prod_bytes > bytes_flushed) ? (prod_bytes - bytes_flushed) : 0u;
        uint32_t want = is_first ? (chunk_sz - data_off) : chunk_sz;

        uint32_t used = prod - cons_frames;
        if (used > peak) {
            peak = used;
            c->peak_used = peak;
        }

        uint32_t take = 0u;
        if (avail >= (uint64_t)want) {
            take = want;
        } else if (vst == VSTATE_STOPPED) {
            if (avail == 0u) {
                break;
            }
            take = (uint32_t)avail;
        } else {
            dly_tsk(2u);
            continue;
        }

        uint32_t src_addr;
        if (ring_off + take <= ring_bytes) {
            src_addr = ring_base + ring_off;
            ring_off += take;
            if (ring_off == ring_bytes) {
                ring_off = 0u;
            }
        } else {
            uint32_t part1 = ring_bytes - ring_off;
            uint32_t part2 = take - part1;
            copy_16b_unc(bounce, ring_base + ring_off, part1);
            copy_16b_unc(bounce + part1, ring_base, part2);
            src_addr = bounce;
            ring_off = part2;
            c->wrap_count += 1u;
        }

        if (write_chunk_direct(c, fh, src_addr, take) != 0u) {
            err = 1u;
            v->stop_req = 1u;
            break;
        }

        bytes_flushed += (uint64_t)take;
        is_first = 0u;
        cons_rem += take;
        while (cons_rem >= frame_bytes) {
            cons_rem -= frame_bytes;
            cons_frames += 1u;
        }
        v->cons_frames = cons_frames;
        c->bytes_lo = (uint32_t)(bytes_flushed & 0xFFFFFFFFu);
        c->bytes_hi = (uint32_t)(bytes_flushed >> 32);
        c->chunks_done += 1u;
    }

    if (err != 0u) {
        for (uint32_t w = 0u; w < 30u && v->state != VSTATE_STOPPED && v->state != VSTATE_IDLE; ++w) {
            dly_tsk(5u);
        }
    }

    c->task_state = RTASK_CLOSING;
    ((fs_close_fn_t)FN_FS_CLOSE_RAW)(fh, 0u);
    __asm__ volatile("dsb sy" ::: "memory");
    c->task_state = err ? RTASK_ERROR : RTASK_DONE;
    __asm__ volatile("dsb sy" ::: "memory");
    c->task_done = 1u;
}

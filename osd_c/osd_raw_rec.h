#ifndef YIPENG_OSD_RAW_REC_H
#define YIPENG_OSD_RAW_REC_H

#include <stdint.h>

/* =========================================================================
 * Yi Peng Cinema OS — Autonomous FHD 12-bit Continuous RAW Video Engine
 *
 * Resident postboot4 memory map (0x06AC6000..0x06AC7BFF = 7,168 B free 0xFF
 * strictly below OsdHist @ 0x06AC7C00; zero overlap with postboot3 0x06AA6000..
 * 0x06AC5FFF and zero overlap with volatile ram_deployer/WebUSB 0x06AA2000..2FFF):
 *   0x06AC6000..0x06AC60FF (256 B) : Thumb-2 VSync Ring Producer Cave (108 B)
 *   0x06AC6100..0x06AC61FF (256 B) : VSyncRingCtrl (uncached @ 0x86AC6100)
 *   0x06AC6200..0x06AC62FF (256 B) : RawRecCtrl    (uncached @ 0x86AC6200)
 *   0x06AC6300..0x06AC7BFF (6,400B): osd_raw_rec.bin (μITRON4 SD consumer task)
 * ========================================================================= */

#define RAW_VSYNC_CAVE_VA       0x06AC6000u
#define RAW_VSYNC_CTRL_VA       0x06AC6100u
#define RAW_VSYNC_CTRL_UNC      0x86AC6100u
#define RAW_REC_CTRL_VA         0x06AC6200u
#define RAW_REC_CTRL_UNC        0x86AC6200u
#define RAW_TASK_CODE_VA        0x06AC6300u
#define RAW_TASK_MAX_SIZE       0x00001900u /* 0x06AC6300..0x06AC7BFF */

/* Fixed 20-byte Thumb-2 entry vector table at 0x06AC6300 (bit 0 = 1 for Thumb calls) */
#define FN_RAW_TASK_ENTRY       ((RAW_TASK_CODE_VA + 0x00u) | 1u)
#define FN_RAW_TRY_START        ((RAW_TASK_CODE_VA + 0x04u) | 1u)
#define FN_RAW_TICK_100HZ       ((RAW_TASK_CODE_VA + 0x08u) | 1u)
#define FN_RAW_REQUEST_STOP     ((RAW_TASK_CODE_VA + 0x0Cu) | 1u)
#define FN_RAW_FMT_STATUS       ((RAW_TASK_CODE_VA + 0x10u) | 1u)

/* Return flags from FN_RAW_FMT_STATUS -> out_meta[0..3]:
 *   meta[0]: flags (bit0=show_pill, bit1=show_ring, bit2=show_toast, bit3=rec_border)
 *   meta[1]: pill_kind (0=idle_cyan, 1=idle_teal, 2=warn_amber, 3=err_red, 4=rec_red, 5=drain_amber)
 *   meta[2]: ring_pct (0..100)
 *   meta[3]: toast_kind (RAW_TOAST_*) */
#define RAW_UI_F_PILL           (1u << 0)
#define RAW_UI_F_RING           (1u << 1)
#define RAW_UI_F_TOAST          (1u << 2)
#define RAW_UI_F_BORDER         (1u << 3)

#define RAW_REC_MAGIC           0x59505231u /* "YPR1" */

/* Verified GH5S V2.5 COLD_FREE DRAM ring pool (544 MiB: 0x43000000..0x65000000) */
#define RAW_DRAM_PA_MIN         0x43000000u
#define RAW_RING_LIMIT_PA       0x64600000u /* 534 MiB ring buffer */
#define RAW_BOUNCE_PA           0x64600000u /* 8 MiB wrap bounce */
#define RAW_HDR_PA              0x64E00000u /* 512 KiB streaming YPRW v2 header */
#define RAW_TASK_STACK_VA       0xE4F00000u /* 32 KiB uncached RW stack (del_tsk skips free) */
#define RAW_TASK_STACK_SIZE     0x00008000u
#define RAW_DRAM_UNC_MASK       0x80000000u

#define RAW_YPR_DATA_OFFSET     0x00080000u /* 512 KiB aligned YPRW v2 header */
#define RAW_AU_CHUNK_BYTES      0x00800000u /* 8 MiB AU streaming chunk */

/* Verified GH5S V2.5 Venus 10 VFE Writer #0 & Dedicated Sub-Cropper A */
#define ADDR_VFE_SHADOW         0x08191D34u /* cached shadow copied to 0x7B19B000 on VSync */
#define ADDR_VFE_CROPA_SHAD_EN  0x0819186Cu /* u32: 1=bypass, 0=enable Writer #0 sub-crop A */
#define ADDR_VFE_CROPA_SHAD_X   0x08191870u /* u32: x0 | (x1 << 16) -> MMIO 0x7B1979A8 */
#define ADDR_VFE_CROPA_SHAD_Y   0x08191874u /* u32: y0 | (y1 << 16) -> MMIO 0x7B1979A4 */
#define MMIO_VFE_CROPA_EN       0x7B1979A0u /* u32: 1=bypass, 0=crop active (ROM 0x063BE52C) */
#define MMIO_VFE_CROPA_Y        0x7B1979A4u /* u32: y_start | (y_end << 16) */
#define MMIO_VFE_CROPA_X        0x7B1979A8u /* u32: x_start | (x_end << 16) */

#define VFE_CTRL_CMP12_ON       0x20000009u /* 12-bit HW CMP (panasonicC6, 14px/16B) */
#define VFE_CTRL_OFF            0x20000000u

/* Verified GH5S V2.5 LiveView Sensor Geometry, Live AE ISO/WB & Mounted CFS Volume FS-Type */
#define ADDR_LIVE_ISO_DIV5      0x0848092Eu /* u16: live ISO / 5 (ROM 0x0626AC80: [0x08480928+6] * 5) */
#define ADDR_LIVE_WB_RGB        0x0823B9A4u /* u16[3]: live ISP WB gains {R, G, B} (ROM 0x062034E6+0x200) */
#define ADDR_LV_SENS_W          0x099C2B58u /* u32: active LiveView sensor readout W (1920 when FHD+ETC ON) */
#define ADDR_LV_SENS_H          0x099C2B5Cu /* u32: active LiveView sensor readout H (1080 when FHD+ETC ON) */
#define ADDR_FS_VOL_A_TYPE      0x8B39454Cu /* u16: Slot 1 (A:\) mounted fs_type: 0x10=exFAT, 7=FAT32, 0=empty */
#define ADDR_FS_VOL_B_TYPE      0x8B4B5454u /* u16: Slot 2 (B:\) mounted fs_type: 0x10=exFAT, 7=FAT32, 0=empty */
#define SD_SLOT_NONE            0u
#define SD_SLOT_1_EXFAT         1u
#define SD_SLOT_2_EXFAT         2u
#define SD_SLOT_FAT32_ONLY      0xF2u

/* Verified μITRON4 & Panasonic Stream-FS Thumb entry points (bit 0 = 1) */
#define FN_RTOS_ACRE_TSK        0x060DF469u
#define FN_RTOS_STA_TSK         0x0614CF81u
#define FN_RTOS_DEL_TSK         0x060DF851u
#define FN_RTOS_DLY_TSK         0x062D2D09u
#define FN_FS_STREAM_WRITE      0x060F5E9Bu
#define FN_FS_STREAM_START_REC  0x0610EA35u

/* RAW Video Menu Selection Modes (always reset to RAW_MODE_OFF on cold boot) */
#define RAW_MODE_OFF            0u
#define RAW_MODE_1080P          1u /* 1920x1080 12b HW CMP (2.49 MB/f, 59.7 MB/s @ 23.98p) */
#define RAW_MODE_800P_SCOPE     2u /* 1920x800  12b HW CMP centered y=140..939 (44.2 MB/s, UHS-I unlimited!) */
#define RAW_MODE_COUNT          3u

/* VSync ring producer state ([VSyncRingCtrl + 0x00]) */
#define VSTATE_IDLE             0u
#define VSTATE_RECORDING        1u
#define VSTATE_DISARMING        2u
#define VSTATE_STOPPED          3u

/* Task 240 orchestration state ([RawRecCtrl + 0x04]) */
#define RAW_ST_IDLE             0u
#define RAW_ST_OPENING          1u
#define RAW_ST_RECORDING        2u
#define RAW_ST_DRAINING         3u
#define RAW_ST_CLEANUP          4u

/* Consumer task internal state ([RawRecCtrl + 0x08]) */
#define RTASK_IDLE              0u
#define RTASK_RUNNING_IO        2u
#define RTASK_DONE              3u
#define RTASK_OPENING           4u
#define RTASK_CLOSING           5u
#define RTASK_ERROR             0xEEu

/* Pre-flight & runtime error codes */
#define RAW_ERR_NONE            0u
#define RAW_ERR_ETC_OFF         1u /* Not Movie LV or Ex. Tele Conv. OFF (sensor != 1920x1080) */
#define RAW_ERR_FPS             2u /* Unsupported FPS (50p/60p/VFR/AVCHD) */
#define RAW_ERR_NO_SD           3u /* No mounted SD card in Slot 1 or Slot 2 */
#define RAW_ERR_FAT32           4u /* Card is FAT32 (fs_type != 0x10 exFAT) */
#define RAW_ERR_OPEN            5u /* FS open / mount failed */
#define RAW_ERR_WRITE           6u /* SD write error / card full */
#define RAW_ERR_TASK            7u /* acre_tsk / sta_tsk failed */
#define RAW_ERR_FULL_IDX        8u /* RAW0001..RAW9999 exhausted */
#define RAW_ERR_BUSY            9u /* Mode switch or native REC busy */

/* Toast banner kinds */
#define RAW_TOAST_NONE          0u
#define RAW_TOAST_ERR           1u
#define RAW_TOAST_SAVED         2u
#define RAW_TOAST_RING_FULL     3u

/* Exact 56-byte VSyncRingCtrl layout @ 0x86AC6100 (cur_pa/frame_bytes 8B-aligned for LDRD) */
typedef struct {
    volatile uint32_t state;         /* +0x00: 0=IDLE, 1=RECORDING, 2=DISARMING, 3=STOPPED */
    volatile uint32_t stop_req;      /* +0x04: 1 requests clean VSync N disarm */
    volatile uint32_t cur_pa;        /* +0x08: 8B aligned */
    volatile uint32_t frame_bytes;   /* +0x0C */
    volatile uint32_t ring_base_pa;  /* +0x10: 0x43000000 */
    volatile uint32_t ring_end_pa;   /* +0x14: ring_base_pa + ring_frames * frame_bytes */
    volatile uint32_t row_pitch;     /* +0x18: 2304 B for 1920px CMP12 */
    volatile uint32_t ctrl_on;       /* +0x1C: 0x20000009 */
    volatile uint32_t ctrl_off;      /* +0x20: 0x20000000 */
    volatile uint32_t vfe_shadow_va; /* +0x24: 0x08191D34 (cached!) */
    volatile uint32_t ring_max_used; /* +0x28: ring_frames - 2 */
    volatile uint32_t prod_frames;   /* +0x2C: monotonic programmed VFE frames */
    volatile uint32_t cons_frames;   /* +0x30: monotonic flushed frames */
    volatile uint32_t overflow_flag; /* +0x34: 1 if cleanly stopped on ring full */
} VSyncRingCtrl;

_Static_assert(sizeof(VSyncRingCtrl) == 56u, "VSyncRingCtrl ABI must be 56 bytes");

/* Exact 64-byte YPRW v2 header matching tools/ypr2dng.py */
typedef struct {
    uint32_t magic;       /* +0x00: 0x57525059 ("YPRW") */
    uint16_t version;     /* +0x04: 2 */
    uint16_t codec;       /* +0x06: 6 (panasonicC6 12b HW CMP) */
    uint32_t sensor_w;    /* +0x08: stride_px (2016 for 1920px CMP12) */
    uint32_t sensor_h;    /* +0x0C: cap_h (1080 or 800) */
    uint32_t fps_num;     /* +0x10 */
    uint32_t fps_den;     /* +0x14 */
    uint16_t crop_top;    /* +0x18: 0 */
    uint16_t crop_left;   /* +0x1A: 0 */
    uint16_t crop_bottom; /* +0x1C: cap_h */
    uint16_t crop_right;  /* +0x1E: cap_w (1920) */
    uint16_t bpp;         /* +0x20: 12 */
    uint16_t cfa_id;      /* +0x22: 1 (RGGB) */
    uint16_t wb_r;        /* +0x24: 256 */
    uint16_t wb_g;        /* +0x26: 256 */
    uint32_t iso;         /* +0x28: 400 */
    uint16_t wb_b;        /* +0x2C: 256 */
    uint16_t black_r;     /* +0x2E: 128 */
    uint16_t black_g;     /* +0x30: 128 */
    uint16_t black_b;     /* +0x32: 128 */
    uint16_t white_level; /* +0x34: 4095 */
    uint16_t pad_tail;    /* +0x36: 0 */
    uint32_t data_offset; /* +0x38: 0x00080000 (512 KiB) */
    uint32_t n_frames;    /* +0x3C: 0 (streaming auto-EOF sentinel) */
} YprV2Header;

_Static_assert(sizeof(YprV2Header) == 64u, "YprV2Header must be exactly 64 bytes");

/* Shared uncached RawRecCtrl mailbox @ 0x86AC6200 (256 B max) */
typedef struct {
    volatile uint32_t magic;           /* +0x00: RAW_REC_MAGIC ("YPR1") */
    volatile uint32_t ui_state;        /* +0x04: RAW_ST_* */
    volatile uint32_t task_state;      /* +0x08: RTASK_* */
    volatile int32_t  tskid;           /* +0x0C: active μITRON4 task id */
    volatile uint32_t task_done;       /* +0x10: 1 once consumer task is exiting */
    volatile uint32_t task_prio;       /* +0x14: 0x69 (Slot 1) or 0x6A (Slot 2) */
    volatile uint32_t ring_base_unc;   /* +0x18: 0xC3000000 */
    volatile uint32_t ring_bytes;      /* +0x1C: ring_frames * frame_bytes */
    volatile uint32_t frame_bytes;     /* +0x20 */
    volatile uint32_t ring_frames;     /* +0x24 */
    volatile uint32_t bounce_unc;      /* +0x28: 0xE4600000 */
    volatile uint32_t hdr_buf_unc;     /* +0x2C: 0xE4E00000 */
    volatile uint32_t data_offset;     /* +0x30: 0x00080000 */
    volatile uint32_t chunk_bytes;     /* +0x34: 0x00800000 */
    volatile uint32_t bytes_lo;        /* +0x38 */
    volatile uint32_t bytes_hi;        /* +0x3C */
    volatile uint32_t chunks_done;     /* +0x40 */
    volatile uint32_t wrap_count;      /* +0x44 */
    volatile uint32_t peak_used;       /* +0x48 */
    volatile uint32_t last_rc;         /* +0x4C */
    volatile uint32_t vol_info;        /* +0x50: fs_type | (media_t << 16) */
    volatile uint32_t startrec_rc;     /* +0x54 */
    volatile uint32_t err_code;        /* +0x58: RAW_ERR_* */
    volatile uint32_t fallback_used;   /* +0x5C */
    volatile uint32_t next_clip_idx;   /* +0x60: 1..9999 monotonic clip counter */
    volatile uint32_t active_clip_idx; /* +0x64: currently recording/last clip index */
    volatile uint32_t orig_vfe[4];     /* +0x68: saved VFE_SHADOW s08, s10, s24, s28 */
    volatile uint32_t orig_crop_a[3];  /* +0x78: saved crop_sub_A [0x0819186C/70/74] */
    volatile uint16_t cleanup_wait;    /* +0x84: 100Hz ticks before del_tsk */
    volatile uint16_t toast_timer;     /* +0x86: 100Hz toast display countdown */
    volatile uint8_t  drive_slot;      /* +0x88: 1=A:\, 2=B:\ */
    volatile uint8_t  crop_a_active;   /* +0x89: 1 when 800p Scope programmed crop_sub_A */
    volatile uint8_t  vfe_saved;       /* +0x8A: 1 when VFE/crop_sub_A need restore */
    volatile uint8_t  toast_kind;      /* +0x8B: RAW_TOAST_* */
    volatile uint8_t  toast_err;       /* +0x8C: RAW_ERR_* snapshot for banner */
    volatile uint8_t  raw_mode_active; /* +0x8D: 1=1080p, 2=800p */
    volatile uint8_t  rec_min;         /* +0x8E: elapsed minutes */
    volatile uint8_t  rec_sec;         /* +0x8F: elapsed seconds */
    volatile uint8_t  rec_sub100;      /* +0x90: 100Hz sub-second */
    volatile uint8_t  pad[3];          /* +0x91..+0x93 */
    char              clip_path[20];   /* +0x94: "A:\RAW0001.YPR\0" */
    YprV2Header       ypr_hdr;         /* +0xA8..+0xE7: 64-byte YPRW v2 header */
} RawRecCtrl;

_Static_assert(sizeof(RawRecCtrl) <= 256u, "RawRecCtrl must fit in 0x06AC6200..0x06AC62FF");

#define VSYNC_RING_PTR ((volatile VSyncRingCtrl *)RAW_VSYNC_CTRL_UNC)
#define RAW_REC_PTR    ((volatile RawRecCtrl    *)RAW_REC_CTRL_UNC)

#endif /* YIPENG_OSD_RAW_REC_H */

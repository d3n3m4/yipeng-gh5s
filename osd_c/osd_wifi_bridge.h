#ifndef YIPENG_OSD_WIFI_BRIDGE_H
#define YIPENG_OSD_WIFI_BRIDGE_H

#include <stdint.h>

/* =========================================================================
 * Yi Peng Cinema OS — Always-On Bidirectional Wi-Fi RTOS Bridge (postboot4)
 *
 * Resides entirely inside PROG_CAVE (0x06AD5000..0x06AD6FFF, 8 KiB) above
 * osd_cinema's .pb4_rodata/.bss (0x06ACA800..0x06AD375C), within single
 * 4-byte Thumb-2 `bl` range (+/-16 MiB) of `postboot5` (0x07760000..0x07820000).
 *
 * Zero Linux `rootfs1` flashing required: tunnels through stock `/cam.cgi`:
 *   1. Hook `postboot5:0x07783D42` (`bl 0x07780DAA` = netmw_set_target_name)
 *      -> intercepts `GET /cam.cgi?mode=setsetting&type=device_name&value=YP_...`
 *      -> passes all non-`YP_` names through to stock `0x07780DAB` untouched.
 *   2. Hook `postboot5:0x07781CF0` (`bl 0x0779D41E` = lens_info_fmt)
 *      -> when `YP_Q` armed `query_armed=1`, returns live Yi Peng OS telemetry
 *         CSV on `GET /cam.cgi?mode=getinfo&type=lens`; otherwise runs stock
 *         `0x0779D41F` untouched so Lumix Image App sees 100% stock lens info.
 * ========================================================================= */

#define WIFI_BRIDGE_CODE_VA      0x06AD5000u  /* 4 KiB Thumb-2 code+rodata */
#define WIFI_BRIDGE_MAX_SIZE     0x00001000u
#define WIFI_BRIDGE_STATE_VA     0x06AD6000u  /* 4 KiB state + .YP3 staging */
#define WIFI_BRIDGE_STATE_UNC    0x86AD6000u
#define WIFI_BRIDGE_RESP_CACHED  0x06AD6040u  /* 128 B cached CSV reply buffer (own cachelines!) */
#define WIFI_BRIDGE_YP3_UNC      0x86AD6100u  /* 2,304 B (0x900) uncached .YP3 staging buffer */

/* `wifi_cmd` mailbox opcodes consumed by Task 240 (`osd_cinema.c`) */
#define WIFI_CMD_NONE            0u
#define WIFI_CMD_COMMIT_BANK     1u  /* Route slot 27 -> active_film_bank + apply Portrait + commit ISP */
#define WIFI_CMD_UPLOAD_YP3      2u  /* Copy uncached 0x86AA5500 -> cached 0x06AA5500 + clean + bank 8 */
#define WIFI_CMD_REDRAW_HUD      3u  /* Force immediate LiveView HUD / Scope / Guide redraw */
#define WIFI_CMD_COMMIT_ISP      4u  /* Sync uncached 0x86AA100C -> cached 0x06AA100C + commit ISP */

/* Verified stock postboot5 hook sites & targets */
#define PB5_SET_TARGET_HOOK_VA   0x07783D42u
#define PB5_FN_SET_TARGET_NAME   0x07780DABu  /* Thumb entry of netmw_set_target_name */
#define PB5_LENS_INFO_HOOK_VA    0x07781CF0u
#define PB5_FN_LENS_INFO_FMT     0x0779D41Fu  /* Thumb entry of lens_info_fmt */

typedef struct {
    volatile uint32_t query_armed;   /* +0x00: 1 -> next getinfo&type=lens returns Yi Peng telemetry */
    volatile uint32_t lut_rc;        /* +0x04: 0=OK, 1=BAD_MAGIC, 2=BAD_CRC, 0xFF=none */
    volatile uint32_t rx_bytes;      /* +0x08: total bytes written into yp3_buf since YP_L0 */
    volatile uint32_t cmd_cnt;       /* +0x0C: monotonic YP_ command counter */
    uint32_t          pad0[12];      /* +0x10..+0x3F (keep resp_buf strictly on its own 64B lines) */
    char              resp_buf[128]; /* +0x40..+0xBF: written via WIFI_BRIDGE_RESP_CACHED */
    uint8_t           pad1[0x40];    /* +0xC0..+0xFF */
    uint8_t           yp3_buf[0x900];/* +0x100..+0x9FF (2,304 B) */
} WifiBridgeState;

_Static_assert(sizeof(WifiBridgeState) <= 0x1000u, "WifiBridgeState must fit inside 4 KiB");

#endif /* YIPENG_OSD_WIFI_BRIDGE_H */

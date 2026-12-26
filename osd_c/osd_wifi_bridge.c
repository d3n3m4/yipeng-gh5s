/*
 * osd_wifi_bridge.c — Freestanding Thumb-2 Always-On Wi-Fi RTOS Bridge (`postboot4` @ 0x06AD5000)
 *
 * Strictly pure [A-Za-z0-9_-] command grammar <= 31 ASCII bytes per request over stock
 * `/cam.cgi?mode=setsetting&type=device_name&value=...` (zero Linux `rootfs1` modification):
 *   - `YP_Q`            : Arm 1-shot telemetry readback for next `/cam.cgi?mode=getinfo&type=lens`
 *   - `YP_FC<0..3>`     : False Color (0=OFF, 1=Rec.709, 2=V-Log L, 3=Mono)
 *   - `YP_WF<0..3>`     : Luma Waveform 60 fps (0=OFF, 1=BR, 2=BL, 3=Spot)
 *   - `YP_MK<0..18>`    : Cinema & Anamorphic Guides (all 19 v6.2 guides!)
 *   - `YP_ISP<0..2>`    : Live Venus Engine Organic ISP (0=Stock, 1=Organic, 2=Pure)
 *   - `YP_BK<0..8>`     : Hardware 9x9x9 3D LUT Film Bank (0..7 ROM, 8 SD/Wireless)
 *   - `YP_HR<0..3>`     : High-Res RAW Burst mode (0=OFF, 1=6RAW, 2=8RAW, 3=12RAW)
 *   - `YP_L0`           : Begin wireless 2,304 B `.YP3` 3D LUT upload session
 *   - `YP_D<3hex><b64>` : Write base64url (`A-Za-z0-9-_`) bytes at hex offset `000..8FF`
 *   - `YP_LC`           : Verify `"YP3L"` magic + IEEE CRC-32, relocate & commit bank 8 live!
 *
 * Telemetry response on `GET /cam.cgi?mode=getinfo&type=lens` (when armed by `YP_Q`):
 *   `ok,YP,<magic>,<spot_ire>,<fc>,<wf>,<mask>,<bank>,<isp>,<hires>,<ar>,<lut_rc>,<sd_lut_name>`
 */

#include <stdint.h>
#include "osd_wifi_bridge.h"

#define ADDR_EEP_ASPECT_RATIO   0x05FCF0D0u
#define ADDR_G_ISP_ORGANIC_UNC  0x86AA100Cu
#define ADDR_CUSTOM_LUT_CACHED  0x06AA5500u
#define ADDR_CUSTOM_LUT_UNC     0x86AA5500u
#define ADDR_G_OSD_CTRL_UNC     0x86AA5F00u
#define YP3_MAGIC               0x4C335059u /* "YP3L" */

/* Fixed offsets inside OsdCtrl @ 0x86AA5F00 (must match osd_cinema.c!) */
#define CTRL_OFF_MAGIC          0x00u /* u32 */
#define CTRL_OFF_CROPMASK       0x08u /* u32 */
#define CTRL_OFF_FILM_BANK      0xB8u /* u8 */
#define CTRL_OFF_FC_MODE        0xB9u /* u8 */
#define CTRL_OFF_SPOT_IRE       0xBCu /* u8 */
#define CTRL_OFF_SD_LUT_NAME    0xC0u /* char[12] */
#define CTRL_OFF_WIFI_CMD       0xCCu /* u32 */
#define CTRL_OFF_WAVEFORM       0xE3u /* u8 */
#define CTRL_OFF_HIRES_MODE     0xF4u /* u8 */

static inline volatile WifiBridgeState *get_wstate(void) {
    return (volatile WifiBridgeState *)WIFI_BRIDGE_STATE_UNC;
}

static uint32_t parse_dec(const char *s) {
    uint32_t v = 0u;
    while (*s >= '0' && *s <= '9') {
        v = (v << 3) + (v << 1) + (uint32_t)(*s - '0');
        s++;
    }
    return v;
}

static int hex_val(char ch) {
    if (ch >= '0' && ch <= '9') return (int)(ch - '0');
    if (ch >= 'A' && ch <= 'F') return (int)(ch - 'A' + 10);
    if (ch >= 'a' && ch <= 'f') return (int)(ch - 'a' + 10);
    return -1;
}

static int b64url_val(char ch) {
    if (ch >= 'A' && ch <= 'Z') return (int)(ch - 'A');
    if (ch >= 'a' && ch <= 'z') return (int)(ch - 'a' + 26);
    if (ch >= '0' && ch <= '9') return (int)(ch - '0' + 52);
    if (ch == '-') return 62;
    if (ch == '_') return 63;
    return -1;
}

static uint32_t crc32_ieee_unc(volatile const uint8_t *buf, uint32_t len) {
    uint32_t crc = 0xFFFFFFFFu;
    for (uint32_t i = 0u; i < len; i++) {
        crc ^= (uint32_t)buf[i];
        for (int b = 0; b < 8; b++) {
            uint32_t mask = -(crc & 1u);
            crc = (crc >> 1) ^ (0xEDB88320u & mask);
        }
    }
    return ~crc;
}

static uint32_t rd_le32_unc(volatile const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8)
         | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static void wr_le32_unc(volatile uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)((v >> 8) & 0xFFu);
    p[2] = (uint8_t)((v >> 16) & 0xFFu);
    p[3] = (uint8_t)((v >> 24) & 0xFFu);
}

static char *append_str(char *dst, const char *src) {
    while (*src) *dst++ = *src++;
    return dst;
}

static char *append_u32(char *dst, uint32_t v) {
    char tmp[12];
    int n = 0;
    if (v == 0u) {
        *dst++ = '0';
        return dst;
    }
    while (v > 0u) {
        /* Multiply-shift divmod 10 without libgcc __aeabi_uidiv */
        uint32_t q = (uint32_t)(((uint64_t)v * 0xCCCCCCCDull) >> 35);
        uint32_t r = v - ((q << 3) + (q << 1));
        tmp[n++] = (char)('0' + r);
        v = q;
    }
    while (n > 0) *dst++ = tmp[--n];
    return dst;
}

static void handle_yp3_commit(volatile WifiBridgeState *st, volatile uint8_t *ctrl) {
    /* Operates directly in uncached WIFI_BRIDGE_YP3_UNC (zero 2.3 KiB stack frame on Netmw!) */
    volatile uint8_t *pkt = (volatile uint8_t *)WIFI_BRIDGE_YP3_UNC;
    uint32_t magic = rd_le32_unc(&pkt[0]);
    if (magic != YP3_MAGIC) {
        st->lut_rc = 1u;
        return;
    }
    uint32_t exp_crc = rd_le32_unc(&pkt[0x10]);
    if (crc32_ieee_unc(&pkt[0x14], 0x8ECu) != exp_crc) {
        st->lut_rc = 2u;
        return;
    }

    /* Relocate the 8 Venus sub-LUT descriptor pointers to ADDR_CUSTOM_LUT_CACHED if needed */
    volatile uint8_t *desc = &pkt[0x14 + 0x88C];
    uint32_t first_ptr = rd_le32_unc(&desc[4]);
    if (first_ptr != ADDR_CUSTOM_LUT_CACHED) {
        uint32_t delta = ADDR_CUSTOM_LUT_CACHED - first_ptr;
        for (uint32_t b = 0u; b < 8u; b++) {
            uint32_t bo = b * 12u;
            wr_le32_unc(&desc[bo + 4u], rd_le32_unc(&desc[bo + 4u]) + delta);
            wr_le32_unc(&desc[bo + 8u], rd_le32_unc(&desc[bo + 8u]) + delta);
        }
    }

    volatile uint32_t *dst_lut = (volatile uint32_t *)ADDR_CUSTOM_LUT_UNC;
    for (uint32_t i = 0u; i < (0x8ECu >> 2); i++) {
        dst_lut[i] = rd_le32_unc(&pkt[0x14u + (i << 2)]);
    }
    for (uint32_t i = 0u; i < 11u; i++) {
        uint8_t ch = pkt[4u + i];
        ctrl[CTRL_OFF_SD_LUT_NAME + i] = (ch >= 0x20u && ch <= 0x7Eu) ? ch : 0u;
    }
    ctrl[CTRL_OFF_SD_LUT_NAME + 11u] = 0u;
    ctrl[CTRL_OFF_FILM_BANK] = 8u;
    __asm__ volatile("dmb sy" ::: "memory");
    *(volatile uint32_t *)(ctrl + CTRL_OFF_WIFI_CMD) = WIFI_CMD_UPLOAD_YP3;
    st->lut_rc = 0u;
}

/* Hook #1 @ postboot5:0x07783D42 (replaces `bl netmw_set_target_name`) */
uint32_t wifi_set_target_hook(const char *name) {
    if (name == 0 || name[0] != 'Y' || name[1] != 'P' || name[2] != '_') {
        return ((uint32_t (*)(const char *))PB5_FN_SET_TARGET_NAME)(name);
    }

    volatile uint8_t *ctrl = (volatile uint8_t *)ADDR_G_OSD_CTRL_UNC;
    uint32_t magic = *(volatile uint32_t *)(ctrl + CTRL_OFF_MAGIC);
    if ((magic >> 16) != 0x5950u) {
        /* Yi Peng OS not initialized yet: fall back safely without mutating RAM */
        return 0u;
    }

    volatile WifiBridgeState *st = get_wstate();
    st->cmd_cnt++;
    const char *p = name + 3;

    if (p[0] == 'Q' && p[1] == '\0') {
        st->query_armed = 1u;
        return 0u;
    }
    if (p[0] == 'F' && p[1] == 'C') {
        uint32_t v = parse_dec(p + 2);
        if (v <= 3u) {
            ctrl[CTRL_OFF_FC_MODE] = (uint8_t)v;
            __asm__ volatile("dmb sy" ::: "memory");
            *(volatile uint32_t *)(ctrl + CTRL_OFF_WIFI_CMD) = WIFI_CMD_REDRAW_HUD;
        }
        return 0u;
    }
    if (p[0] == 'W' && p[1] == 'F') {
        uint32_t v = parse_dec(p + 2);
        if (v <= 3u) {
            ctrl[CTRL_OFF_WAVEFORM] = (uint8_t)v;
            __asm__ volatile("dmb sy" ::: "memory");
            *(volatile uint32_t *)(ctrl + CTRL_OFF_WIFI_CMD) = WIFI_CMD_REDRAW_HUD;
        }
        return 0u;
    }
    if (p[0] == 'M' && p[1] == 'K') {
        uint32_t v = parse_dec(p + 2);
        if (v <= 18u) {
            *(volatile uint32_t *)(ctrl + CTRL_OFF_CROPMASK) = v;
            __asm__ volatile("dmb sy" ::: "memory");
            *(volatile uint32_t *)(ctrl + CTRL_OFF_WIFI_CMD) = WIFI_CMD_REDRAW_HUD;
        }
        return 0u;
    }
    if (p[0] == 'I' && p[1] == 'S' && p[2] == 'P') {
        uint32_t v = parse_dec(p + 3);
        if (v <= 2u) {
            *(volatile uint32_t *)ADDR_G_ISP_ORGANIC_UNC = v;
            __asm__ volatile("dmb sy" ::: "memory");
            *(volatile uint32_t *)(ctrl + CTRL_OFF_WIFI_CMD) = WIFI_CMD_COMMIT_ISP;
        }
        return 0u;
    }
    if (p[0] == 'B' && p[1] == 'K') {
        uint32_t v = parse_dec(p + 2);
        if (v <= 8u) {
            ctrl[CTRL_OFF_FILM_BANK] = (uint8_t)v;
            __asm__ volatile("dmb sy" ::: "memory");
            *(volatile uint32_t *)(ctrl + CTRL_OFF_WIFI_CMD) = WIFI_CMD_COMMIT_BANK;
        }
        return 0u;
    }
    if (p[0] == 'H' && p[1] == 'R') {
        uint32_t v = parse_dec(p + 2);
        if (v <= 3u) {
            ctrl[CTRL_OFF_HIRES_MODE] = (uint8_t)v;
            __asm__ volatile("dmb sy" ::: "memory");
            *(volatile uint32_t *)(ctrl + CTRL_OFF_WIFI_CMD) = WIFI_CMD_REDRAW_HUD;
        }
        return 0u;
    }
    if (p[0] == 'L' && p[1] == '0' && p[2] == '\0') {
        st->rx_bytes = 0u;
        st->lut_rc = 0xFFu;
        volatile uint32_t *z = (volatile uint32_t *)WIFI_BRIDGE_YP3_UNC;
        for (uint32_t i = 0u; i < (0x900u >> 2); i++) z[i] = 0u;
        return 0u;
    }
    if (p[0] == 'D') {
        int h0 = hex_val(p[1]);
        int h1 = hex_val(p[2]);
        int h2 = hex_val(p[3]);
        if (h0 < 0 || h1 < 0 || h2 < 0) return 0u;
        uint32_t off = ((uint32_t)h0 << 8) | ((uint32_t)h1 << 4) | (uint32_t)h2;
        const char *q = p + 4;
        volatile uint8_t *dst = (volatile uint8_t *)WIFI_BRIDGE_YP3_UNC;
        while (q[0] && q[1] && off < 0x900u) {
            int c0 = b64url_val(q[0]);
            int c1 = b64url_val(q[1]);
            if (c0 < 0 || c1 < 0) break;
            dst[off++] = (uint8_t)((c0 << 2) | (c1 >> 4));
            st->rx_bytes++;
            if (!q[2] || off >= 0x900u) break;
            int c2 = b64url_val(q[2]);
            if (c2 < 0) break;
            dst[off++] = (uint8_t)(((c1 & 0x0F) << 4) | (c2 >> 2));
            st->rx_bytes++;
            if (!q[3] || off >= 0x900u) break;
            int c3 = b64url_val(q[3]);
            if (c3 < 0) break;
            dst[off++] = (uint8_t)(((c2 & 0x03) << 6) | c3);
            st->rx_bytes++;
            q += 4;
        }
        return 0u;
    }
    if (p[0] == 'L' && p[1] == 'C' && p[2] == '\0') {
        handle_yp3_commit(st, ctrl);
        return 0u;
    }
    return 0u;
}

/* Hook #2 @ postboot5:0x07781CF0 (replaces `bl lens_info_fmt`) */
void wifi_lens_info_hook(uint32_t *out_struct) {
    volatile WifiBridgeState *st = get_wstate();
    if (st->query_armed == 0u) {
        ((void (*)(uint32_t *))PB5_FN_LENS_INFO_FMT)(out_struct);
        return;
    }
    st->query_armed = 0u;

    volatile const uint8_t *ctrl = (volatile const uint8_t *)ADDR_G_OSD_CTRL_UNC;
    uint32_t magic    = *(volatile const uint32_t *)(ctrl + CTRL_OFF_MAGIC);
    uint32_t cropmask = *(volatile const uint32_t *)(ctrl + CTRL_OFF_CROPMASK);
    uint32_t bank     = ctrl[CTRL_OFF_FILM_BANK];
    uint32_t fc       = ctrl[CTRL_OFF_FC_MODE];
    uint32_t spot_ire = ctrl[CTRL_OFF_SPOT_IRE];
    uint32_t wf       = ctrl[CTRL_OFF_WAVEFORM];
    uint32_t hires    = ctrl[CTRL_OFF_HIRES_MODE];
    uint32_t isp      = *(volatile const uint32_t *)ADDR_G_ISP_ORGANIC_UNC;
    if (isp > 2u) isp = 0u;
    uint32_t ar       = *(volatile const uint16_t *)ADDR_EEP_ASPECT_RATIO;
    uint32_t lut_rc   = st->lut_rc;

    char *dst = (char *)WIFI_BRIDGE_RESP_CACHED;
    char *p = dst;
    p = append_str(p, "ok,YP,");
    p = append_u32(p, magic);    *p++ = ',';
    p = append_u32(p, spot_ire); *p++ = ',';
    p = append_u32(p, fc);       *p++ = ',';
    p = append_u32(p, wf);       *p++ = ',';
    p = append_u32(p, cropmask); *p++ = ',';
    p = append_u32(p, bank);     *p++ = ',';
    p = append_u32(p, isp);      *p++ = ',';
    p = append_u32(p, hires);    *p++ = ',';
    p = append_u32(p, ar);       *p++ = ',';
    p = append_u32(p, lut_rc);   *p++ = ',';
    for (int i = 0; i < 11; i++) {
        uint8_t ch = ctrl[CTRL_OFF_SD_LUT_NAME + (uint32_t)i];
        if (ch < 0x20u || ch > 0x7Eu) break;
        if (ch == ',') ch = '_';
        *p++ = (char)ch;
    }
    *p = '\0';

    /* Netmw_get_wlv_lens_info immediately runs strlen(out_struct[0]) + dcache_clean(9) */
    out_struct[0] = WIFI_BRIDGE_RESP_CACHED;
}

__attribute__((section(".text.entry"), naked))
void wifi_entry_table(void) {
    __asm__ volatile(
        "b.w wifi_set_target_hook\n"
        "b.w wifi_lens_info_hook\n"
    );
}

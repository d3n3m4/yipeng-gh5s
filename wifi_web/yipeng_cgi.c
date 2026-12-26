/*
 * yipeng_cgi.c — Freestanding Static ARMv7 Linux `/dev/mem` CGI for Lumix DC-GH5S `rootfs1`
 *
 * Installed at `/etc/www/yipeng.cgi` (served by stock lighttpd on 192.168.54.1:80).
 * Zero libc / zero dynamic libraries: uses raw ARM EABI Linux syscalls to map the single
 * shared 4 KiB physical DRAM page `0x86AA5000` (`memory@80200000` + RTOS `0x06AA5000`),
 * which holds BOTH:
 *   - `page + 0x500` (`0x86AA5500`): 2,284-byte hot-reloadable Venus `b8=15` 3D LUT slot
 *   - `page + 0xF00` (`0x86AA5F00`): Yi Peng OS v3.2 `OsdCtrl` live telemetry & `wifi_cmd` mailbox
 */
#include <stdint.h>

#define PHYS_SHARED_PAGE_LO  0x06AA5000u  /* RTOS L1 MMU physical section (0x06a15c06) */
#define PHYS_SHARED_PAGE_HI  0x86AA5000u  /* Alternate SoC high DRAM alias */
#define OFF_CUSTOM_LUT       0x500u
#define OFF_OSD_CTRL         0xF00u
#define RTOS_CUSTOM_LUT      0x06AA5500u
#define YP3_MAGIC            0x4C335059u  /* "YP3L" */

#define O_RDWR_SYNC       0x00101002u  /* ARM Linux O_RDWR | O_SYNC */
#define PROT_RW           0x3u         /* PROT_READ | PROT_WRITE */
#define MAP_SHARED        0x1u

/* Raw ARM EABI Linux syscall wrappers */
static inline long sys1(long nr, long a0) {
    register long r7 __asm__("r7") = nr;
    register long r0 __asm__("r0") = a0;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r7) : "memory");
    return r0;
}

static inline long sys2(long nr, long a0, long a1) {
    register long r7 __asm__("r7") = nr;
    register long r0 __asm__("r0") = a0;
    register long r1 __asm__("r1") = a1;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r7), "r"(r1) : "memory");
    return r0;
}

static inline long sys3(long nr, long a0, long a1, long a2) {
    register long r7 __asm__("r7") = nr;
    register long r0 __asm__("r0") = a0;
    register long r1 __asm__("r1") = a1;
    register long r2 __asm__("r2") = a2;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r7), "r"(r1), "r"(r2) : "memory");
    return r0;
}

static inline long sys6(long nr, long a0, long a1, long a2, long a3, long a4, long a5) {
    register long r7 __asm__("r7") = nr;
    register long r0 __asm__("r0") = a0;
    register long r1 __asm__("r1") = a1;
    register long r2 __asm__("r2") = a2;
    register long r3 __asm__("r3") = a3;
    register long r4 __asm__("r4") = a4;
    register long r5 __asm__("r5") = a5;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r7), "r"(r1), "r"(r2), "r"(r3), "r"(r4), "r"(r5) : "memory");
    return r0;
}

static uint32_t str_len(const char *s) {
    uint32_t n = 0;
    while (s[n]) n++;
    return n;
}

static void write_str(const char *s) {
    sys3(4, 1, (long)s, (long)str_len(s));
}

static int starts_with(const char *s, const char *pfx) {
    while (*pfx) {
        if (*s++ != *pfx++) return 0;
    }
    return 1;
}

static const char *find_param(const char *qs, const char *key) {
    uint32_t klen = str_len(key);
    const char *p = qs;
    while (*p) {
        if (starts_with(p, key) && p[klen] == '=') {
            return p + klen + 1;
        }
        while (*p && *p != '&') p++;
        if (*p == '&') p++;
    }
    return 0;
}

static int param_eq(const char *val, const char *want) {
    if (!val) return 0;
    while (*want) {
        if (*val != *want) return 0;
        val++;
        want++;
    }
    return (*val == '\0' || *val == '&');
}

static uint32_t parse_u32(const char *s) {
    if (!s) return 0u;
    uint32_t v = 0u;
    while (*s >= '0' && *s <= '9') {
        v = (v << 3) + (v << 1) + (uint32_t)(*s - '0');
        s++;
    }
    return v;
}

static char *append_str(char *dst, const char *src) {
    while (*src) *dst++ = *src++;
    return dst;
}

static char *append_u32(char *dst, uint32_t v) {
    char tmp[12];
    int i = 0;
    if (v == 0u) {
        *dst++ = '0';
        return dst;
    }
    while (v > 0u) {
        /* Multiply-shift divmod 10 without __aeabi_uidiv */
        uint32_t q = (uint32_t)(((uint64_t)v * 0xCCCCCCCDull) >> 35);
        uint32_t r = v - ((q << 3) + (q << 1));
        tmp[i++] = (char)('0' + r);
        v = q;
    }
    while (i > 0) *dst++ = tmp[--i];
    return dst;
}

static uint32_t crc32_ieee(const uint8_t *buf, uint32_t len) {
    uint32_t crc = 0xFFFFFFFFu;
    for (uint32_t i = 0; i < len; i++) {
        crc ^= buf[i];
        for (int b = 0; b < 8; b++) {
            uint32_t mask = -(crc & 1u);
            crc = (crc >> 1) ^ (0xEDB88320u & mask);
        }
    }
    return ~crc;
}

int cgi_main(int argc, char **argv) {
    char **envp = argv + argc + 1;
    const char *qs = "";
    for (int i = 0; envp[i]; i++) {
        if (starts_with(envp[i], "QUERY_STRING=")) {
            qs = envp[i] + 13;
            break;
        }
    }

    long fd = sys3(5, (long)"/dev/mem", (long)O_RDWR_SYNC, 0);
    if (fd < 0) {
        write_str("Status: 500 Internal Server Error\r\nContent-Type: application/json\r\n\r\n{\"ok\":false,\"err\":\"devmem\"}\n");
        return 0;
    }

    /* Auto-probe RTOS physical page 0x06AA5000 first, then high alias 0x86AA5000.
     * Require a valid "YP.." (0x5950xxxx) OsdCtrl magic before allowing any write! */
    long map_res = -1;
    uint32_t cand_pages[2] = { PHYS_SHARED_PAGE_LO, PHYS_SHARED_PAGE_HI };
    for (int i = 0; i < 2; i++) {
        long m = sys6(192, 0, 4096, PROT_RW, MAP_SHARED, fd, (long)(cand_pages[i] >> 12));
        if ((unsigned long)m <= 0xFFFFF000ul) {
            volatile uint8_t *probe_ctrl = ((volatile uint8_t *)m) + OFF_OSD_CTRL;
            if (((*(volatile uint32_t *)probe_ctrl) >> 16) == 0x5950u) {
                map_res = m;
                break;
            }
            sys2(91, m, 4096);
        }
    }
    if ((unsigned long)map_res > 0xFFFFF000ul) {
        sys1(6, fd);
        write_str("Status: 503 Service Unavailable\r\nContent-Type: application/json\r\n\r\n{\"ok\":false,\"err\":\"magic_or_mmap\"}\n");
        return 0;
    }

    volatile uint8_t *page = (volatile uint8_t *)map_res;
    volatile uint8_t *ctrl = page + OFF_OSD_CTRL;
    const char *op = find_param(qs, "op");
    const char *val_s = find_param(qs, "val");
    uint32_t val = parse_u32(val_s);

    if (param_eq(op, "set_fc")) {
        ctrl[0xB9] = (uint8_t)(val & 3u);
    } else if (param_eq(op, "set_wf")) {
        if (val <= 3u) ctrl[0xE3] = (uint8_t)val;
    } else if (param_eq(op, "set_mask")) {
        if (val <= 18u) *(volatile uint32_t *)(ctrl + 0x08) = val;  /* MASK_OFF..MASK_M43_16_9 (all 19 guides) */
    } else if (param_eq(op, "set_hires")) {
        if (val <= 3u) ctrl[0xF4] = (uint8_t)val;
    } else if (param_eq(op, "set_bank")) {
        if (val <= 8u) {
            ctrl[0xB8] = (uint8_t)val;
            __asm__ volatile("dmb sy" ::: "memory");
            *(volatile uint32_t *)(ctrl + 0xCC) = 1u;  /* WIFI_CMD_COMMIT_BANK */
        }
    } else if (param_eq(op, "upload_yp3")) {
        uint8_t pkt[0x900];
        uint32_t got = 0u;
        while (got < 0x900u) {
            long r = sys3(3, 0, (long)(pkt + got), (long)(0x900u - got));
            if (r <= 0) break;
            got += (uint32_t)r;
        }
        uint32_t magic = *(const uint32_t *)(const void *)&pkt[0];
        uint32_t exp_crc = *(const uint32_t *)(const void *)&pkt[0x10];
        if (got == 0x900u && magic == YP3_MAGIC && crc32_ieee(&pkt[0x14], 0x8ECu) == exp_crc) {
            uint32_t *desc = (uint32_t *)(void *)&pkt[0x14 + 0x88C];
            if (desc[1] != RTOS_CUSTOM_LUT) {
                uint32_t delta = RTOS_CUSTOM_LUT - desc[1];
                for (int b = 0; b < 8; b++) {
                    desc[b * 3 + 1] += delta;
                    desc[b * 3 + 2] += delta;
                }
            }
            volatile uint32_t *dst_lut = (volatile uint32_t *)(page + OFF_CUSTOM_LUT);
            const uint32_t *src_lut = (const uint32_t *)(const void *)&pkt[0x14];
            for (uint32_t i = 0; i < (0x8ECu >> 2); i++) dst_lut[i] = src_lut[i];
            for (int i = 0; i < 11; i++) {
                char ch = (char)pkt[4 + i];
                ctrl[0xC0 + i] = (ch >= 0x20 && ch <= 0x7E) ? (uint8_t)ch : 0u;
            }
            ctrl[0xCB] = 0u;
            ctrl[0xB8] = 8u;
            __asm__ volatile("dmb sy" ::: "memory");
            *(volatile uint32_t *)(ctrl + 0xCC) = 2u;  /* WIFI_CMD_UPLOAD_YP3 */
        } else {
            write_str("Status: 400 Bad Request\r\nContent-Type: application/json\r\n\r\n{\"ok\":false,\"err\":\"yp3\"}\n");
            sys2(91, map_res, 4096);
            sys1(6, fd);
            return 0;
        }
    }

    uint32_t magic      = *(volatile uint32_t *)(ctrl + 0x00);
    uint32_t cropmask   = *(volatile uint32_t *)(ctrl + 0x08);
    uint32_t film_bank  = ctrl[0xB8];
    uint32_t fc_mode    = ctrl[0xB9];
    uint32_t spot_ire   = ctrl[0xBC];

    char out[320];
    char *p = out;
    p = append_str(p, "Content-Type: application/json\r\nCache-Control: no-store\r\n\r\n{\"ok\":true,\"magic\":");
    p = append_u32(p, magic);
    p = append_str(p, ",\"spot_ire\":");
    p = append_u32(p, spot_ire);
    p = append_str(p, ",\"false_color\":");
    p = append_u32(p, fc_mode);
    p = append_str(p, ",\"cropmask\":");
    p = append_u32(p, cropmask);
    p = append_str(p, ",\"film_bank\":");
    p = append_u32(p, film_bank);
    p = append_str(p, ",\"sd_lut_name\":\"");
    for (int i = 0; i < 11 && ctrl[0xC0 + i] >= 0x20 && ctrl[0xC0 + i] <= 0x7E; i++) {
        char ch = (char)ctrl[0xC0 + i];
        if (ch == '"' || ch == '\\') ch = '_';
        *p++ = ch;
    }
    p = append_str(p, "\"}\n");
    *p = '\0';

    write_str(out);
    sys2(91, map_res, 4096);
    sys1(6, fd);
    return 0;
}

__attribute__((naked)) void _start(void) {
    __asm__ volatile(
        "ldr r0, [sp]\n"
        "add r1, sp, #4\n"
        "bic sp, sp, #7\n"
        "bl cgi_main\n"
        "mov r7, #248\n"
        "svc #0\n"
    );
}

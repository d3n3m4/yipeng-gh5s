#ifndef YIPENG_OSD_LANG_H
#define YIPENG_OSD_LANG_H

#include <stdint.h>

/* =========================================================================
 * Yi Peng OS v4.6 - 5-Language Cinema String & [DISP] Technical Info Table
 * Languages: English (EN), Français (FR), Español (ES), Deutsch (DE), Italiano (IT)
 * Extended glyph escape macros (matching fonts_noto.h 0x80..0x9B):
 * ========================================================================= */
#define G_e_ac   "\x80"  /* é */
#define G_e_gr   "\x81"  /* è */
#define G_e_cf   "\x82"  /* ê */
#define G_a_gr   "\x83"  /* à */
#define G_c_cd   "\x84"  /* ç */
#define G_E_ac   "\x85"  /* É */
#define G_deg    "\x86"  /* ° */
#define G_mul    "\x87"  /* × */
#define G_left   "\x88"  /* ◄ */
#define G_right  "\x89"  /* ► */
#define G_dot    "\x8A"  /* ● */
#define G_mid    "\x8B"  /* · */
#define G_o_cf   "\x8C"  /* ô */
#define G_i_cf   "\x8D"  /* î */
#define G_u_cf   "\x8E"  /* û */
#define G_up     "\x8F"  /* ▲ */
#define G_down   "\x90"  /* ▼ */
#define G_a_ac   "\x91"  /* á */
#define G_i_ac   "\x92"  /* í */
#define G_o_ac   "\x93"  /* ó */
#define G_u_ac   "\x94"  /* ú */
#define G_n_til  "\x95"  /* ñ */
#define G_a_um   "\x96"  /* ä */
#define G_o_um   "\x97"  /* ö */
#define G_u_um   "\x98"  /* ü */
#define G_sz     "\x99"  /* ß */
#define G_i_gr   "\x9A"  /* ì */
#define G_o_gr   "\x9B"  /* ò */

#define LANG_EN    0u
#define LANG_FR    1u
#define LANG_ES    2u
#define LANG_DE    3u
#define LANG_IT    4u
#define NUM_LANGS  5u

#define NUM_TABS   6u
#define TAB_FAV    5u
#define NUM_ITEMS  39u

/* Item indices across the 5 Cinema tabs (9 + 8 + 8 + 6 + 8 = 39 controls) */
enum {
    /* Tab 0: 1. SENSOR (0..5) */
    ITEM_SENSOR_FMT  = 0,
    ITEM_DUAL_ISO    = 1,
    ITEM_SS_GAIN     = 2,
    ITEM_LUMINANCE   = 3,
    ITEM_SILENT      = 4,
    ITEM_STEALTH_REC = 5,

    /* Tab 1: 2. COLOR (6..11 + ITEM_WB_MODE=30) */
    ITEM_FILM_STYLE  = 6,
    ITEM_CONTRAST    = 7,
    ITEM_SHARPNESS   = 8,
    ITEM_NR          = 9,
    ITEM_SATURATION  = 10,
    ITEM_VLOG_ASSIST = 11,

    /* Tab 2: 3. ASSIST (12..17 + ITEM_WAVEFORM=31, ITEM_AF_MODE=32) */
    ITEM_CROPMASK    = 12,
    ITEM_FALSE_COLOR = 13,
    ITEM_PEAKING     = 14,
    ITEM_ZEBRA       = 15,
    ITEM_CONST_PREV  = 16,
    ITEM_LV_BOOST    = 17,

    /* Tab 3: 4. AUDIO (18..23) */
    ITEM_LPCM        = 18,
    ITEM_MIC_GAIN    = 19,
    ITEM_MIC_LIMITER = 20,
    ITEM_WIND_CUT    = 21,
    ITEM_HP_VOL      = 22,
    ITEM_AUDIO_MON   = 23,

    /* Tab 4: 5. SYSTEM (24..29 + ITEM_USER_MODE=33) */
    ITEM_HUD_MODE    = 24,
    ITEM_LV_OVERLAYS = 25,
    ITEM_SD_LUT      = 26,
    ITEM_SD_CFG      = 27,
    ITEM_WIFI_AP     = 28,
    ITEM_LANG        = 29,

    /* v5.0 Expanded Cinema OS Controls (scrollable 6-card pages) */
    ITEM_WB_MODE     = 30,
    ITEM_WAVEFORM    = 31,
    ITEM_AF_MODE     = 32,
    ITEM_USER_MODE   = 33,
    ITEM_ISP_ORGANIC = 34,
    ITEM_HIRES_BURST = 35,
    ITEM_REC_CODEC   = 36,
    ITEM_RAW_VIDEO   = 37,
    ITEM_EVF_HUD     = 38
};

typedef struct {
    const char *title;    /* Single-line 12x24 row label (<= 22 chars) */
    const char *info;     /* 2-line '\n'-delimited [DISP] overview + tip (live per-option detail in Spotlight) (<= 92 chars/line) */
} ItemText;

typedef struct {
    const char *lang_name;
    const char *tabs[NUM_TABS];
    const char *hdr_raw_hdmi;
    const char *hdr_hdmi;
    const char *disp_badge;
    const char *help_sub;
    const char *footer_nav;
    const char *footer_info;
    const char *footer_preview;
    const char *nav_keys[6];
    const char *nav_labs[6];
    const char *info_keys[3];
    const char *info_labs[3];
    const char *prev_keys[4];
    const char *prev_labs[4];
    const char *hud_profs[5];
    const char *vu_peak_lbl;
    const char *act_launch_ap;
    const char *dock_sensor_l;
    const char *dock_sensor_r;
    const char *dock_color_l;
    const char *dock_color_r;
    const char *dock_assist_l;
    const char *dock_assist_r;
    const char *dock_osd_l;
    const char *dock_osd_r;

    const char *locked_lbl;
    const char *stealth_on;
    const char *lpcm_int16;
    const char *film_natural;
    const char *vu_hdr;
    const char *size_large;
    const char *size_compact;
    const char *mon_live;
    const char *mon_rec;
    const char *wind_std;
    const char *wind_high;

    const char *ovl_both;
    const char *ovl_vu;
    const char *ovl_rec;
    const char *fc_709;
    const char *fc_vlog;
    const char *fc_bw;
    const char *fc_spec;
    const char *wifi_off;
    const char *wifi_on;
    const char *cfg_idle;
    const char *cfg_saved;
    const char *cfg_loaded;
    const char *sd_no_file;
    const char *sd_crc_err;

    const char *mask_xpan;
    const char *mask_239_blk;
    const char *mask_239_lin;
    const char *mask_185;
    const char *mask_916;
    const char *mask_phi;
    const char *mask_grid3;
    const char *mask_cross;

    const char *prev_film_title;
    const char *prev_film_sub;
    const char *prev_mask_title;
    const char *prev_mask_sub;
    const char *prev_fc_title;
    const char *prev_fc_sub;

    ItemText items[NUM_ITEMS];
} UiStrings;

#ifndef OSD_PB4_RODATA
#define OSD_PB4_RODATA __attribute__((section(".pb4_rodata")))
#endif

static const UiStrings UI_LANGS[NUM_LANGS] OSD_PB4_RODATA = {
    /* =====================================================================
     * 0: ENGLISH (Default)
     * ===================================================================== */
    {
        .lang_name      = "English",
        .tabs           = { "1 SENSOR", "2 COLOR", "3 ASSIST", "4 AUDIO", "5 OSD", "FAV" },
        .hdr_raw_hdmi   = "CLEAN HDMI",
        .hdr_hdmi       = "CLEAN HDMI",
        .disp_badge     = "DISP " G_mid " INFO",
        .help_sub       = "TECHNICAL HELP",
        .footer_nav     = "Front: Tab  " G_left G_right "/Rear: Val  " G_up G_down ": Row  SET: Action/0  DISP: Info  Fn4: Exit",
        .footer_info    = G_left G_right "/Rear: Adjust live   " G_up G_down ": Other row   DISP/SET: Close",
        .footer_preview = G_left G_right "/Rear: Cycle live   " G_up G_down "/SET: Menu   DISP: Info   Fn4: Exit",
        .nav_keys       = { "Fr.Dial", G_left G_right "/Rear", G_up G_down, "SET", "DISP", "Fn4" },
        .nav_labs       = { "Tab", "Value", "Row", "Action/0", "Info", "Exit" },
        .info_keys      = { G_left G_right "/Rear", G_up G_down, "DISP / SET" },
        .info_labs      = { "Adjust live", "Other row", "Close" },
        .prev_keys      = { G_left G_right "/Rear", G_up G_down " / SET", "DISP", "Fn4" },
        .prev_labs      = { "Cycle live", "Back to menu", "Info", "Exit" },
        .hud_profs      = { "OFF (LUMIX)", "CINEMA TOP", "FULL (TOP+VU)", "AUDIO VU BOT", "EVF 28px" },
        .vu_peak_lbl    = "8s Peak : ",
        .act_launch_ap  = G_right " Launch AP",
        .dock_sensor_l  = "IMX294 MULTI-ASPECT SENSOR",
        .dock_sensor_r  = "ACTIVE ANALOG CIRCUIT",
        .dock_color_l   = "HW 3D LUT ENGINE (SLOT 27)",
        .dock_color_r   = "ACTIVE IRE SCALE",
        .dock_assist_l  = "CENTER YUV LUMA METER",
        .dock_assist_r  = "EXTERNAL OUTPUT",
        .dock_osd_l     = "SELECTABLE PROFILES (5 MODES)",
        .dock_osd_r     = "EYE SENSOR (lcdevf)",

        .locked_lbl     = "LOCKED",
        .stealth_on     = "ON",
        .lpcm_int16     = "Internal 16-bit",
        .film_natural   = "Natural",
        .vu_hdr         = "STEREO VU dBFS " G_mid " 16 HW STEPS",
        .size_large     = "Large 12" G_mul "24",
        .size_compact   = "Compact 8" G_mul "16",
        .mon_live       = "REALTIME",
        .mon_rec        = "REC SOUND",
        .wind_std       = "STANDARD",
        .wind_high      = "HIGH",

        .ovl_both       = "VU + REC Tally",
        .ovl_vu         = "VU Bar Only",
        .ovl_rec        = "REC Tally Only",
        .fc_709         = "False Col 709",
        .fc_vlog        = "False Col VLog",
        .fc_bw          = "Mono B&W",
        .fc_spec        = "FC Spectrum",
        .wifi_off       = "OFF (" G_right " Start)",
        .wifi_on        = "ACTIVE 5GHz",
        .cfg_idle       = "Load / Save",
        .cfg_saved      = "SAVED YIPENG.CFG",
        .cfg_loaded     = "LOADED YIPENG.CFG",
        .sd_no_file     = "NO .YP3 ON SD",
        .sd_crc_err     = "BAD .YP3 CRC",

        .mask_xpan      = "XPan 65:24",
        .mask_239_blk   = "2.39:1 Black",
        .mask_239_lin   = "2.39:1 Lines",
        .mask_185       = "1.85:1 Flat",
        .mask_916       = "9:16 Vertical",
        .mask_phi       = "Golden Phi",
        .mask_grid3     = "Grid 3" G_mul "3",
        .mask_cross     = "Center +",

        .prev_film_title = G_dot " Live Preview " G_mid " 3D Film / Fuji Bank",
        .prev_film_sub   = "9 HW 3D LUTs (Kodak/Fuji/SD b8=15) " G_mid " Clean 14-bit .RW2 RAW",
        .prev_mask_title = G_dot " Live Preview " G_mid " Cinema Guides",
        .prev_mask_sub   = "LCD/EVF framing overlay " G_mid " HDMI stays 100% clean",
        .prev_fc_title   = G_dot " Live Preview " G_mid " False Color IRE / B&W",
        .prev_fc_sub     = "PURP:Crush  BLU:Shd  GRN:18%  PNK:Skin  YEL:Knee  RED:Clip",

        .items = {
            /* 1. SENSOR */
            [ITEM_SENSOR_FMT] = {
                "Sensor Format",
                "Switches active 10-bit 4:2:2 4K/A sensor geometry & Photo Open Gate on the fly.\n"
                "Tip: Use LEFT/RIGHT right here to switch format, or pair with XPan / 2.39:1 guides."
            },
            [ITEM_DUAL_ISO] = {
                "Dual Native ISO",
                "Selects between the two physical analog readout circuits on the GH5S sensor.\n"
                "Tip: Lock LOW or HIGH manually to avoid circuit shifts during ISO ramps."
            },
            [ITEM_SS_GAIN] = {
                "Shutter / Gain",
                "Switches exposure display & dial units between photography and cinema standards.\n"
                "Tip: Set ANGLE/ISO so changing frame rate never breaks motion cadence."
            },
            [ITEM_LUMINANCE] = {
                "Luminance Range",
                "Sets YCbCr digital code values recorded to MOV and output over HDMI.\n"
                "Note: Automatically locked by firmware when V-Log L or HLG is active."
            },
            [ITEM_SILENT] = {
                "Silent Mode",
                "Engages full silent set operation: electronic shutter + muted speaker + LEDs off.\n"
                "Tip: Combine with Stealth REC below for zero light and zero sound on set."
            },
            [ITEM_STEALTH_REC] = {
                "Stealth REC",
                "Turns the LCD panel pure opaque black the instant video recording starts.\n"
                "Tip: Shows a violet STL badge on the top HUD when armed before rolling."
            },

            /* 2. COLOR */
            [ITEM_FILM_STYLE] = {
                "3D Film / Style",
                "Cycles 9 hardware 9" G_mul "9" G_mul "9 (b8=15) 3D LUTs plus native Venus profiles at 60fps.\n"
                "14-bit .RW2 RAW stays 100% clean. Dial enters 82% Live Preview automatically."
            },
            [ITEM_CONTRAST] = {
                "Contrast",
                "Adjusts the hardware tone curve slope for the currently active Photo Style.\n"
                "Tip: Try -1 or -2 on Kodachrome 64 under harsh midday sunlight."
            },
            [ITEM_SHARPNESS] = {
                "Sharpness",
                "Controls hardware high-frequency luma edge enhancement in the Venus ISP.\n"
                "Tip: Set -2 or -3 with Fuji/Kodak 3D LUTs for halation-friendly roll-off."
            },
            [ITEM_NR] = {
                "Noise Reduction",
                "Controls internal chroma and luma noise filtering before H.264/JPEG encoding.\n"
                "Tip: -3 at ISO 2500 (HIGH circuit) gives crisp, film-like shadow texture."
            },
            [ITEM_SATURATION] = {
                "Saturation",
                "Scales overall Cr/Cb color intensity feeding into or following the active style.\n"
                "Tip: Keep at 0 for calibrated Portra / Fuji Eterna / Classic Neg skin tones."
            },
            [ITEM_VLOG_ASSIST] = {
                "V-Log Assist",
                "Normalizes flat V-Log L gamma on the viewfinder using the built-in 709 LUT.\n"
                "Tip: Pair with False Color V-Log (Tab 3) for exact 42% gray & 52% skin stops!"
            },

            /* 3. ASSIST */
            [ITEM_CROPMASK] = {
                "Cinema Guides",
                "Draws precision aspect masks & composition hairlines on LCD/EVF only.\n"
                "Turning the dial previews masks live over 82% of the frame."
            },
            [ITEM_FALSE_COLOR] = {
                "False Color / B&W",
                "Real-time 1x1 IRE exposure map & B&W viewfinder (HDMI stays 100% clean!).\n"
                "Modes: ARRI V-Log L, Rec.709, 12-zone Spectrum, or pure hardware Mono B&W."
            },
            [ITEM_PEAKING] = {
                "Focus Peaking",
                "Toggles the Venus Engine hardware focus peaking overlay in real time.\n"
                "Tip: Pair Peaking ON + Mono B&W for razor-sharp night focus pulling."
            },
            [ITEM_ZEBRA] = {
                "Zebra Pattern",
                "Cycles hardware IRE luminance warning stripes directly on LCD/EVF.\n"
                "Tip: In V-Log L, V-Log clips at 80% IRE - or use False Col VLog above!"
            },
            [ITEM_CONST_PREV] = {
                "Constant Preview",
                "Shows true exposure & motion blur effect continuously in Manual (M) mode.\n"
                "Updates live without leaving your shooting setup."
            },
            [ITEM_LV_BOOST] = {
                "Night LV Boost",
                "Boosts viewfinder gain in near-total darkness for framing astrophotography.\n"
                "Tip: Turn OFF when judging critical exposure by eye."
            },

            /* 4. AUDIO */
            [ITEM_LPCM] = {
                "LPCM Bit Depth",
                "Selects uncompressed Linear PCM audio format recorded inside MOV containers.\n"
                "24-bit adds 48 dB of extra dynamic floor over 16-bit."
            },
            [ITEM_MIC_GAIN] = {
                "Mic Preamp Gain",
                "Adjusts hardware microphone preamp gain live from -12 dB to +6 dB (0 dB = step 12).\n"
                "Tip: Aim for dialogue peaks around -12 dBFS and never hit 0 dBFS."
            },
            [ITEM_MIC_LIMITER] = {
                "Mic Limiter",
                "Engages Panasonic's internal audio peak limiter before digital 0 dBFS clipping.\n"
                "Tip: Leave ON with 48kHz 24-bit LPCM for bulletproof single-operator audio."
            },
            [ITEM_WIND_CUT] = {
                "Low-Cut / Wind",
                "Applies hardware high-pass filtering to attenuate wind buffeting & mic handling.\n"
                "Tip: Use physical furry windjammers first, then LOW cut if breeze persists."
            },
            [ITEM_HP_VOL] = {
                "Headphone Vol.",
                "Controls the 3.5mm headphone output DAC volume in real time (steps 0..15).\n"
                "Tip: Pair with REC SOUND right below to hear exact post-codec audio."
            },
            [ITEM_AUDIO_MON] = {
                "Audio Monitor",
                "Selects tap point routed to the 3.5mm headphone jack during video shooting.\n"
                "Tip: Use REC SOUND to verify 24-bit LPCM & limiter behavior."
            },

            /* 5. OSD */
            [ITEM_HUD_MODE] = {
                "LCD HUD",
                "Selects the LiveView HUD preset for the rear 3.2\" LCD screen.\n"
                "Tip: Hold your Menu button (>0.4s) in LiveView to cycle presets instantly."
            },
            [ITEM_LV_OVERLAYS] = {
                "Menu Button",
                "Chooses which physical GH5S button launches Yi Peng OS in LiveView:\n"
                "Tip: Stock MENU/SET stays 100% untouched for SD Format, C1-C3 & Timecode."
            },
            [ITEM_SD_LUT] = {
                "SD Custom LUT",
                "Loads modular 2,304B .YP3 3D LUT files from SD Slot 1 (A:\\) or Slot 2 (B:\\).\n"
                "Zero reflashing, zero reboot, and shows your LUT's embedded title."
            },
            [ITEM_SD_CFG] = {
                "SD Preset (.CFG)",
                "Saves or restores your complete Yi Peng OS setup to YIPENG.CFG on SD card.\n"
                "Press " G_right " (when not recording) to save, or " G_left " to reload anytime."
            },
            [ITEM_WIFI_AP] = {
                "Wi-Fi Studio / AP",
                "Shows live MT6630 802.11ac 5GHz Wi-Fi status and triggers native Wi-Fi mode.\n"
                "wireless iPhone/PC LiveView, Film LUT control, Super-Res bursts & RAW transfer!"
            },
            [ITEM_LANG] = {
                "Menu Language",
                "Switches all Yi Peng OS menus, HUD badges and [DISP] technical cards live.\n"
                "Default boot language can also be set via --osd-lang or saved in YIPENG.CFG."
            },
            [ITEM_WB_MODE] = {
                "White Balance",
                "Switches active White Balance directly without opening Panasonic stock menus.\n"
                "Double-press SET to restore AWB instantly."
            },
            [ITEM_WAVEFORM] = {
                "Luma Waveform",
                "Samples the hardware VOU0 YUV LiveView luma plane directly in real time.\n"
                "HDMI output remains 100% clean during monitoring and recording."
            },
            [ITEM_AF_MODE] = {
                "Focus Mode",
                "Switches autofocus behavior directly via Panasonic's live property engine.\n"
                "Press SET to preview framing cleanly while toggling focus modes."
            },
            [ITEM_USER_MODE] = {
                "Operator Mode",
                "PUBLIC keeps standard predictable controls for shared cinema camera crews.\n"
                "Double-press SET to return to PUBLIC standard mode."
            },
            [ITEM_ISP_ORGANIC] = {
                "ISP Detail Bypass",
                "Bypasses Venus Engine 2D digital edge sharpening in hardware (even in V-Log L!).\n"
                "Press SET for 86% naked LiveView comparison; double-press SET for STOCK."
            },
            [ITEM_HIRES_BURST] = {
                "High-Res Burst",
                "1-press fixed 6, 8 or 12-frame Open Gate .RW2 sequence for Handheld Super-Res.\n"
                "Fuse on PC via tools/superres_rw2.py into 25.6 MP (1.5x) or 45.4 MP (2.0x) 16-bit TIFF."
            },
            [ITEM_REC_CODEC] = {
                "Codec / Quality",
                "Switches 10-bit Video Codec (ALL-I <-> LongGOP) or Still Quality (RAW / RAW+JPG / JPG).\n"
                "Tip: Keeps your active framerate (23.98/24/25p); double-click SET resets to default."
            },
            [ITEM_RAW_VIDEO] = {
                "RAW 12-Bit Video",
                "Records continuous 12-bit RAW (.YPR) to exFAT SD (FHD 24/25/30p + Ex. Tele Conv. ON).\n"
                "800p 2.40 Scope runs unlimited even on UHS-I (~44 MB/s). REC/Shutter starts & stops."
            },
            [ITEM_EVF_HUD] = {
                "EVF HUD",
                "Selects the LiveView HUD preset for the OLED viewfinder (auto eye sensor).\n"
                "Tip: EVF 28px keeps the eyepiece uncluttered while LCD stays full-featured."
            },
        },
    },

    /* =====================================================================
     * 1: FRANÇAIS
     * ===================================================================== */
    {
        .lang_name      = "Fran" G_c_cd "ais",
        .tabs           = { "1 CAPTEUR", "2 COULEUR", "3 ASSIST", "4 AUDIO", "5 OSD", "FAV" },
        .hdr_raw_hdmi   = "HDMI PROPRE",
        .hdr_hdmi       = "HDMI PROPRE",
        .disp_badge     = "DISP " G_mid " INFO",
        .help_sub       = "AIDE TECHNIQUE",
        .footer_nav     = "Mol.Av: Onglet  " G_left G_right "/Arr: Val  " G_up G_down ": Ligne  SET: Action/0  DISP: Info  Fn4: Sortir",
        .footer_info    = G_left G_right "/Arr: R" G_e_ac "gler en direct   " G_up G_down ": Autre ligne   DISP/SET: Fermer",
        .footer_preview = G_left G_right "/Arr: Changer live   " G_up G_down "/SET: Menu   DISP: Info   Fn4: Quitter",
        .nav_keys       = { "Mol.Av", G_left G_right "/Arr", G_up G_down, "SET", "DISP", "Fn4" },
        .nav_labs       = { "Onglet", "Valeur", "Ligne", "Action/0", "Info", "Sortir" },
        .info_keys      = { G_left G_right "/Arr", G_up G_down, "DISP / SET" },
        .info_labs      = { "R" G_e_ac "gler en direct", "Autre ligne", "Fermer" },
        .prev_keys      = { G_left G_right "/Mol.Arr", G_up G_down " / SET", "DISP", "Fn4" },
        .prev_labs      = { "Changer en direct", "Retour menu", "Info", "Quitter" },
        .hud_profs      = { "OFF (LUMIX)", "CIN" G_E_ac "MA HAUT", "COMPLET (HAUT+VU)", "AUDIO VU BAS", "VISEUR 28px" },
        .vu_peak_lbl    = "Cr" G_e_cf "te 8 s : ",
        .act_launch_ap  = G_right " Lancer AP",
        .dock_sensor_l  = "CAPTEUR MULTI-ASPECT IMX294",
        .dock_sensor_r  = "CIRCUIT ANALOGIQUE ACTIF",
        .dock_color_l   = "MOTEUR 3D LUT MAT" G_E_ac "RIEL (BANC 27)",
        .dock_color_r   = G_E_ac "CHELLE IRE ACTIVE",
        .dock_assist_l  = "MESURE LUMA YUV CENTRALE",
        .dock_assist_r  = "SORTIE EXTERNE",
        .dock_osd_l     = "PR" G_E_ac "R" G_E_ac "GLAGES AU CHOIX (5 PROFILS)",
        .dock_osd_r     = "D" G_E_ac "TECTEUR OCULAIRE (lcdevf)",

        .locked_lbl     = "VERROUILL" G_E_ac,
        .stealth_on     = "ON",
        .lpcm_int16     = "Interne 16-bit",
        .film_natural   = "Naturel",
        .vu_hdr         = "VU ST" G_E_ac "R" G_E_ac "O dBFS " G_mid " 16 PAS MAT" G_E_ac "RIELS",
        .size_large     = "Grand 12" G_mul "24",
        .size_compact   = "Compact 8" G_mul "16",
        .mon_live       = "TEMPS R" G_E_ac "EL",
        .mon_rec        = "SON ENREG.",
        .wind_std       = "STANDARD",
        .wind_high      = "FORT",

        .ovl_both       = "VU + Cadre REC",
        .ovl_vu         = "VU Seul",
        .ovl_rec        = "Cadre REC Seul",
        .fc_709         = "False Col 709",
        .fc_vlog        = "False Col VLog",
        .fc_bw          = "Viseur N&B",
        .fc_spec        = "FC Spectre",
        .wifi_off       = "OFF (" G_right " Lancer)",
        .wifi_on        = "ACTIF 5GHz",
        .cfg_idle       = "Charg. / Sauv.",
        .cfg_saved      = "SAUV" G_E_ac " YIPENG.CFG",
        .cfg_loaded     = "CHARG" G_E_ac " YIPENG.CFG",
        .sd_no_file     = "AUCUN .YP3 SD",
        .sd_crc_err     = "ERREUR CRC .YP3",

        .mask_xpan      = "XPan 65:24",
        .mask_239_blk   = "2.39:1 Noir",
        .mask_239_lin   = "2.39:1 Lignes",
        .mask_185       = "1.85:1 Cin" G_e_ac,
        .mask_916       = "9:16 Vertical",
        .mask_phi       = "Nombre d'Or",
        .mask_grid3     = "Grille 3" G_mul "3",
        .mask_cross     = "Croix +",

        .prev_film_title = G_dot " Aper" G_c_cd "u Direct " G_mid " Pellicules Kodak & Fuji",
        .prev_film_sub   = "9 LUTs 3D ISP (Kodak/Fuji/SD b8=15) " G_mid " RAW .RW2 14-bit pur",
        .prev_mask_title = G_dot " Aper" G_c_cd "u Direct " G_mid " Guides Cin" G_e_ac "ma",
        .prev_mask_sub   = "Cadre LCD/EVF en direct " G_mid " Sortie HDMI 100% propre",
        .prev_fc_title   = G_dot " Aper" G_c_cd "u Direct " G_mid " False Color IRE / N&B",
        .prev_fc_sub     = "VIOL:Noir  BLEU:Ombre  VERT:18%  ROSE:Peau  JAUN:Haut  ROUG:Clip",

        .items = {
            /* 1. CAPTEUR */
            [ITEM_SENSOR_FMT] = {
                "Format Capteur",
                "Change " G_a_gr " chaud la g" G_e_ac "om" G_e_ac "trie capteur 4K/A 10-bit 4:2:2 & Photo Open Gate.\n"
                "Astuce : Utilisez GAUCHE/DROITE ici m" G_e_cf "me, ou associez le masque XPan 65:24 (Onglet 3)."
            },
            [ITEM_DUAL_ISO] = {
                "Double ISO Natif",
                "S" G_e_ac "lectionne l'un des deux circuits de gain analogique natifs du GH5S.\n"
                "Astuce : Fixez BAS ou HAUT en manuel pour " G_e_ac "viter tout saut de texture."
            },
            [ITEM_SS_GAIN] = {
                "Obtur. / Gain",
                "Bascule l'affichage d'exposition entre standard photo et standard cin" G_e_ac "ma.\n"
                "Astuce : Restez en ANGLE/ISO en tournage film pour un flou constant."
            },
            [ITEM_LUMINANCE] = {
                "Plage Luminance",
                "D" G_e_ac "finit la plage num" G_e_ac "rique enregistr" G_e_ac "e en MOV et envoy" G_e_ac "e en HDMI.\n"
                "Note : Verrouill" G_e_ac " automatiquement par le bo" G_i_cf "tier en V-Log L et HLG."
            },
            [ITEM_SILENT] = {
                "Mode Silencieux",
                "Active le silence plateau total : obturateur " G_e_ac "lectronique + HP/LED coup" G_e_ac "s.\n"
                "Astuce : Combinez avec Mode Stealth ci-dessous (z" G_e_ac "ro bruit, z" G_e_ac "ro lumi" G_e_gr "re)."
            },
            [ITEM_STEALTH_REC] = {
                "Mode Stealth REC",
                "Passe l'" G_e_ac "cran LCD en noir opaque d" G_e_gr "s que l'enregistrement vid" G_e_ac "o d" G_e_ac "marre.\n"
                "Astuce : Un badge violet STL s'affiche sur le HUD quand le mode est arm" G_e_ac "."
            },

            /* 2. COULEUR */
            [ITEM_FILM_STYLE] = {
                "Pellicule / Style",
                "Parcourt nos 9 LUTs 3D mat" G_e_ac "rielles 9" G_mul "9" G_mul "9 (b8=15) et profils Venus " G_a_gr " 60fps.\n"
                "Le .RW2 RAW 14-bit reste intact. Aper" G_c_cd "u Direct 82% d" G_e_gr "s rotation molette."
            },
            [ITEM_CONTRAST] = {
                "Contraste",
                "Ajuste en direct la pente de contraste du style photo/pellicule actif.\n"
                "Astuce : -1 ou -2 adoucit magnifiquement la Kodachrome 64 en plein soleil."
            },
            [ITEM_SHARPNESS] = {
                "Nettet" G_e_ac,
                "Pilote le rehaussement de contours haute fr" G_e_ac "quence du Venus Engine.\n"
                "Astuce : -2 ou -3 avec nos LUTs Fuji/Kodak donne un piqu" G_e_ac " argentique."
            },
            [ITEM_NR] = {
                "R" G_e_ac "d. Bruit (NR)",
                "Dose le d" G_e_ac "bruitage interne avant compression H.264 ou JPEG.\n"
                "Astuce : -3 " G_a_gr " ISO 2500 (circuit HAUT) donne un grain fin tr" G_e_gr "s cin" G_e_ac "ma."
            },
            [ITEM_SATURATION] = {
                "Saturation",
                "Module l'intensit" G_e_ac " couleur globale Cr/Cb du profil actif en temps r" G_e_ac "el.\n"
                "Astuce : Laissez " G_a_gr " 0 pour la colorim" G_e_ac "trie Fuji Eterna / Classic Neg."
            },
            [ITEM_VLOG_ASSIST] = {
                "Assist. V-Log",
                "R" G_e_ac "tablit un contraste Rec.709 naturel dans le viseur en mode V-Log L.\n"
                "Astuce : Coupler avec False Col VLog (Onglet 3) pour caler 42% gris & peau !"
            },

            /* 3. ASSIST. */
            [ITEM_CROPMASK] = {
                "Guides Cin" G_e_ac "ma",
                "Affiche masques opaques ou rep" G_e_gr "res fins sur LCD/EVF uniquement.\n"
                "Tourner la molette active l'Aper" G_c_cd "u Direct sur 82% de l'image."
            },
            [ITEM_FALSE_COLOR] = {
                "False Color / N&B",
                "Carte d'exposition IRE 1x1 & viseur N&B en direct (HDMI 100% propre !).\n"
                "Modes : ARRI V-Log L, Rec.709, Spectre 12 zones ou Viseur N&B mat" G_e_ac "riel."
            },
            [ITEM_PEAKING] = {
                "Focus Peaking",
                "Active ou coupe le Focus Peaking mat" G_e_ac "riel du Venus Engine en direct.\n"
                "Astuce : Peaking ON + Viseur N&B = point ultra-pr" G_e_ac "cis m" G_e_cf "me de nuit."
            },
            [ITEM_ZEBRA] = {
                "Motif Z" G_e_ac "bra",
                "Bascule les hachures d'exposition mat" G_e_ac "rielles directement sur LCD/EVF.\n"
                "Rappel : En V-Log L, le capteur plafonne " G_a_gr " 80% IRE (ou utilisez False Col VLog)."
            },
            [ITEM_CONST_PREV] = {
                "Aper" G_c_cd "u Constant",
                "Affiche en continu l'exposition r" G_e_ac "elle et le fil" G_e_ac " en mode Manuel (M).\n"
                "Modifiable instantan" G_e_ac "ment sans quitter la vis" G_e_ac "e."
            },
            [ITEM_LV_BOOST] = {
                "Boost Vis" G_e_ac "e Nuit",
                "Amplifie le gain d'affichage pour cadrer de nuit ou sous les " G_e_ac "toiles.\n"
                "Astuce : Remettez sur OFF d" G_e_gr "s que vous jugez l'exposition " G_a_gr " l'oeil."
            },

            /* 4. AUDIO */
            [ITEM_LPCM] = {
                "Format LPCM",
                "Choisit le format PCM lin" G_e_ac "aire enregistr" G_e_ac " dans les fichiers vid" G_e_ac "o MOV.\n"
                "Le 24-bit offre +48 dB de marge dynamique suppl" G_e_ac "mentaire."
            },
            [ITEM_MIC_GAIN] = {
                "Gain Pr" G_e_ac "ampli",
                "R" G_e_gr "gle en direct le pr" G_e_ac "ampli micro de -12 dB " G_a_gr " +6 dB (0 dB = cran 12).\n"
                "Astuce : Visez -12 dBFS sur les voix et ne touchez jamais 0 dBFS."
            },
            [ITEM_MIC_LIMITER] = {
                "Limiteur Micro",
                "Active le limiteur de cr" G_e_cf "tes interne avant l'" G_e_ac "cr" G_e_cf "tage num" G_e_ac "rique.\n"
                "Astuce : Limiteur ON + LPCM 24-bit = prise de son solo ultra-s" G_u_cf "re."
            },
            [ITEM_WIND_CUT] = {
                "Coupe-Bas / Vent",
                "Att" G_e_ac "nue les infrabasses du vent et des bruits de manipulation micro.\n"
                "Astuce : Privil" G_e_ac "giez une bonnette poils + LOW plut" G_o_cf "t que FORT."
            },
            [ITEM_HP_VOL] = {
                "Volume Casque",
                "Pilote en temps r" G_e_ac "el l'ampli casque 3,5mm du bo" G_i_cf "tier (niveaux 0..15).\n"
                "Astuce : Coupler avec SON ENREG. juste en dessous."
            },
            [ITEM_AUDIO_MON] = {
                "Retours Casque",
                "Choisit le point d'" G_e_ac "coute envoy" G_e_ac " vers la prise casque 3,5mm.\n"
                "Astuce : Utilisez SON ENREG. pour contr" G_o_cf "ler le LPCM 24-bit."
            },

            /* 5. OSD */
            [ITEM_HUD_MODE] = {
                "HUD " G_E_ac "cran",
                "Choisit le profil HUD LiveView pour l'" G_e_ac "cran LCD arri" G_e_gr "re.\n"
                "Astuce : Maintenez votre touche Menu (>0,4 s) en vis" G_e_ac "e pour changer au vol."
            },
            [ITEM_LV_OVERLAYS] = {
                "Touche Menu",
                "Choisit quel bouton physique du GH5S ouvre Yi Peng OS en LiveView :\n"
                "Astuce : MENU/SET reste 100% natif pour Formater SD, C1-C3 et Timecode."
            },
            [ITEM_SD_LUT] = {
                "LUT SD (.YP3)",
                "Charge " G_a_gr " chaud un fichier .YP3 (2304 o) depuis la carte SD Slot 1 (A:\\) ou 2 (B:\\).\n"
                "Z" G_e_ac "ro reflash, z" G_e_ac "ro red" G_e_ac "marrage."
            },
            [ITEM_SD_CFG] = {
                "Profil SD (.CFG)",
                "Sauvegarde ou restaure tous vos r" G_e_ac "glages Yi Peng OS dans YIPENG.CFG sur SD.\n"
                "Appuyez sur " G_right " (hors REC) pour sauvegarder, ou " G_left " pour recharger."
            },
            [ITEM_WIFI_AP] = {
                "Wi-Fi Studio / AP",
                "Affiche l'" G_e_ac "tat temps r" G_e_ac "el de la puce MT6630 802.11ac 5GHz du GH5S.\n"
                "retour LiveView iPhone/PC, LUTs, rafale Super-Res et transfert RAW sans fil !"
            },
            [ITEM_LANG] = {
                "Langue Menu",
                "Change instantan" G_e_ac "ment la langue des 5 onglets et des fiches [DISP].\n"
                "Sauvegardable dans YIPENG.CFG ou via --osd-lang."
            },
            [ITEM_WB_MODE] = {
                "Balance Blancs",
                "Change la balance des blancs sans ouvrir les menus Panasonic.\n"
                "Double-clic SET pour revenir en AWB."
            },
            [ITEM_WAVEFORM] = {
                "Waveform Luma",
                "Lit directement le plan YUV mat" G_e_ac "riel VOU0 du LiveView en temps r" G_e_ac "el.\n"
                "La sortie HDMI reste 100% propre."
            },
            [ITEM_AF_MODE] = {
                "Mode Autofocus",
                "Bascule la motorisation AF sans passer par le menu Panasonic.\n"
                "Double-clic SET pour restaurer AFS."
            },
            [ITEM_USER_MODE] = {
                "Profil Op" G_e_ac "rateur",
                "PUBLIC conserve un comportement standard pr" G_e_ac "visible pour tout op" G_e_ac "rateur.\n"
                "Double-clic SET pour revenir au mode PUBLIC."
            },
            [ITEM_ISP_ORGANIC] = {
                "Bypass ISP Cin" G_e_ac,
                "Coupe les 6 filtres d'accentuation num" G_e_ac "rique du Venus Engine (m" G_e_cf "me en V-Log L !).\n"
                "SET ouvre l'aper" G_c_cd "u nu 86% en direct ; double-clic SET restaure STOCK."
            },
            [ITEM_HIRES_BURST] = {
                "Rafale High-Res",
                "S" G_e_ac "quence fixe 6, 8 ou 12 .RW2 Open Gate en un seul clic pour Super-R" G_e_ac "solution.\n"
                "Fusionnez via tools/superres_rw2.py en TIFF 16 bits 25,6 MP ou 45,4 MP."
            },
            [ITEM_REC_CODEC] = {
                "Codec / Qualit" G_e_ac,
                "Bascule le codec Vid" G_e_ac "o 10-bit (ALL-I <-> LongGOP) ou Photo (RAW / RAW+JPG / JPG).\n"
                "Astuce : Conserve votre cadence (23.98/24/25p) ; double-clic SET r" G_e_ac "initialise."
            },
            [ITEM_RAW_VIDEO] = {
                "Vid" G_e_ac "o RAW 12-bit",
                "Enregistre en RAW 12 bits continu (.YPR) sur SD exFAT (FHD 24/25/30p + Ex. Tele Conv.).\n"
                "800p 2.40 Scope illimit" G_e_ac " m" G_e_cf "me en UHS-I (~44 Mo/s). Bouton REC d" G_e_ac "marre/arr" G_e_cf "te."
            },
            [ITEM_EVF_HUD] = {
                "HUD Viseur",
                "Choisit le profil HUD LiveView pour le viseur OLED (d" G_e_ac "tecteur oculaire).\n"
                "Astuce : VISEUR 28px garde l'oeilleton " G_e_ac "pur" G_e_ac " ind" G_e_ac "pendamment du LCD."
            },
        },
    },

    /* =====================================================================
     * 2: ESPAÑOL
     * ===================================================================== */
    {
        .lang_name      = "Espa" G_n_til "ol",
        .tabs           = { "1 SENSOR", "2 COLOR", "3 ASIST", "4 AUDIO", "5 OSD", "FAV" },
        .hdr_raw_hdmi   = "HDMI LIMPIO",
        .hdr_hdmi       = "HDMI LIMPIO",
        .disp_badge     = "DISP " G_mid " INFO",
        .help_sub       = "AYUDA T" G_E_ac "CNICA",
        .footer_nav     = "Del: Pest  " G_left G_right "/Tras: Val  " G_up G_down ": Fila  SET: Acci" G_o_ac "n/0  DISP: Info  Fn4: Salir",
        .footer_info    = G_left G_right "/Tras: Ajustar vivo   " G_up G_down ": Otra fila   DISP/SET: Cerrar",
        .footer_preview = G_left G_right "/Tras: Cambiar vivo   " G_up G_down "/SET: Men" G_u_ac "   DISP: Info   Fn4: Salir",
        .nav_keys       = { "DialDel", G_left G_right "/Tras", G_up G_down, "SET", "DISP", "Fn4" },
        .nav_labs       = { "Pesta" G_n_til "a", "Valor", "Fila", "Acci" G_o_ac "n/0", "Info", "Salir" },
        .info_keys      = { G_left G_right "/Tras", G_up G_down, "DISP / SET" },
        .info_labs      = { "Ajustar en vivo", "Otra fila", "Cerrar" },
        .prev_keys      = { G_left G_right "/Tras", G_up G_down " / SET", "DISP", "Fn4" },
        .prev_labs      = { "Cambiar en vivo", "Volver men" G_u_ac, "Info", "Salir" },
        .hud_profs      = { "OFF (LUMIX)", "CINE SUP", "COMPLETO (SUP+VU)", "AUDIO VU INF", "VISOR 28px" },
        .vu_peak_lbl    = "Pico 8 s : ",
        .act_launch_ap  = G_right " Iniciar AP",
        .dock_sensor_l  = "SENSOR MULTI-ASPECTO IMX294",
        .dock_sensor_r  = "CIRCUITO ANAL" G_o_ac "GICO ACTIVO",
        .dock_color_l   = "MOTOR 3D LUT HW (BANCO 27)",
        .dock_color_r   = "ESCALA IRE ACTIVA",
        .dock_assist_l  = "MEDICI" G_o_ac "N LUMA YUV CENTRAL",
        .dock_assist_r  = "SALIDA EXTERNA",
        .dock_osd_l     = "PERFILES A ELECCI" G_o_ac "N (5 MODOS)",
        .dock_osd_r     = "SENSOR OCULAR (lcdevf)",

        .locked_lbl     = "BLOQ.",
        .stealth_on     = "ON",
        .lpcm_int16     = "Interno 16-bit",
        .film_natural   = "Natural",
        .vu_hdr         = "VU EST" G_E_ac "REO dBFS " G_mid " 16 PASOS HW",
        .size_large     = "Grande 12" G_mul "24",
        .size_compact   = "Compacto 8" G_mul "16",
        .mon_live       = "TIEMPO REAL",
        .mon_rec        = "SONIDO REC",
        .wind_std       = "ESTANDAR",
        .wind_high      = "ALTO",

        .ovl_both       = "VU + Marco REC",
        .ovl_vu         = "Solo VU",
        .ovl_rec        = "Solo Marco REC",
        .fc_709         = "False Col 709",
        .fc_vlog        = "False Col VLog",
        .fc_bw          = "Visor B/N",
        .fc_spec        = "FC Espectro",
        .wifi_off       = "OFF (" G_right " Iniciar)",
        .wifi_on        = "ACTIVO 5GHz",
        .cfg_idle       = "Cargar / Guar.",
        .cfg_saved      = "GUARDADO .CFG",
        .cfg_loaded     = "CARGADO .CFG",
        .sd_no_file     = "SIN .YP3 EN SD",
        .sd_crc_err     = "ERROR CRC .YP3",

        .mask_xpan      = "XPan 65:24",
        .mask_239_blk   = "2.39:1 Negro",
        .mask_239_lin   = "2.39:1 L" G_i_ac "neas",
        .mask_185       = "1.85:1 Cine",
        .mask_916       = "9:16 Vertical",
        .mask_phi       = "Proporci" G_o_ac "n Phi",
        .mask_grid3     = "Rejilla 3" G_mul "3",
        .mask_cross     = "Centro +",

        .prev_film_title = G_dot " Vista Viva " G_mid " Pel" G_i_ac "cula 3D Kodak & Fuji",
        .prev_film_sub   = "9 LUTs 3D ISP (Kodak/Fuji/SD b8=15) " G_mid " RAW .RW2 14-bit puro",
        .prev_mask_title = G_dot " Vista Viva " G_mid " Gu" G_i_ac "as de Cine",
        .prev_mask_sub   = "Encuadre LCD/EVF en vivo " G_mid " Salida HDMI 100% limpia",
        .prev_fc_title   = G_dot " Vista Viva " G_mid " False Color IRE / B&N",
        .prev_fc_sub     = "VIOL:Negro  AZUL:Somb  VERD:18%  ROSA:Piel  AMAR:Altas  ROJO:Clip",

        .items = {
            [ITEM_SENSOR_FMT] = {
                "Formato Sensor",
                "Cambia al vuelo la geometr" G_i_ac "a del sensor en 4K/A 10-bit 4:2:2.\n"
                "Consejo: Combina Open Gate con XPan 65:24 en la Pesta" G_n_til "a 3."
            },
            [ITEM_DUAL_ISO] = {
                "ISO Dual Nativo",
                "Elige entre los dos circuitos anal" G_o_ac "gicos nativos del sensor GH5S.\n"
                "Consejo: Fija LOW o HIGH en manual para mantener grano uniforme."
            },
            [ITEM_SS_GAIN] = {
                "Obtur. / Ganancia",
                "Alterna unidades de exposici" G_o_ac "n entre fotograf" G_i_ac "a y cine profesional.\n"
                "Consejo: Usa ANGLE/ISO para cadencia de movimiento constante."
            },
            [ITEM_LUMINANCE] = {
                "Rango Luminancia",
                "Define el rango digital grabado en MOV y enviado por HDMI.\n"
                "Nota: Bloqueado autom" G_a_ac "ticamente en V-Log L y HLG."
            },
            [ITEM_SILENT] = {
                "Modo Silencioso",
                "Operaci" G_o_ac "n totalmente silenciosa: obturador electr" G_o_ac "nico + LED/altavoz off.\n"
                "Consejo: Combina con Stealth REC para cero ruido y cero luz."
            },
            [ITEM_STEALTH_REC] = {
                "Stealth REC",
                "Pone el panel LCD en negro opaco en cuanto inicia la grabaci" G_o_ac "n.\n"
                "Consejo: Muestra insignia violeta STL en el HUD al estar armado."
            },
            [ITEM_FILM_STYLE] = {
                "Pel" G_i_ac "cula / Estilo",
                "Recorre 9 LUTs 3D por hardware 9" G_mul "9" G_mul "9 (b8=15) y estilos Venus a 60fps.\n"
                "El RAW .RW2 14-bit queda intacto. Girar el dial abre Vista Viva 82%."
            },
            [ITEM_CONTRAST] = {
                "Contraste",
                "Ajusta la pendiente tonal del estilo o pel" G_i_ac "cula activa.\n"
                "Consejo: Prueba -1 o -2 con Kodachrome 64 bajo sol fuerte."
            },
            [ITEM_SHARPNESS] = {
                "Nitidez",
                "Controla el realce de contornos de alta frecuencia en el ISP.\n"
                "Consejo: Usa -2 o -3 con LUTs Fuji/Kodak para bordes org" G_a_ac "nicos."
            },
            [ITEM_NR] = {
                "Red. Ruido (NR)",
                "Controla la reducci" G_o_ac "n de ruido interna antes de codificar H.264/JPEG.\n"
                "Consejo: -3 a ISO 2500 ofrece grano fino cinematogr" G_a_ac "fico."
            },
            [ITEM_SATURATION] = {
                "Saturaci" G_o_ac "n",
                "Escala la intensidad de color Cr/Cb del perfil seleccionado.\n"
                "Consejo: Deja en 0 para tonos de piel calibrados en Portra/Fuji."
            },
            [ITEM_VLOG_ASSIST] = {
                "Asist. V-Log",
                "Normaliza el gamma plano V-Log L en el visor con LUT Rec.709.\n"
                "Consejo: Combina con False Col VLog en Pesta" G_n_til "a 3."
            },
            [ITEM_CROPMASK] = {
                "Gu" G_i_ac "as de Cine",
                "Dibuja m" G_a_ac "scaras de aspecto y gu" G_i_ac "as finas solo en LCD/EVF.\n"
                "Girar el dial muestra Vista Viva sobre el 82% del cuadro."
            },
            [ITEM_FALSE_COLOR] = {
                "False Color / B&N",
                "Lee el plano luma YUV en tiempo real (salida HDMI 100% limpia!).\n"
                "Visor B/N pasa LCD/EVF a blanco y negro para enfoque y contraste."
            },
            [ITEM_PEAKING] = {
                "Focus Peaking",
                "Activa o desactiva el Focus Peaking del Venus Engine en vivo.\n"
                "Consejo: Peaking ON + Visor B/N = enfoque nocturno ultra preciso."
            },
            [ITEM_ZEBRA] = {
                "Patr" G_o_ac "n Cebra",
                "Alterna las franjas de luminancia IRE por hardware en LCD/EVF.\n"
                "Nota: En V-Log L el clip ocurre al 80% IRE."
            },
            [ITEM_CONST_PREV] = {
                "Vista Constante",
                "Muestra la exposici" G_o_ac "n real continuamente en modo foto Manual (M).\n"
                "Cambio inmediato sin salir del disparo."
            },
            [ITEM_LV_BOOST] = {
                "Boost Visor Noche",
                "Aumenta la ganancia del visor para encuadrar de noche o astrofoto.\n"
                "Consejo: Apaga al evaluar exposici" G_o_ac "n real a ojo."
            },
            [ITEM_LPCM] = {
                "Audio LPCM",
                "Selecciona formato PCM lineal grabado dentro de archivos MOV.\n"
                "24-bit a" G_n_til "ade 48 dB de rango din" G_a_ac "mico extra."
            },
            [ITEM_MIC_GAIN] = {
                "Ganancia Mic",
                "Ajusta la ganancia de micro de -12 dB a +6 dB (0 dB = paso 12).\n"
                "Consejo: Apunta a picos de voz en -12 dBFS sin tocar 0 dBFS."
            },
            [ITEM_MIC_LIMITER] = {
                "Limitador Mic",
                "Activa el limitador interno antes del recorte digital 0 dBFS.\n"
                "Consejo: Limitador ON + LPCM 24-bit = audio seguro."
            },
            [ITEM_WIND_CUT] = {
                "Corte Bajo/Viento",
                "Aten" G_u_ac "a subgraves de viento y manejo de c" G_a_ac "mara/micr" G_o_ac "fono.\n"
                "Consejo: Usa paravientos de pelo + LOW en brisa."
            },
            [ITEM_HP_VOL] = {
                "Vol. Auriculares",
                "Controla el volumen de auriculares 3.5mm en tiempo real (0..15).\n"
                "Consejo: Combina con SONIDO REC justo debajo."
            },
            [ITEM_AUDIO_MON] = {
                "Monitor Audio",
                "Elige la se" G_n_til "al enviada a la toma de auriculares 3.5mm.\n"
                "Consejo: Usa SONIDO REC para verificar LPCM 24-bit."
            },
            [ITEM_HUD_MODE] = {
                "HUD Pantalla",
                "Selecciona el perfil HUD en directo para la pantalla LCD trasera.\n"
                "Consejo: Mant" G_e_ac "n tu bot" G_o_ac "n Men" G_u_ac " (>0,4 s) en LiveView para cambiar al vuelo."
            },
            [ITEM_LV_OVERLAYS] = {
                "Bot" G_o_ac "n Men" G_u_ac,
                "Elige qu" G_e_ac " bot" G_o_ac "n f" G_i_ac "sico de la GH5S abre Yi Peng OS en LiveView:\n"
                "Consejo: MENU/SET sigue 100% nativo para Formatear SD, C1-C3 y Timecode."
            },
            [ITEM_SD_LUT] = {
                "LUT SD (.YP3)",
                "Carga archivos .YP3 (2304 B) desde tarjeta SD Ranura 1 (A:\\) o 2 (B:\\).\n"
                "Sin reflashear ni reiniciar la c" G_a_ac "mara."
            },
            [ITEM_SD_CFG] = {
                "Perfil SD (.CFG)",
                "Guarda o restaura tu configuraci" G_o_ac "n Yi Peng OS en YIPENG.CFG en la SD.\n"
                "Pulsa " G_right " (sin grabar) para guardar, o " G_left " para cargar."
            },
            [ITEM_WIFI_AP] = {
                "Wi-Fi Studio / AP",
                "Muestra el estado del chip MT6630 802.11ac 5GHz y lanza el modo Wi-Fi.\n"
                "LiveView en iPhone/PC, LUTs, r" G_a_ac "fagas Super-Res y descarga RAW!"
            },
            [ITEM_LANG] = {
                "Idioma Men" G_u_ac,
                "Cambia al instante el idioma de las 5 pesta" G_n_til "as y fichas [DISP].\n"
                "Tambi" G_e_ac "n seleccionable con --osd-lang o en YIPENG.CFG."
            },
            [ITEM_WB_MODE] = {
                "Balance Blancos",
                "Cambia el balance de blancos sin abrir el men" G_u_ac " de Panasonic.\n"
                "Doble clic en SET restaura AWB."
            },
            [ITEM_WAVEFORM] = {
                "Monitor Waveform",
                "Muestrea el plano YUV de hardware VOU0 en tiempo real.\n"
                "La salida HDMI permanece 100% limpia."
            },
            [ITEM_AF_MODE] = {
                "Modo Enfoque AF",
                "Cambia el modo de enfoque directamente desde Yi Peng OS.\n"
                "Doble clic en SET restaura AFS."
            },
            [ITEM_USER_MODE] = {
                "Modo Operador",
                "PUBLIC mantiene controles est" G_a_ac "ndar para equipos de rodaje.\n"
                "Doble clic en SET vuelve a PUBLIC."
            },
            [ITEM_ISP_ORGANIC] = {
                "Bypass ISP Cine",
                "Desactiva por hardware el realce digital de bordes Venus (incluso en V-Log L).\n"
                "SET abre vista limpia 86%; doble clic en SET restaura STOCK."
            },
            [ITEM_HIRES_BURST] = {
                "R" G_a_ac "faga High-Res",
                "R" G_a_ac "faga fija de 6, 8 o 12 .RW2 Open Gate con un solo toque para Super-Res.\n"
                "Apile con tools/superres_rw2.py a TIFF 16 bits de 25,6 MP o 45,4 MP."
            },
            [ITEM_REC_CODEC] = {
                "C" G_o_ac "dec / Calidad",
                "Cambia c" G_o_ac "dec de V" G_i_ac "deo 10-bit (ALL-I <-> LongGOP) o Foto (RAW / RAW+JPG / JPG).\n"
                "Consejo: Mantiene el framerate activo; doble clic en SET restablece el valor."
            },
            [ITEM_RAW_VIDEO] = {
                "V" G_i_ac "deo RAW 12-bit",
                "Graba RAW 12 bits continuo (.YPR) en SD exFAT (FHD 24/25/30p + Ex. Tele Conv. ON).\n"
                "800p 2.40 Scope ilimitado incluso en UHS-I (~44 MB/s). Bot" G_o_ac "n REC inicia/detiene."
            },
            [ITEM_EVF_HUD] = {
                "HUD Visor",
                "Selecciona el perfil HUD para el visor OLED (cambio auto por sensor ocular).\n"
                "Consejo: VISOR 28px mantiene el ocular despejado sin afectar el LCD."
            },
        },
    },

    /* =====================================================================
     * 3: DEUTSCH
     * ===================================================================== */
    {
        .lang_name      = "Deutsch",
        .tabs           = { "1 SENSOR", "2 FARBE", "3 ASSIST", "4 AUDIO", "5 OSD", "FAV" },
        .hdr_raw_hdmi   = "HDMI SAUBER",
        .hdr_hdmi       = "HDMI SAUBER",
        .disp_badge     = "DISP " G_mid " INFO",
        .help_sub       = "TECHNIK-INFO",
        .footer_nav     = "Vorn: Tab  " G_left G_right "/Hint: Wert  " G_up G_down ": Zeile  SET: Aktion/0  DISP: Info  Fn4: Ende",
        .footer_info    = G_left G_right "/Hint: Live " G_a_um "ndern   " G_up G_down ": Zeile   DISP/SET: Schlie" G_sz "en",
        .footer_preview = G_left G_right "/Hint: Live wechseln   " G_up G_down "/SET: Men" G_u_um "   DISP: Info   Fn4: Ende",
        .nav_keys       = { "RadVorn", G_left G_right "/Hint", G_up G_down, "SET", "DISP", "Fn4" },
        .nav_labs       = { "Tab", "Wert", "Zeile", "Aktion/0", "Info", "Ende" },
        .info_keys      = { G_left G_right "/Hint", G_up G_down, "DISP / SET" },
        .info_labs      = { "Live " G_a_um "ndern", "Andere Zeile", "Schlie" G_sz "en" },
        .prev_keys      = { G_left G_right "/Hint", G_up G_down " / SET", "DISP", "Fn4" },
        .prev_labs      = { "Live wechseln", "Zum Men" G_u_um, "Info", "Ende" },
        .hud_profs      = { "OFF (LUMIX)", "KINO OBEN", "VOLL (OBEN+VU)", "AUDIO VU UNTEN", "SUCHER 28px" },
        .vu_peak_lbl    = "8s Spitze : ",
        .act_launch_ap  = G_right " AP starten",
        .dock_sensor_l  = "MULTI-ASPECT-SENSOR IMX294",
        .dock_sensor_r  = "AKTIVER ANALOGKREIS",
        .dock_color_l   = "HW 3D-LUT-ENGINE (BANK 27)",
        .dock_color_r   = "AKTIVE IRE-SKALA",
        .dock_assist_l  = "ZENTRALE YUV-LUMA-MESSUNG",
        .dock_assist_r  = "EXTERNER AUSGANG",
        .dock_osd_l     = "W" G_a_um "HLBARE PROFILE (5 MODI)",
        .dock_osd_r     = "AUGENSENSOR (lcdevf)",

        .locked_lbl     = "GESPERRT",
        .stealth_on     = "ON",
        .lpcm_int16     = "Intern 16-bit",
        .film_natural   = "Nat" G_u_um "rlich",
        .vu_hdr         = "STEREO-VU dBFS " G_mid " 16 HW-STUFEN",
        .size_large     = "Gro" G_sz " 12" G_mul "24",
        .size_compact   = "Kompakt 8" G_mul "16",
        .mon_live       = "ECHTZEIT",
        .mon_rec        = "AUFN.-TON",
        .wind_std       = "STANDARD",
        .wind_high      = "STARK",

        .ovl_both       = "VU + REC-Rahmen",
        .ovl_vu         = "Nur VU-Pegel",
        .ovl_rec        = "Nur REC-Rahmen",
        .fc_709         = "False Col 709",
        .fc_vlog        = "False Col VLog",
        .fc_bw          = "S/W-Sucher",
        .fc_spec        = "FC Spektrum",
        .wifi_off       = "OFF (" G_right " Start)",
        .wifi_on        = "AKTIV 5GHz",
        .cfg_idle       = "Laden / Speich.",
        .cfg_saved      = "GESPEICHERT .CFG",
        .cfg_loaded     = "GELADEN .CFG",
        .sd_no_file     = "KEIN .YP3 AUF SD",
        .sd_crc_err     = "CRC-FEHLER .YP3",

        .mask_xpan      = "XPan 65:24",
        .mask_239_blk   = "2.39:1 Schwarz",
        .mask_239_lin   = "2.39:1 Linien",
        .mask_185       = "1.85:1 Kino",
        .mask_916       = "9:16 Vertikal",
        .mask_phi       = "Goldener Phi",
        .mask_grid3     = "Raster 3" G_mul "3",
        .mask_cross     = "Fadenkreuz +",

        .prev_film_title = G_dot " Live-Vorschau " G_mid " Kodak & Fuji 3D-LUTs",
        .prev_film_sub   = "9 ISP 3D-LUTs (Kodak/Fuji/SD b8=15) " G_mid " 14-bit .RW2 RAW rein",
        .prev_mask_title = G_dot " Live-Vorschau " G_mid " Kino-Masken",
        .prev_mask_sub   = "LCD/EVF-Rahmen live " G_mid " HDMI bleibt 100% sauber",
        .prev_fc_title   = G_dot " Live-Vorschau " G_mid " False Color IRE / S&W",
        .prev_fc_sub     = "LILA:Tief  BLAU:Schatt  GR" G_u_um "N:18%  ROSA:Haut  GELB:Hell  ROT:Clip",

        .items = {
            [ITEM_SENSOR_FMT] = {
                "Sensorformat",
                "Schaltet die aktive 10-Bit 4:2:2 4K/A Sensorgeometrie live um.\n"
                "Tipp: Open Gate mit XPan 65:24 oder 2.39:1 in Tab 3 kombinieren."
            },
            [ITEM_DUAL_ISO] = {
                "Dual Native ISO",
                "W" G_a_um "hlt direkt zwischen den zwei analogen Basis-ISO-Schaltkreisen.\n"
                "Tipp: Manuell auf LOW oder HIGH fixieren f" G_u_um "r konstantes Korn."
            },
            [ITEM_SS_GAIN] = {
                "Verschl. / Gain",
                "Schaltet Belichtungseinheiten zwischen Foto- und Filmstandard um.\n"
                "Tipp: ANGLE/ISO f" G_u_um "r konsistente Bewegungsunsch" G_a_um "rfe nutzen."
            },
            [ITEM_LUMINANCE] = {
                "Luminanzbereich",
                "Legt den digitalen Pegelbereich f" G_u_um "r MOV und HDMI-Ausgang fest.\n"
                "Hinweis: In V-Log L und HLG automatisch gesperrt."
            },
            [ITEM_SILENT] = {
                "Lautlos-Modus",
                "Komplett lautloser Drehbetrieb: Elektronischer Verschluss + Ton/LED aus.\n"
                "Tipp: Mit Stealth REC kombinieren f" G_u_um "r null Licht und null Ton."
            },
            [ITEM_STEALTH_REC] = {
                "Stealth REC",
                "Verdunkelt das LCD sofort auf Tiefschwarz, sobald Video-REC startet.\n"
                "Tipp: Violettes STL-Symbol im HUD zeigt Bereitschaft an."
            },
            [ITEM_FILM_STYLE] = {
                "3D Film / Stil",
                "Wechselt zwischen 9 Hardware-3D-LUTs (b8=15) und Venus-Stilen mit 60fps.\n"
                "14-Bit .RW2 RAW bleibt rein. Rad drehen startet 82% Live-Vorschau."
            },
            [ITEM_CONTRAST] = {
                "Kontrast",
                "Steuert die Hardware-Gradationskurve des aktiven Bildstils.\n"
                "Tipp: -1 oder -2 bei Kodachrome 64 in hartem Sonnenlicht."
            },
            [ITEM_SHARPNESS] = {
                "Sch" G_a_um "rfe",
                "Regelt die hochfrequente Kantenanhebung im Venus-ISP-Prozessor.\n"
                "Tipp: -2 oder -3 mit Fuji/Kodak-3D-LUTs f" G_u_um "r organische Zeichnung."
            },
            [ITEM_NR] = {
                "Rauschmind. (NR)",
                "Steuert die Rauschunterdr" G_u_um "ckung vor der H.264/JPEG-Kompression.\n"
                "Tipp: -3 bei ISO 2500 liefert feines, filmisches Korn."
            },
            [ITEM_SATURATION] = {
                "S" G_a_um "ttigung",
                "Skaliert die gesamte Cr/Cb-Farbintensit" G_a_um "t des gew" G_a_um "hlten Profils.\n"
                "Tipp: Auf 0 belassen f" G_u_um "r kalibrierte Portra/Fuji-Hautt" G_o_um "ne."
            },
            [ITEM_VLOG_ASSIST] = {
                "V-Log Assist",
                "Wandelt flaches V-Log L im Sucher per Rec.709-LUT in normales Kontrastbild.\n"
                "Tipp: Mit False Col VLog (Tab 3) f" G_u_um "r exakte Belichtung kombinieren."
            },
            [ITEM_CROPMASK] = {
                "Kino-Masken",
                "Zeichnet pr" G_a_um "zise Formatmasken und Hilfslinien nur auf LCD/EVF.\n"
                "Rad drehen startet sofort die 82% Live-Vorschau."
            },
            [ITEM_FALSE_COLOR] = {
                "False Color / S&W",
                "Liest das Live-YUV-Luma-Bild in Echtzeit (HDMI bleibt 100% sauber!).\n"
                "S/W-Sucher schaltet LCD/EVF f" G_u_um "r Fokus & Lichtkontrast auf Schwarzwei" G_sz "."
            },
            [ITEM_PEAKING] = {
                "Focus Peaking",
                "Schaltet das Hardware-Focus-Peaking der Venus Engine in Echtzeit um.\n"
                "Tipp: Peaking EIN + S/W-Sucher f" G_u_um "r maximale Fokus-Pr" G_a_um "zision."
            },
            [ITEM_ZEBRA] = {
                "Zebra-Muster",
                "Schaltet die Hardware-Zebrastreifen direkt auf LCD/EVF um.\n"
                "Hinweis: V-Log L clippt bereits bei 80% IRE."
            },
            [ITEM_CONST_PREV] = {
                "Konst. Vorschau",
                "Zeigt Belichtung und Verschlusszeit im manuellen Modus (M) live an.\n"
                "Sofort umschaltbar ohne Men" G_u_um "wechsel."
            },
            [ITEM_LV_BOOST] = {
                "Nacht-LV-Boost",
                "Hebt die Sucherhelligkeit f" G_u_um "r Nacht- und Astrofotografie stark an.\n"
                "Tipp: Zur echten Belichtungsbeurteilung wieder auf OFF stellen."
            },
            [ITEM_LPCM] = {
                "LPCM-Bittiefe",
                "W" G_a_um "hlt das unkomprimierte Linear-PCM-Format in MOV-Containern.\n"
                "24-Bit bietet 48 dB mehr Dynamikumfang als 16-Bit."
            },
            [ITEM_MIC_GAIN] = {
                "Mikro-Pegel",
                "Regelt den Hardware-Mikrofonvorverst" G_a_um "rker live von -12 dB bis +6 dB.\n"
                "Tipp: Sprachspitzen bei ca. -12 dBFS halten, nie 0 dBFS erreichen."
            },
            [ITEM_MIC_LIMITER] = {
                "Mikro-Limiter",
                "Aktiviert den internen Peak-Limiter vor digitaler " G_u_um "bersteuerung.\n"
                "Tipp: Limiter ON + 24-Bit LPCM f" G_u_um "r maximale Sicherheit."
            },
            [ITEM_WIND_CUT] = {
                "Trittschall/Wind",
                "D" G_a_um "mpft tieffrequentes Windgrollen und Stativ-/Handger" G_a_um "usche.\n"
                "Tipp: Erst Fellwindschutz nutzen, dann bei Bedarf LOW."
            },
            [ITEM_HP_VOL] = {
                "Kopfh" G_o_um "rer-Laut.",
                "Steuert die Lautst" G_a_um "rke des 3,5mm-Kopfh" G_o_um "rerausgangs in Echtzeit (0..15).\n"
                "Tipp: Mit AUFN.-TON direkt darunter kombinieren."
            },
            [ITEM_AUDIO_MON] = {
                "Audio-Monitor",
                "W" G_a_um "hlt das Abh" G_o_um "rsignal f" G_u_um "r die 3,5mm-Kopfh" G_o_um "rerbuchse.\n"
                "Tipp: AUFN.-TON zur Kontrolle von 24-Bit LPCM nutzen."
            },
            [ITEM_HUD_MODE] = {
                "LCD-HUD",
                "W" G_a_um "hlt das LiveView-HUD-Profil f" G_u_um "r das hintere LCD-Display.\n"
                "Tipp: Men" G_u_um "taste (>0,4 s) im LiveView halten wechselt das Profil sofort."
            },
            [ITEM_LV_OVERLAYS] = {
                "Men" G_u_um "taste",
                "W" G_a_um "hlt die physische GH5S-Taste zum " G_o_um "ffnen von Yi Peng OS im LiveView:\n"
                "Tipp: MENU/SET bleibt 100% original f" G_u_um "r SD-Formatierung, C1-C3 & Timecode."
            },
            [ITEM_SD_LUT] = {
                "SD-LUT (.YP3)",
                "L" G_a_um "dt modulare .YP3-3D-LUTs (2304 B) von SD-Karte Slot 1 (A:\\) oder 2 (B:\\).\n"
                "Kein Reflash und kein Neustart n" G_o_um "tig."
            },
            [ITEM_SD_CFG] = {
                "SD-Profil (.CFG)",
                "Speichert oder l" G_a_um "dt alle Yi-Peng-OS-Einstellungen in YIPENG.CFG auf SD.\n"
                "Rechts " G_right " speichert (au" G_sz "erhalb REC), Links " G_left " l" G_a_um "dt jederzeit."
            },
            [ITEM_WIFI_AP] = {
                "Wi-Fi Studio / AP",
                "Zeigt den Live-Status des MT6630 802.11ac 5GHz-Chips und startet Wi-Fi.\n"
                "f" G_u_um "r iPhone/PC-LiveView, Film-LUTs, Super-Res-Serien & RAW-Transfer!"
            },
            [ITEM_LANG] = {
                "Men" G_u_um "sprache",
                "Schaltet alle 5 Tabs, HUD-Texte und [DISP]-Karten sofort um.\n"
                "Auch per --osd-lang oder in YIPENG.CFG speicherbar."
            },
            [ITEM_WB_MODE] = {
                "Wei" G_sz "abgleich",
                "Wechselt den Wei" G_sz "abgleich direkt ohne Panasonic-Men" G_u_um ".\n"
                "Doppelklick auf SET setzt auf AWB zur" G_u_um "ck."
            },
            [ITEM_WAVEFORM] = {
                "Luma-Waveform",
                "Liest die VOU0-YUV-Luma-Ebene direkt in Echtzeit aus.\n"
                "HDMI-Ausgang bleibt 100% sauber."
            },
            [ITEM_AF_MODE] = {
                "AF-Modus",
                "Schaltet den Autofokus-Modus direkt aus Yi Peng OS um.\n"
                "Doppelklick auf SET setzt auf AFS zur" G_u_um "ck."
            },
            [ITEM_USER_MODE] = {
                "Operator-Profil",
                "PUBLIC bietet Standardverhalten f" G_u_um "r Kamera-Crews.\n"
                "Doppelklick auf SET wechselt zu PUBLIC."
            },
            [ITEM_ISP_ORGANIC] = {
                "ISP-Detail-Bypass",
                "Schaltet die digitale 2D-Kantensch" G_a_um "rfung im Venus-ASIC ab (auch in V-Log L!).\n"
                "SET f" G_u_um "r 86% Live-Vorschau; Doppelklick auf SET f" G_u_um "r STOCK."
            },
            [ITEM_HIRES_BURST] = {
                "High-Res-Serie",
                "Feste 6-, 8- oder 12-Bild Open-Gate-.RW2-Serie per Einzeldruck f" G_u_um "r Super-Res.\n"
                "Mit tools/superres_rw2.py zu 25,6 MP oder 45,4 MP 16-Bit-TIFF verrechnen."
            },
            [ITEM_REC_CODEC] = {
                "Codec / Qualit" G_a_um "t",
                "Wechselt 10-Bit-Videocodec (ALL-I <-> LongGOP) oder Fotoqualit" G_a_um "t (RAW / JPG).\n"
                "Tipp: Beh" G_a_um "lt die aktive Bildrate (23.98/24/25p); Doppelklick SET setzt zur" G_u_um "ck."
            },
            [ITEM_RAW_VIDEO] = {
                "12-Bit RAW-Video",
                "Nimmt 12-Bit-RAW (.YPR) endlos auf exFAT-SD auf (FHD 24/25/30p + Ex. Tele Conv. AN).\n"
                "800p 2.40 Scope unbegrenzt auch mit UHS-I (~44 MB/s). REC startet/stoppt."
            },
            [ITEM_EVF_HUD] = {
                "Sucher-HUD",
                "W" G_a_um "hlt das LiveView-HUD-Profil f" G_u_um "r den OLED-Sucher (Augensensor).\n"
                "Tipp: SUCHER 28px h" G_a_um "lt den Sucher schlank, unabh" G_a_um "ngig vom LCD."
            },
        },
    },

    /* =====================================================================
     * 4: ITALIANO
     * ===================================================================== */
    {
        .lang_name      = "Italiano",
        .tabs           = { "1 SENSORE", "2 COLORE", "3 ASSIST", "4 AUDIO", "5 OSD", "FAV" },
        .hdr_raw_hdmi   = "HDMI PULITO",
        .hdr_hdmi       = "HDMI PULITO",
        .disp_badge     = "DISP " G_mid " INFO",
        .help_sub       = "GUIDA TECNICA",
        .footer_nav     = "Ant: Scheda  " G_left G_right "/Post: Val  " G_up G_down ": Riga  SET: Azione/0  DISP: Info  Fn4: Esci",
        .footer_info    = G_left G_right "/Post: Regola live   " G_up G_down ": Altra riga   DISP/SET: Chiudi",
        .footer_preview = G_left G_right "/Post: Cambia live   " G_up G_down "/SET: Menu   DISP: Info   Fn4: Esci",
        .nav_keys       = { "Gh.Ant", G_left G_right "/Post", G_up G_down, "SET", "DISP", "Fn4" },
        .nav_labs       = { "Scheda", "Valore", "Riga", "Azione/0", "Info", "Esci" },
        .info_keys      = { G_left G_right "/Post", G_up G_down, "DISP / SET" },
        .info_labs      = { "Regola dal vivo", "Altra riga", "Chiudi" },
        .prev_keys      = { G_left G_right "/Post", G_up G_down " / SET", "DISP", "Fn4" },
        .prev_labs      = { "Cambia dal vivo", "Torna menu", "Info", "Esci" },
        .hud_profs      = { "OFF (LUMIX)", "CINEMA ALTO", "COMPLETO (ALTO+VU)", "AUDIO VU BASSO", "MIRINO 28px" },
        .vu_peak_lbl    = "Picco 8 s : ",
        .act_launch_ap  = G_right " Avvia AP",
        .dock_sensor_l  = "SENSORE MULTI-ASPECT IMX294",
        .dock_sensor_r  = "CIRCUITO ANALOGICO ATTIVO",
        .dock_color_l   = "MOTORE 3D LUT HW (BANCO 27)",
        .dock_color_r   = "SCALA IRE ATTIVA",
        .dock_assist_l  = "MISURA LUMA YUV CENTRALE",
        .dock_assist_r  = "USCITA ESTERNA",
        .dock_osd_l     = "PROFILI A SCELTA (5 MODI)",
        .dock_osd_r     = "SENSORE OCULARE (lcdevf)",

        .locked_lbl     = "BLOCCATO",
        .stealth_on     = "ON",
        .lpcm_int16     = "Interno 16-bit",
        .film_natural   = "Naturale",
        .vu_hdr         = "VU STEREO dBFS " G_mid " 16 PASSI HW",
        .size_large     = "Grande 12" G_mul "24",
        .size_compact   = "Compatto 8" G_mul "16",
        .mon_live       = "TEMPO REALE",
        .mon_rec        = "AUDIO REC",
        .wind_std       = "STANDARD",
        .wind_high      = "ALTO",

        .ovl_both       = "VU + Cornice REC",
        .ovl_vu         = "Solo VU",
        .ovl_rec        = "Solo Cornice REC",
        .fc_709         = "False Col 709",
        .fc_vlog        = "False Col VLog",
        .fc_bw          = "Mirino B/N",
        .fc_spec        = "FC Spettro",
        .wifi_off       = "OFF (" G_right " Avvia)",
        .wifi_on        = "ATTIVO 5GHz",
        .cfg_idle       = "Carica / Salva",
        .cfg_saved      = "SALVATO .CFG",
        .cfg_loaded     = "CARICATO .CFG",
        .sd_no_file     = "NO .YP3 SU SD",
        .sd_crc_err     = "ERRORE CRC .YP3",

        .mask_xpan      = "XPan 65:24",
        .mask_239_blk   = "2.39:1 Nero",
        .mask_239_lin   = "2.39:1 Linee",
        .mask_185       = "1.85:1 Cine",
        .mask_916       = "9:16 Verticale",
        .mask_phi       = "Sezione Aurea",
        .mask_grid3     = "Griglia 3" G_mul "3",
        .mask_cross     = "Centro +",

        .prev_film_title = G_dot " Anteprima Live " G_mid " Pellicole Kodak & Fuji",
        .prev_film_sub   = "9 LUT 3D ISP (Kodak/Fuji/SD b8=15) " G_mid " RAW .RW2 14-bit puro",
        .prev_mask_title = G_dot " Anteprima Live " G_mid " Guide Cinema",
        .prev_mask_sub   = "Cornici su LCD/EVF " G_mid " Uscita HDMI 100% pulita",
        .prev_fc_title   = G_dot " Anteprima Live " G_mid " False Color IRE / B&N",
        .prev_fc_sub     = "VIOL:Nero  BLU:Ombre  VERD:18%  ROSA:Pelle  GIAL:Alte  ROSS:Clip",

        .items = {
            [ITEM_SENSOR_FMT] = {
                "Formato Sensore",
                "Cambia dal vivo la geometria del sensore in 4K/A 10-bit 4:2:2.\n"
                "Consiglio: Abbina Open Gate a XPan 65:24 o 2.39:1 nella Scheda 3."
            },
            [ITEM_DUAL_ISO] = {
                "Dual Native ISO",
                "Seleziona tra i due circuiti analogici nativi del sensore GH5S.\n"
                "Consiglio: Blocca LOW o HIGH in manuale per evitare cambi di grana."
            },
            [ITEM_SS_GAIN] = {
                "Ottur. / Guadagno",
                "Passa le unit" G_a_gr " di esposizione tra standard foto e cinema.\n"
                "Consiglio: Usa ANGLE/ISO per motion blur sempre naturale."
            },
            [ITEM_LUMINANCE] = {
                "Liv. Luminanza",
                "Imposta i livelli digitali registrati in MOV e inviati via HDMI.\n"
                "Nota: Bloccato automaticamente in V-Log L e HLG."
            },
            [ITEM_SILENT] = {
                "Modo Silenzioso",
                "Silenzio totale sul set: otturatore elettronico + altoparlante/LED spenti.\n"
                "Consiglio: Unisci a Stealth REC per zero suoni e zero luci."
            },
            [ITEM_STEALTH_REC] = {
                "Stealth REC",
                "Oscura completamente il pannello LCD appena parte la registrazione.\n"
                "Consiglio: Mostra il badge viola STL sul HUD quando " G_e_gr " attivo."
            },
            [ITEM_FILM_STYLE] = {
                "Pellicola / Stile",
                "Scorre 9 LUT 3D hardware 9" G_mul "9" G_mul "9 (b8=15) e profili Venus a 60fps.\n"
                "Il file .RW2 RAW 14-bit resta puro. La ghiera apre Anteprima 82%."
            },
            [ITEM_CONTRAST] = {
                "Contrasto",
                "Regola dal vivo la curva di contrasto dello stile o pellicola attiva.\n"
                "Consiglio: Prova -1 o -2 su Kodachrome 64 sotto sole intenso."
            },
            [ITEM_SHARPNESS] = {
                "Nitidezza",
                "Controlla l'accentuazione dei contorni ad alta frequenza nell'ISP.\n"
                "Consiglio: Imposta -2 o -3 con le LUT 3D Fuji/Kodak."
            },
            [ITEM_NR] = {
                "Rid. Rumore (NR)",
                "Regola la riduzione rumore interna prima della codifica H.264/JPEG.\n"
                "Consiglio: -3 a ISO 2500 regala una grana fine cinematografica."
            },
            [ITEM_SATURATION] = {
                "Saturazione",
                "Scala l'intensit" G_a_gr " colore Cr/Cb del profilo selezionato.\n"
                "Consiglio: Lascia a 0 per incarnati Portra/Fuji calibrati."
            },
            [ITEM_VLOG_ASSIST] = {
                "Assist. V-Log",
                "Normalizza il gamma piatto V-Log L nel mirino tramite LUT Rec.709.\n"
                "Consiglio: Abbina a False Col VLog (Scheda 3) per incarnati perfetti."
            },
            [ITEM_CROPMASK] = {
                "Guide Cinema",
                "Disegna maschere d'aspetto e linee guida solo su LCD/EVF.\n"
                "Ruotare la ghiera apre subito l'Anteprima Live 82%."
            },
            [ITEM_FALSE_COLOR] = {
                "False Color / B&N",
                "Legge il piano luma YUV dal vivo (uscita HDMI 100% pulita!).\n"
                "Mirino B/N commuta LCD/EVF in bianco e nero per fuoco e luci."
            },
            [ITEM_PEAKING] = {
                "Focus Peaking",
                "Attiva o spegne il Focus Peaking hardware del Venus Engine.\n"
                "Consiglio: Peaking ON + Mirino B/N per fuoco notturno preciso."
            },
            [ITEM_ZEBRA] = {
                "Motivo Zebra",
                "Alterna le strisce zebra hardware direttamente su LCD/EVF.\n"
                "Nota: In V-Log L il sensore satura all'80% IRE."
            },
            [ITEM_CONST_PREV] = {
                "Anteprima Cost.",
                "Mostra esposizione reale ed effetto mosso continuo in Manuale (M).\n"
                "Commutabile all'istante senza cambiare menu."
            },
            [ITEM_LV_BOOST] = {
                "Boost Mirino Notte",
                "Aumenta il guadagno del mirino per inquadrare di notte o le stelle.\n"
                "Consiglio: Rimetti su OFF per valutare l'esposizione reale."
            },
            [ITEM_LPCM] = {
                "Profondit" G_a_gr " LPCM",
                "Sceglie il formato Linear PCM registrato nei contenitori MOV.\n"
                "Il 24-bit offre +48 dB di gamma dinamica extra."
            },
            [ITEM_MIC_GAIN] = {
                "Guadagno Mic",
                "Regola il preamplificatore microfonico da -12 dB a +6 dB (0 dB = 12).\n"
                "Consiglio: Mantieni i picchi voce a -12 dBFS senza toccare 0 dBFS."
            },
            [ITEM_MIC_LIMITER] = {
                "Limitatore Mic",
                "Inserisce il limitatore interno prima del clipping digitale 0 dBFS.\n"
                "Consiglio: Limitatore ON + LPCM 24-bit = audio sicuro."
            },
            [ITEM_WIND_CUT] = {
                "Taglia-Bassi/Vento",
                "Attenua le basse frequenze da vento e maneggiamento.\n"
                "Consiglio: Usa antivento in pelo + LOW con brezza leggera."
            },
            [ITEM_HP_VOL] = {
                "Volume Cuffie",
                "Controlla il volume dell'uscita cuffie 3,5mm in tempo reale (0..15).\n"
                "Consiglio: Abbina ad AUDIO REC proprio qui sotto."
            },
            [ITEM_AUDIO_MON] = {
                "Monitor Audio",
                "Seleziona il segnale inviato all'uscita cuffie da 3,5mm.\n"
                "Consiglio: Usa AUDIO REC per verificare il LPCM 24-bit."
            },
            [ITEM_HUD_MODE] = {
                "HUD Schermo",
                "Seleziona il profilo HUD LiveView per lo schermo LCD posteriore.\n"
                "Consiglio: Tieni premuto Tasto Menu (>0,4 s) in LiveView per cambiare al volo."
            },
            [ITEM_LV_OVERLAYS] = {
                "Tasto Menu",
                "Sceglie quale tasto fisico della GH5S apre Yi Peng OS in LiveView:\n"
                "Consiglio: MENU/SET resta 100% nativo per Formattare SD, C1-C3 e Timecode."
            },
            [ITEM_SD_LUT] = {
                "LUT SD (.YP3)",
                "Carica a caldo file .YP3 (2304 B) da scheda SD Slot 1 (A:\\) o 2 (B:\\).\n"
                "Zero reflash e zero riavvio."
            },
            [ITEM_SD_CFG] = {
                "Profilo SD (.CFG)",
                "Salva o ripristina tutte le impostazioni Yi Peng OS in YIPENG.CFG su SD.\n"
                "Premi " G_right " (fuori REC) per salvare, o " G_left " per ricaricare."
            },
            [ITEM_WIFI_AP] = {
                "Wi-Fi Studio / AP",
                "Mostra lo stato live del chip MT6630 802.11ac 5GHz e avvia il Wi-Fi.\n"
                "LiveView su iPhone/PC, LUT, raffiche Super-Res e scarico RAW!"
            },
            [ITEM_LANG] = {
                "Lingua Menu",
                "Cambia all'istante la lingua delle 5 schede e delle info [DISP].\n"
                "Impostabile anche con --osd-lang o salvabile in YIPENG.CFG."
            },
            [ITEM_WB_MODE] = {
                "Bilanc. Bianco",
                "Cambia il bilanciamento del bianco senza aprire i menu Panasonic.\n"
                "Doppio clic su SET ripristina AWB."
            },
            [ITEM_WAVEFORM] = {
                "Waveform Luma",
                "Legge direttamente il piano YUV hardware VOU0 in tempo reale.\n"
                "L'uscita HDMI resta 100% pulita."
            },
            [ITEM_AF_MODE] = {
                "Modo Autofocus",
                "Cambia il modo AF direttamente da Yi Peng OS.\n"
                "Doppio clic su SET ripristina AFS."
            },
            [ITEM_USER_MODE] = {
                "Modo Operatore",
                "PUBLIC mantiene controlli standard per troupe cinematografiche.\n"
                "Doppio clic su SET torna a PUBLIC."
            },
            [ITEM_ISP_ORGANIC] = {
                "Bypass ISP Cine",
                "Disattiva in hardware i 6 filtri di nitidezza digitale Venus (anche in V-Log L!).\n"
                "SET apre anteprima pulita 86%; doppio clic su SET ripristina STOCK."
            },
            [ITEM_HIRES_BURST] = {
                "Raffica High-Res",
                "Raffica fissa da 6, 8 o 12 .RW2 Open Gate con un solo tocco per Super-Res.\n"
                "Unisci con tools/superres_rw2.py in TIFF 16 bit da 25,6 MP o 45,4 MP."
            },
            [ITEM_REC_CODEC] = {
                "Codec / Qualit" G_a_gr,
                "Cambia codec Video 10-bit (ALL-I <-> LongGOP) o qualit" G_a_gr " Foto (RAW / RAW+JPG / JPG).\n"
                "Suggerimento: Mantiene il framerate attivo; doppio clic su SET ripristina."
            },
            [ITEM_RAW_VIDEO] = {
                "Video RAW 12-bit",
                "Registra RAW 12 bit continuo (.YPR) su SD exFAT (FHD 24/25/30p + Ex. Tele Conv. ON).\n"
                "800p 2.40 Scope illimitato anche su UHS-I (~44 MB/s). Tasto REC avvia/ferma."
            },
            [ITEM_EVF_HUD] = {
                "HUD Mirino",
                "Seleziona il profilo HUD per il mirino OLED (cambio auto sensore oculare).\n"
                "Consiglio: MIRINO 28px mantiene l'oculare pulito indipendentemente dall'LCD."
            },
        },
    },
};

#endif /* YIPENG_OSD_LANG_H */

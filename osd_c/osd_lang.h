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

#define NUM_TABS   5u
#define NUM_ITEMS  30u

/* Flat item indices across the 5 uniform 6-row tabs (6 x 5 = 30 controls) */
enum {
    /* Tab 0: 1. SENSOR (0..5) */
    ITEM_SENSOR_FMT  = 0,
    ITEM_DUAL_ISO    = 1,
    ITEM_SS_GAIN     = 2,
    ITEM_LUMINANCE   = 3,
    ITEM_SILENT      = 4,
    ITEM_STEALTH_REC = 5,

    /* Tab 1: 2. COLOR (6..11) */
    ITEM_FILM_STYLE  = 6,
    ITEM_CONTRAST    = 7,
    ITEM_SHARPNESS   = 8,
    ITEM_NR          = 9,
    ITEM_SATURATION  = 10,
    ITEM_VLOG_ASSIST = 11,

    /* Tab 2: 3. ASSIST (12..17) */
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

    /* Tab 4: 5. SYSTEM (24..29) */
    ITEM_HUD_MODE    = 24,
    ITEM_LV_OVERLAYS = 25,
    ITEM_SD_LUT      = 26,
    ITEM_SD_CFG      = 27,
    ITEM_WIFI_AP     = 28,
    ITEM_LANG        = 29
};

typedef struct {
    const char *title;    /* Single-line 12x24 row label (<= 22 chars) */
    const char *summary;  /* Concise 1-line status strip summary (<= 88 chars) */
    const char *info;     /* 4-line '\n'-delimited [DISP] technical card (<= 92 chars/line) */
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

static const UiStrings UI_LANGS[NUM_LANGS] = {
    /* =====================================================================
     * 0: ENGLISH (Default)
     * ===================================================================== */
    {
        .lang_name      = "English",
        .tabs           = { "1 SENSOR", "2 COLOR", "3 ASSIST", "4 AUDIO", "5 OSD" },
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
                "Live sensor readout: Open Gate 3680" G_mul "2496, 3:2 MFT, 4:3 Anamorphic or 1:1",
                "Switches active 10-bit 4:2:2 4K/A sensor readout geometry on the fly.\n"
                "Open Gate (3680" G_mul "2496) captures 99.2% of the multi-aspect IMX294 sensor.\n"
                "3:2 (3744" G_mul "2496) fits MFT image circles; 4:3 (3328" G_mul "2496) suits 2x anamorphic.\n"
                "Tip: Pair Open Gate with XPan 65:24 or 2.39:1 guides in Tab 3."
            },
            [ITEM_DUAL_ISO] = {
                "Dual Native ISO",
                "Hardware IMX294 analog gain circuit: AUTO, LOW (400/160) or HIGH (2500/800)",
                "Selects between the two physical analog readout circuits on the GH5S sensor.\n"
                "LOW circuit: base ISO 400 in V-Log L (ISO 160 in Rec.709 / 3D Film styles).\n"
                "HIGH circuit: base ISO 2500 in V-Log L (ISO 800 in Rec.709) with ultra-low noise.\n"
                "Tip: Lock LOW or HIGH manually to avoid circuit shifts during ISO ramps."
            },
            [ITEM_SS_GAIN] = {
                "Shutter / Gain",
                "Cinema exposure units: SEC/ISO, 180" G_deg " ANGLE/ISO, SEC/dB or ANGLE/dB",
                "Switches exposure display & dial units between photography and cinema standards.\n"
                "ANGLE/ISO lets you lock a true 180" G_deg " shutter angle across 24p, 25p and 50p.\n"
                "dB gain mode expresses sensor amplification in broadcast decibels (0 dB = base).\n"
                "Tip: Set ANGLE/ISO so changing frame rate never breaks motion cadence."
            },
            [ITEM_LUMINANCE] = {
                "Luminance Range",
                "Output luma code range: 16-235 (64-940), 16-255 (64-1023) or 0-255",
                "Sets YCbCr digital code values recorded to MOV and output over HDMI.\n"
                "16-235 (64-940 in 10-bit) is standard SMPTE legal broadcast/cinema range.\n"
                "16-255 (64-1023) preserves superwhite highlights; 0-255 is full 8-bit data range.\n"
                "Note: Automatically locked by firmware when V-Log L or HLG is active."
            },
            [ITEM_SILENT] = {
                "Silent Mode",
                "Disables mechanical shutter, AF/menu beeps and illuminator in one click",
                "Engages full silent set operation: electronic shutter + muted speaker + LEDs off.\n"
                "Essential for dialogue takes, classical concerts, theater and documentary work.\n"
                "Updates Panasonic RAM & EEPROM immediately without entering stock menus.\n"
                "Tip: Combine with Stealth REC below for zero light and zero sound on set."
            },
            [ITEM_STEALTH_REC] = {
                "Stealth REC",
                "Blacks out the rear LCD completely during video REC (HDMI stays clean)",
                "Turns the LCD panel pure opaque black the instant video recording starts.\n"
                "Restores normal LiveView automatically as soon as recording stops.\n"
                "External HDMI monitors/recorders keep receiving a 100% clean live feed.\n"
                "Tip: Shows a violet STL badge on the top HUD when armed before rolling."
            },

            /* 2. COLOR */
            [ITEM_FILM_STYLE] = {
                "3D Film / Style",
                "8 Kodak & Fuji HW 3D LUTs + SD Custom LUT + V-Log L, HLG, L.Mono D & stocks",
                "Cycles 9 hardware 9" G_mul "9" G_mul "9 (b8=15) 3D LUTs plus native Venus profiles at 60fps.\n"
                "Includes Portra 400, Classic Chrome, Fuji Eterna, Classic Neg, Nostalgic Neg,\n"
                "Kodachrome 64, CineStill 800T, Kodak 2383 Print, plus hot-loaded SD Custom LUT!\n"
                "14-bit .RW2 RAW stays 100% clean. Dial enters 82% Live Preview automatically."
            },
            [ITEM_CONTRAST] = {
                "Contrast",
                "Live Venus ISP S-curve contrast (-5 to +5; locked in V-Log L / Like709)",
                "Adjusts the hardware tone curve slope for the currently active Photo Style.\n"
                "Saved independently per Photo Style in camera memory (-5 soft to +5 punchy).\n"
                "Automatically locked at neutral 0 when V-Log L, HLG or Like709 is active.\n"
                "Tip: Try -1 or -2 on Kodachrome 64 under harsh midday sunlight."
            },
            [ITEM_SHARPNESS] = {
                "Sharpness",
                "Live Venus ISP edge acutance (-5 to +5; negative avoids digital halos)",
                "Controls hardware high-frequency luma edge enhancement in the Venus ISP.\n"
                "Negative values (-2 to -5) eliminate digital edge ringing for organic 35mm texture.\n"
                "Automatically locked when V-Log L, HLG or Like709 is active.\n"
                "Tip: Set -2 or -3 with Fuji/Kodak 3D LUTs for halation-friendly roll-off."
            },
            [ITEM_NR] = {
                "Noise Reduction",
                "Live Venus ISP temporal/spatial denoise (-5 preserves natural film grain)",
                "Controls internal chroma and luma noise filtering before H.264/JPEG encoding.\n"
                "Lowering to -2..-5 prevents waxy skin smoothing and preserves fine grain detail.\n"
                "Locked at neutral 0 in V-Log L so sensor noise floor stays unmanipulated.\n"
                "Tip: -3 at ISO 2500 (HIGH circuit) gives crisp, film-like shadow texture."
            },
            [ITEM_SATURATION] = {
                "Saturation",
                "Live Venus ISP global chroma gain (-5 to +5; locked in B&W and Log)",
                "Scales overall Cr/Cb color intensity feeding into or following the active style.\n"
                "Saved per Photo Style; automatically locked in Monochrome, V-Log L and HLG.\n"
                "Our 3D Film LUTs include vector soft-knee protection against gamut clipping.\n"
                "Tip: Keep at 0 for calibrated Portra / Fuji Eterna / Classic Neg skin tones."
            },
            [ITEM_VLOG_ASSIST] = {
                "V-Log Assist",
                "Applies Panasonic's Rec.709 monitoring LUT on LCD/EVF while shooting V-Log L",
                "Normalizes flat V-Log L gamma on the viewfinder using the built-in 709 LUT.\n"
                "Makes manual focus and skin exposure effortless without baking into the MOV file.\n"
                "Only affects viewfinder monitoring when V-Log L is selected.\n"
                "Tip: Pair with False Color V-Log (Tab 3) for exact 42% gray & 52% skin stops!"
            },

            /* 3. ASSIST */
            [ITEM_CROPMASK] = {
                "Cinema Guides",
                "10 framing guides: XPan 65:24, 2.39 Scope, 1.85, 9:16, Golden Phi, 3" G_mul "3 & +",
                "Draws precision aspect masks & composition hairlines on LCD/EVF only.\n"
                "Includes XPan 65:24, 2.39:1 Black/Lines/+9:16, 1.85:1, 9:16, Golden Phi & 3" G_mul "3.\n"
                "HDMI output is never touched so external recorders get the full clean frame.\n"
                "Turning the dial previews masks live over 82% of the frame."
            },
            [ITEM_FALSE_COLOR] = {
                "Monochrome Finder",
                "Hardware Venus B&W viewfinder for lighting ratios & razor-sharp peaking",
                "Switches LCD & EVF to crisp hardware monochrome while keeping MOV/RAW in full color.\n"
                "Eliminates color distractions to judge pure luminance contrast and key-to-fill ratios.\n"
                "100% hardware-driven inside the Venus Engine (zero frame lag, clean HDMI output).\n"
                "Tip: For live IRE Waveform & Histogram, open Wi-Fi Director Studio on iPhone."
            },
            [ITEM_PEAKING] = {
                "Focus Peaking",
                "Hardware edge-contrast focus highlight overlay for manual cinema lenses",
                "Toggles the Venus Engine hardware focus peaking overlay in real time.\n"
                "Highlights in-focus micro-contrast edges during manual focus & MF assist.\n"
                "Works seamlessly alongside Cinema Guides and Mono B&W Finder.\n"
                "Tip: Pair Peaking ON + Mono B&W for razor-sharp night focus pulling."
            },
            [ITEM_ZEBRA] = {
                "Zebra Pattern",
                "Live IRE exposure warning stripes: OFF, ZEBRA 1 or ZEBRA 2",
                "Cycles hardware IRE luminance warning stripes directly on LCD/EVF.\n"
                "Use Zebra 1 for skin-tone key checks (e.g. 55-70%) and Zebra 2 for clip (95-100%).\n"
                "Thresholds follow your saved Zebra 1 / Zebra 2 percentages in camera memory.\n"
                "Tip: In V-Log L, V-Log clips at 80% IRE - or use False Col VLog above!"
            },
            [ITEM_CONST_PREV] = {
                "Constant Preview",
                "Real-time shutter speed & aperture exposure simulation in Manual photo mode",
                "Shows true exposure & motion blur effect continuously in Manual (M) mode.\n"
                "Turn OFF when shooting studio strobes/flash in dark rooms so EVF stays bright.\n"
                "Turn ON for natural-light street, XPan and landscape photography.\n"
                "Updates live without leaving your shooting setup."
            },
            [ITEM_LV_BOOST] = {
                "Night LV Boost",
                "Amplifies EVF/LCD brightness in starlight/darkness (OFF, MODE 1, MODE 2)",
                "Boosts viewfinder gain in near-total darkness for framing astrophotography.\n"
                "MODE 1 prioritizes smooth frame rate; MODE 2 maximizes extreme low-light visibility.\n"
                "Does not alter recorded RAW/video exposure - viewfinder aid only.\n"
                "Tip: Turn OFF when judging critical exposure by eye."
            },

            /* 4. AUDIO */
            [ITEM_LPCM] = {
                "LPCM Bit Depth",
                "Uncompressed MOV audio: Internal 16b, 48kHz 16b, 48kHz 24b or XLR 96k/24b",
                "Selects uncompressed Linear PCM audio format recorded inside MOV containers.\n"
                "Unlocks 48kHz 24-bit LPCM directly on 3.5mm & internal mics without DMW-XLR1!\n"
                "Automatically exposes 96kHz 24-bit when a physical DMW-XLR1 adapter is attached.\n"
                "24-bit adds 48 dB of extra dynamic floor over 16-bit."
            },
            [ITEM_MIC_GAIN] = {
                "Mic Preamp Gain",
                "Live analog/codec mic gain (-12 dB to +6 dB in 1 dB steps; watch VU below!)",
                "Adjusts hardware microphone preamp gain live from -12 dB to +6 dB (0 dB = step 12).\n"
                "Watch the live stereo dBFS peak-hold meter right below while dialing your level!\n"
                "Lower gain (-6 to -12 dB) when feeding hot wireless receivers or active shotguns.\n"
                "Tip: Aim for dialogue peaks around -12 dBFS and never hit 0 dBFS."
            },
            [ITEM_MIC_LIMITER] = {
                "Mic Limiter",
                "Hardware analog/DSP peak limiter protecting against sudden loud transients",
                "Engages Panasonic's internal audio peak limiter before digital 0 dBFS clipping.\n"
                "Essential for run-and-gun documentary, weddings and unpredictable live sound.\n"
                "Turn OFF only when feeding pre-limited line/mic mixes from an external mixer.\n"
                "Tip: Leave ON with 48kHz 24-bit LPCM for bulletproof single-operator audio."
            },
            [ITEM_WIND_CUT] = {
                "Low-Cut / Wind",
                "High-pass rumble & wind filter: OFF, LOW, STANDARD or HIGH",
                "Applies hardware high-pass filtering to attenuate wind buffeting & mic handling.\n"
                "OFF keeps flat sub-bass response for music and indoor studio foley.\n"
                "LOW / STANDARD gently roll off sub-80Hz rumble outdoors without thinning voices.\n"
                "Tip: Use physical furry windjammers first, then LOW cut if breeze persists."
            },
            [ITEM_HP_VOL] = {
                "Headphone Vol.",
                "Live 3.5mm headphone amplifier monitoring level (0 to 15; never alters REC)",
                "Controls the 3.5mm headphone output DAC volume in real time (steps 0..15).\n"
                "Changes monitoring loudness only - recorded LPCM audio level is untouched.\n"
                "Adjust live while checking noise floor and dialogue clarity on set.\n"
                "Tip: Pair with REC SOUND right below to hear exact post-codec audio."
            },
            [ITEM_AUDIO_MON] = {
                "Audio Monitor",
                "Headphone tap: REALTIME (zero-latency analog) or REC SOUND (post-codec)",
                "Selects tap point routed to the 3.5mm headphone jack during video shooting.\n"
                "REALTIME eliminates digital latency (best when speaking on mic yourself).\n"
                "REC SOUND monitors actual digitized/limited audio being written to SD card.\n"
                "Tip: Use REC SOUND to verify 24-bit LPCM & limiter behavior."
            },

            /* 5. OSD */
            [ITEM_HUD_MODE] = {
                "LiveView HUD",
                "Cinema LiveView overlay for active display (hold Menu key >0.4s to cycle)",
                "Selects the LiveView HUD preset for the display you are using (LCD or EVF).\n"
                "OFF (Lumix), CINEMA TOP (42px + native expo), FULL (Top+VU), AUDIO or EVF 28px.\n"
                "Wipes overlapping Panasonic top/side icons cleanly while preserving AF focus.\n"
                "Tip: Hold your Menu button (>0.4s) in LiveView to cycle presets instantly."
            },
            [ITEM_LV_OVERLAYS] = {
                "Menu Button",
                "Hardware button that opens Yi Peng OS: Q.MENU (default), Fn4 or Both",
                "Chooses which physical GH5S button launches Yi Peng OS in LiveView:\n"
                "Q.MENU replaces Panasonic's legacy Quick Menu right under your right thumb.\n"
                "Fn4 / Trash restores stock Q.MENU and uses Fn4 (keeping Delete in Playback).\n"
                "Tip: Stock MENU/SET stays 100% untouched for SD Format, C1-C3 & Timecode."
            },
            [ITEM_SD_LUT] = {
                "SD Custom LUT",
                "Modular hot-loader: loads LUT1.YP3 .. LUT4.YP3 from SD card at 60fps!",
                "Loads modular 2,304B .YP3 3D LUT files from SD Slot 1 (A:\\) or Slot 2 (B:\\).\n"
                "Convert any .cube LUT via: python3 tools/cube_to_yp3.py My.cube -o LUT1.YP3\n"
                "Verifies IEEE CRC-32, injects into 0x06AA5500, and activates at 60fps live!\n"
                "Zero reflashing, zero reboot, and shows your LUT's embedded title."
            },
            [ITEM_SD_CFG] = {
                "SD Preset (.CFG)",
                "Modular SD config: press " G_left " to LOAD or " G_right " to SAVE A:\\YIPENG.CFG",
                "Saves or restores your complete Yi Peng OS setup to YIPENG.CFG on SD card.\n"
                "Stores Film Sim, ISP sliders, Guides, False Color, HUD, Stealth REC & Language.\n"
                "Protected by 32-bit magic & IEEE CRC-32 (zero Panasonic EEPROM risk!).\n"
                "Press " G_right " (when not recording) to save, or " G_left " to reload anytime."
            },
            [ITEM_WIFI_AP] = {
                "Wi-Fi Studio / AP",
                "Live 5GHz Wi-Fi status & 1-click launcher for Yi Peng Wi-Fi Studio / Remote",
                "Shows live MT6630 802.11ac 5GHz Wi-Fi status and triggers native Wi-Fi mode.\n"
                "Press " G_left " or " G_right " to launch the GH5S Wi-Fi AP / Remote connection screen.\n"
                "Pair with tools/yipeng_wifi_studio.py (or rootfs1 Web UI at 192.168.54.1) for\n"
                "wireless iPhone/PC LiveView, Film LUT control, Super-Res bursts & RAW transfer!"
            },
            [ITEM_LANG] = {
                "Menu Language",
                "Instant interface & [DISP] info language: EN / FR / ES / DE / IT",
                "Switches all Yi Peng OS menus, HUD badges and [DISP] technical cards live.\n"
                "Includes English, Fran" G_c_cd "ais, Espa" G_n_til "ol, Deutsch and Italiano.\n"
                "Fn4 / Trash opens Yi Peng OS on LiveView while keeping Delete in Playback!\n"
                "Default boot language can also be set via --osd-lang or saved in YIPENG.CFG."
            },
        },
    },

    /* =====================================================================
     * 1: FRANÇAIS
     * ===================================================================== */
    {
        .lang_name      = "Fran" G_c_cd "ais",
        .tabs           = { "1 CAPTEUR", "2 COULEUR", "3 ASSIST", "4 AUDIO", "5 OSD" },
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
                "Lecture capteur en direct : Open Gate 3680" G_mul "2496, 3:2 MFT, 4:3 Anamo. ou 1:1",
                "Change " G_a_gr " chaud la g" G_e_ac "om" G_e_ac "trie capteur 4K/A 10-bit 4:2:2.\n"
                "Open Gate (3680" G_mul "2496) lit 99,2% du capteur multi-aspect IMX294.\n"
                "3:2 (3744" G_mul "2496) respecte le cercle MFT ; 4:3 (3328" G_mul "2496) pour anamo 2x.\n"
                "Astuce : Combinez Open Gate avec le masque XPan 65:24 (Onglet 3)."
            },
            [ITEM_DUAL_ISO] = {
                "Double ISO Natif",
                "Circuit analogique IMX294 : AUTO, BAS (400/160) ou HAUT (2500/800)",
                "S" G_e_ac "lectionne l'un des deux circuits de gain analogique natifs du GH5S.\n"
                "Circuit BAS : base ISO 400 en V-Log L (ISO 160 en Rec.709 / Pellicules 3D).\n"
                "Circuit HAUT : base ISO 2500 en V-Log L (ISO 800 en Rec.709), bruit minimal.\n"
                "Astuce : Fixez BAS ou HAUT en manuel pour " G_e_ac "viter tout saut de texture."
            },
            [ITEM_SS_GAIN] = {
                "Obtur. / Gain",
                "Unit" G_e_ac "s cin" G_e_ac "ma : SEC/ISO, ANGLE/ISO (180" G_deg "), SEC/dB ou ANGLE/dB",
                "Bascule l'affichage d'exposition entre standard photo et standard cin" G_e_ac "ma.\n"
                "ANGLE/ISO verrouille un vrai angle 180" G_deg " quelle que soit la cadence (24/25/50p).\n"
                "Le mode dB exprime l'amplification capteur en d" G_e_ac "cibels broadcast (0 dB = base).\n"
                "Astuce : Restez en ANGLE/ISO en tournage film pour un flou constant."
            },
            [ITEM_LUMINANCE] = {
                "Plage Luminance",
                "Plage de niveaux YCbCr : 16-235 (64-940), 16-255 (64-1023) ou 0-255",
                "D" G_e_ac "finit la plage num" G_e_ac "rique enregistr" G_e_ac "e en MOV et envoy" G_e_ac "e en HDMI.\n"
                "16-235 (64-940 en 10-bit) est la norme broadcast/cin" G_e_ac "ma SMPTE l" G_e_ac "gale.\n"
                "16-255 (64-1023) garde les super-blancs ; 0-255 = pleine plage 8-bit.\n"
                "Note : Verrouill" G_e_ac " automatiquement par le bo" G_i_cf "tier en V-Log L et HLG."
            },
            [ITEM_SILENT] = {
                "Mode Silencieux",
                "Coupe obturateur m" G_e_ac "canique, bips AF et lampe d'assistance en un clic",
                "Active le silence plateau total : obturateur " G_e_ac "lectronique + HP/LED coup" G_e_ac "s.\n"
                "Indispensable en prise de son dialogue, concert classique, th" G_e_ac "atre ou docu.\n"
                "Appliqu" G_e_ac " imm" G_e_ac "diatement en RAM et EEPROM sans ouvrir le menu Lumix.\n"
                "Astuce : Combinez avec Mode Stealth ci-dessous (z" G_e_ac "ro bruit, z" G_e_ac "ro lumi" G_e_gr "re)."
            },
            [ITEM_STEALTH_REC] = {
                "Mode Stealth REC",
                G_E_ac "teint l'" G_e_ac "cran LCD en noir pur pendant REC (sortie HDMI intacte)",
                "Passe l'" G_e_ac "cran LCD en noir opaque d" G_e_gr "s que l'enregistrement vid" G_e_ac "o d" G_e_ac "marre.\n"
                "R" G_e_ac "tablit instantan" G_e_ac "ment le LiveView d" G_e_gr "s l'arr" G_e_cf "t de la prise.\n"
                "La sortie HDMI reste 100% active et propre pour un moniteur/enregistreur.\n"
                "Astuce : Un badge violet STL s'affiche sur le HUD quand le mode est arm" G_e_ac "."
            },

            /* 2. COULEUR */
            [ITEM_FILM_STYLE] = {
                "Pellicule / Style",
                "8 simulations Kodak & Fuji 3D LUT + LUT SD Custom + V-Log L, HLG & N&B",
                "Parcourt nos 9 LUTs 3D mat" G_e_ac "rielles 9" G_mul "9" G_mul "9 (b8=15) et profils Venus " G_a_gr " 60fps.\n"
                "Inclut Portra 400, Classic Chrome, Fuji Eterna, Classic Neg, Nostalgic Neg,\n"
                "Kodachrome 64, CineStill 800T, Kodak 2383 Print + votre LUT SD (.YP3) !\n"
                "Le .RW2 RAW 14-bit reste intact. Aper" G_c_cd "u Direct 82% d" G_e_gr "s rotation molette."
            },
            [ITEM_CONTRAST] = {
                "Contraste",
                "Courbe en S mat" G_e_ac "rielle Venus ISP (-5 " G_a_gr " +5 ; verrouill" G_e_ac " en V-Log L)",
                "Ajuste en direct la pente de contraste du style photo/pellicule actif.\n"
                "M" G_e_ac "moris" G_e_ac " individuellement par style (-5 doux " G_a_gr " +5 dense).\n"
                "Verrouill" G_e_ac " " G_a_gr " 0 automatiquement en V-Log L, HLG et Like709.\n"
                "Astuce : -1 ou -2 adoucit magnifiquement la Kodachrome 64 en plein soleil."
            },
            [ITEM_SHARPNESS] = {
                "Nettet" G_e_ac,
                "Accentuation des contours ISP (-5 " G_a_gr " +5 ; n" G_e_ac "gatif = rendu 35mm)",
                "Pilote le rehaussement de contours haute fr" G_e_ac "quence du Venus Engine.\n"
                "Baisser entre -2 et -5 supprime les halos num" G_e_ac "riques pour un grain organique.\n"
                "Verrouill" G_e_ac " automatiquement en V-Log L, HLG et Like709.\n"
                "Astuce : -2 ou -3 avec nos LUTs Fuji/Kodak donne un piqu" G_e_ac " argentique."
            },
            [ITEM_NR] = {
                "R" G_e_ac "d. Bruit (NR)",
                "Filtrage spatial/temporel ISP (-5 pr" G_e_ac "serve le grain fin naturel)",
                "Dose le d" G_e_ac "bruitage interne avant compression H.264 ou JPEG.\n"
                "R" G_e_ac "duire entre -2 et -5 " G_e_ac "vite le lissage plastique des peaux.\n"
                "Verrouill" G_e_ac " " G_a_gr " 0 en V-Log L pour pr" G_e_ac "server le bruit capteur brut.\n"
                "Astuce : -3 " G_a_gr " ISO 2500 (circuit HAUT) donne un grain fin tr" G_e_gr "s cin" G_e_ac "ma."
            },
            [ITEM_SATURATION] = {
                "Saturation",
                "Gain chromatique global ISP (-5 " G_a_gr " +5 ; verrouill" G_e_ac " en N&B et Log)",
                "Module l'intensit" G_e_ac " couleur globale Cr/Cb du profil actif en temps r" G_e_ac "el.\n"
                "Verrouill" G_e_ac " automatiquement en Monochrome, V-Log L, HLG et Like709.\n"
                "Nos 3D LUTs incluent une compression vectorielle douce anti-clipping.\n"
                "Astuce : Laissez " G_a_gr " 0 pour la colorim" G_e_ac "trie Fuji Eterna / Classic Neg."
            },
            [ITEM_VLOG_ASSIST] = {
                "Assist. V-Log",
                "Applique la LUT Rec.709 de vis" G_e_ac "e sur LCD/EVF en tournage V-Log L",
                "R" G_e_ac "tablit un contraste Rec.709 naturel dans le viseur en mode V-Log L.\n"
                "Facilite le point manuel et l'exposition des peaux sans toucher au fichier MOV.\n"
                "N'agit que lorsque le style V-Log L est s" G_e_ac "lectionn" G_e_ac ".\n"
                "Astuce : Coupler avec False Col VLog (Onglet 3) pour caler 42% gris & peau !"
            },

            /* 3. ASSIST. */
            [ITEM_CROPMASK] = {
                "Guides Cin" G_e_ac "ma",
                "10 guides : XPan 65:24, Scope 2.39, 1.85, 9:16, Nombre d'Or, Grille 3" G_mul "3",
                "Affiche masques opaques ou rep" G_e_gr "res fins sur LCD/EVF uniquement.\n"
                "Inclut XPan 65:24, 2.39:1 Noir/Lignes/+9:16, 1.85:1, 9:16, Nombre d'Or & 3" G_mul "3.\n"
                "Sortie HDMI 100% intacte : les enregistreurs externes re" G_c_cd "oivent tout le cadre.\n"
                "Tourner la molette active l'Aper" G_c_cd "u Direct sur 82% de l'image."
            },
            [ITEM_FALSE_COLOR] = {
                "Viseur Monochrome",
                "Vis" G_e_ac "e N&B mat" G_e_ac "rielle Venus pour juger les contrastes et le Focus Peaking",
                "Passe LCD et EVF en noir & blanc mat" G_e_ac "riel pur tout en enregistrant en couleur.\n"
                "Id" G_e_ac "al pour " G_e_ac "valuer les ratios d'" G_e_ac "clairage sans distraction chromatique.\n"
                "100% mat" G_e_ac "riel dans le Venus Engine (z" G_e_ac "ro latence, sortie HDMI intacte).\n"
                "Astuce : Pour la Forme d'onde Luma en direct, ouvrez Wi-Fi Studio sur l'iPhone."
            },
            [ITEM_PEAKING] = {
                "Focus Peaking",
                "Surlignage mat" G_e_ac "riel des contours nets pour optiques cin" G_e_ac "ma manuelles",
                "Active ou coupe le Focus Peaking mat" G_e_ac "riel du Venus Engine en direct.\n"
                "Colore les micro-contrastes dans le plan de nettet" G_e_ac " en mise au point MF.\n"
                "Compatible simultan" G_e_ac "ment avec nos Guides Cin" G_e_ac "ma et le Viseur N&B.\n"
                "Astuce : Peaking ON + Viseur N&B = point ultra-pr" G_e_ac "cis m" G_e_cf "me de nuit."
            },
            [ITEM_ZEBRA] = {
                "Motif Z" G_e_ac "bra",
                "Hachures d'alerte d'exposition IRE en direct : OFF, ZEBRA 1 ou ZEBRA 2",
                "Bascule les hachures d'exposition mat" G_e_ac "rielles directement sur LCD/EVF.\n"
                "Z" G_e_ac "bra 1 id" G_e_ac "al pour les tons chair (55-70%) ; Z" G_e_ac "bra 2 pour l'" G_e_ac "cr" G_e_cf "tage.\n"
                "Utilise vos seuils % m" G_e_ac "moris" G_e_ac "s pour Z" G_e_ac "bra 1 et Z" G_e_ac "bra 2.\n"
                "Rappel : En V-Log L, le capteur plafonne " G_a_gr " 80% IRE (ou utilisez False Col VLog)."
            },
            [ITEM_CONST_PREV] = {
                "Aper" G_c_cd "u Constant",
                "Simulation temps r" G_e_ac "el vitesse/ouverture en mode photo Manuel (M)",
                "Affiche en continu l'exposition r" G_e_ac "elle et le fil" G_e_ac " en mode Manuel (M).\n"
                "Coupez (OFF) au flash de studio pour garder un viseur clair dans le noir.\n"
                "Activez (ON) en lumi" G_e_gr "re naturelle, photo de rue et cadrage XPan.\n"
                "Modifiable instantan" G_e_ac "ment sans quitter la vis" G_e_ac "e."
            },
            [ITEM_LV_BOOST] = {
                "Boost Vis" G_e_ac "e Nuit",
                "Amplifie la clart" G_e_ac " du viseur dans l'obscurit" G_e_ac " (OFF, MODE 1, MODE 2)",
                "Amplifie le gain d'affichage pour cadrer de nuit ou sous les " G_e_ac "toiles.\n"
                "MODE 1 privil" G_e_ac "gie la fluidit" G_e_ac " ; MODE 2 pousse la visibilit" G_e_ac " extr" G_e_cf "me.\n"
                "N'affecte jamais l'exposition enregistr" G_e_ac "e (aide de cadrage uniquement).\n"
                "Astuce : Remettez sur OFF d" G_e_gr "s que vous jugez l'exposition " G_a_gr " l'oeil."
            },

            /* 4. AUDIO */
            [ITEM_LPCM] = {
                "Format LPCM",
                "Audio MOV non compress" G_e_ac " : Interne 16b, 48k 16b, 48k 24b ou XLR 96k/24b",
                "Choisit le format PCM lin" G_e_ac "aire enregistr" G_e_ac " dans les fichiers vid" G_e_ac "o MOV.\n"
                "D" G_e_ac "bloque le 48kHz 24-bit natif sur micro 3,5mm et interne sans bloc XLR !\n"
                "Propose automatiquement le 96kHz 24-bit si l'adaptateur DMW-XLR1 est mont" G_e_ac ".\n"
                "Le 24-bit offre +48 dB de marge dynamique suppl" G_e_ac "mentaire."
            },
            [ITEM_MIC_GAIN] = {
                "Gain Pr" G_e_ac "ampli",
                "Gain micro mat" G_e_ac "riel (-12 dB " G_a_gr " +6 dB par pas de 1 dB ; VU en direct !)",
                "R" G_e_gr "gle en direct le pr" G_e_ac "ampli micro de -12 dB " G_a_gr " +6 dB (0 dB = cran 12).\n"
                "Surveillez le VU-m" G_e_gr "tre st" G_e_ac "r" G_e_ac "o dBFS juste en dessous pendant le r" G_e_ac "glage !\n"
                "Baissez entre -6 et -12 dB avec un r" G_e_ac "cepteur HF ou micro canon actif.\n"
                "Astuce : Visez -12 dBFS sur les voix et ne touchez jamais 0 dBFS."
            },
            [ITEM_MIC_LIMITER] = {
                "Limiteur Micro",
                "Limiteur de cr" G_e_cf "tes mat" G_e_ac "riel prot" G_e_ac "geant contre la saturation 0 dBFS",
                "Active le limiteur de cr" G_e_cf "tes interne avant l'" G_e_ac "cr" G_e_cf "tage num" G_e_ac "rique.\n"
                "Indispensable en documentaire, reportage et ambiances impr" G_e_ac "visibles.\n"
                "Coupez uniquement si votre mixette externe limite d" G_e_ac "j" G_a_gr " le signal.\n"
                "Astuce : Limiteur ON + LPCM 24-bit = prise de son solo ultra-s" G_u_cf "re."
            },
            [ITEM_WIND_CUT] = {
                "Coupe-Bas / Vent",
                "Filtre passe-haut anti-vent & vibrations : OFF, LOW, STANDARD ou FORT",
                "Att" G_e_ac "nue les infrabasses du vent et des bruits de manipulation micro.\n"
                "OFF conserve toute l'assise grave pour la musique et le studio.\n"
                "LOW ou STANDARD filtrent sous 80 Hz en ext" G_e_ac "rieur sans d" G_e_ac "timbrer les voix.\n"
                "Astuce : Privil" G_e_ac "giez une bonnette poils + LOW plut" G_o_cf "t que FORT."
            },
            [ITEM_HP_VOL] = {
                "Volume Casque",
                "Niveau d'" G_e_ac "coute casque 3,5mm en direct (0 " G_a_gr " 15 ; n'alt" G_e_gr "re pas REC)",
                "Pilote en temps r" G_e_ac "el l'ampli casque 3,5mm du bo" G_i_cf "tier (niveaux 0..15).\n"
                "Modifie uniquement le confort d'" G_e_ac "coute - le niveau enregistr" G_e_ac " reste fixe.\n"
                "Ajustable " G_a_gr " la vol" G_e_ac "e pour v" G_e_ac "rifier le souffle ou la clart" G_e_ac " des dialogues.\n"
                "Astuce : Coupler avec SON ENREG. juste en dessous."
            },
            [ITEM_AUDIO_MON] = {
                "Retours Casque",
                "Source casque : TEMPS R" G_E_ac "EL (z" G_e_ac "ro latence) ou SON ENREG. (post-codec)",
                "Choisit le point d'" G_e_ac "coute envoy" G_e_ac " vers la prise casque 3,5mm.\n"
                "TEMPS R" G_E_ac "EL supprime l'" G_e_ac "cho de latence num" G_e_ac "rique.\n"
                "SON ENREG. fait entendre le flux exact num" G_e_ac "ris" G_e_ac " et limit" G_e_ac " sur carte SD.\n"
                "Astuce : Utilisez SON ENREG. pour contr" G_o_cf "ler le LPCM 24-bit."
            },

            /* 5. OSD */
            [ITEM_HUD_MODE] = {
                "HUD LiveView",
                "Profil HUD vid" G_e_ac "o pour l'affichage actif (maintien touche Menu >0,4s)",
                "Choisit le profil HUD vid" G_e_ac "o pour l'" G_e_ac "cran actif (LCD ou viseur EVF).\n"
                "OFF (Lumix), CIN" G_E_ac "MA HAUT (42px), COMPLET (Haut+VU), AUDIO ou VISEUR 28px.\n"
                "Efface proprement les ic" G_o_cf "nes Panasonic parasites tout en gardant la zone AF.\n"
                "Astuce : Maintenez votre touche Menu (>0,4 s) en vis" G_e_ac "e pour changer au vol."
            },
            [ITEM_LV_OVERLAYS] = {
                "Touche Menu",
                "Bouton d'ouverture de Yi Peng OS : Q.MENU (d" G_e_ac "faut), Fn4 ou Les deux",
                "Choisit quel bouton physique du GH5S ouvre Yi Peng OS en LiveView :\n"
                "Q.MENU remplace l'ancien menu rapide Panasonic directement sous le pouce droit.\n"
                "Fn4 / Corbeille rend Q.MENU d'origine (tout en gardant Supprimer en Lecture).\n"
                "Astuce : MENU/SET reste 100% natif pour Formater SD, C1-C3 et Timecode."
            },
            [ITEM_SD_LUT] = {
                "LUT SD (.YP3)",
                "Chargeur modulaire : injecte LUT1.YP3 .. LUT4.YP3 depuis la SD " G_a_gr " 60fps !",
                "Charge " G_a_gr " chaud un fichier .YP3 (2304 o) depuis la carte SD Slot 1 (A:\\) ou 2 (B:\\).\n"
                "Convertissez tout .cube via : python3 tools/cube_to_yp3.py Mon.cube -o LUT1.YP3\n"
                "V" G_e_ac "rifie le CRC-32, injecte dans l'ISP " G_a_gr " 60fps et affiche le nom de la LUT !\n"
                "Z" G_e_ac "ro reflash, z" G_e_ac "ro red" G_e_ac "marrage."
            },
            [ITEM_SD_CFG] = {
                "Profil SD (.CFG)",
                "Config modulaire sur SD : " G_left " CHARGER ou " G_right " SAUVER A:\\YIPENG.CFG",
                "Sauvegarde ou restaure tous vos r" G_e_ac "glages Yi Peng OS dans YIPENG.CFG sur SD.\n"
                "M" G_e_ac "morise Pellicule, curseurs ISP, Guides, False Color, HUD, Stealth & Langue.\n"
                "Prot" G_e_ac "g" G_e_ac " par signature 32-bit & CRC-32 (z" G_e_ac "ro " G_e_ac "criture EEPROM risqu" G_e_ac "e !).\n"
                "Appuyez sur " G_right " (hors REC) pour sauvegarder, ou " G_left " pour recharger."
            },
            [ITEM_WIFI_AP] = {
                "Wi-Fi Studio / AP",
                G_E_ac "tat Wi-Fi 5GHz en direct & lancement 1-clic du mode Wi-Fi / Studio Web",
                "Affiche l'" G_e_ac "tat temps r" G_e_ac "el de la puce MT6630 802.11ac 5GHz du GH5S.\n"
                "Appuyez sur " G_left " ou " G_right " pour ouvrir directement la connexion Wi-Fi native.\n"
                "Utilisez tools/yipeng_wifi_studio.py (ou l'app Web rootfs1 sur 192.168.54.1) :\n"
                "retour LiveView iPhone/PC, LUTs, rafale Super-Res et transfert RAW sans fil !"
            },
            [ITEM_LANG] = {
                "Langue Menu",
                "Langue de l'interface et des fiches [DISP] : EN / FR / ES / DE / IT",
                "Change instantan" G_e_ac "ment la langue des 5 onglets et des fiches [DISP].\n"
                "Disponible en English, Fran" G_c_cd "ais, Espa" G_n_til "ol, Deutsch et Italiano.\n"
                "Fn4 / Corbeille ouvre Yi Peng OS en LiveView et supprime en Lecture !\n"
                "Sauvegardable dans YIPENG.CFG ou via --osd-lang."
            },
        },
    },

    /* =====================================================================
     * 2: ESPAÑOL
     * ===================================================================== */
    {
        .lang_name      = "Espa" G_n_til "ol",
        .tabs           = { "1 SENSOR", "2 COLOR", "3 ASIST", "4 AUDIO", "5 OSD" },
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
                "Lectura viva del sensor: Open Gate 3680" G_mul "2496, 3:2, 4:3 Anamo. o 1:1",
                "Cambia al vuelo la geometr" G_i_ac "a del sensor en 4K/A 10-bit 4:2:2.\n"
                "Open Gate (3680" G_mul "2496) captura el 99,2% del sensor IMX294 completo.\n"
                "3:2 (3744" G_mul "2496) cubre el c" G_i_ac "rculo MFT; 4:3 ideal para anam" G_o_ac "rfico 2x.\n"
                "Consejo: Combina Open Gate con XPan 65:24 en la Pesta" G_n_til "a 3."
            },
            [ITEM_DUAL_ISO] = {
                "ISO Dual Nativo",
                "Circuito anal" G_o_ac "gico IMX294: AUTO, LOW (400/160) o HIGH (2500/800)",
                "Elige entre los dos circuitos anal" G_o_ac "gicos nativos del sensor GH5S.\n"
                "LOW: base ISO 400 en V-Log L (ISO 160 en Rec.709 / Pel" G_i_ac "culas 3D).\n"
                "HIGH: base ISO 2500 en V-Log L (ISO 800 en Rec.709) con ruido m" G_i_ac "nimo.\n"
                "Consejo: Fija LOW o HIGH en manual para mantener grano uniforme."
            },
            [ITEM_SS_GAIN] = {
                "Obtur. / Ganancia",
                "Unidades de cine: SEC/ISO, " G_a_ac "ngulo 180" G_deg " ANGLE/ISO, SEC/dB o ANGLE/dB",
                "Alterna unidades de exposici" G_o_ac "n entre fotograf" G_i_ac "a y cine profesional.\n"
                "ANGLE/ISO bloquea 180" G_deg " exactos al cambiar entre 24p, 25p y 50p.\n"
                "El modo dB expresa la ganancia en decibelios broadcast (0 dB = base).\n"
                "Consejo: Usa ANGLE/ISO para cadencia de movimiento constante."
            },
            [ITEM_LUMINANCE] = {
                "Rango Luminancia",
                "Rango digital YCbCr: 16-235 (64-940), 16-255 (64-1023) o 0-255",
                "Define el rango digital grabado en MOV y enviado por HDMI.\n"
                "16-235 (64-940 en 10-bit) es el est" G_a_ac "ndar legal de cine y broadcast.\n"
                "16-255 conserva superblancos; 0-255 usa rango completo de 8 bits.\n"
                "Nota: Bloqueado autom" G_a_ac "ticamente en V-Log L y HLG."
            },
            [ITEM_SILENT] = {
                "Modo Silencioso",
                "Silencia obturador mec" G_a_ac "nico, pitidos AF y luz de ayuda al instante",
                "Operaci" G_o_ac "n totalmente silenciosa: obturador electr" G_o_ac "nico + LED/altavoz off.\n"
                "Esencial en rodaje de di" G_a_ac "logos, conciertos, teatro y documental.\n"
                "Actualiza RAM y EEPROM al instante sin entrar al men" G_u_ac " Lumix.\n"
                "Consejo: Combina con Stealth REC para cero ruido y cero luz."
            },
            [ITEM_STEALTH_REC] = {
                "Stealth REC",
                "Apaga la pantalla LCD en negro puro durante REC (HDMI sigue limpio)",
                "Pone el panel LCD en negro opaco en cuanto inicia la grabaci" G_o_ac "n.\n"
                "Restaura la imagen LiveView autom" G_a_ac "ticamente al detener REC.\n"
                "Monitores y grabadores HDMI reciben se" G_n_til "al 100% limpia.\n"
                "Consejo: Muestra insignia violeta STL en el HUD al estar armado."
            },
            [ITEM_FILM_STYLE] = {
                "Pel" G_i_ac "cula / Estilo",
                "8 pel" G_i_ac "culas 3D LUT Kodak & Fuji + LUT SD + V-Log L, HLG y B/N",
                "Recorre 9 LUTs 3D por hardware 9" G_mul "9" G_mul "9 (b8=15) y estilos Venus a 60fps.\n"
                "Incluye Portra 400, Classic Chrome, Fuji Eterna, Classic Neg, Nostalgic Neg,\n"
                "Kodachrome 64, CineStill 800T, Kodak 2383 + LUT personalizada en SD (.YP3)!\n"
                "El RAW .RW2 14-bit queda intacto. Girar el dial abre Vista Viva 82%."
            },
            [ITEM_CONTRAST] = {
                "Contraste",
                "Curva de contraste Venus ISP en vivo (-5 a +5; bloq. en V-Log L)",
                "Ajusta la pendiente tonal del estilo o pel" G_i_ac "cula activa.\n"
                "Se guarda por separado para cada estilo (-5 suave a +5 intenso).\n"
                "Bloqueado en 0 cuando V-Log L, HLG o Like709 est" G_a_ac "n activos.\n"
                "Consejo: Prueba -1 o -2 con Kodachrome 64 bajo sol fuerte."
            },
            [ITEM_SHARPNESS] = {
                "Nitidez",
                "Realce de bordes Venus ISP (-5 a +5; negativo evita halos digitales)",
                "Controla el realce de contornos de alta frecuencia en el ISP.\n"
                "Valores negativos (-2 a -5) eliminan halos digitales (textura 35mm).\n"
                "Bloqueado autom" G_a_ac "ticamente en V-Log L, HLG y Like709.\n"
                "Consejo: Usa -2 o -3 con LUTs Fuji/Kodak para bordes org" G_a_ac "nicos."
            },
            [ITEM_NR] = {
                "Red. Ruido (NR)",
                "Filtro de ruido espacial/temporal ISP (-5 conserva grano natural)",
                "Controla la reducci" G_o_ac "n de ruido interna antes de codificar H.264/JPEG.\n"
                "Bajar a -2..-5 evita piel pl" G_a_ac "stica y preserva micro-detalle.\n"
                "Bloqueado en 0 en V-Log L para mantener el sensor puro.\n"
                "Consejo: -3 a ISO 2500 ofrece grano fino cinematogr" G_a_ac "fico."
            },
            [ITEM_SATURATION] = {
                "Saturaci" G_o_ac "n",
                "Ganancia global de croma ISP (-5 a +5; bloq. en B/N y Log)",
                "Escala la intensidad de color Cr/Cb del perfil seleccionado.\n"
                "Bloqueado en Monocromo, V-Log L, HLG y Like709.\n"
                "Nuestras LUTs 3D incluyen protecci" G_o_ac "n vectorial suave anti-clipping.\n"
                "Consejo: Deja en 0 para tonos de piel calibrados en Portra/Fuji."
            },
            [ITEM_VLOG_ASSIST] = {
                "Asist. V-Log",
                "Aplica LUT Rec.709 en pantalla/visor al grabar en V-Log L",
                "Normaliza el gamma plano V-Log L en el visor con LUT Rec.709.\n"
                "Facilita el enfoque manual sin alterar el archivo MOV grabado.\n"
                "Solo act" G_u_ac "a en monitoreo cuando V-Log L est" G_a_ac " activo.\n"
                "Consejo: Combina con False Col VLog en Pesta" G_n_til "a 3."
            },
            [ITEM_CROPMASK] = {
                "Gu" G_i_ac "as de Cine",
                "10 gu" G_i_ac "as: XPan 65:24, Scope 2.39, 1.85, 9:16, Phi, Rejilla 3" G_mul "3 y +",
                "Dibuja m" G_a_ac "scaras de aspecto y gu" G_i_ac "as finas solo en LCD/EVF.\n"
                "Incluye XPan 65:24, 2.39:1, 1.85:1, 9:16, Proporci" G_o_ac "n Phi y 3" G_mul "3.\n"
                "La salida HDMI nunca se toca (100% limpia para grabadores).\n"
                "Girar el dial muestra Vista Viva sobre el 82% del cuadro."
            },
            [ITEM_FALSE_COLOR] = {
                "False Color / B&N",
                "Mapa de exposici" G_o_ac "n IRE en vivo (Rec.709 o V-Log L) o Visor B/N",
                "Lee el plano luma YUV en tiempo real (salida HDMI 100% limpia!).\n"
                "False Col 709: Verde = gris 18% (45%), Rosa = piel (56%), Rojo = clip.\n"
                "False Col VLog: Calibrado V-Log L (Verde = 42% gris, Rosa = 52% piel, Rojo = 78%).\n"
                "Visor B/N pasa LCD/EVF a blanco y negro para enfoque y contraste."
            },
            [ITEM_PEAKING] = {
                "Focus Peaking",
                "Resaltado por hardware de bordes enfocados para lentes manuales",
                "Activa o desactiva el Focus Peaking del Venus Engine en vivo.\n"
                "Destaca bordes n" G_i_ac "tidos durante enfoque manual MF.\n"
                "Funciona junto a Gu" G_i_ac "as de Cine y Visor B/N.\n"
                "Consejo: Peaking ON + Visor B/N = enfoque nocturno ultra preciso."
            },
            [ITEM_ZEBRA] = {
                "Patr" G_o_ac "n Cebra",
                "Franjas de aviso de exposici" G_o_ac "n IRE en vivo: OFF, ZEBRA 1 o ZEBRA 2",
                "Alterna las franjas de luminancia IRE por hardware en LCD/EVF.\n"
                "Usa Zebra 1 para piel (55-70%) y Zebra 2 para altas luces (95-100%).\n"
                "Respeta los niveles % configurados en memoria.\n"
                "Nota: En V-Log L el clip ocurre al 80% IRE."
            },
            [ITEM_CONST_PREV] = {
                "Vista Constante",
                "Simulaci" G_o_ac "n viva de exposici" G_o_ac "n y obturaci" G_o_ac "n en modo Manual (M)",
                "Muestra la exposici" G_o_ac "n real continuamente en modo foto Manual (M).\n"
                "Apaga (OFF) al usar flashes de estudio en interiores oscuros.\n"
                "Activa (ON) para luz natural, calle y encuadre XPan.\n"
                "Cambio inmediato sin salir del disparo."
            },
            [ITEM_LV_BOOST] = {
                "Boost Visor Noche",
                "Amplifica el brillo del visor en oscuridad extrema (OFF, MODE 1, 2)",
                "Aumenta la ganancia del visor para encuadrar de noche o astrofoto.\n"
                "MODE 1 prioriza fluidez; MODE 2 maximiza visibilidad nocturna.\n"
                "No cambia la exposici" G_o_ac "n grabada en RAW/video.\n"
                "Consejo: Apaga al evaluar exposici" G_o_ac "n real a ojo."
            },
            [ITEM_LPCM] = {
                "Audio LPCM",
                "Audio MOV sin comprimir: Interno 16b, 48k 16b, 48k 24b o XLR 96k/24b",
                "Selecciona formato PCM lineal grabado dentro de archivos MOV.\n"
                "Desbloquea 48kHz 24-bit nativo en mic 3.5mm e interno sin XLR1!\n"
                "Habilita 96kHz 24-bit autom" G_a_ac "ticamente al conectar DMW-XLR1.\n"
                "24-bit a" G_n_til "ade 48 dB de rango din" G_a_ac "mico extra."
            },
            [ITEM_MIC_GAIN] = {
                "Ganancia Mic",
                "Preamplificador de mic en vivo (-12 dB a +6 dB; mira el VU abajo!)",
                "Ajusta la ganancia de micro de -12 dB a +6 dB (0 dB = paso 12).\n"
                "Observa el v" G_u_ac "metro est" G_e_ac "reo dBFS debajo mientras ajustas!\n"
                "Baja a -6..-12 dB con micros inal" G_a_ac "mbricos o ca" G_n_til "ones activos.\n"
                "Consejo: Apunta a picos de voz en -12 dBFS sin tocar 0 dBFS."
            },
            [ITEM_MIC_LIMITER] = {
                "Limitador Mic",
                "Limitador de picos por hardware contra saturaci" G_o_ac "n brusca a 0 dBFS",
                "Activa el limitador interno antes del recorte digital 0 dBFS.\n"
                "Clave en documental, eventos y sonido directo impredecible.\n"
                "Apaga solo con mezclador externo ya limitado.\n"
                "Consejo: Limitador ON + LPCM 24-bit = audio seguro."
            },
            [ITEM_WIND_CUT] = {
                "Corte Bajo/Viento",
                "Filtro paso alto contra viento y vibraci" G_o_ac "n: OFF, LOW, ESTANDAR, ALTO",
                "Aten" G_u_ac "a subgraves de viento y manejo de c" G_a_ac "mara/micr" G_o_ac "fono.\n"
                "OFF mantiene graves planos para m" G_u_ac "sica e interiores.\n"
                "LOW / ESTANDAR filtran bajo 80Hz en exterior sin adelgazar voces.\n"
                "Consejo: Usa paravientos de pelo + LOW en brisa."
            },
            [ITEM_HP_VOL] = {
                "Vol. Auriculares",
                "Nivel vivo de salida 3.5mm (0 a 15; no altera el audio grabado)",
                "Controla el volumen de auriculares 3.5mm en tiempo real (0..15).\n"
                "Solo afecta tu monitoreo - el nivel LPCM grabado no cambia.\n"
                "Ajusta en rodaje para revisar ruido de fondo y voces.\n"
                "Consejo: Combina con SONIDO REC justo debajo."
            },
            [ITEM_AUDIO_MON] = {
                "Monitor Audio",
                "Fuente auriculares: TIEMPO REAL (sin latencia) o SONIDO REC (codec)",
                "Elige la se" G_n_til "al enviada a la toma de auriculares 3.5mm.\n"
                "TIEMPO REAL elimina latencia digital al hablar t" G_u_ac " mismo.\n"
                "SONIDO REC escucha el audio digitalizado y limitado real.\n"
                "Consejo: Usa SONIDO REC para verificar LPCM 24-bit."
            },
            [ITEM_HUD_MODE] = {
                "HUD LiveView",
                "Perfil HUD de video para la pantalla activa (mant" G_e_ac "n Bot" G_o_ac "n Men" G_u_ac " >0,4s)",
                "Selecciona el perfil HUD en directo para el LCD o EVF activo:\n"
                "OFF (Lumix), CINE ARRIBA (barra 42px + expo Lumix), COMPLETO, AUDIO VU o EVF 28px.\n"
                "Limpia los iconos Panasonic superpuestos conservando AF y modo Foto.\n"
                "Consejo: Mant" G_e_ac "n tu bot" G_o_ac "n Men" G_u_ac " (>0,4 s) en LiveView para cambiar al vuelo."
            },
            [ITEM_LV_OVERLAYS] = {
                "Bot" G_o_ac "n Men" G_u_ac,
                "Bot" G_o_ac "n f" G_i_ac "sico para abrir Yi Peng OS: Q.MENU (defecto), Fn4 o Ambos",
                "Elige qu" G_e_ac " bot" G_o_ac "n f" G_i_ac "sico de la GH5S abre Yi Peng OS en LiveView:\n"
                "Q.MENU sustituye el antiguo men" G_u_ac " r" G_a_ac "pido Panasonic bajo el pulgar derecho.\n"
                "Fn4 / Papelera restaura el Q.MENU original (manteniendo Borrar en Reproducci" G_o_ac "n).\n"
                "Consejo: MENU/SET sigue 100% nativo para Formatear SD, C1-C3 y Timecode."
            },
            [ITEM_SD_LUT] = {
                "LUT SD (.YP3)",
                "Carga modular en caliente: LUT1.YP3 .. LUT4.YP3 desde SD a 60fps!",
                "Carga archivos .YP3 (2304 B) desde tarjeta SD Ranura 1 (A:\\) o 2 (B:\\).\n"
                "Convierte cualquier .cube con: python3 tools/cube_to_yp3.py Mi.cube -o LUT1.YP3\n"
                "Verifica CRC-32, inyecta en ISP a 60fps y muestra el nombre del LUT!\n"
                "Sin reflashear ni reiniciar la c" G_a_ac "mara."
            },
            [ITEM_SD_CFG] = {
                "Perfil SD (.CFG)",
                "Config modular en SD: " G_left " CARGAR o " G_right " GUARDAR A:\\YIPENG.CFG",
                "Guarda o restaura tu configuraci" G_o_ac "n Yi Peng OS en YIPENG.CFG en la SD.\n"
                "Almacena Pel" G_i_ac "cula, controles ISP, Gu" G_i_ac "as, False Color, HUD y Idioma.\n"
                "Protegido con firma 32-bit y CRC-32 (cero riesgo para EEPROM!).\n"
                "Pulsa " G_right " (sin grabar) para guardar, o " G_left " para cargar."
            },
            [ITEM_WIFI_AP] = {
                "Wi-Fi Studio / AP",
                "Estado Wi-Fi 5GHz vivo y acceso directo a Wi-Fi / Yi Peng Studio",
                "Muestra el estado del chip MT6630 802.11ac 5GHz y lanza el modo Wi-Fi.\n"
                "Pulsa " G_left " o " G_right " para abrir la conexi" G_o_ac "n Wi-Fi nativa de la GH5S.\n"
                "Usa tools/yipeng_wifi_studio.py (o Web App rootfs1 en 192.168.54.1) para\n"
                "LiveView en iPhone/PC, LUTs, r" G_a_ac "fagas Super-Res y descarga RAW!"
            },
            [ITEM_LANG] = {
                "Idioma Men" G_u_ac,
                "Idioma instant" G_a_ac "neo de men" G_u_ac " y fichas [DISP]: EN / FR / ES / DE / IT",
                "Cambia al instante el idioma de las 5 pesta" G_n_til "as y fichas [DISP].\n"
                "Incluye English, Fran" G_c_cd "ais, Espa" G_n_til "ol, Deutsch e Italiano.\n"
                "Fn4 / Papelera abre Yi Peng OS en LiveView y borra en Reproducci" G_o_ac "n!\n"
                "Tambi" G_e_ac "n seleccionable con --osd-lang o en YIPENG.CFG."
            },
        },
    },

    /* =====================================================================
     * 3: DEUTSCH
     * ===================================================================== */
    {
        .lang_name      = "Deutsch",
        .tabs           = { "1 SENSOR", "2 FARBE", "3 ASSIST", "4 AUDIO", "5 OSD" },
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
                "Live-Sensorauslesung: Open Gate 3680" G_mul "2496, 3:2, 4:3 Anamo. oder 1:1",
                "Schaltet die aktive 10-Bit 4:2:2 4K/A Sensorgeometrie live um.\n"
                "Open Gate (3680" G_mul "2496) nutzt 99,2% des gesamten IMX294-Sensors.\n"
                "3:2 (3744" G_mul "2496) f" G_u_um "r MFT-Bildkreis; 4:3 ideal f" G_u_um "r 2x Anamorphoten.\n"
                "Tipp: Open Gate mit XPan 65:24 oder 2.39:1 in Tab 3 kombinieren."
            },
            [ITEM_DUAL_ISO] = {
                "Dual Native ISO",
                "Analoger IMX294-Schaltkreis: AUTO, LOW (400/160) oder HIGH (2500/800)",
                "W" G_a_um "hlt direkt zwischen den zwei analogen Basis-ISO-Schaltkreisen.\n"
                "LOW: Basis ISO 400 in V-Log L (ISO 160 in Rec.709 / 3D-Filmen).\n"
                "HIGH: Basis ISO 2500 in V-Log L (ISO 800 in Rec.709) extrem rauscharm.\n"
                "Tipp: Manuell auf LOW oder HIGH fixieren f" G_u_um "r konstantes Korn."
            },
            [ITEM_SS_GAIN] = {
                "Verschl. / Gain",
                "Kino-Einheiten: SEC/ISO, 180" G_deg " ANGLE/ISO, SEC/dB oder ANGLE/dB",
                "Schaltet Belichtungseinheiten zwischen Foto- und Filmstandard um.\n"
                "ANGLE/ISO h" G_a_um "lt echte 180" G_deg " Dunkelsektor bei 24p, 25p und 50p.\n"
                "dB zeigt die Sensorverst" G_a_um "rkung in Broadcast-Dezibel (0 dB = Basis).\n"
                "Tipp: ANGLE/ISO f" G_u_um "r konsistente Bewegungsunsch" G_a_um "rfe nutzen."
            },
            [ITEM_LUMINANCE] = {
                "Luminanzbereich",
                "YCbCr-Wertebereich: 16-235 (64-940), 16-255 (64-1023) oder 0-255",
                "Legt den digitalen Pegelbereich f" G_u_um "r MOV und HDMI-Ausgang fest.\n"
                "16-235 (64-940 in 10-Bit) ist der legale Broadcast/Kino-Standard.\n"
                "16-255 erh" G_a_um "lt Superwei" G_sz "; 0-255 nutzt vollen 8-Bit-Bereich.\n"
                "Hinweis: In V-Log L und HLG automatisch gesperrt."
            },
            [ITEM_SILENT] = {
                "Lautlos-Modus",
                "Deaktiviert mechanischen Verschluss, AF-T" G_o_um "ne und Hilfslicht sofort",
                "Komplett lautloser Drehbetrieb: Elektronischer Verschluss + Ton/LED aus.\n"
                "Unverzichtbar f" G_u_um "r O-Ton-Dialoge, Konzerte, Theater und Dokumentarfilm.\n"
                "Wird sofort in RAM und EEPROM gespeichert ohne Lumix-Men" G_u_um ".\n"
                "Tipp: Mit Stealth REC kombinieren f" G_u_um "r null Licht und null Ton."
            },
            [ITEM_STEALTH_REC] = {
                "Stealth REC",
                "Schaltet das LCD bei Video-REC komplett schwarz (HDMI bleibt sauber)",
                "Verdunkelt das LCD sofort auf Tiefschwarz, sobald Video-REC startet.\n"
                "Stellt das normale LiveView-Bild beim Stoppen automatisch wieder her.\n"
                "Externe HDMI-Monitore erhalten weiterhin ein 100% sauberes Signal.\n"
                "Tipp: Violettes STL-Symbol im HUD zeigt Bereitschaft an."
            },
            [ITEM_FILM_STYLE] = {
                "3D Film / Stil",
                "8 Kodak & Fuji 3D-LUTs + SD Custom LUT + V-Log L, HLG & S/W",
                "Wechselt zwischen 9 Hardware-3D-LUTs (b8=15) und Venus-Stilen mit 60fps.\n"
                "Portra 400, Classic Chrome, Fuji Eterna, Classic Neg, Nostalgic Neg,\n"
                "Kodachrome 64, CineStill 800T, Kodak 2383 + eigener SD-LUT (.YP3)!\n"
                "14-Bit .RW2 RAW bleibt rein. Rad drehen startet 82% Live-Vorschau."
            },
            [ITEM_CONTRAST] = {
                "Kontrast",
                "Live Venus-ISP Kontrastkurve (-5 bis +5; in V-Log L gesperrt)",
                "Steuert die Hardware-Gradationskurve des aktiven Bildstils.\n"
                "Wird pro Bildstil separat gespeichert (-5 weich bis +5 kr" G_a_um "ftig).\n"
                "In V-Log L, HLG und Like709 automatisch auf 0 gesperrt.\n"
                "Tipp: -1 oder -2 bei Kodachrome 64 in hartem Sonnenlicht."
            },
            [ITEM_SHARPNESS] = {
                "Sch" G_a_um "rfe",
                "Venus-ISP Kantenanhebung (-5 bis +5; negativ verhindert Digital-Halos)",
                "Regelt die hochfrequente Kantenanhebung im Venus-ISP-Prozessor.\n"
                "Negative Werte (-2 bis -5) vermeiden digitale Doppelkanten (35mm-Look).\n"
                "In V-Log L, HLG und Like709 automatisch gesperrt.\n"
                "Tipp: -2 oder -3 mit Fuji/Kodak-3D-LUTs f" G_u_um "r organische Zeichnung."
            },
            [ITEM_NR] = {
                "Rauschmind. (NR)",
                "Venus-ISP Rauschfilter (-5 erh" G_a_um "lt nat" G_u_um "rliches Filmkorn und Details)",
                "Steuert die Rauschunterdr" G_u_um "ckung vor der H.264/JPEG-Kompression.\n"
                "-2 bis -5 verhindert glatte Wachshaut und erh" G_a_um "lt feine Texturen.\n"
                "In V-Log L auf 0 gesperrt f" G_u_um "r unverf" G_a_um "lschte Sensordaten.\n"
                "Tipp: -3 bei ISO 2500 liefert feines, filmisches Korn."
            },
            [ITEM_SATURATION] = {
                "S" G_a_um "ttigung",
                "Globale Venus-ISP Farbs" G_a_um "ttigung (-5 bis +5; in S/W & Log gesperrt)",
                "Skaliert die gesamte Cr/Cb-Farbintensit" G_a_um "t des gew" G_a_um "hlten Profils.\n"
                "Automatisch gesperrt in Monochrom, V-Log L, HLG und Like709.\n"
                "Unsere 3D-LUTs sch" G_u_um "tzen ges" G_a_um "ttigte Farben per Soft-Knee.\n"
                "Tipp: Auf 0 belassen f" G_u_um "r kalibrierte Portra/Fuji-Hautt" G_o_um "ne."
            },
            [ITEM_VLOG_ASSIST] = {
                "V-Log Assist",
                "Zeigt Rec.709-Vorschau-LUT auf LCD/EVF bei V-Log L (MOV bleibt flach)",
                "Wandelt flaches V-Log L im Sucher per Rec.709-LUT in normales Kontrastbild.\n"
                "Erleichtert Fokus und Hautton-Belichtung ohne Einbrennen in die Datei.\n"
                "Nur wirksam, wenn V-Log L ausgew" G_a_um "hlt ist.\n"
                "Tipp: Mit False Col VLog (Tab 3) f" G_u_um "r exakte Belichtung kombinieren."
            },
            [ITEM_CROPMASK] = {
                "Kino-Masken",
                "10 Rahmen: XPan 65:24, 2.39, 1.85, 9:16, Goldener Phi, 3" G_mul "3 & Kreuz +",
                "Zeichnet pr" G_a_um "zise Formatmasken und Hilfslinien nur auf LCD/EVF.\n"
                "Enth" G_a_um "lt XPan 65:24, 2.39:1, 1.85:1, 9:16, Goldener Phi & 3" G_mul "3 Raster.\n"
                "HDMI bleibt komplett frei f" G_u_um "r externe Recorder.\n"
                "Rad drehen startet sofort die 82% Live-Vorschau."
            },
            [ITEM_FALSE_COLOR] = {
                "False Color / S&W",
                "Echtzeit-IRE-Belichtungsanalyse (Rec.709 / V-Log L) oder S/W-Sucher",
                "Liest das Live-YUV-Luma-Bild in Echtzeit (HDMI bleibt 100% sauber!).\n"
                "False Col 709: Gr" G_u_um "n = 18%-Grau (45%), Rosa = Haut (56%), Rot = Clip.\n"
                "False Col VLog: F" G_u_um "r V-Log L kalibriert (Gr" G_u_um "n = 42%, Rosa = 52%, Rot = 78%).\n"
                "S/W-Sucher schaltet LCD/EVF f" G_u_um "r Fokus & Lichtkontrast auf Schwarzwei" G_sz "."
            },
            [ITEM_PEAKING] = {
                "Focus Peaking",
                "Hardware-Kantenhervorhebung f" G_u_um "r manuelle Kino- und Fotoobjektive",
                "Schaltet das Hardware-Focus-Peaking der Venus Engine in Echtzeit um.\n"
                "Markiert scharfe Kontrastkanten bei manuellem Fokus sofort farbig.\n"
                "Kombinierbar mit Kino-Masken und S/W-Sucher.\n"
                "Tipp: Peaking EIN + S/W-Sucher f" G_u_um "r maximale Fokus-Pr" G_a_um "zision."
            },
            [ITEM_ZEBRA] = {
                "Zebra-Muster",
                "Live-IRE-Belichtungswarnung im Sucher: OFF, ZEBRA 1 oder ZEBRA 2",
                "Schaltet die Hardware-Zebrastreifen direkt auf LCD/EVF um.\n"
                "Zebra 1 f" G_u_um "r Hautt" G_o_um "ne (55-70%), Zebra 2 als Clip-Warnung (95-100%).\n"
                "Nutzt die in der Kamera gespeicherten Zebra-Prozentwerte.\n"
                "Hinweis: V-Log L clippt bereits bei 80% IRE."
            },
            [ITEM_CONST_PREV] = {
                "Konst. Vorschau",
                "Echtzeit-Belichtungs- & Bewegungsunsch" G_a_um "rfe-Vorschau im M-Modus",
                "Zeigt Belichtung und Verschlusszeit im manuellen Modus (M) live an.\n"
                "Im dunklen Studio mit Blitzanlage auf OFF stellen f" G_u_um "r helles Sucherbild.\n"
                "F" G_u_um "r Available Light, Street und XPan auf ON lassen.\n"
                "Sofort umschaltbar ohne Men" G_u_um "wechsel."
            },
            [ITEM_LV_BOOST] = {
                "Nacht-LV-Boost",
                "Verst" G_a_um "rkt die Sucherhelligkeit bei Dunkelheit (OFF, MODE 1, MODE 2)",
                "Hebt die Sucherhelligkeit f" G_u_um "r Nacht- und Astrofotografie stark an.\n"
                "MODE 1 h" G_a_um "lt fl" G_u_um "ssige Bildrate; MODE 2 f" G_u_um "r minimales Sternenlicht.\n"
                "Nur Sucherhilfe - ver" G_a_um "ndert niemals die aufgezeichnete Belichtung.\n"
                "Tipp: Zur echten Belichtungsbeurteilung wieder auf OFF stellen."
            },
            [ITEM_LPCM] = {
                "LPCM-Bittiefe",
                "Unkomprimiertes MOV-Audio: Intern 16b, 48k 16b, 48k 24b oder XLR 96k/24b",
                "W" G_a_um "hlt das unkomprimierte Linear-PCM-Format in MOV-Containern.\n"
                "Schaltet natives 48kHz 24-Bit f" G_u_um "r 3,5mm- & Intern-Mikro ohne XLR frei!\n"
                "Mit aufgesetztem DMW-XLR1 steht zus" G_a_um "tzlich 96kHz 24-Bit bereit.\n"
                "24-Bit bietet 48 dB mehr Dynamikumfang als 16-Bit."
            },
            [ITEM_MIC_GAIN] = {
                "Mikro-Pegel",
                "Live-Vorverst" G_a_um "rker (-12 dB bis +6 dB in 1-dB-Schritten; VU unten!)",
                "Regelt den Hardware-Mikrofonvorverst" G_a_um "rker live von -12 dB bis +6 dB.\n"
                "Beobachten Sie beim Einpegeln direkt die dBFS-Pegelanzeige darunter!\n"
                "Bei Funkstrecken oder aktiven Richtmikros auf -6 bis -12 dB absenken.\n"
                "Tipp: Sprachspitzen bei ca. -12 dBFS halten, nie 0 dBFS erreichen."
            },
            [ITEM_MIC_LIMITER] = {
                "Mikro-Limiter",
                "Hardware-Spitzenbegrenzer sch" G_u_um "tzt vor pl" G_o_um "tzlichem 0-dBFS-Clipping",
                "Aktiviert den internen Peak-Limiter vor digitaler " G_u_um "bersteuerung.\n"
                "Unverzichtbar bei Dokumentarfilm, Reportage und wechselnder Lautst" G_a_um "rke.\n"
                "Nur bei externem Mischer mit eigenem Limiter ausschalten.\n"
                "Tipp: Limiter ON + 24-Bit LPCM f" G_u_um "r maximale Sicherheit."
            },
            [ITEM_WIND_CUT] = {
                "Trittschall/Wind",
                "Hochpassfilter gegen Wind- & Griffger" G_a_um "usche: OFF, LOW, STANDARD, STARK",
                "D" G_a_um "mpft tieffrequentes Windgrollen und Stativ-/Handger" G_a_um "usche.\n"
                "OFF erh" G_a_um "lt vollen Tiefbass f" G_u_um "r Musik und Innenr" G_a_um "ume.\n"
                "LOW oder STANDARD filtern Rumpeln im Freien ohne d" G_u_um "nne Stimmen.\n"
                "Tipp: Erst Fellwindschutz nutzen, dann bei Bedarf LOW."
            },
            [ITEM_HP_VOL] = {
                "Kopfh" G_o_um "rer-Laut.",
                "Live-3,5mm-Kopfh" G_o_um "rerpegel (0 bis 15; Aufnahmepegel bleibt unber" G_u_um "hrt)",
                "Steuert die Lautst" G_a_um "rke des 3,5mm-Kopfh" G_o_um "rerausgangs in Echtzeit (0..15).\n"
                "Ver" G_a_um "ndert nur das Abh" G_o_um "ren - der Aufnahmepegel bleibt konstant.\n"
                "Ideal zur schnellen Rausch- und Dialogkontrolle am Set.\n"
                "Tipp: Mit AUFN.-TON direkt darunter kombinieren."
            },
            [ITEM_AUDIO_MON] = {
                "Audio-Monitor",
                "Kopfh" G_o_um "rerquelle: ECHTZEIT (latenzfrei) oder AUFN.-TON (nach Codec)",
                "W" G_a_um "hlt das Abh" G_o_um "rsignal f" G_u_um "r die 3,5mm-Kopfh" G_o_um "rerbuchse.\n"
                "ECHTZEIT vermeidet digitale Verz" G_o_um "gerung beim eigenen Sprechen.\n"
                "AUFN.-TON gibt exakt das digitalisierte Signal inkl. Limiter wieder.\n"
                "Tipp: AUFN.-TON zur Kontrolle von 24-Bit LPCM nutzen."
            },
            [ITEM_HUD_MODE] = {
                "LiveView HUD",
                "Video-HUD-Profil f" G_u_um "r aktives Display (Men" G_u_um "taste >0,4 s halten)",
                "W" G_a_um "hlt das LiveView-HUD-Profil f" G_u_um "r das aktive LCD oder EVF:\n"
                "OFF (Lumix), KINO OBEN (42px + Lumix-Bel.), VOLL, AUDIO VU oder EVF 28px.\n"
                "Entfernt " G_u_um "berlappende Lumix-Symbole, AF und Fotomodus bleiben sauber.\n"
                "Tipp: Men" G_u_um "taste (>0,4 s) im LiveView halten wechselt das Profil sofort."
            },
            [ITEM_LV_OVERLAYS] = {
                "Men" G_u_um "taste",
                "Taste f" G_u_um "r Yi Peng OS: Q.MENU (Standard), Fn4 oder Beide",
                "W" G_a_um "hlt die physische GH5S-Taste zum " G_o_um "ffnen von Yi Peng OS im LiveView:\n"
                "Q.MENU ersetzt das alte Panasonic-Schnellmen" G_u_um " direkt unter dem Daumen.\n"
                "Fn4 / Papierkorb beh" G_a_um "lt das originale Q.MENU (L" G_o_um "schen im Play-Modus intakt).\n"
                "Tipp: MENU/SET bleibt 100% original f" G_u_um "r SD-Formatierung, C1-C3 & Timecode."
            },
            [ITEM_SD_LUT] = {
                "SD-LUT (.YP3)",
                "Modularer Hot-Loader: l" G_a_um "dt LUT1.YP3 .. LUT4.YP3 live von SD mit 60fps!",
                "L" G_a_um "dt modulare .YP3-3D-LUTs (2304 B) von SD-Karte Slot 1 (A:\\) oder 2 (B:\\).\n"
                "Konvertiere .cube per: python3 tools/cube_to_yp3.py Mein.cube -o LUT1.YP3\n"
                "Pr" G_u_um "ft CRC-32, aktiviert sofort mit 60fps und zeigt den LUT-Namen!\n"
                "Kein Reflash und kein Neustart n" G_o_um "tig."
            },
            [ITEM_SD_CFG] = {
                "SD-Profil (.CFG)",
                "Modulare SD-Konfig: " G_left " LADEN oder " G_right " SPEICHERN (A:\\YIPENG.CFG)",
                "Speichert oder l" G_a_um "dt alle Yi-Peng-OS-Einstellungen in YIPENG.CFG auf SD.\n"
                "Sichert Filmstil, ISP-Regler, Masken, False Color, HUD, Stealth & Sprache.\n"
                "Per 32-Bit-Signatur & CRC-32 gesch" G_u_um "tzt (null EEPROM-Risiko!).\n"
                "Rechts " G_right " speichert (au" G_sz "erhalb REC), Links " G_left " l" G_a_um "dt jederzeit."
            },
            [ITEM_WIFI_AP] = {
                "Wi-Fi Studio / AP",
                "Live-5GHz-Wi-Fi-Status & Direktstart f" G_u_um "r Wi-Fi / Yi Peng Studio",
                "Zeigt den Live-Status des MT6630 802.11ac 5GHz-Chips und startet Wi-Fi.\n"
                "Dr" G_u_um "cke " G_left " oder " G_right ", um den nativen GH5S-Wi-Fi-Bildschirm zu " G_o_um "ffnen.\n"
                "Nutze tools/yipeng_wifi_studio.py (oder rootfs1 Web-App auf 192.168.54.1)\n"
                "f" G_u_um "r iPhone/PC-LiveView, Film-LUTs, Super-Res-Serien & RAW-Transfer!"
            },
            [ITEM_LANG] = {
                "Men" G_u_um "sprache",
                "Sofortige Sprache f" G_u_um "r Men" G_u_um " & [DISP]-Infos: EN / FR / ES / DE / IT",
                "Schaltet alle 5 Tabs, HUD-Texte und [DISP]-Karten sofort um.\n"
                "Unterst" G_u_um "tzt English, Fran" G_c_cd "ais, Espa" G_n_til "ol, Deutsch und Italiano.\n"
                "Fn4 / Papierkorb " G_o_um "ffnet im LiveView das Men" G_u_um " und l" G_o_um "scht bei Wiedergabe!\n"
                "Auch per --osd-lang oder in YIPENG.CFG speicherbar."
            },
        },
    },

    /* =====================================================================
     * 4: ITALIANO
     * ===================================================================== */
    {
        .lang_name      = "Italiano",
        .tabs           = { "1 SENSORE", "2 COLORE", "3 ASSIST", "4 AUDIO", "5 OSD" },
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
                "Lettura sensore live: Open Gate 3680" G_mul "2496, 3:2, 4:3 Anamo. o 1:1",
                "Cambia dal vivo la geometria del sensore in 4K/A 10-bit 4:2:2.\n"
                "Open Gate (3680" G_mul "2496) legge il 99,2% del sensore multi-aspect IMX294.\n"
                "3:2 (3744" G_mul "2496) copre il cerchio MFT; 4:3 ideale per anamorfico 2x.\n"
                "Consiglio: Abbina Open Gate a XPan 65:24 o 2.39:1 nella Scheda 3."
            },
            [ITEM_DUAL_ISO] = {
                "Dual Native ISO",
                "Circuito analogico IMX294: AUTO, LOW (400/160) o HIGH (2500/800)",
                "Seleziona tra i due circuiti analogici nativi del sensore GH5S.\n"
                "LOW: base ISO 400 in V-Log L (ISO 160 in Rec.709 / Pellicole 3D).\n"
                "HIGH: base ISO 2500 in V-Log L (ISO 800 in Rec.709) a bassissimo rumore.\n"
                "Consiglio: Blocca LOW o HIGH in manuale per evitare cambi di grana."
            },
            [ITEM_SS_GAIN] = {
                "Ottur. / Guadagno",
                "Unit" G_a_gr " cinema: SEC/ISO, Angolo 180" G_deg " ANGLE/ISO, SEC/dB o ANGLE/dB",
                "Passa le unit" G_a_gr " di esposizione tra standard foto e cinema.\n"
                "ANGLE/ISO mantiene un vero angolo di 180" G_deg " tra 24p, 25p e 50p.\n"
                "La modalit" G_a_gr " dB mostra il guadagno in decibel broadcast (0 dB = base).\n"
                "Consiglio: Usa ANGLE/ISO per motion blur sempre naturale."
            },
            [ITEM_LUMINANCE] = {
                "Liv. Luminanza",
                "Intervallo digitale YCbCr: 16-235 (64-940), 16-255 (64-1023) o 0-255",
                "Imposta i livelli digitali registrati in MOV e inviati via HDMI.\n"
                "16-235 (64-940 a 10-bit) " G_e_gr " lo standard legale broadcast e cinema.\n"
                "16-255 preserva i superbianchi; 0-255 usa l'intera gamma 8-bit.\n"
                "Nota: Bloccato automaticamente in V-Log L e HLG."
            },
            [ITEM_SILENT] = {
                "Modo Silenzioso",
                "Disattiva otturatore meccanico, bip AF e luce guida con un clic",
                "Silenzio totale sul set: otturatore elettronico + altoparlante/LED spenti.\n"
                "Essenziale per dialoghi in presa diretta, concerti, teatro e docu.\n"
                "Aggiorna subito RAM ed EEPROM senza aprire il menu Lumix.\n"
                "Consiglio: Unisci a Stealth REC per zero suoni e zero luci."
            },
            [ITEM_STEALTH_REC] = {
                "Stealth REC",
                "Spegne il display LCD in nero puro durante REC (HDMI resta pulito)",
                "Oscura completamente il pannello LCD appena parte la registrazione.\n"
                "Ripristina il LiveView automaticamente appena fermi la ripresa.\n"
                "Monitor e recorder HDMI continuano a ricevere segnale 100% pulito.\n"
                "Consiglio: Mostra il badge viola STL sul HUD quando " G_e_gr " attivo."
            },
            [ITEM_FILM_STYLE] = {
                "Pellicola / Stile",
                "8 pellicole 3D LUT Kodak & Fuji + LUT SD + V-Log L, HLG e B/N",
                "Scorre 9 LUT 3D hardware 9" G_mul "9" G_mul "9 (b8=15) e profili Venus a 60fps.\n"
                "Include Portra 400, Classic Chrome, Fuji Eterna, Classic Neg, Nostalgic Neg,\n"
                "Kodachrome 64, CineStill 800T, Kodak 2383 + LUT personalizzata su SD (.YP3)!\n"
                "Il file .RW2 RAW 14-bit resta puro. La ghiera apre Anteprima 82%."
            },
            [ITEM_CONTRAST] = {
                "Contrasto",
                "Curva di contrasto Venus ISP live (-5 a +5; bloccato in V-Log L)",
                "Regola dal vivo la curva di contrasto dello stile o pellicola attiva.\n"
                "Salvato individualmente per ogni stile (-5 morbido a +5 deciso).\n"
                "Bloccato a 0 in V-Log L, HLG e Like709.\n"
                "Consiglio: Prova -1 o -2 su Kodachrome 64 sotto sole intenso."
            },
            [ITEM_SHARPNESS] = {
                "Nitidezza",
                "Dettaglio bordi Venus ISP (-5 a +5; negativo evita aloni digitali)",
                "Controlla l'accentuazione dei contorni ad alta frequenza nell'ISP.\n"
                "Valori negativi (-2..-5) eliminano gli aloni digitali per resa 35mm.\n"
                "Bloccato automaticamente in V-Log L, HLG e Like709.\n"
                "Consiglio: Imposta -2 o -3 con le LUT 3D Fuji/Kodak."
            },
            [ITEM_NR] = {
                "Rid. Rumore (NR)",
                "Filtro rumore Venus ISP (-5 preserva la grana naturale del film)",
                "Regola la riduzione rumore interna prima della codifica H.264/JPEG.\n"
                "Scendere a -2..-5 evita pelle cerosa e mantiene la texture fine.\n"
                "Bloccato a 0 in V-Log L per non alterare il sensore.\n"
                "Consiglio: -3 a ISO 2500 regala una grana fine cinematografica."
            },
            [ITEM_SATURATION] = {
                "Saturazione",
                "Guadagno cromatico globale ISP (-5 a +5; bloccato in B/N e Log)",
                "Scala l'intensit" G_a_gr " colore Cr/Cb del profilo selezionato.\n"
                "Bloccato automaticamente in Monocromo, V-Log L, HLG e Like709.\n"
                "Le nostre LUT 3D includono protezione soft-knee anti-clipping.\n"
                "Consiglio: Lascia a 0 per incarnati Portra/Fuji calibrati."
            },
            [ITEM_VLOG_ASSIST] = {
                "Assist. V-Log",
                "Applica LUT Rec.709 su LCD/EVF durante le riprese in V-Log L",
                "Normalizza il gamma piatto V-Log L nel mirino tramite LUT Rec.709.\n"
                "Aiuta fuoco manuale ed esposizione senza alterare il file MOV.\n"
                "Attivo solo quando " G_e_gr " selezionato V-Log L.\n"
                "Consiglio: Abbina a False Col VLog (Scheda 3) per incarnati perfetti."
            },
            [ITEM_CROPMASK] = {
                "Guide Cinema",
                "10 guide: XPan 65:24, Scope 2.39, 1.85, 9:16, Sez. Aurea, 3" G_mul "3 e +",
                "Disegna maschere d'aspetto e linee guida solo su LCD/EVF.\n"
                "Include XPan 65:24, 2.39:1, 1.85:1, 9:16, Sezione Aurea e Griglia 3" G_mul "3.\n"
                "Uscita HDMI mai toccata (100% pulita per recorder esterni).\n"
                "Ruotare la ghiera apre subito l'Anteprima Live 82%."
            },
            [ITEM_FALSE_COLOR] = {
                "False Color / B&N",
                "Mappa esposizione IRE live (Rec.709 o V-Log L) o Mirino B/N",
                "Legge il piano luma YUV dal vivo (uscita HDMI 100% pulita!).\n"
                "False Col 709: Verde = grigio 18% (45%), Rosa = pelle (56%), Rosso = clip.\n"
                "False Col VLog: Tarato V-Log L (Verde = 42% grigio, Rosa = 52% pelle, Rosso = 78%).\n"
                "Mirino B/N commuta LCD/EVF in bianco e nero per fuoco e luci."
            },
            [ITEM_PEAKING] = {
                "Focus Peaking",
                "Evidenziazione hardware dei bordi a fuoco per ottiche manuali",
                "Attiva o spegne il Focus Peaking hardware del Venus Engine.\n"
                "Colora i micro-contrasti a fuoco durante la messa a fuoco manuale.\n"
                "Funziona insieme alle Guide Cinema e al Mirino B/N.\n"
                "Consiglio: Peaking ON + Mirino B/N per fuoco notturno preciso."
            },
            [ITEM_ZEBRA] = {
                "Motivo Zebra",
                "Strisce di avviso esposizione IRE live: OFF, ZEBRA 1 o ZEBRA 2",
                "Alterna le strisce zebra hardware direttamente su LCD/EVF.\n"
                "Zebra 1 per incarnati (55-70%), Zebra 2 per alte luci (95-100%).\n"
                "Usa le soglie % salvate in memoria.\n"
                "Nota: In V-Log L il sensore satura all'80% IRE."
            },
            [ITEM_CONST_PREV] = {
                "Anteprima Cost.",
                "Simulazione live di tempi e diaframma in modalit" G_a_gr " foto Manuale (M)",
                "Mostra esposizione reale ed effetto mosso continuo in Manuale (M).\n"
                "Spegni (OFF) in sala pose con flash da studio per mirino luminoso.\n"
                "Attiva (ON) in luce naturale, street e formato XPan.\n"
                "Commutabile all'istante senza cambiare menu."
            },
            [ITEM_LV_BOOST] = {
                "Boost Mirino Notte",
                "Amplifica la luminosit" G_a_gr " del mirino al buio (OFF, MODE 1, MODE 2)",
                "Aumenta il guadagno del mirino per inquadrare di notte o le stelle.\n"
                "MODE 1 privilegia la fluidit" G_a_gr "; MODE 2 massimizza la visione al buio.\n"
                "Non altera mai l'esposizione registrata in RAW/video.\n"
                "Consiglio: Rimetti su OFF per valutare l'esposizione reale."
            },
            [ITEM_LPCM] = {
                "Profondit" G_a_gr " LPCM",
                "Audio MOV non compresso: Interno 16b, 48k 16b, 48k 24b o XLR 96k/24b",
                "Sceglie il formato Linear PCM registrato nei contenitori MOV.\n"
                "Sblocca il 48kHz 24-bit nativo su jack 3,5mm e mic interno senza XLR1!\n"
                "Attiva automaticamente 96kHz 24-bit collegando l'adattatore DMW-XLR1.\n"
                "Il 24-bit offre +48 dB di gamma dinamica extra."
            },
            [ITEM_MIC_GAIN] = {
                "Guadagno Mic",
                "Preamp microfonico live (-12 dB a +6 dB a passi 1 dB; guarda il VU!)",
                "Regola il preamplificatore microfonico da -12 dB a +6 dB (0 dB = 12).\n"
                "Controlla il VU-meter stereo dBFS qui sotto mentre regoli il livello!\n"
                "Abbassa a -6..-12 dB con radiomicrofoni o shotgun alimentati.\n"
                "Consiglio: Mantieni i picchi voce a -12 dBFS senza toccare 0 dBFS."
            },
            [ITEM_MIC_LIMITER] = {
                "Limitatore Mic",
                "Limitatore di picco hardware contro saturazioni improvvise a 0 dBFS",
                "Inserisce il limitatore interno prima del clipping digitale 0 dBFS.\n"
                "Fondamentale in documentari, eventi e audio live imprevedibile.\n"
                "Spegni solo se usi un mixer esterno gi" G_a_gr " limitato.\n"
                "Consiglio: Limitatore ON + LPCM 24-bit = audio sicuro."
            },
            [ITEM_WIND_CUT] = {
                "Taglia-Bassi/Vento",
                "Filtro passa-alto contro vento e rumori: OFF, LOW, STANDARD o ALTO",
                "Attenua le basse frequenze da vento e maneggiamento.\n"
                "OFF mantiene i sub-bassi pieni per musica e interni.\n"
                "LOW / STANDARD filtrano sotto 80Hz all'aperto senza svuotare le voci.\n"
                "Consiglio: Usa antivento in pelo + LOW con brezza leggera."
            },
            [ITEM_HP_VOL] = {
                "Volume Cuffie",
                "Livello ascolto cuffie 3,5mm live (0 a 15; non altera l'audio REC)",
                "Controlla il volume dell'uscita cuffie 3,5mm in tempo reale (0..15).\n"
                "Modifica solo il tuo ascolto - il livello LPCM registrato resta fisso.\n"
                "Regola sul set per controllare fruscio e chiarezza dialoghi.\n"
                "Consiglio: Abbina ad AUDIO REC proprio qui sotto."
            },
            [ITEM_AUDIO_MON] = {
                "Monitor Audio",
                "Sorgente cuffie: TEMPO REALE (zero latenza) o AUDIO REC (post-codec)",
                "Seleziona il segnale inviato all'uscita cuffie da 3,5mm.\n"
                "TEMPO REALE elimina la latenza digitale quando parli al microfono.\n"
                "AUDIO REC fa ascoltare il flusso digitalizzato e limitato reale.\n"
                "Consiglio: Usa AUDIO REC per verificare il LPCM 24-bit."
            },
            [ITEM_HUD_MODE] = {
                "HUD LiveView",
                "Profilo HUD video per lo schermo attivo (tieni premuto Tasto Menu >0,4s)",
                "Seleziona il profilo HUD LiveView per lo schermo LCD o EVF attivo:\n"
                "OFF (Lumix), CINEMA ALTO (42px + expo Lumix), TUTTO, AUDIO VU o EVF 28px.\n"
                "Elimina le icone Panasonic sovrapposte mantenendo AF e modo Foto puliti.\n"
                "Consiglio: Tieni premuto Tasto Menu (>0,4 s) in LiveView per cambiare al volo."
            },
            [ITEM_LV_OVERLAYS] = {
                "Tasto Menu",
                "Tasto fisico per aprire Yi Peng OS: Q.MENU (predefinito), Fn4 o Entrambi",
                "Sceglie quale tasto fisico della GH5S apre Yi Peng OS in LiveView:\n"
                "Q.MENU sostituisce il vecchio menu rapido Panasonic sotto il pollice destro.\n"
                "Fn4 / Cestino ripristina il Q.MENU nativo (mantenendo Elimina in Play).\n"
                "Consiglio: MENU/SET resta 100% nativo per Formattare SD, C1-C3 e Timecode."
            },
            [ITEM_SD_LUT] = {
                "LUT SD (.YP3)",
                "Caricatore modulare: carica LUT1.YP3 .. LUT4.YP3 da SD a 60fps!",
                "Carica a caldo file .YP3 (2304 B) da scheda SD Slot 1 (A:\\) o 2 (B:\\).\n"
                "Converti ogni .cube con: python3 tools/cube_to_yp3.py Mio.cube -o LUT1.YP3\n"
                "Verifica CRC-32, inietta nell'ISP a 60fps e mostra il nome del LUT!\n"
                "Zero reflash e zero riavvio."
            },
            [ITEM_SD_CFG] = {
                "Profilo SD (.CFG)",
                "Config modulare su SD: " G_left " CARICA o " G_right " SALVA A:\\YIPENG.CFG",
                "Salva o ripristina tutte le impostazioni Yi Peng OS in YIPENG.CFG su SD.\n"
                "Include Pellicola, cursori ISP, Guide, False Color, HUD, Stealth e Lingua.\n"
                "Protetto da firma 32-bit e CRC-32 (zero rischio per la EEPROM!).\n"
                "Premi " G_right " (fuori REC) per salvare, o " G_left " per ricaricare."
            },
            [ITEM_WIFI_AP] = {
                "Wi-Fi Studio / AP",
                "Stato Wi-Fi 5GHz live e avvio rapido per Wi-Fi / Yi Peng Studio",
                "Mostra lo stato live del chip MT6630 802.11ac 5GHz e avvia il Wi-Fi.\n"
                "Premi " G_left " o " G_right " per aprire la schermata Wi-Fi nativa della GH5S.\n"
                "Usa tools/yipeng_wifi_studio.py (o Web App rootfs1 su 192.168.54.1) per\n"
                "LiveView su iPhone/PC, LUT, raffiche Super-Res e scarico RAW!"
            },
            [ITEM_LANG] = {
                "Lingua Menu",
                "Lingua istantanea per menu e schede [DISP]: EN / FR / ES / DE / IT",
                "Cambia all'istante la lingua delle 5 schede e delle info [DISP].\n"
                "Include English, Fran" G_c_cd "ais, Espa" G_n_til "ol, Deutsch e Italiano.\n"
                "Fn4 / Cestino apre Yi Peng OS in LiveView ed elimina in Riproduzione!\n"
                "Impostabile anche con --osd-lang o salvabile in YIPENG.CFG."
            },
        },
    },
};

#endif /* YIPENG_OSD_LANG_H */

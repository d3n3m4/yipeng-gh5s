/*
 * Yi Peng Cinema OS v6.2 — ARRI MVF-2 True 3.2" Scale (72px Uniform Grid), Mineral Domain Palette,
 * Cockpit 2x4 & Finger #0 Capacitive Touch for Lumix DC-GH5S (V2.5)
 *
 * Linked at 0x06AA6000 (postboot3 128 KiB) with Noto Sans AA fonts & UI_LANGS in 0x06ACA800 (postboot4).
 * Fixed 20-byte entry vector table at 0x06AA6000:
 *   +0x00 (0x06AA6000): b.w osd_gfx_hook_impl   (hooked at 0x062DE8C8, AVIO_PLANE_SetGfxDisplaySource)
 *   +0x04 (0x06AA6004): b.w osd_key_hook_impl   (hooked at 0x0608B904, Task 240 UI msg dispatcher)
 *   +0x08 (0x06AA6008): b.w osd_flip_entry      (hooked at 0x062DE844, AVIO_PLANE_ChangeGfxDisplayAddress)
 *   +0x0C (0x06AA600C): b.w osd_param_hook_impl (hooked at 0x062DE63C, AVIO_PLANE_SetGfxDisplayParam)
 *   +0x10 (0x06AA6010): b.w osd_flip2_entry     (hooked at 0x062DEBFE, AVIO_PLANE_ChangeGfxDisplayAddress2)
 *
 * v6.2 Architecture ("ARRI MVF-2 True 3.2\" Scale — 600px Exact: 56 + 12 + 432 + 12 + 76 + 12"):
 *   - Unified 72px (5.41mm) row height across ALL 5 list tabs including 4 AUDIO (4x72 + 12 + 132 VU = 432)
 *   - Center column rule aligned on Cockpit axis x=444 (432px label | 444px control) -> 100% FONT_LG (32px)
 *   - 56px FONT_MD (26px) header tabs + 76px FONT_MD live INFO bar with big DISP/EXIT touch buttons
 *   - Proven Finger #0 Capacitive Touch (0x0862252C, EVF-guarded) with 16.7mm thumb zones & swipe scroll
 *   - HDMI output (output != 0) NEVER touched (100% clean HDMI); Photo Mode (0x1001) kept 100% clean
 */

#include <stdint.h>
#include "fonts_noto.h"
#include "osd_lang.h"
#include "osd_raw_rec.h"
#include "osd_wifi_bridge.h"

/* -------------------------------------------------------------------------
 * Verified GH5S V2.5 EEPROM / RAM State Addresses
 * ------------------------------------------------------------------------- */
#define ADDR_EEP_BURST_RATE     0x05FCF004u  /* u8:  EEPROM Burst Rate (7=H, 6=M, 2=L, 1=SH) */
#define ADDR_EEP_LUMINANCE      0x05FCF220u  /* u8:  0=0-255(0-1023), 1=16-235(64-940), 2=16-255(64-1023) */
#define ADDR_EEP_ASPECT_RATIO   0x05FCF0D0u  /* u16: 0x0100=4:3, 0x0200=3:2, 0x0300=16:9(OG), 0x0400=1:1 */
#define ADDR_EEP_CONST_PREVIEW  0x05FCF0DCu  /* u32: bit 31 = Constant Preview (0=OFF, 1=ON) */
#define ADDR_EEP_CUST_BITS      0x05FCF0E0u  /* u32: bit 27 = Focus Peaking, bit 28 = Mic Limiter */
#define ADDR_EEP_SILENT_MODE    0x05FCF0FCu  /* u8:  0=OFF, 1=ON (RAM mirror 0x0837353C) */
#define ADDR_EEP_LV_BOOST       0x05FCF0FDu  /* u8:  0=OFF, 1=MODE 1, 2=MODE 2 */
#define ADDR_EEP_WIND_CUT       0x05FCF0FEu  /* u8:  0=OFF, 1=LOW, 2=STANDARD, 3=HIGH */
#define ADDR_EEP_ZEBRA          0x05FCF210u  /* u8:  0=OFF, 1=ZEBRA 1, 2=ZEBRA 2 */
#define ADDR_EEP_AUDIO_MON      0x05FCF222u  /* u8:  1=REALTIME, 2=REC SOUND */
#define ADDR_EEP_MIC_GAIN       0x05FCF224u  /* u8:  0..18 (-12 dB .. +6 dB, 12 = 0 dB) */
#define ADDR_EEP_XLR_SETTING    0x05FCF25Cu  /* u8:  0=Int 16b, 1=48k/16b, 2=48k/24b, 3=96k/24b */
#define ADDR_EEP_VLOG_ASSIST    0x05FCF2A2u  /* u8:  0=OFF, 1=LUT Rec.709 ON */
#define ADDR_EEP_DUAL_ISO       0x05FCF2E9u  /* u8:  0=AUTO, 1=LOW (400/160), 2=HIGH (2500/800) */
#define ADDR_EEP_SS_GAIN        0x05FCF313u  /* u8:  0=SEC/ISO, 1=ANGLE/ISO, 2=SEC/dB, 3=ANGLE/dB */
#define ADDR_EEP_MONO_LV        0x05FCF31Fu  /* u8:  0=OFF, 1=B&W Finder ON */
#define ADDR_EEP_HP_VOL         0x05FCF474u  /* u8:  0..15 (RAM mirror 0x083738B4) */
#define ADDR_CCD_TEMP_K         0x05FC9222u  /* u16: [0x05FC9000+546] smoothed IMX294 thermistor (Kelvin) */
#define ADDR_BODY_TEMP_K        0x05FC9226u  /* u16: [0x05FC9000+550] smoothed body/overheat thermistor (Kelvin) */

#define ADDR_WIFI_INIT_GUARD    0x0819FE68u  /* u32: mode_struct+0x18 (0 before postboot5 net init, 1 after) */
#define ADDR_NETMW_INIT_FLAG    0x0B1544F8u  /* u32: postboot5 0x07775A1E (app_net_is_init) */
#define ADDR_WIFI_STATE         0x0B154C74u  /* u32: postboot5 0x0777BE78 (app_net_is_wifi_active, 1=ON) */
#define ADDR_UI_SCREEN_ID       0x08196D68u  /* u16: 0x1001=LiveView, 0x2xxx=MovieLV, 0x3xxx=Play */
#define ADDR_VU_LEVEL_L         0x0819949Cu  /* u32: live smoothed VU bar L (0..16) */
#define ADDR_VU_LEVEL_R         0x081994A0u  /* u32: live smoothed VU bar R (0..16) */
#define ADDR_HELD_KEYS_W0       0x0819FC1Cu  /* u32: [0x0819FBE8+0x34] live injected held-key bitmask */
#define ADDR_STILL_CAP_BASE     0x081A270Cu  /* struct: +0x0A(u16)/+0x0E(u16 b8)/+0x14/+0x18/+0x20(u32) busy */
#define ADDR_STILL_SHOT_SEQ     0x081AC706u  /* u16: [0x081AC704+2] monotonic Still shot seq (0..254) */
#define ADDR_VOU0_GFX_FB        0x081B9534u  /* u32: active LCD OSD frontbuffer ([0x081B952C + 0x08]) */
#define ADDR_VOU0_GFX_STRIDE    0x081B9544u  /* u32: active LCD OSD stride 5120 ([0x081B952C + 0x18]) */
#define ADDR_VOU0_GFX_W         0x081B9548u  /* u32: 900 */
#define ADDR_VOU0_GFX_H         0x081B954Cu  /* u32: 600 */
#define ADDR_VOU0_GFX_DIRTY     0x081BB344u  /* u32: [0x081B93DC + 0x1F68] 1 while flip awaits VSync */
#define ADDR_VOU0_LCD_VIS       0x0819D6DCu  /* u8:  ROM 0x0633104E latched VOU0 LCD/EVF vis mask (b7=en,b4=P2,b5=P3) */
#define ADDR_VOU0_PIC_PLANE2    0x082D46FCu  /* 80B: live VOU0 LCD/EVF PicSrc (selPlane=2) */
#define ADDR_VOU0_PIC_PLANE3    0x082D474Cu  /* 80B: live VOU0 LCD/EVF PicSrc (selPlane=3) */
#define ADDR_ISP_HD10_W         0x099C2C6Au  /* u16: live linear 10-bit ISP LV width (e.g. 864) */
#define ADDR_ISP_HD10_H         0x099C2C6Cu  /* u16: live linear 10-bit ISP LV height (e.g. 576) */
#define ADDR_ISP_HD10_PA        0x099C2C8Cu  /* u32: live linear 10-bit ISP LV Pool #1 ring PA */
#define ADDR_ISP_HD10_SZ        0x099C2C90u  /* u32: live linear 10-bit ISP LV buffer bytes (e.g. 0xA2000) */
#define ADDR_ISP_HD10_ST        0x099C2C94u  /* u32: live linear 10-bit ISP LV stride (e.g. 1152 = 864/6*8) */
#define ADDR_DRIVE_STATE_W      0x08361B50u  /* u32: [0x08361B20+0x30] bits[7:4] = Drive Dial (0=Burst,2=Single) */
#define ADDR_PHYS_HELD_W0       0x08361B74u  /* u32: ROM 0x062824D2 live physical held-key bitmask W0 */
#define ADDR_PLAYBACK_SUBSTATE  0x08361BDBu  /* u8:  2 while in Playback mode */
#define ADDR_IS_CREATIVE_VIDEO  0x081ACE10u  /* ROM 0x061F76BA: ([+1] | [+2]) != 0 in Video/RecArea mode */
#define ADDR_MODE_SW_BUSY       0x0819F5BCu  /* u8:  1 while Mode Dial switch is in progress (ROM 0x0638AC60) */
#define ADDR_PIPE_MODE          0x0861E78Cu  /* u8:  [0x0861E684+0x108] 1=Still LV, 2=Movie LV, 0=transition */
#define ADDR_EXP_MODE           0x0836FFD8u  /* u8:  exposure sub-mode (11=P,16=A,17=S,18=M, shared Photo/Video) */
#define ADDR_STILL_QUAL         0x0836FFE0u  /* u8:  [0x0836FB40+0x4A0] 1=Fine, 2=Std, 3=RAW+Fine, 4=RAW+Std, 5=RAW */
#define ADDR_PHOTO_STYLE_UI     0x08370014u  /* u8:  [0x0836FB40+0x4D4] live shooting UI Photo Style ID */
#define ADDR_ISP_CONTRAST       0x08370015u  /* u8:  [+0x4D5] param #0: 0..10 (5 = 0 neutral) */
#define ADDR_ISP_SHARPNESS      0x08370016u  /* u8:  [+0x4D6] param #1: 0..10 (5 = 0 neutral) */
#define ADDR_ISP_SATURATION     0x08370017u  /* u8:  [+0x4D7] param #2: 0..10 (5 = 0 neutral) */
#define ADDR_ISP_NR             0x08370018u  /* u8:  [+0x4D8] param #3: 0..10 (5 = 0 neutral) */
#define ADDR_PHOTO_STYLE_CUR    0x0837001Eu  /* u8:  [+0x4DE] live shooting Effective Photo Style ID */
#define ADDR_TONE_MOD_FLAG      0x08370026u  /* u8:  [+0x4E6] non-default tone parameter flag */
#define ADDR_CAP_LOCKOUT        0x08370034u  /* u8:  [0x0836FB40+0x4F4] ROM 0x062C2052 capture lockout */

#define ISP_PARAM_CONTRAST      0u
#define ISP_PARAM_SHARPNESS     1u
#define ISP_PARAM_SATURATION    2u
#define ISP_PARAM_NR            3u

#define ADDR_AF_MODE            0x08370BFDu  /* u8:  [0x08370B40+0xBD] live AF mode (1=AFS, 5=AFF, 8=AFC) */
#define ADDR_WB_K_TABLE         0x08370C26u  /* u16[4]: [0x0836FB40+0x10E6] live K1..K4 Kelvin values */
#define ADDR_WB_K_SLOT          0x08370F8Eu  /* u8:  active K1..K4 slot index (0..3) */
#define ADDR_EEP_AF_STILL       0x05FCF439u  /* u8:  EEPROM Still AF mode */
#define ADDR_EEP_PEAK_LVL       0x05FCF471u  /* u8:  0=OFF, 1=LOW, 2=HIGH (SetCamProp #10) */
#define ADDR_EEP_WB_MODE        0x05FCF4D0u  /* u8:  EEPROM WB mode (SetCamProp #18, table 0x08187DF8) */
#define ADDR_EEP_WB_MOVIE       0x05FCF4D3u  /* u8:  EEPROM Creative Video WB mode when separated */
#define ADDR_RAM_SEP_VID_WB     0x083727F4u  /* u8:  1 when Creative Video WB is separated from Still */
#define ADDR_RAM_CUST_BITS      0x08373520u  /* u32: RAM mirror of ADDR_EEP_CUST_BITS (bits 26..28) */
#define ADDR_RAM_BURST_RATE     0x08373444u  /* u8:  RAM mirror of Burst Rate (7=H, 6=M, 2=L, 1=SH) */
#define ADDR_RAM_AF_EFF0        0x08373878u  /* u8:  resolved AF sub-mode 0 */
#define ADDR_RAM_AF_MIRROR      0x08373879u  /* u8:  RAM mirror of AF mode (10 for AFC) */
#define ADDR_RAM_AF_EFF1        0x0837387Au  /* u8:  resolved AF sub-mode 1 */
#define ADDR_RAM_PEAK_LVL       0x083738B1u  /* u8:  RAM mirror of Focus Peaking level (0..2) */
#define ADDR_WB_MODE            0x08373910u  /* u8:  [0x0836FB40+0x3DD0] live WB mode (0=AWB,10..13=K1..4,19/20=AWBc/w) */
#define ADDR_RAM_WB_SUB1        0x08373911u  /* u8:  RAM mirror of Still WB mode */

#define ADDR_RAM_SILENT_MIRROR  0x0837353Cu  /* u8:  RAM mirror of Silent Mode */
#define ADDR_RAM_XLR_EFF_FMT    0x0837369Cu  /* u8:  >0 only when physical DMW-XLR1 is attached */
#define ADDR_RAM_A4K_MODE       0x083736A1u  /* u8:  Anamorphic (4:3) enum: 0=OFF, 11..14=10b LongG, 15..18=10b ALL-I */
#define ADDR_RAM_A4K_QUAL       0x08373766u  /* u16: live 4K Anamorphic Rec Quality mirror */
#define ADDR_RAM_HP_VOL_MIRROR  0x083738B4u  /* u8:  RAM mirror of Headphone Volume */
#define ADDR_RAM_CONTAINER      0x08373512u  /* u8:  0=AVCHD, 5=MP4-AAC, 6=MOV, 7=MP4-LPCM */
#define ADDR_RAM_ASPECT_MIRROR  0x08373510u  /* u16: live RAM mirror of ADDR_EEP_ASPECT_RATIO */
#define ADDR_MOVIE_REC_STATE    0x0819FE7Cu  /* u32: [0x0819FE50+0x2C] 4/6/8=REC, 3/5=Standby, 0/1=Off (ROM 0x062CDE08) */
#define ADDR_LUT_SLOT27_DESC    0x069C89ECu  /* u32: master_tbl[27].desc_ptr (Portrait dynamic bank!) */

#define ADDR_G_ACTIVE_A4K_W     0x06AA1000u  /* u32: active 4K/A width */
#define ADDR_G_CONFIG_FLAGS     0x06AA1004u  /* u32: [8:19]=longg_M, [20:31]=alli_M, bit5=open_gate */
#define ADDR_G_PHOTO_RAW_WH     0x06AA1008u  /* u32: (H<<16)|W or 0xFFFFFFFF */
#define ADDR_G_ISP_ORGANIC      0x06AA100Cu  /* u32: 0=Stock, 1=Organic(0-Sharp), 2=Pure(0-Sharp+0-NR) */
#define ADDR_G_ISP_ORGANIC_UNC  0x86AA100Cu  /* u32: uncached DMA/SMP mirror of ADDR_G_ISP_ORGANIC */
#define ADDR_FILM_BANK_TBL      0x06AA3080u  /* 9 x u32: ROM & SD 3D LUT descriptor VAs */
#define ADDR_CUSTOM_LUT_BASE    0x06AA5500u  /* 2,284B (0x8EC): hot-reloadable SD Custom 3D LUT */
#define ADDR_G_OSD_CTRL         0x86AA5F00u  /* 256B uncached shared control & telemetry block */
#define ADDR_OSD_INIT_LANG      0x86AA5FF8u  /* u32: uncached boot language index (0..4) */
#define ADDR_OSD_HIST           0x86AC7C00u  /* 512B uncached 8s stereo VU history & REC timer block */

/* -------------------------------------------------------------------------
 * Verified Thumb-1/2 Entry Points in `program` (bit 0 = 1)
 * ------------------------------------------------------------------------- */
#define FN_STOCK_UI_DISPATCH    0x0608B559u  /* stock Task 240 ui_msg_dispatch(msg) */
#define FN_FS_READ              0x06151A01u  /* fs_read(fh, buf, 0, size, 0, io_stat) */
#define FN_FS_WRITE             0x06151B2Du  /* fs_write(fh, buf, 0, size, 0, io_stat) */
#define FN_FS_MOUNT_REL         0x06158BBDu  /* fs_mount_token_release(tok) */
#define FN_FS_CLOSE             0x0615C5C3u  /* fs_close(fh, 0) */
#define FN_FS_OPEN              0x06161B9Du  /* fs_open(vol, &fh, subpath, mode_flags) */
#define FN_HEADPHONE_SET_VOL    0x061B12CDu  /* SetHeadphoneVolume(u32 vol_0_15) */
#define FN_LV_NOTIFY            0x061B2DFFu  /* WakeLiveViewIspPipeline() (ROM 0x06444ECC / 0x06445DAA) */
#define FN_QMENU_QUAL_NOTIFY    0x061B2F61u  /* NotifyMovieQualChanged(1) (ROM 0x064402D2 -> 0x061B2F60) */
#define FN_UI_REFRESH_1         0x06274B25u  /* NotifyUiStateChanged() */
#define FN_EXEC_FN_FUNC         0x06276927u  /* ExecuteFnFunction(u32 fn_func_id) — 0x35 = native Wi-Fi -> OpenScreen(0x36,0) */
#define FN_SIM_DRIVE_DIAL       0x0627BA65u  /* SimDriveDial(u32 drive_code, u32 sub_idx) */
#define FN_INJECT_KEY_W0        0x0627BD2Du  /* InjectKeyW0(u32 key_mask, u32 kind: 0=press,2=rel,3=rep) */
#define FN_REMOTE_SHTR_START    0x06283449u  /* StartContinuousShutterHold() (timer 282 + 0x200) */
#define FN_REMOTE_SHTR_STOP     0x06283473u  /* StopContinuousShutterHold()  (timer 282 + 0x100|0x200) */
#define FN_SET_CONST_PREVIEW    0x062B6783u  /* SetConstantPreview(u32 0_or_1) */
#define FN_SET_LV_BOOST         0x062B679Fu  /* SetLiveViewBoost(u32 0..2) */
#define FN_ISP_REFRESH_NOTIFY   0x062D28D1u  /* NotifyIspStateRefresh() ([+0x4C4]=1 -> 0x062D2858) */
#define FN_UI_REFRESH_2         0x062D28E5u  /* RefreshLiveViewIcons() */
#define FN_FS_PARSE_PATH        0x062E43A9u  /* fs_parse_path(path, &vol, &subpath, &drive) */
#define FN_FS_PREP_MOUNT        0x062E4479u  /* fs_prep_mount(drive, &tok, subpath) */
#define FN_AF_RESOLVE_SUB2      0x062B6E5Du  /* ResolveAfSubMode2(af, mirror, slot, eff1) -> u32 */
#define FN_AF_RESOLVE_SUB1      0x062B6EC3u  /* ResolveAfSubMode1(af) -> u32 */
#define FN_APPLY_WB_MODE        0x0634A0F3u  /* ApplyLiveWhiteBalance(u32 is_sep_movie_wb) */
#define FN_RECALC_SETTINGS      0x06352989u  /* RecalculateDependentSettings() */
#define FN_SET_LUMINANCE        0x0635638Fu  /* SetLuminanceLevel(u32 0=Full, 1=Legal, 2=Superwhite) -> 0x05FCF220 / 0x08373660 */
#define FN_SET_BURST_RATE       0x06355B45u  /* SetBurstRate(u32 rate_id: 7=H, 6=M, 2=L, 1=SH) */
#define FN_SET_PEAKING          0x0635627Fu  /* SetFocusPeaking(u32 0_or_1) */
#define FN_SET_MIC_LIMITER      0x063562FDu  /* SetMicLimiter(u32 0_or_1) */
#define FN_SET_AUDIO_MON        0x06356447u  /* SetSoundOutput(u32 1_or_2) */
#define FN_SET_WIND_CUT         0x06356CCDu  /* SetWindNoiseCanceller(u32 0..3) */
#define FN_SET_VLOG_ASSIST      0x06356E9Fu  /* SetVLogViewAssist(u32 0_or_1) */
#define FN_SET_ZEBRA            0x06357169u  /* SetZebraPattern(u32 0..2) */
#define FN_SET_ANAMORPHIC_4K    0x06357295u  /* SetAnamorphic4kMode(u32 enum_0_18) (ROM 0x06357294 -> 0x05FCF261) */
#define FN_SET_XLR_SETTING      0x06357419u  /* SetXlrLpcmSetting(u8 0..3) */
#define FN_SET_DUAL_ISO         0x0635764Bu  /* SetDualNativeIso(u32 0..2) */
#define FN_SET_MIC_GAIN         0x06357A09u  /* SetMicPreampGain(u32 0..18) */
#define FN_SET_SS_GAIN          0x0635A5C1u  /* SetSsGainOperation(u32 0..3) */
#define FN_SET_MONO_LV          0x0635A67Fu  /* SetMonochromeLiveView(u32 0_or_1) */
#define FN_GET_MOVIE_QUAL       0x062B7507u  /* u16 GetMovieRecQuality(u32 arg0=0) (ROM 0x062B7506) */
#define FN_CLEAR_MOVIE_VFR      0x062B8445u  /* SyncMovieVfrFlags(u32 is_vfr) (ROM 0x063055FC -> 0x062B8444) */
#define FN_MOVIE_QUAL_SYNC      0x062CC227u  /* SyncMovieRecQualPipeline(u32 1, u32 1) (ROM 0x062CC226) */
#define FN_MOVIE_QUAL_PRESYNC   0x062CC263u  /* u32 PreSyncMovieRecQual(void) (ROM 0x062CC262) */
#define FN_AVIO_SET_VISIBILITY  0x06331385u  /* u32 AVIO_PLANE_SetVisibility(u32 out, u32 slot, u32 mask, u32 cb) */
#define FN_AVIO_VIS_NOOP_CB     0x06156395u  /* Panasonic stock sentinel no-op callback for AVIO_PLANE_SetVisibility */
#define FN_SET_STILL_QUAL       0x06352A49u  /* SetPictureQuality(u32 qual, u32 write_eep=1) (ROM 0x06352A48) */
#define FN_SET_ASPECT_RATIO     0x0638AC3Fu  /* SetAspectRatio(u32 exp_mode, u32 ar_u16) -> RAM+EEP+LV */
#define FN_SET_MOVIE_QUAL       0x0638B2DDu  /* SetMovieRecQuality(u32 qual_code) -> RAM+EEP+LV (ROM 0x0638B2DC) */
#define FN_CAM_PROP_SYNC8       0x06395D89u  /* NotifyCamPropChanged(8) */
#define FN_CHECK_TONE_MOD       0x063BBE43u  /* CheckPhotoStyleToneModified(u32 exp_mode) -> u32 */
#define FN_SET_PHOTO_STYLE_PARAM 0x063BC21Du /* SetPhotoStyleParam(u32 ui_st, u32 idx_0_6, u32 val_0_10) */
#define FN_FREE_KEY_POOL        0x063BF42Du  /* free_msg_pool(6, payload) */
#define FN_APPLY_PHOTO_STYLE    0x06444C25u  /* ApplyLivePhotoStyle(u32 ui_st) (0x063BC10C+0x062B6354+Mono) */

/* -------------------------------------------------------------------------
 * Control Flags & Constants
 * ------------------------------------------------------------------------- */
#define OSD_MAGIC               0x59503530u  /* "YP50" (v5.0: True False Color + Waveform + WB + Clean Preview) */
#define CFG_FILE_MAGIC          0x47464359u  /* "YCFG" */
#define YP3_FILE_MAGIC          0x4C335059u  /* "YP3L" */
#define TAB_BAR_ROW             0xFFFFu      /* Focus on top 5-tab bar (L/R switches pages) */
#define PREV_STRIP_H            104          /* Compact 104px (82.7% naked image!) FONT_LG Live-Preview bar */
#define PREV_CLEAR_SENTINEL     0x00050A00u  /* Alpha=0 (100% invisible) sentinel detecting stock GUI redraws */

/* Menu Hardware Trigger Modes (Tab 5 Row 2, default = Fn4) */
#define TRIG_QMENU              0u  /* Q.MENU opens/closes Yi Peng OS */
#define TRIG_FN4                1u  /* Fn4 / Delete opens/closes (restores stock Q.MENU) */
#define TRIG_BOTH               2u  /* Both Q.MENU and Fn4 open/close */
#define TRIG_COUNT              3u

#define FLAG_HUD_ENABLED        (1u << 0)
#define FLAG_MENU_OPEN          (1u << 1)
#define FLAG_REC_FRAME          (1u << 2)
#define FLAG_VU_ENABLED         (1u << 3)
#define FLAG_HUD_LARGE          (1u << 4)
#define FLAG_KEY_INTERCEPT      (1u << 5)
#define FLAG_NEED_LUT_SYNC      (1u << 6)
#define FLAG_LIVE_PREVIEW       (1u << 7)    /* Unobstructed 86% naked Live-Preview strip */
#define FLAG_STEALTH_REC        (1u << 8)    /* Pure black LCD during REC (HDMI clean) */
#define FLAG_LANG_SHIFT         9u           /* bits [11:9]: 0=EN, 1=FR, 2=ES, 3=DE, 4=IT */
#define FLAG_LANG_MASK          (7u << FLAG_LANG_SHIFT)
#define FLAG_INFO_OPEN          (1u << 12)   /* Magic Lantern [DISP] Technical Info Card */
#define FLAG_USER_PERSO         (1u << 13)   /* Operator Profile: 0=PUBLIC, 1=PERSONAL */

/* Cinema, Open Gate & M43 Overscan Frame Guides (19 modes; appended so saved YIPENG.CFG keeps meaning) */
#define MASK_OFF                0u
#define MASK_XPAN_65_24         1u
#define MASK_239_BLACK          2u
#define MASK_239_LINES          3u
#define MASK_239_PLUS_9_16      4u
#define MASK_185_FLAT           5u
#define MASK_9_16_VERT          6u
#define MASK_GOLDEN_PHI         7u
#define MASK_GRID_3X3           8u
#define MASK_CENTER_CROSS       9u
#define MASK_16_9               10u  /* OG 16:9 full-width delivery lines inside 3:2 / Open Gate */
#define MASK_4_5_VERT           11u  /* 4:5 portrait social cut */
#define MASK_ANA_20X            12u  /* 2.0x Anamorphic -> 2.39:1 desqueeze target */
#define MASK_ANA_15X            13u  /* 1.5x Anamorphic -> 2.39:1 desqueeze target */
#define MASK_ANA_133X           14u  /* 1.33x Anamorphic -> 2.39:1 desqueeze target */
#define MASK_OG_4_3             15u  /* OG 4:3 full-height extraction inside 3:2 / Open Gate */
#define MASK_M43_3_2            16u  /* M43 3:2 stock sensor-FOV overscan box (3840x2560 inside OG) */
#define MASK_M43_4_3            17u  /* M43 4:3 4-sided safe overscan box (3413x2560 inside OG) */
#define MASK_M43_16_9           18u  /* M43 16:9 stock UHD 4K sensor-FOV overscan box (3840x2160 inside OG) */
#define MASK_COUNT              19u

/* Hardware YUV False Color / B&W Viewfinder Modes */
#define FC_OFF                  0u
#define FC_VLOG_L               1u
#define FC_REC709               2u
#define FC_MONO_BW              3u
#define FC_SPECTRUM             4u
#define FC_COUNT                5u

static inline int is_fc_overlay_mode(uint8_t m) {
    return (m == FC_VLOG_L || m == FC_REC709 || m == FC_SPECTRUM);
}

/* Real-Time 60fps YUV Luma Waveform & Spotmeter Modes */
#define WF_OFF                  0u
#define WF_BR                   1u
#define WF_BL                   2u
#define WF_SPOT                 3u
#define WF_COUNT                4u

/* 1-Press Fixed High-Res RAW Burst Modes */
#define HIRES_OFF               0u
#define HIRES_6_RAW             1u
#define HIRES_8_RAW             2u
#define HIRES_12_RAW            3u
#define HIRES_COUNT             4u

/* SD Operation Status Codes */
#define SD_STAT_IDLE            0u
#define SD_STAT_CFG_SAVED       1u
#define SD_STAT_CFG_LOADED      2u
#define SD_STAT_LUT_LOADED      3u
#define SD_STAT_NO_FILE         4u
#define SD_STAT_BAD_CRC         5u

/* Task 240 UI message IDs & physical key/dial masks */
#define MSG_ID_HW_KEY           0x000FE001u
#define MSG_ID_TICK             0x000FE003u

#define KEY_LEFT                0x00000001u
#define KEY_RIGHT               0x00000002u
#define KEY_UP                  0x00000004u
#define KEY_DOWN                0x00000008u
#define KEY_CENTER              0x00000010u  /* MENU/SET */
#define KEY_PLAY                0x00000020u
#define KEY_DISPLAY             0x00000040u  /* DISP -> [DISP] Info Card! */
#define KEY_DELETE              0x00000080u  /* Corbeille / Fn4 -> Menu Trigger! */
#define KEY_SHUTTER_HALF        0x00000100u
#define KEY_SHUTTER_FULL        0x00000200u
#define KEY_MOVIE               0x00000800u
#define KEY_WIFI                0x00001000u  /* Native Fn1 / Wi-Fi launcher event! */
#define KEY_Q_MENU              0x00002000u
#define KEY_FN4                 0x00400000u
#define KEY_CTRL_DIAL_L         0x04000000u
#define KEY_CTRL_DIAL_R         0x08000000u

#define DIAL_FRONT_LEFT         0x00000011u  /* Body Front (0x01) + Grip Front (0x10) in payload[5|6] */
#define DIAL_FRONT_RIGHT        0x00000022u  /* Body Front (0x02) + Grip Front (0x20) in payload[5|6] */
#define DIAL_REAR_LEFT          0x00000044u  /* Body Rear  (0x04) + Grip Rear  (0x40) in payload[5|6] */
#define DIAL_REAR_RIGHT         0x00000088u  /* Body Rear  (0x08) + Grip Rear  (0x80) in payload[5|6] */
#define KEY_WIFI_W1             0x00000800u  /* Verified payload[4..5] Wi-Fi bit */

#define JOY_LEFT                0x00000021u  /* Joystick Left  (0x01) + Grip (0x20) in payload[9|10] */
#define JOY_RIGHT               0x00000042u  /* Joystick Right (0x02) + Grip (0x40) in payload[9|10] */
#define JOY_UP                  0x00000084u  /* Joystick Up    (0x04) + Grip (0x80) in payload[9|10] */
#define JOY_DOWN                0x00000108u  /* Joystick Down  (0x08) + Grip (0x100) in payload[9|10] */
#define JOY_CENTER              0x00000210u  /* Joystick Push  (0x10) + Grip (0x200) in payload[9]    */

/* GH5S OSD pixel format: 0xRRGGBBAA (alpha in low byte) */
#define RGBA(r, g, b, a) ((((uint32_t)(r)) << 24) | (((uint32_t)(g)) << 16) | (((uint32_t)(b)) << 8) | ((uint32_t)(a)))

/* Matte Hardware Carbon v4.4 Menu Palette (100% opaque) + Frameless Glass LiveView HUD */
#define COL_BG_PURE             RGBA(0x0A, 0x0A, 0x0C, 0xFF)
#define COL_BG_DARK             RGBA(0x0D, 0x0E, 0x10, 0xFF)
#define COL_VAL_BOX             RGBA(0x0D, 0x0E, 0x11, 0xFF)
#define COL_SUM_BG              RGBA(0x11, 0x12, 0x15, 0xFF)
#define COL_HDR_BG              RGBA(0x13, 0x14, 0x17, 0xFF)
#define COL_CARD_BG             RGBA(0x15, 0x16, 0x1A, 0xFF)
#define COL_CARD_SEL            RGBA(0x1D, 0x1F, 0x25, 0xFF)
#define COL_KEYCAP_BG           RGBA(0x20, 0x22, 0x28, 0xFF)
#define COL_VU_OFF              RGBA(0x24, 0x26, 0x2D, 0xFF)
#define COL_BORDER              RGBA(0x28, 0x2A, 0x30, 0xFF)
#define COL_LINE                RGBA(0x2A, 0x2C, 0x34, 0xFF)
#define COL_STEEL               RGBA(0x4A, 0x4F, 0x5A, 0xFF)
#define COL_GREY_BAR            RGBA(0x52, 0x56, 0x62, 0xFF)
#define COL_HUD_BG              0x00000000u                  /* 100% transparent Glass HUD (full-screen OG) */
#define COL_HUD_SHADOW          RGBA(0x00, 0x00, 0x00, 0xC8) /* 1px broadcast halo + drop-shadow for glass text */
#define COL_HUD_PILL_BG         RGBA(0x0D, 0x0E, 0x10, 0x98) /* Translucent smoked pill for YP5.0 / idle CLIP */
#define COL_HUD_VU_OFF          RGBA(0x0D, 0x0E, 0x10, 0x72) /* Subtle translucent inactive VU segment on video */
#define COL_PREV_STRIP_BG       RGBA(0x0D, 0x0E, 0x10, 0x8C) /* Airy 55% smoked veil for MENU/SET Live-Preview */
#define COL_PREV_FOOT_BG        RGBA(0x0D, 0x0E, 0x10, 0x9E) /* Translucent 62% footer bar under Live-Preview */
#define COL_WHITE               RGBA(0xF8, 0xF9, 0xFA, 0xFF)
#define COL_TEXT                RGBA(0xE0, 0xE2, 0xE6, 0xFF)
#define COL_MUTED               RGBA(0x92, 0x96, 0x9E, 0xFF)
#define COL_BAR_IDLE            RGBA(0x8A, 0x8E, 0x98, 0xFF)
#define COL_DIM                 RGBA(0x60, 0x64, 0x6C, 0xFF)
#define COL_AMBER               RGBA(0xF5, 0xA6, 0x23, 0xFF)
#define COL_ROSE                RGBA(0xEC, 0x4E, 0x72, 0xFF)
#define COL_CYAN                RGBA(0x2A, 0xBC, 0xEC, 0xFF)
#define COL_GREEN               RGBA(0x2E, 0xCC, 0x71, 0xFF)
#define COL_VIOLET              RGBA(0x9E, 0x86, 0xF8, 0xFF)
#define COL_RED                 RGBA(0xEF, 0x44, 0x44, 0xFF)
#define COL_YELLOW              RGBA(0xFA, 0xCC, 0x15, 0xFF)
#define COL_TEAL                RGBA(0x20, 0xDF, 0xC8, 0xFF)  /* Tab 1 SENSOR: cool turquoise (contrasts with gold ★) */
#define COL_AZURE               RGBA(0x4A, 0x90, 0xFF, 0xFF)  /* Tab 3 ASSIST: vivid azure blue */
#define COL_FAV                 COL_YELLOW                    /* Tab 6 FAV ★: sole gold/yellow accent in the OSD */
#define COL_CROP                RGBA(0xFF, 0xFF, 0xFF, 0xC8)
#define COL_CROSSHAIR           RGBA(0xFF, 0xFF, 0xFF, 0xB9)
#define COL_PHI                 RGBA(0xF5, 0xA6, 0x23, 0xB8)
#define COL_MASK_BLACK          RGBA(0x00, 0x00, 0x00, 0xEC)

/* Verified ROM Capacitive Touch Panel Driver State (program 0x063E1C74..0x063E1DDE -> 0x0862252C)
 * Auto-calibrated & auto-mirrored on LCD flip: Finger #0 (+0x00/+0x02/+0x08, proven via live USB dump)
 * X in 0..639 (scale *45>>5 -> 900), Y in 0..479 (*5>>2 -> 600), phase: 0=idle, 1=down, 2=up, 3=hold */
#define ADDR_TPL_X              0x0862252Cu  /* u16: Finger #0 X (0..639) */
#define ADDR_TPL_Y              0x0862252Eu  /* u16: Finger #0 Y (0..479) */
#define ADDR_TPL_PHASE          0x08622534u  /* u16: 0=idle, 1=down, 2=up, 3=hold/move */

/* v6.1 "ARRI MVF-2 Framed Instrument Grid" — 95% Achromatic Carbon + Mineral Anodized Domain Palette */
#define COL_V6_BG               RGBA(0x09, 0x0A, 0x0D, 0xFF)
#define COL_V6_HDR              RGBA(0x0D, 0x0F, 0x13, 0xFF)
#define COL_V6_FOOT             RGBA(0x0D, 0x0F, 0x13, 0xFF)
#define COL_V6_TAB_ACT          RGBA(0x17, 0x1B, 0x23, 0xFF)
#define COL_V6_TBL_BG           RGBA(0x0E, 0x10, 0x15, 0xFF)
#define COL_V6_TBL_EMPTY        RGBA(0x0B, 0x0D, 0x11, 0xFF)
#define COL_V6_ROW_SEL          RGBA(0x16, 0x1A, 0x23, 0xFF)
#define COL_V6_VAL_SEL          RGBA(0x1F, 0x24, 0x31, 0xFF)
#define COL_V6_HELP_BG          RGBA(0x10, 0x13, 0x19, 0xFF)
#define COL_V6_TAG_BG           RGBA(0x19, 0x1D, 0x27, 0xFF)
#define COL_V6_TILE_BG          RGBA(0x0F, 0x12, 0x18, 0xFF)
#define COL_V6_TILE_SEL         RGBA(0x18, 0x1D, 0x27, 0xFF)
#define COL_V6_STEP_BG          RGBA(0x22, 0x28, 0x36, 0xFF)
#define COL_V6_HAIRLINE         RGBA(0x17, 0x1A, 0x22, 0xFF)
#define COL_V6_COL_RULE         RGBA(0x19, 0x1D, 0x26, 0xFF)
#define COL_V6_HDR_BD           RGBA(0x1F, 0x23, 0x2C, 0xFF)
#define COL_V6_FOOT_BD          RGBA(0x1C, 0x20, 0x29, 0xFF)
#define COL_V6_BORDER           RGBA(0x20, 0x25, 0x30, 0xFF)
#define COL_V6_STEP_BD          RGBA(0x38, 0x40, 0x54, 0xFF)
#define COL_V6_PIP_OFF          RGBA(0x26, 0x2B, 0x36, 0xFF)
#define COL_V6_LED_OFF          RGBA(0x4D, 0x54, 0x64, 0xFF)
#define COL_V6_RAIL_OFF         RGBA(0x22, 0x26, 0x31, 0xFF)
#define COL_V6_RAIL_IDLE        RGBA(0x94, 0x9B, 0xAB, 0xFF)
#define COL_V6_TAB_IDLE         RGBA(0x70, 0x77, 0x86, 0xFF)
#define COL_V6_TITLE_IDLE       RGBA(0x9E, 0xA4, 0xB2, 0xFF)
#define COL_V6_TITLE_MOD        RGBA(0xD6, 0xDA, 0xE3, 0xFF)
#define COL_V6_VAL_IDLE         RGBA(0xE4, 0xE7, 0xEE, 0xFF)
#define COL_V6_OFF              RGBA(0x54, 0x5A, 0x68, 0xFF)
#define COL_V6_RING_DIM         RGBA(0x78, 0x80, 0x90, 0xFF)
#define COL_V6_DOM_SENSOR       RGBA(0x56, 0xB4, 0xC8, 0xFF)  /* 1 CAPTEUR — Cyan Titane */
#define COL_V6_DOM_COLOR        RGBA(0xE0, 0x9F, 0x48, 0xFF)  /* 2 COULEUR — Ambre Chaud */
#define COL_V6_DOM_ASSIST       RGBA(0x68, 0x97, 0xE8, 0xFF)  /* 3 ASSIST  — Bleu Cobalt */
#define COL_V6_DOM_AUDIO        RGBA(0x4F, 0xBF, 0x82, 0xFF)  /* 4 AUDIO   — Vert Nagra  */
#define COL_V6_DOM_OSD          RGBA(0xA0, 0xA8, 0xB8, 0xFF)  /* 5 OSD     — Argent Acier */
#define COL_V6_DOM_HOME         RGBA(0xE8, 0xBE, 0x4A, 0xFF)  /* ★ HOME    — Or Cinéma   */
#define COL_V6_HOME_DIM         RGBA(0xB5, 0x9A, 0x47, 0xFF)  /* ★ inactive star         */

/* Verified ROM touch panel RTOS handlers (Task 240 src_id == 0x3006 @ 0x0608B9DA) */
#define SRC_ID_TOUCH_PANEL      0x00003006u
#define FN_FREE_TOUCH_POOL      0x063BF159u  /* void free_touch_pool(void *payload) */
#define FN_ACK_TOUCH_EVT        0x062A555Fu  /* void ack_touch_evt(uint32_t evt_id, uint32_t flag) */
#define FN_PARSE_TOUCH_EVT      0x062A5C7Du  /* void parse_touch_evt(const uint32_t raw[4], uint32_t out[4]) */
#define FN_TOUCH_RAW1_EVT       0x06290241u  /* void handle_touch_raw1(uint32_t w1, uint32_t w2) */

/* LiveView HUD Profiles (Magic Lantern zero-overlap LCD & EVF presets with auto lcdevf) */
#define HUD_PROF_OFF            0u  /* 100% Stock Lumix LiveView                       */
#define HUD_PROF_TOP            1u  /* 42px Cinema Top Bar + Native Lumix Bottom Expo  */
#define HUD_PROF_FULL           2u  /* 42px Top + 42px 16-Step VU (Wipes Lumix Icons)  */
#define HUD_PROF_AUDIO          3u  /* 42px Bottom 16-Step Studio VU Bar Only          */
#define HUD_PROF_MINIMAL        4u  /* 28px OLED EVF Top Ribbon (EVF Auto Default)     */
#define HUD_PROF_COUNT          5u

#define VU_HIST_COLS            195u /* 195 * 4px = 780px (7.8s @ 25Hz) */

/* False Color IRE Contour Palette (ARRI translucent so underlying focus & texture stay crisp!) */
#define COL_FC_PURPLE           RGBA(0x93, 0x33, 0xEA, 0xC6)
#define COL_FC_BLUE             RGBA(0x25, 0x63, 0xEB, 0xC2)
#define COL_FC_CYAN             RGBA(0x06, 0xB6, 0xD4, 0xC4)
#define COL_FC_GREEN            RGBA(0x22, 0xC5, 0x5E, 0xC8)
#define COL_FC_PINK             RGBA(0xFB, 0x71, 0x85, 0xCA)
#define COL_FC_YELLOW           RGBA(0xFA, 0xCC, 0x15, 0xD2)
#define COL_FC_RED              RGBA(0xEF, 0x44, 0x44, 0xDC)

/* -------------------------------------------------------------------------
 * Structs matching GH5S V2.5 memory layouts
 * ------------------------------------------------------------------------- */
typedef struct {
    uint32_t output;     /* +0x00: 0=LCD/EVF, 1=HDMI */
    uint32_t selPlane;   /* +0x04 */
    uint32_t fb_addr;    /* +0x08 */
    uint32_t stride;     /* +0x0C: bytes per row (5120 on LCD) */
    uint32_t x;          /* +0x10 */
    uint32_t y;          /* +0x14 */
    uint32_t width;      /* +0x18: 900 on LCD */
    uint32_t height;     /* +0x1C: 600 on LCD */
    uint32_t lcdevf;     /* +0x20: 0=LCD, 1=EVF */
} GfxSrc;

typedef struct {
    uint32_t dest_id;    /* +0x00 */
    uint32_t src_id;     /* +0x04 */
    uint32_t msg_id;     /* +0x08 */
    uint32_t *payload;   /* +0x0C */
    uint32_t size;       /* +0x10 */
} UiMsg;

/* 204-byte control & telemetry block at 0x06AA5F00 (0xF8 = boot lang u32) */
typedef struct {
    uint32_t magic;                  /* +0x00: 0x59503332 ("YP32") */
    uint32_t flags;                  /* +0x04: bitmask FLAG_* */
    uint32_t cropmask;               /* +0x08: MASK_* (0..11) */
    uint32_t menu_cursor;            /* +0x0C: low16=row(0..5), high16=tab(0..4) */
    uint32_t frame_cnt;              /* +0x10 */
    uint32_t last_output;            /* +0x14 */
    uint32_t last_selPlane;          /* +0x18 */
    uint32_t last_fb_addr;           /* +0x1C */
    uint32_t last_stride;            /* +0x20 */
    uint32_t last_x;                 /* +0x24 */
    uint32_t last_y;                 /* +0x28 */
    uint32_t last_w;                 /* +0x2C */
    uint32_t last_h;                 /* +0x30 */
    uint32_t last_lcdevf;            /* +0x34 */
    uint32_t key_event_cnt;          /* +0x38 */
    uint32_t key_log[4][4];          /* +0x3C..0x7B */
    uint32_t wav_rec_state;          /* +0x7C */
    uint32_t vu_peak_l;              /* +0x80 */
    uint32_t vu_peak_r;              /* +0x84 */
    uint32_t vu_hold_l;              /* +0x88 */
    uint32_t vu_hold_r;              /* +0x8C */
    uint32_t vu_clip_timer;          /* +0x90 */
    uint32_t menu_toggle_key;        /* +0x94: KEY_DELETE (0x80) */
    uint32_t tick_cnt;               /* +0x98 */
    uint32_t last_menu_fb;           /* +0x9C */
    uint32_t last_menu_tab;          /* +0xA0 */
    uint32_t last_menu_state;        /* +0xA4 */
    uint32_t clear_pending_fb;       /* +0xA8 */
    uint32_t rec_border_fb;          /* +0xAC */
    uint32_t rec_clear_fb;           /* +0xB0 */
    uint32_t last_ui_screen;         /* +0xB4 */
    uint8_t  active_film_bank;       /* +0xB8: 0,4,5,6,7,8 when routed on slot 27 */
    uint8_t  false_color_mode;       /* +0xB9: 0=OFF, 1=FC709, 2=FCVLog, 3=MonoBW */
    uint8_t  sd_lut_slot;            /* +0xBA: 0..3 -> LUT1.YP3 .. LUT4.YP3 */
    uint8_t  sd_status;              /* +0xBB: SD_STAT_* */
    uint8_t  spot_ire;               /* +0xBC: 0..100 live center spot IRE % */
    uint8_t  fc_dirty;               /* +0xBD: 1 while False Color pixels are on OSD */
    uint16_t status_timer;           /* +0xBE: feedback countdown ticks */
    char     sd_lut_name[12];        /* +0xC0..0xCB: active SD .YP3 ASCII label */
    uint32_t wifi_cmd;               /* +0xCC: Linux /dev/mem -> RTOS Task240 mailbox */
    uint32_t last_hud_fb;            /* +0xD0: zero-flicker HUD framebuffer tracker */
    uint32_t last_hud_hash;          /* +0xD4: zero-flicker HUD state hash */
    uint32_t last_menu_row;          /* +0xD8: previous highlighted row for 2-row diff */
    uint16_t last_hud_ire_x;         /* +0xDC: cached X position of live IRE% text */
    uint16_t last_hud_ire_y;         /* +0xDE: cached Y position of live IRE% text */
    uint8_t  last_spot_ire_drawn;    /* +0xE0: last IRE% value painted on front buffer */
    uint8_t  last_info_open;         /* +0xE1: previous [DISP] card state */
    uint8_t  last_fc_tick;           /* +0xE2: False Color refresh pacing counter */
    uint8_t  waveform_mode;          /* +0xE3: 0=OFF, 1=WF_BR, 2=WF_BL, 3=WF_SPOT */
    uint32_t last_tick_frame_cnt;    /* +0xE4: detects whether VOU0 is actively flipping */
    uint32_t last_flip_tick;         /* +0xE8: tick_cnt snapshot at latest VOU0 page flip */
    uint8_t  lock_flip;              /* +0xEC: 1 while AVIO/GUI flip hook is rendering */
    uint8_t  lock_task;              /* +0xED: 1 while Task 240 idle fallback is rendering */
    uint8_t  ui_settle;              /* +0xEE: countdown frames/ticks after UI screen transition */
    uint8_t  trig_mode;              /* +0xEF: TRIG_QMENU(0), TRIG_FN4(1), TRIG_BOTH(2) */
    uint8_t  hud_lcd_prof;           /* +0xF0: LCD HUD preset (0..4, default 1=TOP) */
    uint8_t  hud_evf_prof;           /* +0xF1: EVF HUD preset (0..4, default 4=MINIMAL) */
    uint8_t  last_hud_prof;          /* +0xF2: previous active HUD preset */
    uint8_t  fast_cache;             /* +0xF3: 0=uncached 0x80000000 (safe), 1=cached+DCacheClean */
    uint8_t  hires_burst_mode;       /* +0xF4: 0=OFF, 1=6 RAW (25MP), 2=8 RAW (45MP), 3=12 RAW (MAX) */
    uint8_t  raw_video_mode;         /* +0xF5: 0=OFF, 1=1080p 12b, 2=800p 2.40 Scope (always OFF at cold boot) */
    uint8_t  vid_aspect_code;        /* +0xF6: independent Video ratio (1=4:3, 2=3:2, 3=OG, 4=1:1) */
    uint8_t  pho_aspect_code;        /* +0xF7: independent Photo ratio (1=4:3/OG, 2=3:2/OG, 3=16:9, 4=1:1) */
} OsdCtrl;

_Static_assert(sizeof(OsdCtrl) <= 0xF8u, "OsdCtrl must not overlap OSD_INIT_LANG_VA (0x06AA5FF8)");

typedef struct {
    uint32_t magic;                  /* OSD_MAGIC */
    uint16_t head;                   /* 0..194 circular write cursor */
    uint16_t rec_min;                /* elapsed REC minutes */
    uint8_t  rec_sec;                /* elapsed REC seconds (0..59) */
    uint8_t  rec_sub100;             /* 100Hz sub-second tick (0..99) */
    uint8_t  was_rec;                /* previous ADDR_IS_MOVIE_REC */
    uint8_t  fn4_hold;               /* hold ticks for Menu button */
    uint32_t last_set_tick;          /* tick_cnt of previous MENU/SET press (double-click reset!) */
    uint32_t last_set_item;          /* item_id of previous MENU/SET press */
    uint8_t  mode_init;              /* 1 once Video/Photo Open Gate auto-bridge initialized */
    uint8_t  last_is_vid;            /* previous is_creative_video_mode() state */
    uint8_t  og_pair_active;         /* 1 when Open Gate should seamlessly follow Video <-> Photo */
    uint8_t  og_sw_cnt;              /* debounce ticks before firing Video <-> Photo OG bridge */
    uint8_t  gfx1_hidden;            /* 1 while VOU0 GFX1 (AF/MF reticle) & Zebra/Peaking hidden */
    uint8_t  sr_state;               /* 0=idle, 1=WAIT_READY, 2=HOLD_UNTIL_FIRED, 3=COOLDOWN */
    uint8_t  sr_target;              /* target RAW frames (6, 8, or 12) */
    uint8_t  sr_phys_held;           /* settle / min-hold countdown (100Hz ticks) */
    uint8_t  sr_release_sent;        /* consecutive timeout retry count (max 3) */
    uint8_t  sr_drive_overridden;    /* consecutive idle-ready ticks (debounce) */
    uint8_t  sr_saved_drive;         /* seq_before (u8 snapshot of ADDR_STILL_SHOT_SEQ, 0..254) */
    uint8_t  sr_saved_rate;          /* spare (layout preserved for RAM hotswap ABI) */
    uint16_t sr_start_seq;           /* baseline ADDR_STILL_SHOT_SEQ */
    uint16_t sr_timer;               /* 100Hz countdown watchdog ticks */
    uint32_t fav_lo;                 /* Favorite item bitmask (items 0..31) */
    uint32_t fav_hi;                 /* Favorite item bitmask (items 32..36) */
    uint32_t set_hold_start;         /* tick_cnt when MENU/SET press started */
    uint8_t  set_holding;            /* 1 while MENU/SET is held down in menu */
    uint8_t  set_long_fired;         /* 1 once long-press toggled Favorite on this hold */
    uint8_t  set_hold_item;          /* item_id captured at MENU/SET press */
    uint8_t  fav_toast_timer;        /* 100Hz countdown for header +FAV/-FAV toast */
    uint8_t  fav_toast_added;        /* 1 = pinned (+FAV), 0 = unpinned (-FAV) */
    uint8_t  fav_init_magic;         /* 0xFA once Favorites + hold state initialized (hotswap-safe!) */
    uint8_t  hist_l[VU_HIST_COLS];   /* 0..16 quantized L history */
    uint8_t  hist_r[VU_HIST_COLS];   /* 0..16 quantized R history */
    uint8_t  menu_scroll;            /* v6.1 sliding window offset (or Cockpit page 0..1) */
    uint8_t  touch_was_down;         /* 1 while capacitive Finger #0 is pressed */
    uint8_t  touch_cooldown;         /* 100Hz debounce ticks between touch taps */
    uint8_t  touch_dragged;          /* 1 if press already triggered tap or vertical drag scroll */
    int16_t  touch_down_x;           /* 900x600 X captured at touch down */
    int16_t  touch_down_y;           /* 900x600 Y captured/anchored for vertical drag */
    uint8_t  wifi_launch_req;        /* 1 -> rewrite next injected HW_KEY into native KEY_WIFI_W1 */
    uint8_t  sr_burst_mode;          /* 1 -> physical Drive Dial on Burst [H] (~300ms/shot hold) */
    uint8_t  sr_toast_timer;         /* 100Hz countdown for HI-RES OK / STOP HUD pill */
    uint8_t  sr_toast_ok;            /* 1=completed, 0=aborted */
} OsdHist;

_Static_assert(sizeof(OsdHist) <= 0x200u, "OsdHist must fit inside 512B @ 0x06AC7C00");

_Static_assert(sizeof(OsdHist) <= 0x200u, "OsdHist fits inside 512B 0x06AC7C00 block");

/* 64-byte modular SD preset file (`A:\YIPENG.CFG`) */
typedef struct {
    uint32_t magic;            /* 0x00: CFG_FILE_MAGIC ("YCFG") */
    uint32_t version;          /* 0x04: 0x00030002 */
    uint32_t flags_saved;      /* 0x08: HUD/VU/Tally/Large/Stealth/Lang */
    uint32_t cropmask;         /* 0x0C: MASK_* */
    uint8_t  film_ring_idx;    /* 0x10: 0..16 */
    uint8_t  false_color_mode; /* 0x11: 0..3 */
    uint8_t  sd_lut_slot;      /* 0x12: 0..3 */
    uint8_t  dual_iso;         /* 0x13: 0..2 */
    uint8_t  ss_gain;          /* 0x14: 0..3 */
    uint8_t  contrast;         /* 0x15: 0..10 */
    uint8_t  sharpness;        /* 0x16: 0..10 */
    uint8_t  nr;               /* 0x17: 0..10 */
    uint8_t  saturation;       /* 0x18: 0..10 */
    uint8_t  mic_gain;         /* 0x19: 0..18 */
    uint8_t  hp_vol;           /* 0x1A: 0..15 */
    uint8_t  lpcm_mode;        /* 0x1B: 0..3 */
    uint16_t aspect_ratio;     /* 0x1C: 0x0100..0x0400 */
    uint16_t reserved_h;       /* 0x1E */
    uint32_t reserved[7];      /* 0x20..0x3B */
    uint32_t crc32;            /* 0x3C: IEEE CRC-32 of bytes 0x00..0x3B */
} YiPengCfgFile;

typedef struct {
    uint8_t *base;
    int32_t  w;
    int32_t  h;
    int32_t  stride;
} Canvas;

void osd_gfx_entry(void);
void osd_gfx_hook_impl(uint32_t *fb_addr_ptr);
int  osd_key_hook_impl(UiMsg *msg);
void osd_flip_entry(void);
void osd_flip_hook_impl(uint32_t *fb_addr_ptr, uint32_t output, uint32_t selPlane);
void osd_param_entry(void);
void osd_param_hook_impl(uint32_t *fb_addr_ptr);
void osd_flip2_entry(void);
void osd_flip2_hook_impl(uint32_t *fb_addr_ptr, uint32_t output, uint32_t selPlane);

/* -------------------------------------------------------------------------
 * Fixed 20-byte Entry Vector Table at 0x06AA6000
 *   +0x00: 0x062DE8C8 (AVIO_PLANE_SetGfxDisplaySource — cold plane setup)
 *   +0x04: 0x0608B904 (Task 240 UI message & 100Hz tick dispatcher)
 *   +0x08: 0x062DE844 (AVIO_PLANE_ChangeGfxDisplayAddress — legacy flip)
 *   +0x0C: 0x062DE63C (AVIO_PLANE_SetGfxDisplayParam — fast plane update)
 *   +0x10: 0x062DEBFE (AVIO_PLANE_ChangeGfxDisplayAddress2 — real 30/60Hz postboot1 GUI flip!)
 * ------------------------------------------------------------------------- */
__attribute__((section(".text.entry"), naked, used))
void osd_entry_table(void) {
    __asm__ volatile (
        "b.w osd_gfx_entry\n"
        "b.w osd_key_hook_impl\n"
        "b.w osd_flip_entry\n"
        "b.w osd_param_entry\n"
        "b.w osd_flip2_entry\n"
    );
}

/* Preserve {r0, r2, r3, r4, r12, lr} (6 regs = 24B, strict 8B AAPCS alignment)
 * so every AVIO caller sees the exact same scratch register footprint as stock 0x0617E256! */
__attribute__((naked, used))
void osd_gfx_entry(void) {
    __asm__ volatile (
        "push.w {r0, r2, r3, r4, r12, lr}\n"
        "bl osd_gfx_hook_impl\n"
        "pop.w {r0, r2, r3, r4, r12, pc}\n"
    );
}

__attribute__((naked, used))
void osd_param_entry(void) {
    __asm__ volatile (
        "push.w {r0, r2, r3, r4, r12, lr}\n"
        "bl osd_param_hook_impl\n"
        "pop.w {r0, r2, r3, r4, r12, pc}\n"
    );
}

__attribute__((naked, used))
void osd_flip_entry(void) {
    __asm__ volatile (
        "push.w {r0, r2, r3, r4, r12, lr}\n"
        "mov r1, r5\n"
        "mov r2, r6\n"
        "bl osd_flip_hook_impl\n"
        "pop.w {r0, r2, r3, r4, r12, pc}\n"
    );
}

__attribute__((naked, used))
void osd_flip2_entry(void) {
    __asm__ volatile (
        "push.w {r0, r2, r3, r4, r12, lr}\n"
        "mov r1, r5\n"
        "mov r2, r9\n"
        "bl osd_flip2_hook_impl\n"
        "pop.w {r0, r2, r3, r4, r12, pc}\n"
    );
}

/* 100% non-blocking lock-free trylock on uncached OsdCtrl (zero spin loops = zero deadlock risk!) */
static inline int try_lock_flip_ctx(volatile OsdCtrl *c) {
    if (c->lock_task != 0u || c->lock_flip != 0u) return 0;
    c->lock_flip = 1u;
    __asm__ volatile("dmb sy" ::: "memory");
    if (c->lock_task != 0u) {
        c->lock_flip = 0u;
        return 0;
    }
    return 1;
}

static inline void unlock_flip_ctx(volatile OsdCtrl *c) {
    __asm__ volatile("dmb sy" ::: "memory");
    c->lock_flip = 0u;
}

static inline int try_lock_task_ctx(volatile OsdCtrl *c) {
    if (c->lock_flip != 0u || c->lock_task != 0u) return 0;
    c->lock_task = 1u;
    __asm__ volatile("dmb sy" ::: "memory");
    if (c->lock_flip != 0u) {
        c->lock_task = 0u;
        return 0;
    }
    return 1;
}

static inline void unlock_task_ctx(volatile OsdCtrl *c) {
    __asm__ volatile("dmb sy" ::: "memory");
    c->lock_task = 0u;
}

/* -------------------------------------------------------------------------
 * IEEE CRC-32 (Zero Lookup Table, Zero Division)
 * ------------------------------------------------------------------------- */
static uint32_t calc_crc32(const uint8_t *data, uint32_t len) {
    uint32_t crc = 0xFFFFFFFFu;
    for (uint32_t i = 0; i < len; i++) {
        crc ^= (uint32_t)data[i];
        for (int b = 0; b < 8; b++) {
            uint32_t mask = (uint32_t)(-(int32_t)(crc & 1u));
            crc = (crc >> 1) ^ (0xEDB88320u & mask);
        }
    }
    return ~crc;
}

/* -------------------------------------------------------------------------
 * ROM-Verified Screen Guard (0x062D2DBA + 0x062C629C) & Lazy Initializer
 *   - 0x1001 is the ONLY clean LiveView shooting screen (both Still & Movie).
 *   - 0x1014..0x10EC (ISO/WB/AF/Q.Menu pickers), 0x0001 (USB/Service menu),
 *     0x2001/0x2003, 0x3xxx (Play), 0x5xxx (Menu), 0x7xxx (Wi-Fi/USB) are NEVER
 *     drawn over by our HUD — 0% mixed menus!
 *   - Creative Video / VFR dial modes at 0x0836FFD8: 11, 16, 17, 18, 68, 75.
 * ------------------------------------------------------------------------- */
static inline int is_movie_recording(void) {
    /* Exact match with stock ROM 0x062CDE08: [0x0819FE50 + 0x2C] is 4, 6, or 8 ONLY during active Movie REC
     * (0/1 when off, 3/5 in Movie standby — unlike 0x0861E896 which stays 1 in idle Movie standby!). */
    uint32_t st = *(volatile uint32_t *)ADDR_MOVIE_REC_STATE;
    return (st == 4u || st == 6u || st == 8u);
}

static inline int is_creative_video_mode(void) {
    /* Exact match with patches/open_gate.py is_video_mode() & stock 0x061C325A:
     * [0x0861E78C] == 2 in Movie LiveView (incl. Video C1..C3), 0 in Still Photo LiveView;
     * [0x081ACE11..12] != 0 in Creative Video / RecArea modes. */
    return (*(volatile uint8_t *)ADDR_PIPE_MODE == 2u)
        || (*(volatile uint8_t *)(ADDR_IS_CREATIVE_VIDEO + 1u) != 0u)
        || (*(volatile uint8_t *)(ADDR_IS_CREATIVE_VIDEO + 2u) != 0u);
}

static inline int is_any_shooting_screen(uint16_t scr) {
    if (*(volatile uint8_t *)ADDR_PLAYBACK_SUBSTATE == 2u) return 0;
    return (scr == 0x1001u);
}

static inline int is_video_liveview_screen(uint16_t scr) {
    if (*(volatile uint8_t *)ADDR_PLAYBACK_SUBSTATE == 2u) return 0;
    return (scr == 0x1001u) && is_creative_video_mode();
}

static inline volatile OsdCtrl *get_ctrl(void) {
    volatile OsdCtrl *c = (volatile OsdCtrl *)ADDR_G_OSD_CTRL;
    if (c->magic != OSD_MAGIC) {
        if (c->magic == 0x5950494Eu) return c; /* Another core is mid-init; flags == 0u (safe no-op) */
        c->flags = 0u;
        __asm__ volatile("dmb sy" ::: "memory");
        c->magic = 0x5950494Eu; /* "YPIN" claim */
        __asm__ volatile("dmb sy" ::: "memory");
        uint32_t init_lang = *(volatile uint32_t *)ADDR_OSD_INIT_LANG;
        if (init_lang >= NUM_LANGS) init_lang = LANG_EN;
        uint32_t fl = FLAG_HUD_ENABLED | FLAG_REC_FRAME | FLAG_VU_ENABLED
                    | FLAG_HUD_LARGE | FLAG_KEY_INTERCEPT | (init_lang << FLAG_LANG_SHIFT);
        c->cropmask = MASK_OFF;
        c->menu_cursor = 0u; /* Open onto Tab 1 (1 CAPTEUR) full-width 900px */
        c->frame_cnt = 0u;
        c->last_output = 0u;
        c->last_selPlane = 0u;
        c->last_fb_addr = 0u;
        c->last_stride = 5120u;
        c->last_x = 0u;
        c->last_y = 0u;
        c->last_w = 900u;
        c->last_h = 600u;
        c->last_lcdevf = 0u;
        c->key_event_cnt = 0u;
        c->wav_rec_state = 0u;
        c->vu_peak_l = 0u;
        c->vu_peak_r = 0u;
        c->vu_hold_l = 0u;
        c->vu_hold_r = 0u;
        c->vu_clip_timer = 0u;
        c->menu_toggle_key = KEY_DELETE;
        c->tick_cnt = 0u;
        c->last_menu_fb = 0u;
        c->last_menu_tab = 0xFFu;
        c->last_menu_state = 0u;
        c->clear_pending_fb = 0u;
        c->rec_border_fb = 0u;
        c->rec_clear_fb = 0u;
        c->last_ui_screen = *(volatile uint16_t *)ADDR_UI_SCREEN_ID;
        c->active_film_bank = 0u;
        c->false_color_mode = (*(volatile uint8_t *)ADDR_EEP_MONO_LV != 0u) ? FC_MONO_BW : FC_OFF;
        c->sd_lut_slot = 0u;
        c->sd_status = SD_STAT_IDLE;
        c->spot_ire = 0u;
        c->fc_dirty = 0u;
        c->status_timer = 0u;
        static const char DEF_SD_NAME[10] = "SD Custom";
        for (int i = 0; i < 10; i++) c->sd_lut_name[i] = DEF_SD_NAME[i];
        c->sd_lut_name[10] = '\0';
        c->sd_lut_name[11] = '\0';
        c->wifi_cmd = 0u;
        c->last_hud_fb = 0u;
        c->last_hud_hash = 0u;
        c->last_menu_row = 0xFFFEu;
        c->last_hud_ire_x = 0u;
        c->last_hud_ire_y = 0u;
        c->last_spot_ire_drawn = 0xFFu;
        c->last_info_open = 0u;
        c->last_fc_tick = 0u;
        c->waveform_mode = WF_OFF;
        c->last_tick_frame_cnt = 0u;
        c->last_flip_tick = 0xFFFFFF00u;
        c->lock_flip = 0u;
        c->lock_task = 0u;
        c->ui_settle = 0u;
        c->trig_mode = TRIG_FN4;
        c->hud_lcd_prof = HUD_PROF_OFF; /* 100% clean native Panasonic LiveView/DISP by default! */
        c->hud_evf_prof = HUD_PROF_OFF;
        c->last_hud_prof = HUD_PROF_OFF;
        c->fast_cache = 0u; /* Uncached 0x80000000 DRAM alias: 100% immune to L1/PL310 L2 glyph scratches */
        c->hires_burst_mode = HIRES_OFF;
        c->raw_video_mode = RAW_MODE_OFF;
        c->vid_aspect_code = 0u;
        c->pho_aspect_code = 0u;
        for (int i = 0; i < 4; i++) {
            c->key_log[i][0] = 0u;
            c->key_log[i][1] = 0u;
            c->key_log[i][2] = 0u;
            c->key_log[i][3] = 0u;
        }
        __asm__ volatile("dmb sy" ::: "memory");
        c->flags = fl;
        __asm__ volatile("dmb sy" ::: "memory");
        c->magic = OSD_MAGIC;
    }
    return c;
}

static inline volatile OsdHist *get_hist(void) {
    volatile OsdHist *h = (volatile OsdHist *)ADDR_OSD_HIST;
    if (h->magic != OSD_MAGIC) {
        h->head = 0u;
        h->rec_min = 0u;
        h->rec_sec = 0u;
        h->rec_sub100 = 0u;
        h->was_rec = 0u;
        h->fn4_hold = 0u;
        h->last_set_tick = 0u;
        h->last_set_item = 0xFFFFFFFFu;
        h->mode_init = 0u;
        h->last_is_vid = 0u;
        h->og_pair_active = 0u;
        h->gfx1_hidden = 0u;
        h->sr_state = 0u;
        h->sr_target = 0u;
        h->sr_phys_held = 0u;
        h->sr_release_sent = 0u;
        h->sr_drive_overridden = 0u;
        h->sr_saved_drive = 2u;
        h->sr_saved_rate = 7u;
        h->sr_start_seq = 0u;
        h->sr_timer = 0u;
        h->fav_init_magic = 0u;
        for (uint32_t i = 0u; i < VU_HIST_COLS; i++) {
            h->hist_l[i] = 0u;
            h->hist_r[i] = 0u;
        }
        h->magic = OSD_MAGIC;
    }
    if (h->fav_init_magic != 0xFAu) {
        h->fav_lo = (1u << ITEM_SENSOR_FMT) | (1u << ITEM_DUAL_ISO)
                  | (1u << ITEM_FILM_STYLE) | (1u << ITEM_WB_MODE)
                  | (1u << ITEM_CROPMASK)   | (1u << ITEM_MIC_GAIN);
        h->fav_hi = (1u << (ITEM_ISP_ORGANIC - 32u)) | (1u << (ITEM_REC_CODEC - 32u));
        h->set_hold_start  = 0u;
        h->set_holding     = 0u;
        h->set_long_fired  = 0u;
        h->set_hold_item   = 0u;
        h->fav_toast_timer = 0u;
        h->fav_toast_added = 0u;
        h->menu_scroll     = 0u;
        h->touch_was_down  = 0u;
        h->touch_cooldown  = 0u;
        h->touch_dragged   = 0u;
        h->touch_down_x    = 0;
        h->touch_down_y    = 0;
        h->wifi_launch_req = 0u;
        h->sr_burst_mode   = 0u;
        h->sr_toast_timer  = 0u;
        h->sr_toast_ok     = 0u;
        h->fav_init_magic  = 0xFAu;
    }
    return h;
}

/* -------------------------------------------------------------------------
 * Fast 32bpp RGBA8888 Primitives (8x unrolled pure 32-bit volatile STR, zero STMIA!)
 * ------------------------------------------------------------------------- */
static void fill_rect(const Canvas *cv, int32_t x, int32_t y, int32_t w, int32_t h, uint32_t col) {
    int32_t x0 = x < 0 ? 0 : x;
    int32_t y0 = y < 0 ? 0 : y;
    int32_t x1 = (x + w > cv->w) ? cv->w : (x + w);
    int32_t y1 = (y + h > cv->h) ? cv->h : (y + h);
    if (x0 >= x1 || y0 >= y1) return;

    for (int32_t yy = y0; yy < y1; yy++) {
        volatile uint32_t *p = (volatile uint32_t *)(cv->base + yy * cv->stride) + x0;
        int32_t n = x1 - x0;
        while (n >= 8) {
            p[0] = col; p[1] = col; p[2] = col; p[3] = col;
            p[4] = col; p[5] = col; p[6] = col; p[7] = col;
            p += 8;
            n -= 8;
        }
        while (n-- > 0) {
            *p++ = col;
        }
    }
}

static void draw_box(const Canvas *cv, int32_t x, int32_t y, int32_t w, int32_t h, int32_t t, uint32_t col) {
    fill_rect(cv, x, y, w, t, col);
    fill_rect(cv, x, y + h - t, w, t, col);
    fill_rect(cv, x, y + t, t, h - 2 * t, col);
    fill_rect(cv, x + w - t, y + t, t, h - 2 * t, col);
}

/* Blend fg over bg by w_fg/256 (0..256, zero division!). Alpha is in low byte 7:0. */
static uint32_t blend_u8(uint32_t fg, uint32_t bg, uint32_t w_fg) {
    uint32_t w_bg = 256u - w_fg;
    uint32_t r = ((((fg >> 24) & 0xFFu) * w_fg) + (((bg >> 24) & 0xFFu) * w_bg)) >> 8;
    uint32_t g = ((((fg >> 16) & 0xFFu) * w_fg) + (((bg >> 16) & 0xFFu) * w_bg)) >> 8;
    uint32_t b = ((((fg >>  8) & 0xFFu) * w_fg) + (((bg >>  8) & 0xFFu) * w_bg)) >> 8;
    uint32_t a = (((fg & 0xFFu) * w_fg) + ((bg & 0xFFu) * w_bg)) >> 8;
    return (r << 24) | (g << 16) | (b << 8) | a;
}

static inline void make_aa_pal(uint32_t fg, uint32_t bg, uint32_t pal[4]) {
    pal[0] = bg;
    pal[3] = fg;
    if ((bg & 0xFFu) == 0u) {
        uint32_t rgb = fg & 0xFFFFFF00u;
        uint32_t fa  = fg & 0xFFu;
        pal[1] = rgb | ((fa * 85u) >> 8);
        pal[2] = rgb | ((fa * 171u) >> 8);
    } else {
        pal[1] = blend_u8(fg, bg, 85u);
        pal[2] = blend_u8(fg, bg, 171u);
    }
}

/* Crisp pixel-aligned geometric triangles for active Option 1 Value Box */
static void draw_tri_left(const Canvas *cv, int32_t tip_x, int32_t cy, int32_t sz, uint32_t col) {
    for (int32_t k = 0; k <= sz; k++) {
        fill_rect(cv, tip_x + k, cy - k, 1, (k << 1) + 1, col);
    }
}

static void draw_tri_right(const Canvas *cv, int32_t tip_x, int32_t cy, int32_t sz, uint32_t col) {
    for (int32_t k = 0; k <= sz; k++) {
        fill_rect(cv, tip_x - k, cy - k, 1, (k << 1) + 1, col);
    }
}

static void fmt_u2(uint32_t v, char *out) {
    uint32_t d10 = 0u;
    while (v >= 100u) v -= 100u;
    while (v >= 10u) { v -= 10u; d10++; }
    out[0] = (char)('0' + d10);
    out[1] = (char)('0' + v);
}

/* -------------------------------------------------------------------------
 * Smooth 2-Bit Anti-Aliased Proportional Noto Sans Text Engine (Zero Division!)
 * ------------------------------------------------------------------------- */
static inline uint32_t map_osd_char(uint8_t ch) {
    if (ch >= 0x20u && ch <= 0x7Eu) return (uint32_t)(ch - 0x20u);
    if (ch >= 0x80u && ch <= 0x9Bu) return (uint32_t)(95u + (ch - 0x80u));
    return 0u;
}

static inline int32_t font_y_for_cy(const AaFont *font, int32_t cy) {
    const AaGlyph *cap = &font->glyphs[0x41u - 0x20u]; /* 'A' cap metrics */
    return cy - ((int32_t)cap->yoff + ((int32_t)cap->h >> 1));
}

static int32_t text_w_n(const AaFont *font, const char *s, int32_t max_chars) {
    int32_t w = 0, cnt = 0;
    while (*s && *s != '\n' && cnt < max_chars) {
        w += (int32_t)font->glyphs[map_osd_char((uint8_t)*s++)].adv;
        cnt++;
    }
    return w;
}

static inline int32_t text_w(const AaFont *font, const char *s) {
    return text_w_n(font, s, 256);
}

static int32_t draw_text_n(const Canvas *cv, const AaFont *font, int32_t x, int32_t y,
                           const char *s, int32_t max_chars, int32_t max_x,
                           uint32_t fg, uint32_t bg) {
    uint32_t pal[4];
    make_aa_pal(fg, bg, pal);
    int32_t cx = x, cnt = 0;

    while (*s && *s != '\n' && cnt < max_chars) {
        const AaGlyph *g = &font->glyphs[map_osd_char((uint8_t)*s++)];
        cnt++;
        if (max_x > 0 && cx + (int32_t)g->adv > max_x) break;
        int32_t gw = (int32_t)g->w;
        int32_t gh = (int32_t)g->h;
        if (gw > 0 && gh > 0) {
            const uint8_t *dp = font->data + g->off;
            uint32_t p = 0u;
            int32_t px0 = cx + (int32_t)g->xoff;
            for (int32_t row = 0; row < gh; row++) {
                int32_t py = y + (int32_t)g->yoff + row;
                if (py < 0 || py >= cv->h) {
                    p += (uint32_t)gw;
                    continue;
                }
                volatile uint32_t *dst = (volatile uint32_t *)(cv->base + py * cv->stride);
                for (int32_t col = 0; col < gw; col++) {
                    uint32_t lv = (dp[p >> 2] >> (6u - ((p & 3u) << 1))) & 3u;
                    p++;
                    if (lv) {
                        int32_t px = px0 + col;
                        if (px >= 0 && px < cv->w) dst[px] = pal[lv];
                    }
                }
            }
        }
        cx += (int32_t)g->adv;
    }
    return cx - x;
}

static inline int32_t draw_text(const Canvas *cv, const AaFont *font, int32_t x, int32_t cy,
                                const char *s, uint32_t fg, uint32_t bg) {
    return draw_text_n(cv, font, x, font_y_for_cy(font, cy), s, 256, 0, fg, bg);
}

static inline int32_t draw_text_clip(const Canvas *cv, const AaFont *font, int32_t x, int32_t cy,
                                     int32_t max_x, const char *s, uint32_t fg, uint32_t bg) {
    return draw_text_n(cv, font, x, font_y_for_cy(font, cy), s, 256, max_x, fg, bg);
}

static inline void draw_text_mid(const Canvas *cv, const AaFont *font, int32_t cx, int32_t cy,
                                 const char *s, uint32_t fg, uint32_t bg) {
    int32_t w = text_w(font, s);
    draw_text_n(cv, font, cx - (w >> 1), font_y_for_cy(font, cy), s, 256, 0, fg, bg);
}

static inline void draw_text_right(const Canvas *cv, const AaFont *font, int32_t rx, int32_t cy,
                                   const char *s, uint32_t fg, uint32_t bg) {
    int32_t w = text_w(font, s);
    draw_text_n(cv, font, rx - w, font_y_for_cy(font, cy), s, 256, 0, fg, bg);
}

/* Write-only 2-pass broadcast shadowed text for 100% transparent Glass HUD over live video:
 * Pass 1 paints a 1px cardinal halo + (+1,+1) drop shadow across the whole string (zero VRAM reads);
 * Pass 2 draws smooth 2-bit AA glyphs blended onto shadow_col for crisp edges on bright skies & darks. */
static int32_t draw_text_shadow_n(const Canvas *cv, const AaFont *font, int32_t x, int32_t y,
                                  const char *s, int32_t max_chars, int32_t max_x,
                                  uint32_t fg, uint32_t shadow_col) {
    int32_t cx = x, cnt = 0;
    const char *sp = s;
    while (*sp && *sp != '\n' && cnt < max_chars) {
        const AaGlyph *g = &font->glyphs[map_osd_char((uint8_t)*sp++)];
        cnt++;
        if (max_x > 0 && cx + (int32_t)g->adv > max_x) break;
        int32_t gw = (int32_t)g->w;
        int32_t gh = (int32_t)g->h;
        if (gw > 0 && gh > 0) {
            const uint8_t *dp = font->data + g->off;
            uint32_t p = 0u;
            int32_t px0 = cx + (int32_t)g->xoff;
            for (int32_t row = 0; row < gh; row++) {
                int32_t py = y + (int32_t)g->yoff + row;
                if (py < -1 || py > cv->h) {
                    p += (uint32_t)gw;
                    continue;
                }
                volatile uint32_t *r_up  = (py > 0 && py - 1 < cv->h)      ? (volatile uint32_t *)(cv->base + (py - 1) * cv->stride) : 0;
                volatile uint32_t *r_mid = (py >= 0 && py < cv->h)         ? (volatile uint32_t *)(cv->base + py * cv->stride)       : 0;
                volatile uint32_t *r_dn  = (py + 1 >= 0 && py + 1 < cv->h) ? (volatile uint32_t *)(cv->base + (py + 1) * cv->stride) : 0;
                for (int32_t col = 0; col < gw; col++) {
                    uint32_t lv = (dp[p >> 2] >> (6u - ((p & 3u) << 1))) & 3u;
                    p++;
                    if (lv >= 2u) {
                        int32_t px = px0 + col;
                        if (r_mid) {
                            if (px - 1 >= 0 && px - 1 < cv->w) r_mid[px - 1] = shadow_col;
                            if (px + 1 >= 0 && px + 1 < cv->w) r_mid[px + 1] = shadow_col;
                        }
                        if (r_up && px >= 0 && px < cv->w) r_up[px] = shadow_col;
                        if (r_dn) {
                            if (px >= 0 && px < cv->w)         r_dn[px]     = shadow_col;
                            if (px + 1 >= 0 && px + 1 < cv->w) r_dn[px + 1] = shadow_col;
                        }
                    }
                }
            }
        }
        cx += (int32_t)g->adv;
    }
    return draw_text_n(cv, font, x, y, s, max_chars, max_x, fg, shadow_col);
}

static inline int32_t draw_text_hud(const Canvas *cv, const AaFont *font, int32_t x, int32_t cy,
                                    const char *s, uint32_t fg) {
    return draw_text_shadow_n(cv, font, x, font_y_for_cy(font, cy), s, 256, 0, fg, COL_HUD_SHADOW);
}

static inline int32_t draw_text_hud_clip(const Canvas *cv, const AaFont *font, int32_t x, int32_t cy,
                                         int32_t max_x, const char *s, uint32_t fg) {
    return draw_text_shadow_n(cv, font, x, font_y_for_cy(font, cy), s, 256, max_x, fg, COL_HUD_SHADOW);
}

static inline void draw_text_hud_right(const Canvas *cv, const AaFont *font, int32_t rx, int32_t cy,
                                       const char *s, uint32_t fg) {
    int32_t w = text_w(font, s);
    draw_text_shadow_n(cv, font, rx - w, font_y_for_cy(font, cy), s, 256, 0, fg, COL_HUD_SHADOW);
}

/* Word-wrap up to 2 lines vertically centered inside a [DISP] info block! */
static void draw_text_wrap2(const Canvas *cv, const AaFont *font, int32_t x, int32_t box_cy,
                            int32_t max_w, int32_t line_step, const char *s, int32_t len,
                            uint32_t fg, uint32_t bg) {
    int32_t s0 = 0;
    while (s0 < len && s[s0] == ' ') s0++;
    if (s0 >= len) return;

    int32_t w = 0, last_sp = -1, j = s0;
    while (j < len) {
        w += (int32_t)font->glyphs[map_osd_char((uint8_t)s[j])].adv;
        if (w > max_w) break;
        if (s[j] == ' ') last_sp = j;
        j++;
    }

    if (j >= len) {
        /* Fits on a single crisp line: vertically centered in the block */
        draw_text_n(cv, font, x, font_y_for_cy(font, box_cy), s + s0, len - s0, 0, fg, bg);
        return;
    }

    int32_t split = (last_sp > s0) ? last_sp : j;
    int32_t s1 = (last_sp > s0) ? (last_sp + 1) : j;
    while (s1 < len && s[s1] == ' ') s1++;

    int32_t cy1 = box_cy - (line_step >> 1);
    int32_t cy2 = box_cy + (line_step >> 1);
    draw_text_n(cv, font, x, font_y_for_cy(font, cy1), s + s0, split - s0, 0, fg, bg);
    if (s1 < len) {
        draw_text_n(cv, font, x, font_y_for_cy(font, cy2), s + s1, len - s1, x + max_w, fg, bg);
    }
}

/* Crisp square hardware keycap + action label for Footers & [DISP] Card (XL 20px) */
static int32_t measure_keycap_pair(const char *key, const char *lab, int32_t kpad) {
    return (text_w(&FONT_SM, key) + kpad) + 6 + text_w(&FONT_SM, lab);
}

static int32_t draw_keycap_pair_bg(const Canvas *cv, int32_t x, int32_t cy,
                                   const char *key, const char *lab, int32_t kpad, int32_t gap_after,
                                   uint32_t key_bg, uint32_t lab_bg, int shadowed) {
    int32_t kw = text_w(&FONT_SM, key) + kpad;
    int32_t kh = 28;
    int32_t ky = cy - (kh >> 1);
    fill_rect(cv, x, ky, kw, kh, key_bg);
    draw_box(cv, x, ky, kw, kh, 1, COL_STEEL);
    draw_text_mid(cv, &FONT_SM, x + (kw >> 1), cy, key, COL_WHITE, key_bg);
    int32_t lx = x + kw + 6;
    int32_t lw = shadowed
        ? draw_text_hud(cv, &FONT_SM, lx, cy, lab, COL_TEXT)
        : draw_text(cv, &FONT_SM, lx, cy, lab, COL_MUTED, lab_bg);
    return lx + lw + gap_after;
}

static int32_t str_len(const char *s) {
    int32_t n = 0;
    while (s[n]) n++;
    return n;
}

static void str_copy(char *dst, const char *src, int32_t max_len) {
    int32_t i = 0;
    while (i + 1 < max_len && src[i]) {
        dst[i] = src[i];
        i++;
    }
    dst[i] = '\0';
}

static void fmt_uint(uint32_t v, char *buf) {
    int n = 0;
    uint32_t d1000 = 0, d100 = 0, d10 = 0;
    while (v >= 1000u) { v -= 1000u; d1000++; }
    while (v >= 100u)  { v -= 100u;  d100++; }
    while (v >= 10u)   { v -= 10u;   d10++; }
    if (d1000) buf[n++] = (char)('0' + d1000);
    if (d1000 || d100) buf[n++] = (char)('0' + d100);
    if (d1000 || d100 || d10) buf[n++] = (char)('0' + d10);
    buf[n++] = (char)('0' + v);
    buf[n] = '\0';
}

static void fmt_signed(int32_t v, const char *suffix, char *buf) {
    int n = 0;
    if (v > 0) {
        buf[n++] = '+';
    } else if (v < 0) {
        buf[n++] = '-';
        v = -v;
    }
    char num[8];
    fmt_uint((uint32_t)v, num);
    for (int i = 0; num[i]; i++) buf[n++] = num[i];
    if (suffix) {
        for (int i = 0; suffix[i]; i++) buf[n++] = suffix[i];
    }
    buf[n] = '\0';
}

/* -------------------------------------------------------------------------
 * Tab & Item Topology (5 Native Tabs + ★ HOME Cockpit = 39 Controls)
 * ------------------------------------------------------------------------- */
static const uint32_t TAB_ACCENTS[NUM_TABS] = {
    COL_V6_DOM_SENSOR,  /* 1. CAPTEUR — Cyan Titane  */
    COL_V6_DOM_COLOR,   /* 2. COULEUR — Ambre Chaud  */
    COL_V6_DOM_ASSIST,  /* 3. ASSIST  — Bleu Cobalt  */
    COL_V6_DOM_AUDIO,   /* 4. AUDIO   — Vert Nagra   */
    COL_V6_DOM_OSD,     /* 5. OSD     — Argent Acier */
    COL_V6_DOM_HOME     /* 6. ★ HOME  — Or Cinéma    */
};

/*
 * 17-item Color / Film Ring:
 *   { photo_style_id, slot27_bank_id (0xFF = fixed slot / stock style) }
 */
#define FILM_RING_LEN 17
typedef struct {
    uint8_t style_id;
    uint8_t bank_id;
} FilmRingEntry;

static const FilmRingEntry FILM_RING[FILM_RING_LEN] = {
    { 6u,  0u    }, /* 0:  Kodak Portra 400    (slot 27 -> bank[0]) */
    { 5u,  0xFFu }, /* 1:  Fuji Classic Chrome (slot 28)            */
    { 6u,  4u    }, /* 2:  Fuji Eterna Cinema  (slot 27 -> bank[4]) */
    { 6u,  5u    }, /* 3:  Fuji Classic Neg.   (slot 27 -> bank[5]) */
    { 6u,  6u    }, /* 4:  Fuji Nostalgic Neg  (slot 27 -> bank[6]) */
    { 1u,  0xFFu }, /* 5:  Kodak Kodachrome 64 (slot 29)            */
    { 12u, 0xFFu }, /* 6:  CineStill 800T      (slot 30, CinelikeV) */
    { 6u,  7u    }, /* 7:  Kodak 2383 Print    (slot 27 -> bank[7]) */
    { 6u,  8u    }, /* 8:  SD Custom LUT       (slot 27 -> bank[8]) */
    { 0u,  0xFFu }, /* 9:  Standard                                 */
    { 2u,  0xFFu }, /* 10: Natural                                  */
    { 11u, 0xFFu }, /* 11: Cinelike D          (GH5S id=11)         */
    { 13u, 0xFFu }, /* 12: Like709                                  */
    { 14u, 0xFFu }, /* 13: V-Log L                                  */
    { 15u, 0xFFu }, /* 14: HLG                                      */
    { 16u, 0xFFu }, /* 15: L.Monochrome D                           */
    { 3u,  0xFFu }  /* 16: Monochrome                               */
};

#define NUM_NATIVE_TABS 5u
#define FAV_MAX_ROWS    12u

static const uint8_t TAB_COUNTS[NUM_NATIVE_TABS] = { 9u, 8u, 8u, 6u, 8u };

static const uint8_t TAB_ITEMS[NUM_NATIVE_TABS][9] = {
    /* 1. SENSOR (9) */ {
        ITEM_SENSOR_FMT, ITEM_REC_CODEC, ITEM_RAW_VIDEO, ITEM_HIRES_BURST, ITEM_DUAL_ISO, ITEM_SS_GAIN, ITEM_LUMINANCE, ITEM_SILENT, ITEM_STEALTH_REC
    },
    /* 2. COLOR  (8) */ {
        ITEM_FILM_STYLE, ITEM_WB_MODE, ITEM_CONTRAST, ITEM_SHARPNESS, ITEM_NR, ITEM_ISP_ORGANIC, ITEM_SATURATION, ITEM_VLOG_ASSIST, 0u
    },
    /* 3. ASSIST (8) */ {
        ITEM_CROPMASK, ITEM_FALSE_COLOR, ITEM_WAVEFORM, ITEM_AF_MODE, ITEM_PEAKING, ITEM_ZEBRA, ITEM_CONST_PREV, ITEM_LV_BOOST, 0u
    },
    /* 4. AUDIO  (6) */ {
        ITEM_LPCM, ITEM_MIC_GAIN, ITEM_MIC_LIMITER, ITEM_WIND_CUT, ITEM_HP_VOL, ITEM_AUDIO_MON, 0u, 0u, 0u
    },
    /* 5. OSD    (8) */ {
        ITEM_HUD_MODE, ITEM_EVF_HUD, ITEM_LV_OVERLAYS, ITEM_USER_MODE, ITEM_SD_LUT, ITEM_SD_CFG, ITEM_WIFI_AP, ITEM_LANG, 0u
    }
};

static inline int is_item_fav(uint32_t iid) {
    volatile OsdHist *hh = get_hist();
    if (iid < 32u) return ((hh->fav_lo >> iid) & 1u) != 0u;
    if (iid < NUM_ITEMS) return ((hh->fav_hi >> (iid - 32u)) & 1u) != 0u;
    return 0;
}

static uint32_t tab_row_count(uint32_t tab) {
    if (tab == TAB_FAV) {
        uint32_t cnt = 0u;
        for (uint32_t t = 0u; t < NUM_NATIVE_TABS; t++) {
            for (uint32_t r = 0u; r < TAB_COUNTS[t]; r++) {
                if (is_item_fav(TAB_ITEMS[t][r])) {
                    cnt++;
                    if (cnt >= FAV_MAX_ROWS) return FAV_MAX_ROWS;
                }
            }
        }
        return cnt;
    }
    if (tab >= NUM_NATIVE_TABS) return 6u;
    return (uint32_t)TAB_COUNTS[tab];
}

static uint32_t flat_item_id(uint32_t tab, uint32_t row) {
    if (tab == TAB_FAV) {
        uint32_t idx = 0u;
        for (uint32_t t = 0u; t < NUM_NATIVE_TABS; t++) {
            for (uint32_t r = 0u; r < TAB_COUNTS[t]; r++) {
                uint32_t iid = TAB_ITEMS[t][r];
                if (is_item_fav(iid)) {
                    if (idx == row) return iid;
                    idx++;
                }
            }
        }
        return ITEM_SENSOR_FMT;
    }
    if (tab >= NUM_NATIVE_TABS) tab = 0u;
    uint32_t rcnt = (uint32_t)TAB_COUNTS[tab];
    if (row >= rcnt) row = 0u;
    return (uint32_t)TAB_ITEMS[tab][row];
}

static uint32_t item_native_tab(uint32_t iid) {
    for (uint32_t t = 0u; t < NUM_NATIVE_TABS; t++) {
        for (uint32_t r = 0u; r < TAB_COUNTS[t]; r++) {
            if (TAB_ITEMS[t][r] == iid) return t;
        }
    }
    return 0u;
}

static uint32_t sync_menu_scroll(volatile OsdHist *hh, uint32_t tab, uint32_t row, uint32_t rcnt) {
    if (tab == TAB_FAV) {
        uint32_t pg = (row >= 8u) ? 1u : 0u;
        hh->menu_scroll = (uint8_t)pg;
        return pg;
    }
    uint32_t max_vis = (tab == 3u) ? 4u : 6u;
    if (rcnt <= max_vis) {
        hh->menu_scroll = 0u;
        return 0u;
    }
    uint32_t sc = (uint32_t)hh->menu_scroll;
    uint32_t max_sc = rcnt - max_vis;
    if (sc > max_sc) sc = max_sc;
    if (row < sc) sc = row;
    else if (row >= sc + max_vis) sc = row - max_vis + 1u;
    hh->menu_scroll = (uint8_t)sc;
    return sc;
}

static void toggle_item_fav(volatile OsdCtrl *c, uint32_t iid) {
    if (iid >= NUM_ITEMS) return;
    volatile OsdHist *hh = get_hist();
    int was_fav = is_item_fav(iid);
    if (!was_fav && tab_row_count(TAB_FAV) >= FAV_MAX_ROWS) {
        /* Cap at 12 Favorites (2 clean 6-row pages) */
        hh->fav_toast_added = 2u; /* FULL */
        hh->fav_toast_timer = 120u;
        c->last_menu_tab = 0xFFFFFFFFu;
        return;
    }
    if (iid < 32u) hh->fav_lo ^= (1u << iid);
    else           hh->fav_hi ^= (1u << (iid - 32u));
    hh->fav_toast_added = was_fav ? 0u : 1u;
    hh->fav_toast_timer = 120u;
    uint32_t cur_tab = (c->menu_cursor >> 16);
    if (cur_tab == TAB_FAV) {
        uint32_t ncnt = tab_row_count(TAB_FAV);
        uint32_t crow = (c->menu_cursor & 0xFFFFu);
        if (ncnt == 0u) crow = 0u;
        else if (crow >= ncnt) crow = ncnt - 1u;
        c->menu_cursor = (cur_tab << 16) | crow;
    }
    c->last_menu_tab = 0xFFFFFFFFu;
}

/* Pure shift-subtract unsigned division (zero __aeabi_uidiv / zero libgcc!) */
static uint32_t div_u32(uint32_t num, uint32_t den) {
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

static inline uint32_t get_lang_idx(volatile OsdCtrl *c) {
    uint32_t l = (c->flags & FLAG_LANG_MASK) >> FLAG_LANG_SHIFT;
    return (l < NUM_LANGS) ? l : LANG_EN;
}

/* -------------------------------------------------------------------------
 * Hardware 3D LUT Bank Router (Slot 27 Dynamic Descriptor Switcher)
 * ------------------------------------------------------------------------- */
static inline void clean_dcache_range(uintptr_t start_va, uint32_t byte_len) {
    uint32_t va  = (uint32_t)start_va & ~31u;
    uint32_t end = ((uint32_t)start_va + byte_len + 31u) & ~31u;
    __asm__ volatile ("dmb sy" ::: "memory");
    for (; va < end; va += 32u) {
        __asm__ volatile ("mcr p15, 0, %0, c7, c10, 1" :: "r"(va) : "memory");
    }
    __asm__ volatile ("dsb sy" ::: "memory");
}

static void route_slot27_bank(volatile OsdCtrl *c, uint8_t bank_id) {
    c->active_film_bank = bank_id;
    if (*(volatile uint32_t *)ADDR_LUT_SLOT27_DESC == 0u) return;
    if (bank_id >= 9u) return;
    uint32_t desc_va = *(volatile uint32_t *)(ADDR_FILM_BANK_TBL + (uint32_t)bank_id * 4u);
    if (desc_va >= 0x06AA3000u && desc_va < 0x06AD8000u) {
        *(volatile uint32_t *)ADDR_LUT_SLOT27_DESC = desc_va;
        *(volatile uint32_t *)(ADDR_LUT_SLOT27_DESC | 0x80000000u) = desc_va;
        clean_dcache_range(ADDR_LUT_SLOT27_DESC, 4u);
    }
}

/* -------------------------------------------------------------------------
 * Hardware State Readers & Lock Guards
 * ------------------------------------------------------------------------- */
static int is_isp_tone_locked(void) {
    uint8_t st = *(volatile uint8_t *)ADDR_PHOTO_STYLE_CUR;
    return (st == 13u || st == 14u || st == 15u);
}

static int is_isp_sat_locked(void) {
    uint8_t st = *(volatile uint8_t *)ADDR_PHOTO_STYLE_CUR;
    return (st == 3u || st == 4u || st == 16u || st == 13u || st == 14u || st == 15u);
}

static int is_luminance_locked(void) {
    uint8_t st = *(volatile uint8_t *)ADDR_PHOTO_STYLE_CUR;
    return (st == 14u || st == 15u);
}

static uint32_t get_isp_organic_mode(void) {
    uint32_t m = *(volatile uint32_t *)ADDR_G_ISP_ORGANIC_UNC;
    return (m <= 2u) ? m : 0u;
}

static const char *get_isp_organic_label(uint32_t m) {
    if (m == 1u) return "ORGANIC 0-SHP";
    if (m == 2u) return "PURE 0-SHP/NR";
    return "STOCK";
}

static uint8_t hires_target_frames(uint8_t mode) {
    if (mode == HIRES_6_RAW)  return 6u;
    if (mode == HIRES_8_RAW)  return 8u;
    if (mode == HIRES_12_RAW) return 12u;
    return 0u;
}

static const char *get_hires_label(uint8_t mode) {
    if (mode == HIRES_6_RAW)  return "6 RAW (25MP)";
    if (mode == HIRES_8_RAW)  return "8 RAW (45MP)";
    if (mode == HIRES_12_RAW) return "12 RAW (MAX)";
    return "OFF";
}

static const char *get_raw_video_label(uint8_t mode) {
    if (mode == RAW_MODE_1080P)      return "1080p 12b (16:9)";
    if (mode == RAW_MODE_800P_SCOPE) return "800p 12b (2.40)";
    return "OFF";
}

static inline int is_raw_rec_active(void) {
    volatile RawRecCtrl *rc = RAW_REC_PTR;
    return (rc->magic == RAW_REC_MAGIC) && (rc->ui_state != RAW_ST_IDLE);
}

static void sync_hires_drive_mode(uint8_t mode) {
    /* Ready-gated & seq-confirmed shutter shots work natively in [S] Single without touching Drive Dial! */
    (void)mode;
}

static int is_still_capture_busy(void) {
    /* Exact ROM V2.5 S2-accept shutter-ready gates (0x062770B6 / 0x06278A70 / 0x062BF7B4):
     * if any of these live flags is set, FN_INJECT_KEY_W0(KEY_SHUTTER_FULL, 0) is silently dropped.
     * Deliberately excludes LiveView AF tracking (0x081A0458/5A) so AF-C / Quick-AF never stalls
     * SR_WAIT_READY — AF lock during capture is naturally handled by SR_HOLD_UNTIL_FIRED. */
    if (*(volatile uint32_t *)(ADDR_STILL_CAP_BASE + 0x14u) != 0u) return 1; /* 0x062BEB7A: capture active */
    if (*(volatile uint32_t *)(ADDR_STILL_CAP_BASE + 0x18u) != 0u) return 1; /* 0x062C1256: post-shot busy */
    if (*(volatile uint32_t *)(ADDR_STILL_CAP_BASE + 0x20u) != 0u) return 1; /* 0x062BE6CA: shutter seq active */
    if (*(volatile uint16_t *)(ADDR_STILL_CAP_BASE + 0x0Au) != 0u) return 1; /* 0x062C301E: shutter pending */
    if ((*(volatile uint16_t *)(ADDR_STILL_CAP_BASE + 0x0Eu) & 0x0100u) != 0u) return 1; /* 0x062BF7BA */
    if (*(volatile uint8_t *)ADDR_CAP_LOCKOUT != 0u) return 1;               /* 0x062C2052: capture lockout */
    return 0;
}

static uint32_t hires_shots_taken(volatile OsdHist *hh) {
    uint16_t cur_seq = *(volatile uint16_t *)ADDR_STILL_SHOT_SEQ;
    return (cur_seq >= hh->sr_start_seq)
         ? (uint32_t)(cur_seq - hh->sr_start_seq)
         : (uint32_t)(255u + (uint32_t)cur_seq - (uint32_t)hh->sr_start_seq);
}

static void stop_hires_burst_now(volatile OsdHist *hh, int completed) {
    uint32_t shtr_mask = (KEY_SHUTTER_FULL | KEY_SHUTTER_HALF);
    if (hh->sr_state == 2u || hh->sr_state == 4u || (*(volatile uint32_t *)ADDR_HELD_KEYS_W0 & shtr_mask) != 0u) {
        ((void (*)(uint32_t, uint32_t))FN_INJECT_KEY_W0)(shtr_mask, 2u);
    }
    if (hh->sr_state == 1u || hh->sr_state == 2u || hh->sr_state == 4u) {
        uint32_t taken = hires_shots_taken(hh);
        if (taken > (uint32_t)hh->sr_target) taken = (uint32_t)hh->sr_target;
        hh->sr_saved_rate       = (uint8_t)taken;
        hh->sr_toast_ok         = completed ? 1u : 0u;
        hh->sr_toast_timer      = (taken > 0u || completed) ? 150u : 0u;
        hh->sr_state            = 3u;
        hh->sr_burst_mode       = 0u;
        hh->sr_release_sent     = 0u;
        hh->sr_drive_overridden = 0u;
        hh->sr_phys_held        = 0u;
        hh->sr_timer            = 50u; /* 500ms cooldown */
    } else if (hh->sr_state != 3u) {
        hh->sr_state            = 0u;
        hh->sr_burst_mode       = 0u;
        hh->sr_release_sent     = 0u;
        hh->sr_drive_overridden = 0u;
        hh->sr_phys_held        = 0u;
        hh->sr_timer            = 0u;
    }
}

static int is_wifi_active(void) {
    if (*(volatile uint32_t *)ADDR_WIFI_INIT_GUARD == 0u) return 0;
    if (*(volatile uint32_t *)ADDR_NETMW_INIT_FLAG != 1u) return 0;
    return (*(volatile uint32_t *)ADDR_WIFI_STATE != 0u) ? 1 : 0;
}

static inline int is_photo_wide_3x2(void) {
    uint32_t cfg = *(volatile uint32_t *)ADDR_G_CONFIG_FLAGS;
    uint32_t pwh = *(volatile uint32_t *)ADDR_G_PHOTO_RAW_WH;
    return (cfg != 0xFFFFFFFFu) && ((cfg & (1u << 6)) != 0u)
        && (pwh != 0u && pwh != 0xFFFFFFFFu && (pwh & 0xFFFFu) == 4128u && ((pwh >> 16) & 0xFFFFu) == 2752u);
}

static const char *get_aspect_label(int compact) {
    uint16_t ar = *(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO;
    if (!is_creative_video_mode()) {
        uint32_t pwh = *(volatile uint32_t *)ADDR_G_PHOTO_RAW_WH;
        uint32_t pw = pwh & 0xFFFFu;
        uint32_t ph = (pwh >> 16) & 0xFFFFu;
        int has_p_og = (pwh != 0u && pwh != 0xFFFFFFFFu && pw >= 4000u);
        if (ar == 0x0100u) {
            if (has_p_og) {
                if (pw == 4128u && ph == 2752u) return compact ? "3:2 OG" : "3:2 OG 4128\x87" "2752";
                if (pw == 4144u)                return compact ? "Open Gate" : "Open Gate 4144\x87" "2768";
                return compact ? "Open Gate" : "Open Gate 4080\x87" "2768";
            }
            return compact ? "4:3" : "4:3 3680\x87" "2760";
        }
        if (ar == 0x0200u) {
            if (has_p_og && pw == 4128u && ph == 2752u) return compact ? "3:2 OG" : "3:2 OG 4128\x87" "2752";
            return compact ? "3:2" : "3:2 3840\x87" "2560";
        }
        if (ar == 0x0300u) return compact ? "16:9" : "16:9 4016\x87" "2256";
        if (ar == 0x0400u) return compact ? "1:1"  : "1:1 2752\x87" "2752";
        return "Auto";
    }
    uint32_t cfg = *(volatile uint32_t *)ADDR_G_CONFIG_FLAGS;
    int has_og   = (cfg != 0xFFFFFFFFu) && ((cfg & (1u << 5)) != 0u);
    int wide_og  = (cfg != 0xFFFFFFFFu) && ((cfg & (1u << 6)) != 0u);
    if (ar == 0x0300u) {
        if (wide_og) return compact ? "3:2 OG"    : "3:2 OG 3744\x87" "2496";
        if (has_og)  return compact ? "Open Gate" : "Open Gate 3680\x87" "2496";
        return compact ? "16:9 UHD" : "16:9 UHD 4K";
    }
    if (ar == 0x0200u) return compact ? "3:2 MFT" : "3:2 MFT 3744\x87" "2496";
    if (ar == 0x0100u) return compact ? "4:3 Ana" : "4:3 Ana 3328\x87" "2496";
    if (ar == 0x0400u) return compact ? "1:1"     : "1:1 2496\x87" "2496";
    return "4K/A Auto";
}

static const char *get_lpcm_label(int compact, const UiStrings *s) {
    uint8_t x = *(volatile uint8_t *)ADDR_EEP_XLR_SETTING;
    if (x == 3u) return compact ? "96k/24b" : "96kHz 24-bit";
    if (x == 2u) return compact ? "48k/24b" : "48kHz 24-bit";
    if (x == 1u) return compact ? "48k/16b" : "48kHz 16-bit";
    return compact ? "INT 16b" : s->lpcm_int16;
}

static const char *get_film_label(volatile OsdCtrl *c, int compact, const UiStrings *s) {
    uint8_t st = *(volatile uint8_t *)ADDR_PHOTO_STYLE_CUR;
    if (st == 6u) {
        switch (c->active_film_bank) {
            case 4u: return compact ? "Fuji Eterna" : "Fuji Eterna Cinema";
            case 5u: return compact ? "Classic Neg" : "Fuji Classic Neg.";
            case 6u: return compact ? "Nostalgic"   : "Fuji Nostalgic Neg";
            case 7u: return compact ? "Kodak 2383"  : "Kodak 2383 Print";
            case 8u: return (const char *)c->sd_lut_name;
            default: return compact ? "Portra 400"  : "Kodak Portra 400";
        }
    }
    switch (st) {
        case 5u:  return compact ? "Classic Chr"  : "Fuji Classic Chrome";
        case 1u:  return compact ? "Kodachrome"   : "Kodak Kodachrome 64";
        case 12u: return compact ? "CineStill800" : "CineStill 800T";
        case 2u:  return s->film_natural;
        case 0u:  return "Standard";
        case 11u: return "Cinelike D";
        case 14u: return "V-Log L";
        case 15u: return "HLG";
        case 16u: return "L.Monochrome D";
        case 4u:  return "L.Monochrome";
        case 3u:  return "Monochrome";
        case 13u: return "Like709";
        default:  return "Custom";
    }
}

static const char *get_mask_label(uint32_t m, const UiStrings *s) {
    switch (m) {
        case MASK_XPAN_65_24:    return s->mask_xpan;
        case MASK_239_BLACK:     return s->mask_239_blk;
        case MASK_239_LINES:     return s->mask_239_lin;
        case MASK_239_PLUS_9_16: return "2.39 + 9:16";
        case MASK_185_FLAT:      return s->mask_185;
        case MASK_9_16_VERT:     return s->mask_916;
        case MASK_GOLDEN_PHI:    return s->mask_phi;
        case MASK_GRID_3X3:      return s->mask_grid3;
        case MASK_CENTER_CROSS:  return s->mask_cross;
        case MASK_16_9:          return "OG 16:9";
        case MASK_4_5_VERT:      return "4:5";
        case MASK_ANA_20X:       return "Ana 2.0\x87 2.39";
        case MASK_ANA_15X:       return "Ana 1.5\x87 2.39";
        case MASK_ANA_133X:      return "Ana 1.33\x87 2.39";
        case MASK_OG_4_3:        return "OG 4:3";
        case MASK_M43_3_2:       return "M43 3:2";
        case MASK_M43_4_3:       return "M43 4:3";
        case MASK_M43_16_9:      return "M43 16:9";
        default:                 return "OFF";
    }
}

/* Verified White Balance Ring (SetCamProp #18 -> table 0x08187DF8) */
#define WB_RING_LEN 11
static const uint8_t WB_RING[WB_RING_LEN] = {
    0u,   /* 0:  AWB */
    19u,  /* 1:  AWBc (Cool) */
    20u,  /* 2:  AWBw (Warm) */
    1u,   /* 3:  Daylight */
    2u,   /* 4:  Cloudy */
    3u,   /* 5:  Shade */
    4u,   /* 6:  Tungsten */
    10u,  /* 7:  Kelvin K1 */
    11u,  /* 8:  Kelvin K2 */
    12u,  /* 9:  Kelvin K3 */
    13u   /* 10: Kelvin K4 */
};

static uint8_t read_live_wb_mode(void) {
    uint8_t m = *(volatile uint8_t *)ADDR_WB_MODE;
    if (m > 24u) m = *(volatile uint8_t *)ADDR_EEP_WB_MODE;
    return (m <= 24u) ? m : 0u;
}

static int get_wb_ring_idx(void) {
    uint8_t m = read_live_wb_mode();
    for (int i = 0; i < WB_RING_LEN; i++) {
        if (WB_RING[i] == m) return i;
    }
    if (m >= 21u && m <= 24u) return 7 + (int)(m - 21u);
    return 0;
}

static const char *fmt_wb_mode_full(char *buf) {
    uint8_t m = read_live_wb_mode();
    if ((m >= 10u && m <= 13u) || (m >= 21u && m <= 24u)) {
        uint32_t slot = (m >= 21u) ? (uint32_t)(m - 21u)
                      : ((m == 10u) ? (*(volatile uint8_t *)ADDR_WB_K_SLOT & 3u) : (uint32_t)(m - 10u));
        uint32_t k = *(volatile uint16_t *)(ADDR_WB_K_TABLE + (slot << 1));
        if (k >= 25u && k <= 100u) k *= 100u;
        int p = 0;
        buf[p++] = 'K';
        buf[p++] = (char)('1' + (slot & 3u));
        if (k >= 2500u && k <= 10000u) {
            buf[p++] = ' ';
            char nb[12];
            fmt_uint(k, nb);
            for (int i = 0; nb[i]; i++) buf[p++] = nb[i];
            buf[p++] = 'K';
        }
        buf[p] = '\0';
        return buf;
    }
    switch (m) {
        case 0u:  return "AWB";
        case 19u: return "AWBc (Cool)";
        case 20u: return "AWBw (Warm)";
        case 1u:  return "Daylight";
        case 2u:  return "Cloudy";
        case 3u:  return "Shade";
        case 4u:  return "Tungsten 3200K";
        case 5u:  return "Flash";
        case 6u:
        case 7u:
        case 9u:
        case 18u: return "Custom Set";
        default:  return "AWB";
    }
}

static const uint8_t FC_RING_ORDER[FC_COUNT] = {
    FC_OFF, FC_VLOG_L, FC_REC709, FC_SPECTRUM, FC_MONO_BW
};

static int fc_mode_to_step(uint8_t fc) {
    for (int i = 0; i < (int)FC_COUNT; i++) {
        if (FC_RING_ORDER[i] == fc) return i;
    }
    return 0;
}

static const char *get_fc_label(uint8_t fc, const UiStrings *s) {
    if (fc == FC_VLOG_L)   return s->fc_vlog;
    if (fc == FC_REC709)   return s->fc_709;
    if (fc == FC_SPECTRUM) return s->fc_spec;
    if (fc == FC_MONO_BW)  return s->fc_bw;
    return "OFF";
}

static const char *get_wf_label(uint8_t wf, uint32_t lang) {
    if (wf == WF_BR)   return (lang == LANG_FR) ? "Waveform BD" : "Waveform BR";
    if (wf == WF_BL)   return (lang == LANG_FR) ? "Waveform BG" : "Waveform BL";
    if (wf == WF_SPOT) return "Spot IRE %";
    return "OFF";
}

static uint8_t read_peaking_level(void) {
    uint32_t on = ((*(volatile uint32_t *)ADDR_EEP_CUST_BITS) >> 27) & 1u;
    if (!on) return 0u;
    uint32_t hi = ((*(volatile uint32_t *)ADDR_EEP_CUST_BITS) >> 26) & 1u;
    uint8_t eep = *(volatile uint8_t *)ADDR_EEP_PEAK_LVL;
    if (eep == 2u || hi != 0u) return 2u;
    return 1u;
}

static int get_film_ring_idx(volatile OsdCtrl *c) {
    uint8_t cur = *(volatile uint8_t *)ADDR_PHOTO_STYLE_CUR;
    if (cur == 6u) {
        uint8_t b = c->active_film_bank;
        for (int i = 0; i < FILM_RING_LEN; i++) {
            if (FILM_RING[i].style_id == 6u && FILM_RING[i].bank_id == b) return i;
        }
        return 0;
    }
    for (int i = 0; i < FILM_RING_LEN; i++) {
        if (FILM_RING[i].style_id == cur) return i;
    }
    return 0;
}

static int get_aspect_ring_cnt(void) {
    return (!is_creative_video_mode() && is_photo_wide_3x2()) ? 3 : 4;
}

static int get_aspect_ring_idx(void) {
    static const uint16_t AR_VID[4]      = { 0x0300u, 0x0200u, 0x0100u, 0x0400u };
    static const uint16_t AR_PHO[4]      = { 0x0100u, 0x0200u, 0x0300u, 0x0400u };
    static const uint16_t AR_PHO_WIDE[3] = { 0x0200u, 0x0300u, 0x0400u };
    uint16_t cur = *(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO;
    if (!is_creative_video_mode() && is_photo_wide_3x2()) {
        if (cur == 0x0100u) return 0; /* 4:3 slot also maps to 3:2 OG 4128x2752 */
        for (int i = 0; i < 3; i++) if (AR_PHO_WIDE[i] == cur) return i;
        return 0;
    }
    const uint16_t *ring = is_creative_video_mode() ? AR_VID : AR_PHO;
    for (int i = 0; i < 4; i++) if (ring[i] == cur) return i;
    return 0;
}

/* ROM-verified 10-bit 4:2:2 Video Rec Quality pairs across BOTH .MOV (fmt=6: 0x80..0xA8)
 * AND MP4-LPCM (fmt=7: 0x2E..0x57) (ROM 0x063E5C74 / 0x0638AF94):
 * Pure 2-step 10-bit toggle (LongGOP 10-bit <-> ALL-I 10-bit) within the active container/fps/res. */
typedef struct { uint8_t longg; uint8_t alli; uint8_t is_fhd; } MovieQualPair;
static const MovieQualPair MOVIE_10B_PAIRS[26] = {
    /* .MOV (fmt=6) 4K/A (Open Gate / 3:2 / 4:3 / 1:1) */
    { 0x96u, 0x97u, 0u }, /* MOV 4K/A 25p / 29.97p */
    { 0x99u, 0x9Au, 0u }, /* MOV 4K/A 23.98p */
    { 0x9Cu, 0x9Du, 0u }, /* MOV 4K/A 24.00p CINEMA */
    /* .MOV (fmt=6) UHD 4K */
    { 0x8Au, 0x8Bu, 0u }, /* MOV UHD 25p / 29.97p */
    { 0x8Eu, 0x8Fu, 0u }, /* MOV UHD 23.98p */
    { 0x91u, 0x92u, 0u }, /* MOV UHD 24.00p CINEMA */
    /* .MOV (fmt=6) C4K */
    { 0x82u, 0x80u, 0u }, /* MOV C4K 23.98p */
    { 0x84u, 0x86u, 0u }, /* MOV C4K 25p / 29.97p */
    { 0x87u, 0x88u, 0u }, /* MOV C4K 24.00p CINEMA */
    /* .MOV (fmt=6) FHD */
    { 0x9Fu, 0x9Eu, 1u }, /* MOV FHD 50p / 60p */
    { 0xA2u, 0xA1u, 1u }, /* MOV FHD 25p / 29.97p */
    { 0xA5u, 0xA4u, 1u }, /* MOV FHD 23.98p */
    { 0xA8u, 0xA7u, 1u }, /* MOV FHD 24.00p CINEMA */
    /* MP4 (LPCM) (fmt=7) 4K/A (Open Gate / 3:2 / 4:3 / 1:1) */
    { 0x45u, 0x46u, 0u }, /* MP4-LPCM 4K/A 25p / 29.97p */
    { 0x48u, 0x49u, 0u }, /* MP4-LPCM 4K/A 23.98p */
    { 0x4Bu, 0x4Cu, 0u }, /* MP4-LPCM 4K/A 24.00p CINEMA */
    /* MP4 (LPCM) (fmt=7) UHD 4K */
    { 0x3Au, 0x3Bu, 0u }, /* MP4-LPCM UHD 25p / 29.97p */
    { 0x3Du, 0x3Eu, 0u }, /* MP4-LPCM UHD 23.98p */
    { 0x40u, 0x41u, 0u }, /* MP4-LPCM UHD 24.00p CINEMA */
    /* MP4 (LPCM) (fmt=7) C4K */
    { 0x31u, 0x2Fu, 0u }, /* MP4-LPCM C4K 23.98p */
    { 0x2Eu, 0x33u, 0u }, /* MP4-LPCM C4K 25p / 29.97p */
    { 0x34u, 0x35u, 0u }, /* MP4-LPCM C4K 24.00p CINEMA */
    /* MP4 (LPCM) (fmt=7) FHD */
    { 0x4Eu, 0x4Du, 1u }, /* MP4-LPCM FHD 50p / 60p */
    { 0x51u, 0x50u, 1u }, /* MP4-LPCM FHD 25p / 29.97p */
    { 0x54u, 0x53u, 1u }, /* MP4-LPCM FHD 23.98p */
    { 0x57u, 0x56u, 1u }, /* MP4-LPCM FHD 24.00p CINEMA */
};

/* Returns pair index (0..25) and *is_alli (0=10b LongG, 1=10b ALL-I); -1 if 8-bit/VFR/MP4-AAC/AVCHD. */
static int find_movie_10b_pair(uint16_t raw_q, int *is_alli) {
    uint16_t c15 = raw_q & 0x7FFFu;
    *is_alli = 0;
    if (c15 > 0xFFu) return -1;
    uint8_t code = (uint8_t)c15;
    for (int i = 0; i < 26; i++) {
        if (code == MOVIE_10B_PAIRS[i].longg) { *is_alli = 0; return i; }
        if (code == MOVIE_10B_PAIRS[i].alli)  { *is_alli = 1; return i; }
    }
    return -1;
}

static int is_active_movie_10bit(void) {
    if (!is_creative_video_mode()) return 0;
    uint16_t mq = ((uint16_t (*)(uint32_t))FN_GET_MOVIE_QUAL)(0u);
    int is_ai = 0;
    return (find_movie_10b_pair(mq, &is_ai) >= 0) ? 1 : 0;
}

static const uint8_t STILL_QUAL_RING[5] = { 5u, 3u, 4u, 1u, 2u }; /* RAW, RAW+Fine, RAW+Std, Fine, Std */
static int get_still_qual_idx(uint8_t q) {
    if (q == 0u) q = 1u;
    for (int i = 0; i < 5; i++) if (STILL_QUAL_RING[i] == q) return i;
    return 0;
}

static uint32_t get_alli_mbps(void) {
    uint32_t cfg = *(volatile uint32_t *)ADDR_G_CONFIG_FLAGS;
    if (cfg == 0xFFFFFFFFu) return 400u;
    uint32_t m = (cfg >> 20) & 0xFFFu;
    return m ? m : 400u;
}

static uint32_t get_longg_mbps(void) {
    uint32_t cfg = *(volatile uint32_t *)ADDR_G_CONFIG_FLAGS;
    if (cfg == 0xFFFFFFFFu) return 150u;
    uint32_t m = (cfg >> 8) & 0xFFFu;
    return m ? m : 150u;
}

/* -------------------------------------------------------------------------
 * Verified Panasonic RTOS SD Card File I/O (Slot 1 A:\ & Slot 2 B:\)
 * ------------------------------------------------------------------------- */
typedef int (*fn_fs_parse_t)(const char *, void **, const char **, uint16_t *);
typedef void (*fn_fs_prep_t)(uint32_t, void **, const char *);
typedef void (*fn_fs_mrel_t)(void *);
typedef int (*fn_fs_open_t)(void *, void **, const char *, uint32_t);
typedef int (*fn_fs_io_t)(void *, void *, uint32_t, uint32_t, uint32_t, uint32_t *);
typedef int (*fn_fs_close_t)(void *, uint32_t);

static int sd_read_exact(const char *path, void *dst_buf, uint32_t req_len) {
    if (is_movie_recording() || is_raw_rec_active()) return -1;
    void *vol = 0;
    const char *subpath = 0;
    uint16_t drive = 0;
    if (((fn_fs_parse_t)FN_FS_PARSE_PATH)(path, &vol, &subpath, &drive) != 0) return -1;

    void *tok = 0;
    ((fn_fs_prep_t)FN_FS_PREP_MOUNT)((uint32_t)drive, &tok, subpath);
    if (tok) ((fn_fs_mrel_t)FN_FS_MOUNT_REL)(tok);

    void *fh = 0;
    if (((fn_fs_open_t)FN_FS_OPEN)(vol, &fh, subpath, 0x0001u) != 0 || !fh) return -1;

    uint32_t io_stat[2] = { 0u, 0u };
    int rc = ((fn_fs_io_t)FN_FS_READ)(fh, dst_buf, 0u, req_len, 0u, io_stat);
    ((fn_fs_close_t)FN_FS_CLOSE)(fh, 0u);
    return (rc == 0 && io_stat[1] == req_len) ? 0 : -1;
}

static int sd_write_exact(const char *path, const void *src_buf, uint32_t req_len) {
    if (is_movie_recording() || is_raw_rec_active()) return -1;
    void *vol = 0;
    const char *subpath = 0;
    uint16_t drive = 0;
    if (((fn_fs_parse_t)FN_FS_PARSE_PATH)(path, &vol, &subpath, &drive) != 0) return -1;

    void *tok = 0;
    ((fn_fs_prep_t)FN_FS_PREP_MOUNT)((uint32_t)drive, &tok, subpath);
    if (tok) ((fn_fs_mrel_t)FN_FS_MOUNT_REL)(tok);

    void *fh = 0;
    int rc = ((fn_fs_open_t)FN_FS_OPEN)(vol, &fh, subpath, 0x0800u);
    if ((uint32_t)rc == 0xA405u) {
        fh = 0;
        rc = ((fn_fs_open_t)FN_FS_OPEN)(vol, &fh, subpath, 0x0200u);
    }
    if (rc != 0 || !fh) return -1;

    uint32_t io_stat[2] = { 0u, 0u };
    rc = ((fn_fs_io_t)FN_FS_WRITE)(fh, (void *)src_buf, 0u, req_len, 0u, io_stat);
    ((fn_fs_close_t)FN_FS_CLOSE)(fh, 0u);
    return (rc == 0 && io_stat[1] == req_len) ? 0 : -1;
}

static int sd_load_yp3_slot(volatile OsdCtrl *c, uint32_t slot_0_3) {
    uint8_t pkt[0x900];
    char p1[16] = "A:\\LUT1.YP3";
    char p2[24] = "A:\\YIPENG\\LUT1.YP3";
    char p3[16] = "B:\\LUT1.YP3";
    char p4[24] = "B:\\YIPENG\\LUT1.YP3";
    char dch = (char)('1' + (slot_0_3 & 3u));
    p1[6] = dch; p2[13] = dch; p3[6] = dch; p4[13] = dch;

    int ok = (sd_read_exact(p1, pkt, 0x900u) == 0)
          || (sd_read_exact(p2, pkt, 0x900u) == 0)
          || (sd_read_exact(p3, pkt, 0x900u) == 0)
          || (sd_read_exact(p4, pkt, 0x900u) == 0);
    if (!ok) {
        c->sd_status = SD_STAT_NO_FILE;
        c->status_timer = 60u;
        return -1;
    }

    uint32_t magic = *(const uint32_t *)(const void *)&pkt[0];
    uint32_t exp_crc = *(const uint32_t *)(const void *)&pkt[0x10];
    if (magic != YP3_FILE_MAGIC || calc_crc32(&pkt[0x14], 0x8ECu) != exp_crc) {
        c->sd_status = SD_STAT_BAD_CRC;
        c->status_timer = 60u;
        return -1;
    }

    /* Relocate 8-bank descriptor pointers at blob+0x88C if built relative to another base */
    uint8_t *blob = &pkt[0x14];
    uint32_t *desc = (uint32_t *)(void *)&blob[0x88C];
    uint32_t first_ptr = desc[1];
    if (first_ptr != ADDR_CUSTOM_LUT_BASE) {
        uint32_t delta = ADDR_CUSTOM_LUT_BASE - first_ptr;
        for (int b = 0; b < 8; b++) {
            desc[b * 3 + 1] += delta;
            desc[b * 3 + 2] += delta;
        }
    }

    /* Write 2,284-byte LUT blob to both cached & uncached G_CUSTOM_LUT_BASE */
    volatile uint32_t *dst_c = (volatile uint32_t *)ADDR_CUSTOM_LUT_BASE;
    volatile uint32_t *dst_u = (volatile uint32_t *)(ADDR_CUSTOM_LUT_BASE | 0x80000000u);
    const uint32_t *src_w = (const uint32_t *)(const void *)blob;
    for (uint32_t i = 0; i < (0x8ECu >> 2); i++) {
        uint32_t v = src_w[i];
        dst_c[i] = v;
        dst_u[i] = v;
    }
    clean_dcache_range(ADDR_CUSTOM_LUT_BASE, 0x8ECu);

    /* Copy embedded ASCII title */
    int has_ch = 0;
    for (int i = 0; i < 11; i++) {
        char ch = (char)pkt[4 + i];
        c->sd_lut_name[i] = ch;
        if (ch != '\0' && ch != ' ') has_ch = 1;
    }
    c->sd_lut_name[11] = '\0';
    if (!has_ch) {
        char defn[12] = "SD LUT #1";
        defn[8] = dch;
        str_copy((char *)c->sd_lut_name, defn, 12);
    }

    c->sd_status = SD_STAT_LUT_LOADED;
    c->status_timer = 75u;
    return 0;
}

/* -------------------------------------------------------------------------
 * Format value string + semantic center-widget metadata for all 30 items
 * ------------------------------------------------------------------------- */
#define WIDGET_NONE     0
#define WIDGET_CRANS    1  /* 2..6 discrete blocks (14x6px) */
#define WIDGET_RING     2  /* 10 or 17 cyclic rail + XX/NN counter */
#define WIDGET_SWITCH   3  /* 36x14px true slide switch */
#define WIDGET_LIN      4  /* 15-bar linear gauge (0..15) */
#define WIDGET_BIP      5  /* Zero-anchored bipolar bar (-5..+5 or -12..+6 dB) */
#define WIDGET_ACTION   6  /* Direct SD / Wi-Fi action cue */
#define WIDGET_LOCKED   7  /* Locked ISP / Luminance item */

typedef struct {
    const char *val_str;
    const char *act_lbl;
    int         step_idx;
    int         step_cnt;
    int         zero_idx;
    int         widget;
} ItemView;

static void query_item_view(uint32_t item_id, volatile OsdCtrl *c, const UiStrings *s, char *tmp, ItemView *out) {
    out->val_str  = "OFF";
    out->act_lbl  = "";
    out->step_idx = 0;
    out->step_cnt = 0;
    out->zero_idx = 0;
    out->widget   = WIDGET_NONE;

    switch (item_id) {
        case ITEM_SENSOR_FMT:
            out->val_str  = get_aspect_label(0);
            out->step_idx = get_aspect_ring_idx();
            out->step_cnt = get_aspect_ring_cnt();
            out->widget   = WIDGET_CRANS;
            break;
        case ITEM_REC_CODEC:
            if (is_creative_video_mode()) {
                uint16_t mq = ((uint16_t (*)(uint32_t))FN_GET_MOVIE_QUAL)(0u);
                int is_ai = 0;
                int pidx = find_movie_10b_pair(mq, &is_ai);
                if (pidx < 0) {
                    uint16_t c15 = mq & 0x7FFFu;
                    if (c15 == 0x43u || c15 == 0x94u || c15 == 0x42u || c15 == 0x93u || c15 == 0x2Bu || c15 == 0x7Fu) {
                        out->val_str = "8-bit 50/60p";
                    } else if ((c15 >= 0x58u && c15 <= 0x68u) || (c15 >= 0xA9u && c15 <= 0xBCu)) {
                        out->val_str = "VFR 8-bit";
                    } else if (c15 >= 0xBEu) {
                        out->val_str = "AVCHD 8-bit";
                    } else {
                        out->val_str = "8-bit 100M";
                    }
                    out->widget = WIDGET_LOCKED;
                } else {
                    uint32_t mbps = MOVIE_10B_PAIRS[pidx].is_fhd
                        ? (is_ai ? 200u : 100u)
                        : (is_ai ? get_alli_mbps() : get_longg_mbps());
                    const char *pfx = is_ai ? "ALL-I 10b " : "LongG 10b ";
                    int p = 0;
                    for (int i = 0; pfx[i]; i++) tmp[p++] = pfx[i];
                    char nb[8];
                    fmt_uint(mbps, nb);
                    for (int i = 0; nb[i]; i++) tmp[p++] = nb[i];
                    tmp[p++] = 'M'; tmp[p] = '\0';
                    out->val_str  = tmp;
                    out->step_idx = is_ai;
                    out->step_cnt = 2;
                    out->widget   = WIDGET_CRANS;
                }
            } else {
                static const char *const SQ_LBLS[5] = {
                    "RAW (14-bit)", "RAW + JPG Fine", "RAW + JPG Std", "JPG Fine", "JPG Std"
                };
                int qi = get_still_qual_idx(*(volatile uint8_t *)ADDR_STILL_QUAL);
                out->val_str  = SQ_LBLS[qi];
                out->step_idx = qi;
                out->step_cnt = 5;
                out->widget   = WIDGET_CRANS;
            }
            break;
        case ITEM_HIRES_BURST: {
            uint8_t hm = (c->hires_burst_mode < HIRES_COUNT) ? c->hires_burst_mode : HIRES_OFF;
            out->val_str  = get_hires_label(hm);
            out->step_idx = (int)hm;
            out->step_cnt = (int)HIRES_COUNT;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_RAW_VIDEO: {
            uint8_t rm = (c->raw_video_mode < RAW_MODE_COUNT) ? c->raw_video_mode : RAW_MODE_OFF;
            out->val_str  = get_raw_video_label(rm);
            out->step_idx = (int)rm;
            out->step_cnt = (int)RAW_MODE_COUNT;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_DUAL_ISO: {
            uint8_t v = *(volatile uint8_t *)ADDR_EEP_DUAL_ISO;
            if (v > 2u) v = 0u;
            out->val_str  = (v == 1u) ? "LOW (400/160)" : ((v == 2u) ? "HIGH (2500/800)" : "AUTO");
            out->step_idx = (int)v;
            out->step_cnt = 3;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_SS_GAIN: {
            uint8_t v = *(volatile uint8_t *)ADDR_EEP_SS_GAIN;
            if (v > 3u) v = 0u;
            static const char *const SS_NAMES[4] = {
                "SEC / ISO", "ANGLE 180\x86 / ISO", "SEC / dB", "ANGLE 180\x86 / dB"
            };
            out->val_str  = SS_NAMES[v];
            out->step_idx = (int)v;
            out->step_cnt = 4;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_LUMINANCE: {
            if (is_luminance_locked()) {
                out->val_str = s->locked_lbl;
                out->widget  = WIDGET_LOCKED;
            } else {
                uint8_t v = *(volatile uint8_t *)ADDR_EEP_LUMINANCE;
                /* True ROM enum @ 0x05FCF220 (0x0634B5E4): 1=Legal, 2=Superwhite, 0=Full */
                int idx = (v == 2u) ? 1 : ((v == 0u) ? 2 : 0);
                if (is_active_movie_10bit()) {
                    out->val_str = (idx == 1) ? "64-1023 (10b)"
                                 : ((idx == 2) ? "0-1023 (Full 10b)" : "64-940 (Legal 10b)");
                } else {
                    out->val_str = (idx == 1) ? "16-255 (8b)"
                                 : ((idx == 2) ? "0-255 (Full 8b)" : "16-235 (Legal 8b)");
                }
                out->step_idx = idx;
                out->step_cnt = 3;
                out->widget   = WIDGET_CRANS;
            }
            break;
        }
        case ITEM_SILENT: {
            int on = (*(volatile uint8_t *)ADDR_EEP_SILENT_MODE != 0u) ? 1 : 0;
            out->val_str  = on ? "ON" : "OFF";
            out->step_idx = on;
            out->widget   = WIDGET_SWITCH;
            break;
        }
        case ITEM_STEALTH_REC: {
            int on = ((c->flags & FLAG_STEALTH_REC) != 0u) ? 1 : 0;
            out->val_str  = on ? s->stealth_on : "OFF";
            out->step_idx = on;
            out->widget   = WIDGET_SWITCH;
            break;
        }

        case ITEM_FILM_STYLE:
            out->val_str  = get_film_label(c, 0, s);
            out->step_idx = get_film_ring_idx(c);
            out->step_cnt = FILM_RING_LEN;
            out->widget   = WIDGET_RING;
            break;
        case ITEM_WB_MODE:
            out->val_str  = fmt_wb_mode_full(tmp);
            out->step_idx = get_wb_ring_idx();
            out->step_cnt = WB_RING_LEN;
            out->widget   = WIDGET_RING;
            break;
        case ITEM_CONTRAST:
        case ITEM_SHARPNESS:
        case ITEM_NR:
        case ITEM_SATURATION: {
            int locked = (item_id == ITEM_SATURATION) ? is_isp_sat_locked() : is_isp_tone_locked();
            if (locked) {
                out->val_str = s->locked_lbl;
                out->widget  = WIDGET_LOCKED;
            } else {
                uintptr_t addr = (item_id == ITEM_CONTRAST)  ? ADDR_ISP_CONTRAST
                               : (item_id == ITEM_SHARPNESS) ? ADDR_ISP_SHARPNESS
                               : (item_id == ITEM_NR)        ? ADDR_ISP_NR
                                                             : ADDR_ISP_SATURATION;
                uint8_t raw = *(volatile uint8_t *)addr;
                if (raw > 10u) raw = 5u;
                fmt_signed((int32_t)raw - 5, 0, tmp);
                out->val_str  = tmp;
                out->step_idx = (int)raw;
                out->step_cnt = 11;
                out->zero_idx = 5;
                out->widget   = WIDGET_BIP;
            }
            break;
        }
        case ITEM_ISP_ORGANIC: {
            uint32_t m = get_isp_organic_mode();
            out->val_str  = get_isp_organic_label(m);
            out->step_idx = (int)m;
            out->step_cnt = 3;
            out->widget   = WIDGET_RING;
            break;
        }
        case ITEM_VLOG_ASSIST: {
            int on = (*(volatile uint8_t *)ADDR_EEP_VLOG_ASSIST != 0u) ? 1 : 0;
            out->val_str  = on ? "ON" : "OFF";
            out->step_idx = on;
            out->widget   = WIDGET_SWITCH;
            break;
        }

        case ITEM_CROPMASK:
            out->val_str  = get_mask_label(c->cropmask, s);
            out->step_idx = (int)c->cropmask;
            out->step_cnt = (int)MASK_COUNT;
            out->widget   = WIDGET_RING;
            break;
        case ITEM_FALSE_COLOR: {
            uint8_t fc = c->false_color_mode;
            if (fc >= FC_COUNT) fc = FC_OFF;
            if (fc == FC_OFF && *(volatile uint8_t *)ADDR_EEP_MONO_LV != 0u) fc = FC_MONO_BW;
            else if (fc == FC_MONO_BW && *(volatile uint8_t *)ADDR_EEP_MONO_LV == 0u) fc = FC_OFF;
            out->val_str  = get_fc_label(fc, s);
            out->step_idx = fc_mode_to_step(fc);
            out->step_cnt = (int)FC_COUNT;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_WAVEFORM: {
            uint8_t wf = c->waveform_mode;
            if (wf >= WF_COUNT) wf = WF_OFF;
            out->val_str  = get_wf_label(wf, get_lang_idx(c));
            out->step_idx = (int)wf;
            out->step_cnt = (int)WF_COUNT;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_AF_MODE: {
            uint8_t af = *(volatile uint8_t *)ADDR_AF_MODE;
            int idx = (af == 5u) ? 1 : ((af == 8u) ? 2 : 0);
            out->val_str  = (af == 5u) ? "AFF (Flex)" : ((af == 8u) ? "AFC (Cont.)" : ((af == 1u) ? "AFS (Single)" : "AFS / MF"));
            out->step_idx = idx;
            out->step_cnt = 3;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_PEAKING: {
            uint8_t pk = read_peaking_level();
            uint32_t l = get_lang_idx(c);
            out->val_str  = (pk == 2u) ? ((l == LANG_FR) ? "FORT (HIGH)" : "HIGH")
                          : ((pk == 1u) ? ((l == LANG_FR) ? "BAS (LOW)" : "LOW") : "OFF");
            out->step_idx = (int)pk;
            out->step_cnt = 3;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_ZEBRA: {
            uint8_t z = *(volatile uint8_t *)ADDR_EEP_ZEBRA;
            if (z > 2u) z = 0u;
            out->val_str  = (z == 1u) ? "ZEBRA 1" : ((z == 2u) ? "ZEBRA 2" : "OFF");
            out->step_idx = (int)z;
            out->step_cnt = 3;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_CONST_PREV: {
            int on = (((*(volatile uint32_t *)ADDR_EEP_CONST_PREVIEW) >> 31) & 1u) ? 1 : 0;
            out->val_str  = on ? "ON" : "OFF";
            out->step_idx = on;
            out->widget   = WIDGET_SWITCH;
            break;
        }
        case ITEM_LV_BOOST: {
            uint8_t b = *(volatile uint8_t *)ADDR_EEP_LV_BOOST;
            if (b > 2u) b = 0u;
            out->val_str  = (b == 1u) ? "MODE 1" : ((b == 2u) ? "MODE 2" : "OFF");
            out->step_idx = (int)b;
            out->step_cnt = 3;
            out->widget   = WIDGET_CRANS;
            break;
        }

        case ITEM_LPCM: {
            int cnt = (*(volatile uint8_t *)ADDR_RAM_XLR_EFF_FMT != 0u) ? 4 : 3;
            uint8_t x = *(volatile uint8_t *)ADDR_EEP_XLR_SETTING;
            if ((int)x >= cnt) x = 0u;
            out->val_str  = get_lpcm_label(0, s);
            out->step_idx = (int)x;
            out->step_cnt = cnt;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_MIC_GAIN: {
            uint8_t g = *(volatile uint8_t *)ADDR_EEP_MIC_GAIN;
            if (g > 18u) g = 12u;
            fmt_signed((int32_t)g - 12, " dB", tmp);
            out->val_str  = tmp;
            out->step_idx = (int)g;
            out->step_cnt = 19;
            out->zero_idx = 12;
            out->widget   = WIDGET_BIP;
            break;
        }
        case ITEM_MIC_LIMITER: {
            int on = (((*(volatile uint32_t *)ADDR_EEP_CUST_BITS) >> 28) & 1u) ? 1 : 0;
            out->val_str  = on ? "ON" : "OFF";
            out->step_idx = on;
            out->widget   = WIDGET_SWITCH;
            break;
        }
        case ITEM_WIND_CUT: {
            uint8_t w = *(volatile uint8_t *)ADDR_EEP_WIND_CUT;
            if (w > 3u) w = 0u;
            out->val_str  = (w == 1u) ? "LOW" : ((w == 2u) ? s->wind_std : ((w == 3u) ? s->wind_high : "OFF"));
            out->step_idx = (int)w;
            out->step_cnt = 4;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_HP_VOL: {
            uint8_t v = *(volatile uint8_t *)ADDR_EEP_HP_VOL;
            if (v > 15u) v = 15u;
            fmt_uint(v, tmp);
            int l = str_len(tmp);
            tmp[l++] = ' '; tmp[l++] = '/'; tmp[l++] = ' '; tmp[l++] = '1'; tmp[l++] = '5'; tmp[l] = '\0';
            out->val_str  = tmp;
            out->step_idx = (int)v;
            out->step_cnt = 15;
            out->widget   = WIDGET_LIN;
            break;
        }
        case ITEM_AUDIO_MON: {
            uint8_t m = *(volatile uint8_t *)ADDR_EEP_AUDIO_MON;
            out->val_str  = (m == 2u) ? s->mon_rec : s->mon_live;
            out->step_idx = (m == 2u) ? 1 : 0;
            out->step_cnt = 2;
            out->widget   = WIDGET_CRANS;
            break;
        }

        case ITEM_HUD_MODE: {
            uint8_t p = c->hud_lcd_prof;
            if (p >= HUD_PROF_COUNT) p = HUD_PROF_TOP;
            out->val_str  = s->hud_profs[p];
            out->step_idx = (int)p;
            out->step_cnt = (int)HUD_PROF_COUNT;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_EVF_HUD: {
            uint8_t p = c->hud_evf_prof;
            if (p >= HUD_PROF_COUNT) p = HUD_PROF_MINIMAL;
            out->val_str  = s->hud_profs[p];
            out->step_idx = (int)p;
            out->step_cnt = (int)HUD_PROF_COUNT;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_LV_OVERLAYS: {
            static const char *const FN4_LBLS[NUM_LANGS] = {
                "Fn4 (Del)", "Fn4 (Corb.)", "Fn4 (Borr.)", "Fn4 (Entf)", "Fn4 (Canc)"
            };
            uint8_t tm = c->trig_mode;
            if (tm >= TRIG_COUNT) tm = TRIG_QMENU;
            out->val_str  = (tm == TRIG_QMENU) ? "Q.MENU"
                          : ((tm == TRIG_FN4)  ? FN4_LBLS[get_lang_idx(c)] : "Q.MENU + Fn4");
            out->step_idx = (int)tm;
            out->step_cnt = (int)TRIG_COUNT;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_SD_LUT: {
            if (c->status_timer > 0u && c->sd_status == SD_STAT_NO_FILE) {
                out->val_str = s->sd_no_file;
            } else if (c->status_timer > 0u && c->sd_status == SD_STAT_BAD_CRC) {
                out->val_str = s->sd_crc_err;
            } else {
                int p = 0;
                tmp[p++] = 'L'; tmp[p++] = 'U'; tmp[p++] = 'T';
                tmp[p++] = (char)('1' + (c->sd_lut_slot & 3u));
                tmp[p++] = ':'; tmp[p++] = ' ';
                for (int i = 0; i < 11 && c->sd_lut_name[i]; i++) tmp[p++] = c->sd_lut_name[i];
                tmp[p] = '\0';
                out->val_str = tmp;
            }
            out->step_idx = (int)(c->sd_lut_slot & 3u);
            out->step_cnt = 4;
            out->widget   = WIDGET_CRANS;
            break;
        }
        case ITEM_SD_CFG:
            if (c->status_timer > 0u && c->sd_status == SD_STAT_CFG_SAVED) {
                out->val_str = s->cfg_saved;
            } else if (c->status_timer > 0u && c->sd_status == SD_STAT_CFG_LOADED) {
                out->val_str = s->cfg_loaded;
            } else if (c->status_timer > 0u && (c->sd_status == SD_STAT_NO_FILE || c->sd_status == SD_STAT_BAD_CRC)) {
                out->val_str = s->sd_no_file;
            } else {
                out->val_str = s->cfg_idle;
            }
            out->act_lbl = "A:\\YIPENG.CFG";
            out->widget  = WIDGET_ACTION;
            break;
        case ITEM_WIFI_AP: {
            int wa = is_wifi_active();
            out->val_str = wa ? s->wifi_on : s->wifi_off;
            out->act_lbl = s->act_launch_ap;
            out->widget  = WIDGET_ACTION;
            break;
        }
        case ITEM_LANG:
            out->val_str  = s->lang_name;
            out->step_idx = (int)get_lang_idx(c);
            out->step_cnt = (int)NUM_LANGS;
            out->widget   = WIDGET_CRANS;
            break;
        case ITEM_USER_MODE: {
            int perso = ((c->flags & FLAG_USER_PERSO) != 0u) ? 1 : 0;
            uint32_t l = get_lang_idx(c);
            out->val_str  = perso ? ((l == LANG_FR) ? "PERSO" : "PERSONAL") : "PUBLIC";
            out->step_idx = perso;
            out->step_cnt = 2;
            out->widget   = WIDGET_CRANS;
            break;
        }
        default:
            break;
    }
}

/* -------------------------------------------------------------------------
 * Stereo dBFS VU-Meter & 12 Cinema Frame Guides
 * ------------------------------------------------------------------------- */
static void update_vu_peaks(volatile OsdCtrl *c, uint32_t *out_l, uint32_t *out_r) {
    uint32_t vl = *(volatile uint32_t *)ADDR_VU_LEVEL_L;
    uint32_t vr = *(volatile uint32_t *)ADDR_VU_LEVEL_R;
    if (vl > 16u) vl = 0u;
    if (vr > 16u) vr = 0u;

    if (vl >= c->vu_peak_l) {
        c->vu_peak_l = vl;
        c->vu_hold_l = 18u;
    } else if (c->vu_hold_l > 0u) {
        c->vu_hold_l--;
    } else if (c->vu_peak_l > 0u) {
        c->vu_peak_l--;
    }

    if (vr >= c->vu_peak_r) {
        c->vu_peak_r = vr;
        c->vu_hold_r = 18u;
    } else if (c->vu_hold_r > 0u) {
        c->vu_hold_r--;
    } else if (c->vu_peak_r > 0u) {
        c->vu_peak_r--;
    }

    if (vl >= 15u || vr >= 15u) {
        c->vu_clip_timer = 25u;
    } else if (c->vu_clip_timer > 0u) {
        c->vu_clip_timer--;
    }

    *out_l = vl;
    *out_r = vr;
}

static void draw_vu_bar16_bg(const Canvas *cv, int32_t x, int32_t y, uint32_t level, uint32_t peak,
                             int32_t seg_w, int32_t seg_h, int32_t gap, uint32_t off_col) {
    int32_t step = seg_w + gap;
    for (uint32_t i = 0u; i < 16u; i++) {
        uint32_t col = (i < level) ? ((i >= 14u) ? COL_RED : ((i >= 10u) ? COL_YELLOW : COL_GREEN)) : off_col;
        if (peak > 0u && i == (peak - 1u) && i >= level) {
            col = COL_WHITE;
        }
        fill_rect(cv, x + (int32_t)(i * (uint32_t)step), y, seg_w, seg_h, col);
    }
}

static inline void draw_vu_bar16(const Canvas *cv, int32_t x, int32_t y, uint32_t level, uint32_t peak,
                                 int32_t seg_w, int32_t seg_h, int32_t gap) {
    draw_vu_bar16_bg(cv, x, y, level, peak, seg_w, seg_h, gap, COL_VU_OFF);
}

typedef struct {
    int32_t ix, iy, iw, ih;  /* Active image rect inside cv->w x cv->h */
    uint32_t sw, sh;         /* Active physical IMX294 sensor readout (px) */
} SensorCanvasGeom;

static void get_active_sensor_geom(const Canvas *cv, SensorCanvasGeom *g) {
    uint16_t ar  = *(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO;
    uint32_t cfg = *(volatile uint32_t *)ADDR_G_CONFIG_FLAGS;
    int has_og   = (cfg != 0xFFFFFFFFu) && ((cfg & (1u << 5)) != 0u);
    int wide_og  = (cfg != 0xFFFFFFFFu) && ((cfg & (1u << 6)) != 0u);

    uint32_t sw = 3840u, sh = 2560u;
    if (is_creative_video_mode()) {
        if (ar == 0x0300u && has_og) {
            sw = 4080u;
            sh = wide_og ? 2720u : 2768u;
        } else if (ar == 0x0100u) {
            sw = 3680u; sh = 2760u;
        } else if (ar == 0x0300u) {
            sw = 3840u; sh = 2160u;
        } else if (ar == 0x0400u) {
            sw = 2560u; sh = 2560u;
        }
    } else {
        uint32_t pwh = *(volatile uint32_t *)ADDR_G_PHOTO_RAW_WH;
        uint32_t pw  = pwh & 0xFFFFu;
        uint32_t ph  = (pwh >> 16) & 0xFFFFu;
        int has_p_og = (pwh != 0u && pwh != 0xFFFFFFFFu && pw >= 4000u && ph >= 2700u);
        if (ar == 0x0100u) {
            sw = has_p_og ? pw : 3680u;
            sh = has_p_og ? ph : 2760u;
        } else if (ar == 0x0200u) {
            if (has_p_og && pw == 4128u && ph == 2752u) {
                sw = 4128u; sh = 2752u;
            } else {
                sw = 3840u; sh = 2560u;
            }
        } else if (ar == 0x0300u) {
            sw = 4016u; sh = 2256u;
        } else if (ar == 0x0400u) {
            sw = 2752u; sh = 2752u;
        }
    }

    int32_t iw = cv->w;
    int32_t ih = cv->h;
    if ((uint32_t)cv->w * sh > (uint32_t)cv->h * sw) {
        iw = (int32_t)div_u32((uint32_t)cv->h * sw + (sh >> 1), sh);
        if (iw > cv->w) iw = cv->w;
    } else if ((uint32_t)cv->h * sw > (uint32_t)cv->w * sh) {
        ih = (int32_t)div_u32((uint32_t)cv->w * sh + (sw >> 1), sw);
        if (ih > cv->h) ih = cv->h;
    }
    g->iw = iw;
    g->ih = ih;
    g->ix = (cv->w - iw) >> 1;
    g->iy = (cv->h - ih) >> 1;
    g->sw = sw;
    g->sh = sh;
}

static void draw_cropmasks(const Canvas *cv, uint32_t cropmask) {
    if (cropmask == MASK_239_LINES || cropmask == MASK_239_PLUS_9_16) {
        int32_t my = 112;
        fill_rect(cv, 16, my, cv->w - 32, 2, COL_CROP);
        fill_rect(cv, 16, cv->h - my - 2, cv->w - 32, 2, COL_CROP);
        if (cropmask == MASK_239_PLUS_9_16) {
            int32_t gx = 281;
            fill_rect(cv, gx, 42, 2, cv->h - 92, COL_CYAN);
            fill_rect(cv, cv->w - gx - 2, 42, 2, cv->h - 92, COL_CYAN);
        }
    } else if (cropmask == MASK_239_BLACK) {
        int32_t my = 112;
        fill_rect(cv, 0, 0, cv->w, my, COL_MASK_BLACK);
        fill_rect(cv, 0, cv->h - my, cv->w, my, COL_MASK_BLACK);
        fill_rect(cv, 0, my, cv->w, 1, COL_BORDER);
        fill_rect(cv, 0, cv->h - my - 1, cv->w, 1, COL_BORDER);
    } else if (cropmask == MASK_XPAN_65_24) {
        int32_t my = 134;
        fill_rect(cv, 0, 0, cv->w, my, COL_MASK_BLACK);
        fill_rect(cv, 0, cv->h - my, cv->w, my, COL_MASK_BLACK);
        fill_rect(cv, 0, my, cv->w, 2, COL_AMBER);
        fill_rect(cv, 0, cv->h - my - 2, cv->w, 2, COL_AMBER);
        draw_text_right(cv, &FONT_SM, cv->w - 16, my - 12, "XPAN 65:24", COL_AMBER, COL_MASK_BLACK);
    } else if (cropmask == MASK_185_FLAT) {
        int32_t my = 57;
        fill_rect(cv, 0, 0, cv->w, my, COL_MASK_BLACK);
        fill_rect(cv, 0, cv->h - my, cv->w, my, COL_MASK_BLACK);
        fill_rect(cv, 0, my, cv->w, 1, COL_BORDER);
        fill_rect(cv, 0, cv->h - my - 1, cv->w, 1, COL_BORDER);
    } else if (cropmask == MASK_9_16_VERT) {
        int32_t gx = 281;
        fill_rect(cv, gx, 0, 2, cv->h, COL_CYAN);
        fill_rect(cv, cv->w - gx - 2, 0, 2, cv->h, COL_CYAN);
        draw_text(cv, &FONT_SM, gx + 10, 86, "9:16", COL_CYAN, 0u);
    } else if (cropmask == MASK_GOLDEN_PHI) {
        fill_rect(cv, 344, 0, 1, cv->h, COL_PHI);
        fill_rect(cv, 556, 0, 1, cv->h, COL_PHI);
        fill_rect(cv, 0, 229, cv->w, 1, COL_PHI);
        fill_rect(cv, 0, 371, cv->w, 1, COL_PHI);
    } else if (cropmask == MASK_GRID_3X3) {
        fill_rect(cv, 300, 0, 1, cv->h, COL_CROP);
        fill_rect(cv, 600, 0, 1, cv->h, COL_CROP);
        fill_rect(cv, 0, 200, cv->w, 1, COL_CROP);
        fill_rect(cv, 0, 400, cv->w, 1, COL_CROP);
    } else if (cropmask == MASK_16_9) {
        /* Full-width 16:9 extraction inside active 3:2 / Open Gate frame (900x506 -> my=47 on 900x600) */
        SensorCanvasGeom g;
        get_active_sensor_geom(cv, &g);
        int32_t bh = (int32_t)div_u32((uint32_t)g.iw * 9u + 8u, 16u);
        if (bh > g.ih) bh = g.ih;
        int32_t by = g.iy + ((g.ih - bh) >> 1);
        int32_t pad = (g.iw > 64) ? 16 : 0;
        fill_rect(cv, g.ix + pad, by, g.iw - (pad << 1), 2, COL_CROP);
        fill_rect(cv, g.ix + pad, by + bh - 2, g.iw - (pad << 1), 2, COL_CROP);
        int32_t ly = (by + 12 < 58) ? 58 : (by + 12);
        draw_text_right(cv, &FONT_SM, g.ix + g.iw - 16, ly, "OG 16:9", COL_CROP, 0u);
    } else if (cropmask == MASK_OG_4_3) {
        /* Full-height 4:3 extraction inside active 3:2 / Open Gate frame (800x600 -> gx=50 on 900x600) */
        SensorCanvasGeom g;
        get_active_sensor_geom(cv, &g);
        int32_t bw = (int32_t)div_u32((uint32_t)g.ih * 4u + 1u, 3u);
        if (bw > g.iw) bw = g.iw;
        int32_t gx = g.ix + ((g.iw - bw) >> 1);
        fill_rect(cv, gx, g.iy, 2, g.ih, COL_CROP);
        fill_rect(cv, gx + bw - 2, g.iy, 2, g.ih, COL_CROP);
        draw_text(cv, &FONT_SM, gx + 10, 58, "OG 4:3", COL_CROP, 0u);
    } else if (cropmask == MASK_M43_3_2 || cropmask == MASK_M43_4_3 || cropmask == MASK_M43_16_9) {
        /* Interior Sensor-FOV Overscan frames ("Surround View" inside Wide 4128x2752 / Full 4080x2768 OG):
         *   M43 3:2  -> 3840x2560 (838x558 on 900x600 = +7.5% optical overscan on all 4 sides)
         *   M43 4:3  -> 3413x2560 (744x558 on 900x600 = exact 4:3 safe box matching +7.5% V stab margin)
         *   M43 16:9 -> 3840x2160 (838x472 on 900x600 = stock UHD 4K FOV with +7.5% H & +27.4% V overscan) */
        SensorCanvasGeom g;
        get_active_sensor_geom(cv, &g);
        uint32_t tw = (cropmask == MASK_M43_4_3) ? 3413u : 3840u;
        uint32_t th = (cropmask == MASK_M43_16_9) ? 2160u : 2560u;
        const char *mlbl = (cropmask == MASK_M43_3_2) ? "M43 3:2"
                         : ((cropmask == MASK_M43_4_3) ? "M43 4:3" : "M43 16:9");
        int32_t bw = (int32_t)div_u32((uint32_t)g.iw * tw + (g.sw >> 1), g.sw);
        int32_t bh = (int32_t)div_u32((uint32_t)g.ih * th + (g.sh >> 1), g.sh);
        if (bw > g.iw || bh > g.ih) {
            if ((uint32_t)g.iw * th > (uint32_t)g.ih * tw) {
                bh = g.ih;
                bw = (int32_t)div_u32((uint32_t)g.ih * tw + (th >> 1), th);
            } else {
                bw = g.iw;
                bh = (int32_t)div_u32((uint32_t)g.iw * th + (tw >> 1), tw);
            }
        }
        if (((g.iw - bw) & 1) != 0 && bw < g.iw) bw++;
        if (((g.ih - bh) & 1) != 0 && bh < g.ih) bh++;
        int32_t bx = g.ix + ((g.iw - bw) >> 1);
        int32_t by = g.iy + ((g.ih - bh) >> 1);
        draw_box(cv, bx, by, bw, bh, 2, COL_CROP);
        if (bw > 40 && bh > 40) {
            const int32_t tk = 16;
            fill_rect(cv, bx,           by,           tk, 2, COL_AMBER);
            fill_rect(cv, bx,           by,           2, tk, COL_AMBER);
            fill_rect(cv, bx + bw - tk, by,           tk, 2, COL_AMBER);
            fill_rect(cv, bx + bw - 2,  by,           2, tk, COL_AMBER);
            fill_rect(cv, bx,           by + bh - 2,  tk, 2, COL_AMBER);
            fill_rect(cv, bx,           by + bh - tk, 2, tk, COL_AMBER);
            fill_rect(cv, bx + bw - tk, by + bh - 2,  tk, 2, COL_AMBER);
            fill_rect(cv, bx + bw - 2,  by + bh - tk, 2, tk, COL_AMBER);
        }
        int32_t ly = (by + 14 < 58) ? 58 : (by + 14);
        draw_text_right(cv, &FONT_SM, bx + bw - 10, ly, mlbl, COL_AMBER, 0u);
    } else if (cropmask == MASK_4_5_VERT) {
        /* 600 * 4/5 = 480 px wide -> 210 px left and right on the 900x600 canvas */
        int32_t gx = 210;
        fill_rect(cv, gx, 0, 2, cv->h, COL_CYAN);
        fill_rect(cv, cv->w - gx - 2, 0, 2, cv->h, COL_CYAN);
        draw_text(cv, &FONT_SM, gx + 10, 86, "4:5", COL_CYAN, 0u);
    } else if (cropmask == MASK_CENTER_CROSS) {
        int32_t cx = cv->w >> 1;
        int32_t cy = cv->h >> 1;
        fill_rect(cv, cx - 22, cy - 1, 17, 2, COL_AMBER);
        fill_rect(cv, cx + 5,  cy - 1, 17, 2, COL_AMBER);
        fill_rect(cv, cx - 1,  cy - 22, 2, 17, COL_AMBER);
        fill_rect(cv, cx - 1,  cy + 5,  2, 17, COL_AMBER);
    } else if (cropmask == MASK_ANA_20X || cropmask == MASK_ANA_15X || cropmask == MASK_ANA_133X) {
        /* Aspect-aware Anamorphic 2.39:1 extraction box inside active 3:2 / Open Gate / 4:3 / 16:9 / 1:1 frame:
         * Squeezed target aspect R_sq = 2.39 / S -> 1.195:1 (2.0x), 1.5933:1 (1.5x), 1.7925:1 (1.33x). */
        SensorCanvasGeom g;
        get_active_sensor_geom(cv, &g);
        uint32_t r_num = (cropmask == MASK_ANA_20X) ? 1195u : ((cropmask == MASK_ANA_15X) ? 1593u : 1793u);
        const char *albl = (cropmask == MASK_ANA_20X) ? "ANA 2.0\x87 \x89 2.39"
                         : ((cropmask == MASK_ANA_15X) ? "ANA 1.5\x87 \x89 2.39" : "ANA 1.33\x87 \x89 2.39");
        int32_t bw = g.iw, bh = g.ih;
        if ((uint32_t)g.iw * 1000u > (uint32_t)g.ih * r_num) {
            bw = (int32_t)div_u32((uint32_t)g.ih * r_num + 500u, 1000u);
        } else {
            bh = (int32_t)div_u32((uint32_t)g.iw * 1000u + (r_num >> 1), r_num);
        }
        int32_t bx = g.ix + ((g.iw - bw) >> 1);
        int32_t by = g.iy + ((g.ih - bh) >> 1);
        draw_box(cv, bx, by, bw, bh, 2, COL_AMBER);
        draw_text_right(cv, &FONT_SM, bx + bw - 10, by + 16, albl, COL_AMBER, 0u);
    }
}

static inline int is_letterbox_mask(uint32_t m) {
    return (m == MASK_239_BLACK || m == MASK_XPAN_65_24 || m == MASK_185_FLAT);
}

/* -------------------------------------------------------------------------
 * Yi Peng OS v5.0 — Real-Time VOU0 Hardware YUV False Color & 60fps Luma Waveform
 *   ROM-verified VOU0 PicSrc (0x0617DF82..0x0617E234, LdVOU 0x0625EE98..0x0625F164):
 *     u32[0]=output(0=LCD/EVF), u32[2]=y_addr (always 8-bit MSB / MEMOCON base),
 *     u32[4]=stride, u32[6]=dst_x, u32[7]=dst_y, u32[8]=width, u32[9]=height,
 *     u32[10]=is_semiplanar, u32[11]=is_422 (0=4:2:0, !=0=4:2:2), u32[13]=h_mirror,
 *     u32[14]=memocon (1=Venus 0x2002 32x2 tile compression; anchor Y[0] @ tile[tile_bytes-1]),
 *     u32[15]=is_10bit, u32[16]=2-bit LSB extension plane in linear 10b (NOT a flipped Y frame!).
 * ------------------------------------------------------------------------- */
typedef struct {
    const volatile uint8_t *y_base;
    uint32_t byte_stride;
    uint32_t w;
    uint32_t h;
    uint32_t dst_x;
    uint32_t dst_y;
    uint32_t step_x;
    uint32_t y_off;
    uint32_t is_memocon;
    uint32_t tile_bytes;
    uint32_t ntiles;
    uint32_t nstripes;
    uint32_t mirror;
} LiveYPlane;

typedef struct {
    const volatile uint8_t *base;
    uint32_t w;
    uint32_t h;
    uint32_t stride;
    uint32_t crop_x0;
    uint32_t crop_w;
    uint32_t crop_y0;
    uint32_t crop_h;
    int      valid;
} LiveHd10Plane;

#define HD10_ALIGN_MAGIC 0xA1195050u

/* Shared scope scratch in .bss (NOLOAD) inside postboot3 cave — ALWAYS serialized by lock_flip/lock_task!
 * WARNING: postboot3 cave contains 0xFF before first write, so every array MUST be initialized explicitly. */
typedef struct {
    uint32_t align_magic;          /* HD10_ALIGN_MAGIC once live crop state initialized */
    uint32_t align_key;            /* Geometry/aspect cache key */
    int32_t  bx0_q4;               /* Q4 fixed-point active left edge inside PA_B */
    int32_t  bw_q4;                /* Q4 fixed-point active width inside PA_B */
    int32_t  by0_q4;               /* Q4 fixed-point active top edge inside PA_B */
    int32_t  bh_q4;                /* Q4 fixed-point active height inside PA_B */
    uint8_t  align_locked;         /* Convergence counter (0..8) */
    uint8_t  align_pad[3];
    uint8_t  lut10[1024];          /* Live weighted-PAVA monotonic 10-bit PA_B -> 8-bit post-LUT Y curve */
    uint16_t prow10[1024];         /* Unpacked 10-bit row (up to 960px) or temp PAVA interpolation */
    union {
        struct {
            uint32_t sums[240];
            uint16_t cnts[240];
            uint32_t pava_sum[240];
            uint16_t pava_cnt[240];
            uint16_t pava_lo[240];
            uint16_t pava_hi[240];
        } cal;
        struct {
            uint8_t  cidx_lut10[1024];   /* Pre-baked 10-bit v10 -> False Color palette index (1-cycle lookup!) */
            uint16_t hsum_ring[3][960];  /* 3-row rolling [1,2,1] horizontal sums for 2D 3x3 Gaussian */
        } fc;
        uint8_t wf_bins[96][50];         /* 96 crisp 2px Waveform columns x 50 IRE bins */
        struct {
            uint8_t row_y[64];
            uint8_t row_cidx[240];
        } fb;
    } u;
} ScopeScratch;

static ScopeScratch g_scope_tmp;

/* 32-byte (8-word) ARM Cortex-A9 AXI3 INCR8 burst copy between L1 cache and uncached 0x80000000 DRAM
 * (eliminates single-beat volatile u32 bus stalls without ever touching external PL310 L2 cache!) */
__attribute__((naked, noinline))
static void burst_copy_u32(volatile uint32_t *dst __attribute__((unused)),
                           const volatile uint32_t *src __attribute__((unused)),
                           uint32_t nwords __attribute__((unused))) {
    __asm__ volatile (
        "push.w {r4-r10, lr}\n"
        "cmp r2, #8\n"
        "blo 2f\n"
        "1:\n"
        "ldmia.w r1!, {r3, r4, r5, r6, r7, r8, r9, r12}\n"
        "stmia.w r0!, {r3, r4, r5, r6, r7, r8, r9, r12}\n"
        "subs r2, r2, #8\n"
        "cmp r2, #8\n"
        "bhs 1b\n"
        "2:\n"
        "cbz r2, 4f\n"
        "3:\n"
        "ldr r3, [r1], #4\n"
        "str r3, [r0], #4\n"
        "subs r2, r2, #1\n"
        "bne 3b\n"
        "4:\n"
        "pop.w {r4-r10, pc}\n"
    );
}

/* Returns 1 iff VOU0 LCD/EVF master output (bit 7) AND at least one LiveView video plane
 * (bit 4 = selPlane 2 or bit 5 = selPlane 3) are enabled in the hardware visibility mask
 * latched by ApplyVisibility (ROM 0x06330FB0 -> 0x0819D6DC). Drops to 0 on LUMIX power-off,
 * LCD blackout, sleep, and USB Service Mode while staying 1 in active Photo/Video LiveView. */
static inline int is_vou0_pic_visible(void) {
    uint8_t vis = *(volatile uint8_t *)ADDR_VOU0_LCD_VIS;
    return ((vis & 0x80u) != 0u) && ((vis & 0x30u) != 0u);
}

/* Decodes the uncompressed 8-bit anchor Y[0] of a Venus MEMOCON (0x2002) 32x2 tile.
 * Hardware quantization header in tile[0] bits[3:0]:
 *   0 = lossless, 1 = chroma-only q1, 2/3 = luma right-shifted by 1 bit (7-bit anchor -> << 1). */
static inline uint8_t memocon_tile_y_ptr(const volatile uint8_t *tile, uint32_t tb, uint32_t *out_q) {
    uint32_t qi = tile[0] & 0x0Fu;
    uint32_t y  = tile[tb - 1u];
    if (out_q) *out_q = qi;
    if (qi == 2u || qi == 3u) {
        y <<= 1;
        if (y > 255u) y = 255u;
    }
    return (uint8_t)y;
}

static inline uint8_t memocon_tile_y(const LiveYPlane *pl, uint32_t stripe, uint32_t tile) {
    const volatile uint8_t *tp = pl->y_base + stripe * pl->byte_stride + tile * pl->tile_bytes;
    return memocon_tile_y_ptr(tp, pl->tile_bytes, (uint32_t *)0);
}

static int get_live_pic_plane(LiveYPlane *out) {
    uint8_t vis = *(volatile uint8_t *)ADDR_VOU0_LCD_VIS;
    if ((vis & 0x80u) == 0u) return 0;
    static const uint32_t PLANE_ADDRS[2] = {
        ADDR_VOU0_PIC_PLANE2 | 0x80000000u,
        ADDR_VOU0_PIC_PLANE3 | 0x80000000u
    };
    for (int i = 0; i < 2; i++) {
        if ((vis & ((i == 0) ? 0x10u : 0x20u)) == 0u) continue; /* Plane must be visible in VOU0 */
        const volatile uint32_t *p = (const volatile uint32_t *)PLANE_ADDRS[i];
        if (p[0] != 0u) continue; /* Must be LCD/EVF (output 0) */
        uint32_t y_raw = p[2]; /* Always 8-bit MSB / MEMOCON base; p[16] is 2-bit LSB extension! */
        uint32_t y_phys = y_raw & 0x7FFFFFFFu;
        uint32_t w = p[8];
        uint32_t h = p[9];
        uint32_t st = p[4];
        if (y_phys < 0x08000000u || y_phys >= 0x3E000000u) continue;
        if (w < 160u || w > 1920u || h < 120u || h > 1200u) continue;
        uint32_t is_memocon = (p[14] != 0u) ? 1u : 0u;
        if (is_memocon != 0u) {
            /* ROM 0x0625EF42 + 0x0617E1A8: 32x2 tiles; 4:2:0 8b=48B, 4:2:2 8b or 4:2:0 10b=64B, 4:2:2 10b=80B */
            uint32_t is_420   = (p[11] == 0u) ? 1u : 0u;
            uint32_t is_10bit = (p[15] != 0u) ? 1u : 0u;
            uint32_t tb = is_420 ? (is_10bit ? 64u : 48u) : (is_10bit ? 80u : 64u);
            uint32_t nt = (w + 31u) >> 5;
            uint32_t ns = h >> 1;
            y_phys &= ~0x3Fu;
            if (nt < 1u || nt > 64u || ns < 1u) continue;
            if (st < nt * tb || st > 8192u) continue;
            if (y_phys + (ns - 1u) * st + nt * tb >= 0x3FF00000u) continue;
            out->y_base      = (const volatile uint8_t *)(y_phys | 0x80000000u);
            out->byte_stride = st;
            out->w           = w;
            out->h           = h;
            out->dst_x       = (p[6] < 900u) ? p[6] : 0u;
            out->dst_y       = (p[7] < 600u) ? p[7] : 0u;
            out->step_x      = 1u;
            out->y_off       = 0u;
            out->is_memocon  = 1u;
            out->tile_bytes  = tb;
            out->ntiles      = nt;
            out->nstripes    = ns;
            out->mirror      = (p[13] != 0u) ? 1u : 0u;
            return 1;
        }
        uint32_t is_nv12 = p[10];
        uint32_t bstride, step_x, y_off;
        if (is_nv12 != 0u) {
            bstride = st;
            step_x  = 1u;
            y_off   = 0u;
        } else {
            bstride = (st >= (w << 1)) ? st : (st << 1);
            step_x  = 2u;
            y_off   = (p[11] != 0u) ? 0u : 1u;
        }
        if (bstride < w * step_x || bstride > 8192u) continue;
        if (y_phys + (h - 1u) * bstride + w * step_x >= 0x3FF00000u) continue;
        out->y_base      = (const volatile uint8_t *)(y_phys | 0x80000000u);
        out->byte_stride = bstride;
        out->w           = w;
        out->h           = h;
        out->dst_x       = (p[6] < 900u) ? p[6] : 0u;
        out->dst_y       = (p[7] < 600u) ? p[7] : 0u;
        out->step_x      = step_x;
        out->y_off       = y_off;
        out->is_memocon  = 0u;
        out->tile_bytes  = 0u;
        out->ntiles      = 0u;
        out->nstripes    = 0u;
        out->mirror      = (p[13] != 0u) ? 1u : 0u;
        return 1;
    }
    return 0;
}

/* Non-uniform 10-bit (0..1023) -> 240-bucket index:
 *   0..127   -> exact 1-LSB 10-bit resolution across the entire V-Log L shadow range
 *   128..1023 -> 8-LSB steps (buckets 128..239) */
static inline uint32_t hd10_bkt(uint32_t v10) {
    if (v10 < 128u) return v10;
    uint32_t b = 128u + ((v10 - 128u) >> 3);
    return (b < 240u) ? b : 239u;
}

/* Unpacks a contiguous row of Venus 6x10-bit packed linear samples (8 bytes / 6 pixels)
 * using 32-byte (8-word = 24-pixel) AXI3 LDMIA bursts from uncached PA_B DRAM! */
static void unpack_hd10_row(const volatile uint8_t *row_ptr, uint32_t w, uint16_t *dst) {
    const volatile uint32_t *src = (const volatile uint32_t *)row_ptr;
    uint32_t blk8[8];
    uint32_t x = 0u;
    while (x + 24u <= w) {
        burst_copy_u32(blk8, src, 8u);
        src += 8u;
        for (uint32_t p = 0u; p < 4u; p++) {
            uint32_t w0 = blk8[p << 1];
            uint32_t w1 = blk8[(p << 1) + 1u];
            dst[x]      = (uint16_t)(w0 & 0x3FFu);
            dst[x + 1u] = (uint16_t)((w0 >> 10) & 0x3FFu);
            dst[x + 2u] = (uint16_t)((w0 >> 20) & 0x3FFu);
            dst[x + 3u] = (uint16_t)(((w0 >> 30) | (w1 << 2)) & 0x3FFu);
            dst[x + 4u] = (uint16_t)((w1 >> 8) & 0x3FFu);
            dst[x + 5u] = (uint16_t)((w1 >> 18) & 0x3FFu);
            x += 6u;
        }
    }
    while (x + 6u <= w) {
        uint32_t w0 = src[0];
        uint32_t w1 = src[1];
        src += 2u;
        dst[x]      = (uint16_t)(w0 & 0x3FFu);
        dst[x + 1u] = (uint16_t)((w0 >> 10) & 0x3FFu);
        dst[x + 2u] = (uint16_t)((w0 >> 20) & 0x3FFu);
        dst[x + 3u] = (uint16_t)(((w0 >> 30) | (w1 << 2)) & 0x3FFu);
        dst[x + 4u] = (uint16_t)((w1 >> 8) & 0x3FFu);
        dst[x + 5u] = (uint16_t)((w1 >> 18) & 0x3FFu);
        x += 6u;
    }
}

/* Reads a MEMOCON stripe's tile anchors with q_Y decoding and edge-preserving 3-stripe
 * [1,2,1]/4 vertical noise damping (<= 5 LSB) to eliminate horizontal stripe chatter. */
static void read_memocon_stripe_y(const LiveYPlane *pl, uint32_t stripe, uint8_t *out_y) {
    uint32_t nt = pl->ntiles;
    uint32_t tb = pl->tile_bytes;
    const volatile uint8_t *rc = pl->y_base + stripe * pl->byte_stride;
    const volatile uint8_t *ru = (stripe > 0u) ? (rc - pl->byte_stride) : rc;
    const volatile uint8_t *rd = (stripe + 1u < pl->nstripes) ? (rc + pl->byte_stride) : rc;
    for (uint32_t t = 0u; t < nt; t++) {
        uint32_t off = t * tb;
        uint32_t yc = memocon_tile_y_ptr(rc + off, tb, (uint32_t *)0);
        uint32_t yu = memocon_tile_y_ptr(ru + off, tb, (uint32_t *)0);
        uint32_t yd = memocon_tile_y_ptr(rd + off, tb, (uint32_t *)0);
        uint32_t du = (yu > yc) ? (yu - yc) : (yc - yu);
        uint32_t dd = (yd > yc) ? (yd - yc) : (yc - yd);
        uint32_t acc = yc << 1;
        uint32_t w   = 2u;
        if (du <= 5u) { acc += yu; w++; }
        if (dd <= 5u) { acc += yd; w++; }
        out_y[t] = (w == 4u) ? (uint8_t)((acc + 2u) >> 2)
                 : ((w == 3u) ? (uint8_t)div_u32(acc + 1u, 3u) : (uint8_t)yc);
    }
}

static inline int is_raw_vlog_plane(void) {
    return (*(volatile uint8_t *)ADDR_PHOTO_STYLE_CUR == 14u)
        && (*(volatile uint8_t *)ADDR_EEP_VLOG_ASSIST == 0u);
}

static inline uint32_t bkt_to_v10(uint32_t b) {
    return (b < 128u) ? b : (128u + ((b - 128u) << 3) + 4u);
}

/* Self-validating linear 10-bit ISP LiveView buffer (0x099C2C8C, full 4080x2720 -> 864x576)
 * with live 2D sub-pixel crop registration (handles Open Gate, 16:9, C4K, 4:3, 1:1, and E-Stab
 * overscan margins to <1px!) and weighted PAVA monotonic tone calibration into lut10[1024].
 * Automatically disables itself in Playback, MF Assist Zoom, Digital Zoom, or Selfie Flip. */
static int prepare_hd10_luma(const LiveYPlane *pl, LiveHd10Plane *out) {
    out->valid = 0;
    if (pl->is_memocon == 0u || pl->mirror != 0u || pl->ntiles < 4u || pl->nstripes < 8u) return 0;
    uint16_t scr = *(volatile uint16_t *)ADDR_UI_SCREEN_ID;
    if (!is_any_shooting_screen(scr) && !is_movie_recording()) return 0;

    uint32_t bw = (uint32_t)(*(volatile uint16_t *)(ADDR_ISP_HD10_W  | 0x80000000u));
    uint32_t bh = (uint32_t)(*(volatile uint16_t *)(ADDR_ISP_HD10_H  | 0x80000000u));
    uint32_t pa = *(volatile uint32_t *)(ADDR_ISP_HD10_PA | 0x80000000u);
    uint32_t sz = *(volatile uint32_t *)(ADDR_ISP_HD10_SZ | 0x80000000u);
    uint32_t st = *(volatile uint32_t *)(ADDR_ISP_HD10_ST | 0x80000000u);
    if (pa < 0x0C000000u || pa >= 0x3E000000u || (pa & 0xFFu) != 0u) return 0;
    if (bw < 320u || bw > 960u || bh < 200u || bh > 720u) return 0;
    uint32_t ng = div_u32(bw, 6u);
    if (ng * 6u != bw) return 0;
    if (st < (ng << 3) || st > 2048u || (st & 3u) != 0u || sz < bh * st) return 0;
    if (pa + sz >= 0x3FF00000u) return 0;

    /* Initialize aspect-aware centered crop prior (matches measured GH5S optical/ISP overscan) */
    uint32_t cur_key = (pl->w << 20) ^ (pl->h << 10) ^ (bw << 5) ^ bh
                     ^ ((uint32_t)(*(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO) << 14);
    if (g_scope_tmp.align_magic != HD10_ALIGN_MAGIC || g_scope_tmp.align_key != cur_key) {
        uint32_t bw_p, bh_p;
        if (bw * 946u * pl->h <= bh * 962u * pl->w) {
            bw_p = div_u32(bw * 946u + 500u, 1000u);
            if (pl->w * bh == pl->h * bw) {
                bh_p = div_u32(bh * 962u + 500u, 1000u);
            } else {
                bh_p = div_u32(bw_p * pl->h + (pl->w >> 1), pl->w);
            }
        } else {
            bh_p = div_u32(bh * 962u + 500u, 1000u);
            bw_p = div_u32(bh_p * pl->w + (pl->h >> 1), pl->h);
        }
        if (bw_p < 160u) bw_p = 160u;
        if (bw_p > bw)   bw_p = bw;
        if (bh_p < 120u) bh_p = 120u;
        if (bh_p > bh)   bh_p = bh;
        uint32_t bx0_p = ((bw - bw_p) >> 1) + 2u;
        if (bx0_p + bw_p > bw) bx0_p = bw - bw_p;
        uint32_t by0_p = (bh - bh_p) >> 1;
        g_scope_tmp.align_magic  = HD10_ALIGN_MAGIC;
        g_scope_tmp.align_key    = cur_key;
        g_scope_tmp.bx0_q4       = (int32_t)(bx0_p << 4);
        g_scope_tmp.bw_q4        = (int32_t)(bw_p << 4);
        g_scope_tmp.by0_q4       = (int32_t)(by0_p << 4);
        g_scope_tmp.bh_q4        = (int32_t)(bh_p << 4);
        g_scope_tmp.align_locked = 0u;
    }

    uint32_t cx0 = (uint32_t)((g_scope_tmp.bx0_q4 + 8) >> 4);
    uint32_t cw  = (uint32_t)((g_scope_tmp.bw_q4  + 8) >> 4);
    uint32_t cy0 = (uint32_t)((g_scope_tmp.by0_q4 + 8) >> 4);
    uint32_t ch  = (uint32_t)((g_scope_tmp.bh_q4  + 8) >> 4);
    if (cw < 160u || cw > bw) { cw = bw; cx0 = 0u; }
    if (cx0 + cw > bw) cx0 = bw - cw;
    if (ch < 120u || ch > bh) { ch = bh; cy0 = 0u; }
    if (cy0 + ch > bh) cy0 = bh - ch;

    const volatile uint8_t *base = (const volatile uint8_t *)(pa | 0x80000000u);
    uint32_t step_bx_fp = div_u32(cw << 16, pl->w);
    uint32_t nt = pl->ntiles;
    uint32_t tb = pl->tile_bytes;

    /* Explicit init of NOLOAD .bss calibration buckets (postboot3 cave starts as 0xFF!) */
    for (uint32_t i = 0u; i < 240u; i++) {
        g_scope_tmp.u.cal.sums[i] = 0u;
        g_scope_tmp.u.cal.cnts[i] = 0u;
    }

    /* 7 live horizontal crop/shift candidates evaluated in L1 during the 16-stripe scan (zero extra DRAM reads!) */
    int do_refine = (g_scope_tmp.align_locked < 4u);
    static const int8_t CD_X0[7] = {  0, -4, +4, -1, +1, +4, -4 };
    static const int8_t CD_W[7]  = {  0,  0,  0,  0,  0, -8, +8 };
    int32_t  c_dot[7];
    uint32_t c_n2[7];
    uint32_t c_x0[7], c_step[7];
    if (do_refine) {
        for (int m = 0; m < 7; m++) {
            c_dot[m] = 0;
            c_n2[m]  = 0u;
            int32_t tx0 = (int32_t)cx0 + CD_X0[m];
            int32_t tw  = (int32_t)cw  + CD_W[m];
            if (tw < 200) tw = 200;
            if (tw > (int32_t)bw) tw = (int32_t)bw;
            if (tx0 < 0) tx0 = 0;
            if (tx0 + tw > (int32_t)bw) tx0 = (int32_t)bw - tw;
            c_x0[m]   = (uint32_t)tx0;
            c_step[m] = div_u32((uint32_t)tw << 16, pl->w);
        }
    }

    uint32_t tested = 0u, agree = 0u, ref_edges = 0u;
    for (uint32_t ky = 0u; ky < 16u; ky++) {
        uint32_t s = div_u32((ky * 2u + 1u) * pl->nstripes, 32u);
        if (s >= pl->nstripes) s = pl->nstripes - 1u;
        uint32_t by = cy0 + div_u32(s * ch, pl->nstripes);
        if (by >= bh) by = bh - 1u;
        unpack_hd10_row(base + by * st, bw, g_scope_tmp.prow10);
        const volatile uint8_t *srow = pl->y_base + s * pl->byte_stride;

        for (uint32_t t = 0u; t < nt; t++) {
            uint32_t qi = 0u;
            uint8_t y8 = memocon_tile_y_ptr(srow + t * tb, tb, &qi);
            if (qi <= 1u) {
                uint32_t bx = cx0 + (((t << 5) * step_bx_fp) >> 16);
                if (bx >= bw) bx = bw - 1u;
                uint32_t b = hd10_bkt(g_scope_tmp.prow10[bx]);
                g_scope_tmp.u.cal.sums[b] += (uint32_t)y8;
                g_scope_tmp.u.cal.cnts[b]++;
            }
        }

        if (do_refine && (ky & 1u) == 0u) {
            for (uint32_t t = 1u; t + 2u < nt; t++) {
                uint32_t q0 = 0u, q1 = 0u;
                uint8_t y0 = memocon_tile_y_ptr(srow + t * tb, tb, &q0);
                uint8_t y1 = memocon_tile_y_ptr(srow + (t + 1u) * tb, tb, &q1);
                if (q0 > 1u || q1 > 1u) continue;
                int32_t dy = (int32_t)y1 - (int32_t)y0;
                if (dy > -16 && dy < 16) continue;
                ref_edges++;
                for (int m = 0; m < 7; m++) {
                    uint32_t bx0 = c_x0[m] + (((t << 5) * c_step[m]) >> 16);
                    uint32_t bx1 = c_x0[m] + ((((t + 1u) << 5) * c_step[m]) >> 16);
                    if (bx0 >= bw) bx0 = bw - 1u;
                    if (bx1 >= bw) bx1 = bw - 1u;
                    int32_t da = (int32_t)hd10_bkt(g_scope_tmp.prow10[bx1])
                               - (int32_t)hd10_bkt(g_scope_tmp.prow10[bx0]);
                    c_dot[m] += dy * da;
                    c_n2[m]  += (uint32_t)(da * da);
                }
            }
        }

        /* Live spatial edge sign-agreement verification on 4x4 interior grid */
        if ((ky & 3u) == 1u) {
            for (uint32_t kx = 1u; kx <= 4u; kx++) {
                uint32_t t = div_u32(kx * (nt - 1u), 5u);
                if (t + 1u >= nt) continue;
                uint32_t q0 = 0u, q1 = 0u;
                uint8_t y0 = memocon_tile_y_ptr(srow + t * tb, tb, &q0);
                uint8_t y1 = memocon_tile_y_ptr(srow + (t + 1u) * tb, tb, &q1);
                if (q0 > 3u || q1 > 3u) continue;
                int32_t dy = (int32_t)y1 - (int32_t)y0;
                if (dy > -20 && dy < 20) continue;
                uint32_t bx0 = cx0 + (((t << 5) * step_bx_fp) >> 16);
                uint32_t bx1 = cx0 + ((((t + 1u) << 5) * step_bx_fp) >> 16);
                if (bx0 >= bw) bx0 = bw - 1u;
                if (bx1 >= bw) bx1 = bw - 1u;
                int32_t da = (int32_t)g_scope_tmp.prow10[bx1] - (int32_t)g_scope_tmp.prow10[bx0];
                if (da > -8 && da < 8) continue;
                tested++;
                if ((dy > 0) == (da > 0)) agree++;
            }
        }
    }
    if (tested >= 2u && (agree << 2) < tested * 3u) return 0;

    if (do_refine && ref_edges >= 10u) {
        uint32_t sc0 = 0u, best_sc = 0u;
        int best_m = 0;
        for (int m = 0; m < 7; m++) {
            uint32_t sc = 0u;
            if (c_dot[m] > 256 && c_n2[m] > 256u) {
                uint32_t d = (uint32_t)c_dot[m] >> 8;
                sc = div_u32(d * d, c_n2[m] >> 8);
            }
            if (m == 0) sc0 = sc;
            if (sc > best_sc) { best_sc = sc; best_m = m; }
        }
        if (best_m != 0 && best_sc * 64u > sc0 * 65u) {
            int32_t nx0_q4 = ((int32_t)cx0 + CD_X0[best_m]) << 4;
            int32_t nw_q4  = ((int32_t)cw  + CD_W[best_m])  << 4;
            g_scope_tmp.bx0_q4 = (g_scope_tmp.bx0_q4 * 3 + nx0_q4 + 2) >> 2;
            g_scope_tmp.bw_q4  = (g_scope_tmp.bw_q4  * 3 + nw_q4  + 2) >> 2;
            if (CD_W[best_m] != 0) {
                /* Keep vertical scale isotropic when electronic stabilization / crop changes */
                int32_t nh_px = (int32_t)div_u32((uint32_t)((g_scope_tmp.bw_q4 + 8) >> 4) * pl->h + (pl->w >> 1), pl->w);
                if (nh_px > (int32_t)bh) nh_px = (int32_t)bh;
                if (nh_px < 120) nh_px = 120;
                int32_t ny0_px = ((int32_t)bh - nh_px) >> 1;
                g_scope_tmp.bh_q4  = nh_px << 4;
                g_scope_tmp.by0_q4 = ny0_px << 4;
            }
            cx0 = (uint32_t)((g_scope_tmp.bx0_q4 + 8) >> 4);
            cw  = (uint32_t)((g_scope_tmp.bw_q4  + 8) >> 4);
            cy0 = (uint32_t)((g_scope_tmp.by0_q4 + 8) >> 4);
            ch  = (uint32_t)((g_scope_tmp.bh_q4  + 8) >> 4);
            if (cx0 + cw > bw) cx0 = bw - cw;
            if (cy0 + ch > bh) cy0 = bh - ch;
        } else {
            g_scope_tmp.align_locked++;
        }
    }

    /* Weighted Pool-Adjacent-Violators Algorithm (PAVA): mathematically guaranteed monotonic! */
    int32_t nb = 0;
    for (int32_t i = 0; i < 240; i++) {
        uint16_t cnt = g_scope_tmp.u.cal.cnts[i];
        if (cnt == 0u) continue;
        g_scope_tmp.u.cal.pava_sum[nb] = g_scope_tmp.u.cal.sums[i];
        g_scope_tmp.u.cal.pava_cnt[nb] = cnt;
        g_scope_tmp.u.cal.pava_lo[nb]  = (uint16_t)i;
        g_scope_tmp.u.cal.pava_hi[nb]  = (uint16_t)i;
        nb++;
        while (nb >= 2) {
            if (g_scope_tmp.u.cal.pava_sum[nb - 2] * (uint32_t)g_scope_tmp.u.cal.pava_cnt[nb - 1]
              > g_scope_tmp.u.cal.pava_sum[nb - 1] * (uint32_t)g_scope_tmp.u.cal.pava_cnt[nb - 2]) {
                g_scope_tmp.u.cal.pava_sum[nb - 2] += g_scope_tmp.u.cal.pava_sum[nb - 1];
                g_scope_tmp.u.cal.pava_cnt[nb - 2] += g_scope_tmp.u.cal.pava_cnt[nb - 1];
                g_scope_tmp.u.cal.pava_hi[nb - 2]   = g_scope_tmp.u.cal.pava_hi[nb - 1];
                nb--;
            } else {
                break;
            }
        }
    }
    if (nb == 0) return 0;

    /* Convert merged PAVA blocks into continuous 10-bit knots (vx in pava_lo, vy in pava_hi) */
    for (int32_t k = 0; k < nb; k++) {
        uint32_t vx = (bkt_to_v10(g_scope_tmp.u.cal.pava_lo[k])
                     + bkt_to_v10(g_scope_tmp.u.cal.pava_hi[k])) >> 1;
        uint32_t cnt = (uint32_t)g_scope_tmp.u.cal.pava_cnt[k];
        uint32_t vy = div_u32(g_scope_tmp.u.cal.pava_sum[k] + (cnt >> 1), cnt);
        if (vy > 255u) vy = 255u;
        g_scope_tmp.u.cal.pava_lo[k] = (uint16_t)vx;
        g_scope_tmp.u.cal.pava_hi[k] = (uint16_t)vy;
    }

    uint32_t vx0 = g_scope_tmp.u.cal.pava_lo[0];
    uint32_t vy0 = g_scope_tmp.u.cal.pava_hi[0];
    uint32_t vxl = g_scope_tmp.u.cal.pava_lo[nb - 1];
    uint32_t vyl = g_scope_tmp.u.cal.pava_hi[nb - 1];
    uint32_t ramp_v = (vxl + 4u < 1023u) ? (vxl + 4u) : 1023u;
    uint32_t y_ceil = is_raw_vlog_plane() ? 196u : 250u;
    if (y_ceil < vyl) y_ceil = vyl;

    /* Linearly interpolate continuous 10-bit curve into prow10[0..1023] */
    int32_t ki = 0;
    for (uint32_t v = 0u; v < 1024u; v++) {
        uint32_t yv;
        if (v <= vx0) {
            yv = vy0;
        } else if (v <= vxl) {
            while (ki + 1 < nb - 1 && (uint32_t)g_scope_tmp.u.cal.pava_lo[ki + 1] < v) ki++;
            uint32_t x0 = g_scope_tmp.u.cal.pava_lo[ki];
            uint32_t y0 = g_scope_tmp.u.cal.pava_hi[ki];
            uint32_t x1 = (ki + 1 < nb) ? g_scope_tmp.u.cal.pava_lo[ki + 1] : x0;
            uint32_t y1 = (ki + 1 < nb) ? g_scope_tmp.u.cal.pava_hi[ki + 1] : y0;
            if (x1 <= x0 || v >= x1) {
                yv = y1;
            } else {
                uint32_t span = x1 - x0;
                yv = y0 + div_u32((v - x0) * (y1 - y0) + (span >> 1), span);
            }
        } else if (v <= ramp_v || ramp_v >= 1023u) {
            yv = vyl;
        } else {
            uint32_t span = 1023u - ramp_v;
            yv = vyl + div_u32((v - ramp_v) * (y_ceil - vyl) + (span >> 1), span);
        }
        g_scope_tmp.prow10[v] = (uint16_t)yv;
    }

    /* 9-tap running-sum smoothing (preserves strict monotonicity -> C1 smooth contours!) */
    for (uint32_t v = 0u; v < 1024u; v++) {
        uint32_t lo = (v >= 4u) ? (v - 4u) : 0u;
        uint32_t hi = (v + 4u < 1024u) ? (v + 4u) : 1023u;
        uint32_t acc = 0u;
        for (uint32_t j = lo; j <= hi; j++) acc += g_scope_tmp.prow10[j];
        uint32_t n = hi - lo + 1u;
        uint32_t yv = div_u32(acc + (n >> 1), n);
        g_scope_tmp.lut10[v] = (yv > 255u) ? 255u : (uint8_t)yv;
    }

    out->base    = base;
    out->w       = bw;
    out->h       = bh;
    out->stride  = st;
    out->crop_x0 = cx0;
    out->crop_w  = cw;
    out->crop_y0 = cy0;
    out->crop_h  = ch;
    out->valid   = 1;
    return 1;
}

/* Detects full-screen opaque Panasonic GFX screens (LUMIX power-off logo, boot splash, black Info
 * display, modal dialogs) by probing 6 points inside the central y=[3/8..5/8] band that is ALWAYS
 * transparent in LiveView (even with XPan 65:24 / 2.39:1 letterbox bars active!). */
static int is_opaque_stock_screen(const Canvas *cv) {
    int32_t w = cv->w, h = cv->h;
    if (w < 320 || h < 200) return 0;
    int32_t qx = w >> 2, rx = (w * 3) >> 2;
    int32_t y1 = (h * 3) >> 3, y2 = (h * 5) >> 3;
    int32_t pts[6][2] = {
        { 12, y1 }, { w - 13, y1 },
        { 12, y2 }, { w - 13, y2 },
        { qx, y1 }, { rx, y2 }
    };
    int opaque = 0;
    for (int i = 0; i < 6; i++) {
        uint32_t px = ((const volatile uint32_t *)(cv->base + pts[i][1] * cv->stride))[pts[i][0]];
        if ((px & 0xFFu) >= 0xE0u) opaque++;
    }
    return (opaque >= 5);
}

static inline uint32_t y_to_ire(uint8_t y, int full_scale) {
    uint32_t ire;
    if (full_scale) {
        ire = ((uint32_t)y * 205u + 256u) >> 9;
    } else {
        if (y <= 16u) return 0u;
        if (y >= 235u) return 100u;
        ire = ((uint32_t)(y - 16u) * 234u + 128u) >> 9;
    }
    return (ire > 100u) ? 100u : ire;
}

static uint32_t sample_center_spot_ire(const LiveYPlane *pl, const LiveHd10Plane *hd, int full_scale) {
    if (pl->is_memocon != 0u && hd != (const LiveHd10Plane *)0 && hd->valid && pl->w >= 32u && pl->h >= 32u) {
        /* Exact 16x16 center reticle spot metering via crop-aligned 10-bit PA_B + PAVA lut10 */
        uint32_t bw = hd->w, bh = hd->h;
        uint32_t step_bx_fp = div_u32(hd->crop_w << 16, pl->w);
        uint32_t step_by_fp = div_u32(hd->crop_h << 16, pl->h);
        uint32_t cx = pl->w >> 1;
        uint32_t cy = pl->h >> 1;
        uint16_t *prow10 = g_scope_tmp.prow10;
        const uint8_t *lut10 = g_scope_tmp.lut10;
        uint32_t sum = 0u;
        for (uint32_t dy = 0u; dy < 8u; dy++) {
            uint32_t py = (cy - 8u) + (dy << 1);
            uint32_t by = hd->crop_y0 + ((py * step_by_fp) >> 16);
            if (by >= bh) by = bh - 1u;
            unpack_hd10_row(hd->base + by * hd->stride, bw, prow10);
            for (uint32_t dx = 0u; dx < 8u; dx++) {
                uint32_t px = (cx - 8u) + (dx << 1);
                uint32_t bx = hd->crop_x0 + ((px * step_bx_fp) >> 16);
                if (bx >= bw) bx = bw - 1u;
                sum += (uint32_t)lut10[prow10[bx]];
            }
        }
        return y_to_ire((uint8_t)((sum + 32u) >> 6), full_scale);
    }
    if (pl->is_memocon != 0u) {
        if (pl->ntiles == 0u || pl->nstripes == 0u) return 0u;
        uint32_t tx = ((pl->w >> 1) + 16u) >> 5;
        if (tx >= pl->ntiles) tx = pl->ntiles - 1u;
        uint32_t sy0 = (pl->nstripes >= 8u) ? ((pl->nstripes >> 1) - 4u) : 0u;
        uint32_t scnt = (pl->nstripes >= 8u) ? 8u : pl->nstripes;
        uint32_t sum = 0u;
        for (uint32_t dy = 0u; dy < scnt; dy++) {
            sum += (uint32_t)memocon_tile_y(pl, sy0 + dy, tx);
        }
        uint8_t yavg = (scnt == 8u) ? (uint8_t)((sum + 4u) >> 3)
                                    : (uint8_t)div_u32(sum + (scnt >> 1), scnt);
        return y_to_ire(yavg, full_scale);
    }
    uint32_t cx = pl->w >> 1;
    uint32_t cy = pl->h >> 1;
    if (cx < 8u || cy < 8u) return 0u;
    uint32_t sum = 0u;
    for (uint32_t dy = 0u; dy < 8u; dy++) {
        const volatile uint8_t *row = pl->y_base + ((cy - 8u) + (dy << 1)) * pl->byte_stride + pl->y_off;
        for (uint32_t dx = 0u; dx < 8u; dx++) {
            uint32_t sx = (cx - 8u) + (dx << 1);
            sum += (uint32_t)row[sx * pl->step_x];
        }
    }
    return y_to_ire((uint8_t)((sum + 32u) >> 6), full_scale);
}

static inline uint8_t false_color_idx_for_ire(uint32_t ire, int is_vlog) {
    if (is_vlog) {
        /* Panasonic V-Log L official SMPTE IRE stops:
         * 7.3% black floor (<=9% crushed/noise), 10..18% deep shadow, 42% 18%-grey,
         * 50..56% skin (+1 stop), 72..77% highlight warning, >=78% GH5S V-Log L hard clip (~80 IRE) */
        if (ire <= 9u)  return 1u; /* PURPLE */
        if (ire <= 18u) return 2u; /* BLUE */
        if (ire >= 40u && ire <= 44u) return 3u; /* GREEN */
        if (ire >= 50u && ire <= 56u) return 4u; /* PINK */
        if (ire >= 78u) return 6u; /* RED */
        if (ire >= 72u) return 5u; /* YELLOW */
        return 0u;
    } else {
        /* Broadcast Rec.709 IRE stops: <=4% crush, 42..48% 18%-grey, 64..72% skin, >=95% clip */
        if (ire <= 4u)  return 1u;
        if (ire <= 12u) return 2u;
        if (ire >= 42u && ire <= 48u) return 3u;
        if (ire >= 64u && ire <= 72u) return 4u;
        if (ire >= 95u) return 6u;
        if (ire >= 88u) return 5u;
        return 0u;
    }
}

/* Atomos / SmallHD 12-zone continuous full-spectrum thermal exposure scale */
static const uint32_t FC_SPEC_PAL[12] = {
    RGBA(0x8B, 0x2A, 0xE2, 0xC8), /*  0: Deep Violet (black clip)  */
    RGBA(0x1D, 0x4E, 0xD8, 0xC4), /*  1: Royal Blue  (deep shadow) */
    RGBA(0x0E, 0xA5, 0xE9, 0xC0), /*  2: Sky Cyan    (low shadow)  */
    RGBA(0x14, 0xB8, 0xA6, 0xBC), /*  3: Teal        (-1 stop)     */
    RGBA(0x52, 0x56, 0x60, 0xA8), /*  4: Dark Grey   (-0.5 stop)   */
    RGBA(0x22, 0xC5, 0x5E, 0xC8), /*  5: Vivid Green (18% grey)    */
    RGBA(0x9E, 0xA4, 0xB0, 0xA8), /*  6: Light Grey  (+0.5 stop)   */
    RGBA(0xF4, 0x72, 0xB6, 0xC8), /*  7: Warm Pink   (+1 stop skin)*/
    RGBA(0xFB, 0xBF, 0x24, 0xC6), /*  8: Amber Gold  (+2 stops)    */
    RGBA(0xFA, 0xCC, 0x15, 0xCE), /*  9: Yellow      (shoulder)    */
    RGBA(0xF9, 0x73, 0x16, 0xD4), /* 10: Orange      (near clip)   */
    RGBA(0xEF, 0x2C, 0x2C, 0xDC), /* 11: Red         (hard clip)   */
};

static inline uint8_t spectrum_idx_for_ire(uint32_t ire, int is_vlog) {
    if (is_vlog) {
        if (ire <= 9u)  return 0u;
        if (ire <= 16u) return 1u;
        if (ire <= 25u) return 2u;
        if (ire <= 34u) return 3u;
        if (ire <= 39u) return 4u;
        if (ire <= 44u) return 5u;
        if (ire <= 49u) return 6u;
        if (ire <= 56u) return 7u;
        if (ire <= 65u) return 8u;
        if (ire <= 72u) return 9u;
        if (ire <= 77u) return 10u;
        return 11u;
    } else {
        if (ire <= 4u)  return 0u;
        if (ire <= 12u) return 1u;
        if (ire <= 24u) return 2u;
        if (ire <= 36u) return 3u;
        if (ire <= 41u) return 4u;
        if (ire <= 48u) return 5u;
        if (ire <= 63u) return 6u;
        if (ire <= 72u) return 7u;
        if (ire <= 81u) return 8u;
        if (ire <= 87u) return 9u;
        if (ire <= 94u) return 10u;
        return 11u;
    }
}

static inline uint32_t false_color_for_ire(uint32_t ire, int is_vlog, int is_spec) {
    if (is_spec) return FC_SPEC_PAL[spectrum_idx_for_ire(ire, is_vlog)];
    static const uint32_t PAL[7] = {
        0x00000000u, COL_FC_PURPLE, COL_FC_BLUE, COL_FC_GREEN, COL_FC_PINK, COL_FC_YELLOW, COL_FC_RED
    };
    return PAL[false_color_idx_for_ire(ire, is_vlog)];
}

static void draw_spot_ire_pill(const Canvas *cv, uint32_t ire, int is_vlog, int is_spec, int32_t y_top) {
    int32_t cx = cv->w >> 1;
    int32_t cy = cv->h >> 1;
    /* Crisp 14px center spot reticle */
    draw_box(cv, cx - 9, cy - 9, 18, 18, 2, COL_WHITE);
    /* Fixed 4px-aligned 140px IRE % pill with left color swatch + crisp white text (ARRI/SmallHD style) */
    char ibuf[20];
    int p = 0;
    const char *pfx = is_vlog ? "V-LOG " : "IRE ";
    for (int i = 0; pfx[i]; i++) ibuf[p++] = pfx[i];
    char nb[8];
    fmt_uint(ire, nb);
    for (int i = 0; nb[i]; i++) ibuf[p++] = nb[i];
    ibuf[p++] = '%';
    ibuf[p] = '\0';
    int32_t pw = text_w(&FONT_SM, ibuf) + 34;
    if (pw < 140) pw = 140;
    pw = (pw + 3) & ~3;
    int32_t px = (cx - (pw >> 1)) & ~3;
    int32_t py = y_top + 8;
    uint32_t acc = false_color_for_ire(ire, is_vlog, is_spec);
    uint32_t bg  = RGBA(0x0A, 0x0B, 0x0E, 0xE6);
    fill_rect(cv, px, py, pw, 28, bg);
    draw_box(cv, px, py, pw, 28, 1, (acc != 0u) ? (acc | 0xFFu) : COL_STEEL);
    if (acc != 0u) {
        fill_rect(cv, px + 8, py + 6, 12, 16, acc | 0xFFu);
        draw_text_mid(cv, &FONT_SM, px + 24 + ((pw - 28) >> 1), py + 14, ibuf, COL_WHITE, bg);
    } else {
        draw_text_mid(cv, &FONT_SM, px + (pw >> 1), py + 14, ibuf, COL_WHITE, bg);
    }
}

/* Rolling 3-row [1,2,1] horizontal sum cache for 1x1 2D 3x3 Gaussian denoising of PA_B (10-bit) */
static const uint16_t *ensure_hd10_hsum_row(const LiveHd10Plane *hd, int32_t target_by,
                                            int32_t r_by[3], uint32_t *next_slot) {
    if (target_by < 0) target_by = 0;
    if ((uint32_t)target_by >= hd->h) target_by = (int32_t)(hd->h - 1u);
    for (int s = 0; s < 3; s++) {
        if (r_by[s] == target_by) return g_scope_tmp.u.fc.hsum_ring[s];
    }
    uint32_t slot = *next_slot;
    *next_slot = (slot + 1u >= 3u) ? 0u : (slot + 1u);
    r_by[slot] = target_by;
    uint32_t bw = hd->w;
    uint16_t *pr = g_scope_tmp.prow10;
    uint16_t *hs = g_scope_tmp.u.fc.hsum_ring[slot];
    unpack_hd10_row(hd->base + (uint32_t)target_by * hd->stride, bw, pr);
    hs[0] = (uint16_t)((uint32_t)pr[0] * 3u + (uint32_t)pr[1]);
    for (uint32_t x = 1u; x + 1u < bw; x++) {
        hs[x] = (uint16_t)((uint32_t)pr[x - 1u] + ((uint32_t)pr[x] << 1) + (uint32_t)pr[x + 1u]);
    }
    hs[bw - 1u] = (uint16_t)((uint32_t)pr[bw - 2u] + (uint32_t)pr[bw - 1u] * 3u);
    return hs;
}

static void draw_false_color_overlay(const Canvas *cv, volatile OsdCtrl *c, const LiveYPlane *pl,
                                     const LiveHd10Plane *hd, int32_t y_top, int32_t y_bot) {
    static const uint32_t ARRI_PAL[7] = {
        0x00000000u, COL_FC_PURPLE, COL_FC_BLUE, COL_FC_GREEN, COL_FC_PINK, COL_FC_YELLOW, COL_FC_RED
    };
    int is_spec = (c->false_color_mode == FC_SPECTRUM);
    int is_vlog = (c->false_color_mode == FC_VLOG_L) || (is_spec && is_raw_vlog_plane());
    int full_scale = (!is_vlog) && (*(volatile uint8_t *)ADDR_EEP_LUMINANCE == 0u);
    const uint32_t *pal = is_spec ? FC_SPEC_PAL : ARRI_PAL;

    int32_t vx0 = (int32_t)pl->dst_x;
    int32_t vy0 = (int32_t)pl->dst_y;
    int32_t vw  = (int32_t)pl->w;
    int32_t vh  = (int32_t)pl->h;
    if (vw <= 0 || vh <= 0) return;
    if (vx0 + vw > cv->w) vw = cv->w - vx0;
    if (vy0 + vh > cv->h) vh = cv->h - vy0;

    int32_t sy0 = (vy0 > y_top) ? vy0 : y_top;
    int32_t sy1 = ((vy0 + vh) < y_bot) ? (vy0 + vh) : y_bot;
    if (sy0 >= sy1 || vw < 32) return;

    /* Clear letterbox / pillarbox margins outside active video rectangle (never wipes active FC area!) */
    if (sy0 > y_top) fill_rect(cv, 0, y_top, cv->w, sy0 - y_top, 0x00000000u);
    if (sy1 < y_bot) fill_rect(cv, 0, sy1, cv->w, y_bot - sy1, 0x00000000u);
    if (vx0 > 0) fill_rect(cv, 0, sy0, vx0, sy1 - sy0, 0x00000000u);
    if (vx0 + vw < cv->w) fill_rect(cv, vx0 + vw, sy0, cv->w - (vx0 + vw), sy1 - sy0, 0x00000000u);

    /* Pixel-exact scanline exclusions for left legend, top Spot IRE pill, active WF box & center reticle */
    int32_t leg_x0 = 8, leg_y0 = y_top + 12, leg_x1 = 68, leg_y1 = y_top + 176;
    int has_leg = (leg_y1 <= y_bot);
    int32_t pill_x0 = ((cv->w >> 1) - 70) & ~3, pill_x1 = pill_x0 + 140;
    int32_t pill_y0 = y_top + 8, pill_y1 = y_top + 36;
    int has_wf_box = (c->waveform_mode == WF_BR || c->waveform_mode == WF_BL) && (y_bot - y_top >= 138);
    int32_t wbx0 = (c->waveform_mode == WF_BL) ? 12 : (cv->w - 240);
    int32_t wby0 = y_bot - 134;
    int32_t wbx1 = wbx0 + 228, wby1 = wby0 + 126;
    int32_t ret_x0 = (cv->w >> 1) - 9, ret_x1 = (cv->w >> 1) + 9;
    int32_t ret_y0 = (cv->h >> 1) - 9, ret_y1 = (cv->h >> 1) + 9;

    if (pl->is_memocon != 0u && hd != (const LiveHd10Plane *)0 && hd->valid) {
        /* Full native 1x1 (900x600) False Color: crop-aligned 2D 3x3 Gaussian on 10-bit PA_B
         * + pre-baked PAVA LUT + 32-byte AXI3 STMIA burst flush (~5-6x faster, ~25fps!) */
        uint8_t *cidx_lut = g_scope_tmp.u.fc.cidx_lut10;
        const uint8_t *lut10 = g_scope_tmp.lut10;
        for (uint32_t v = 0u; v < 1024u; v++) {
            uint32_t ire = y_to_ire(lut10[v], full_scale);
            cidx_lut[v] = is_spec ? spectrum_idx_for_ire(ire, is_vlog)
                                  : false_color_idx_for_ire(ire, is_vlog);
        }

        uint32_t bh = hd->h;
        uint32_t step_bx_fp = div_u32(hd->crop_w << 16, (uint32_t)vw);
        uint32_t step_by_fp = div_u32(hd->crop_h << 16, (uint32_t)vh);
        uint32_t bx0_fp     = (hd->crop_x0 << 16) + (step_bx_fp >> 1);
        int32_t  r_by[3] = { -1, -1, -1 };
        uint32_t next_slot = 0u;
        uint32_t chunk[64];

        for (int32_t cur_y = sy0; cur_y < sy1; cur_y++) {
            int32_t by = (int32_t)hd->crop_y0 + (int32_t)((((uint32_t)(cur_y - vy0) * step_by_fp) >> 16));
            if ((uint32_t)by >= bh) by = (int32_t)(bh - 1u);
            const uint16_t *h0 = ensure_hd10_hsum_row(hd, by - 1, r_by, &next_slot);
            const uint16_t *h1 = ensure_hd10_hsum_row(hd, by,     r_by, &next_slot);
            const uint16_t *h2 = ensure_hd10_hsum_row(hd, by + 1, r_by, &next_slot);

            volatile uint32_t *dst = (volatile uint32_t *)(cv->base + cur_y * cv->stride) + vx0;
            int s_leg  = has_leg && (cur_y >= leg_y0) && (cur_y < leg_y1);
            int s_pill = (cur_y >= pill_y0) && (cur_y < pill_y1);
            int s_wf   = has_wf_box && (cur_y >= wby0) && (cur_y < wby1);
            int s_ret  = (cur_y >= ret_y0) && (cur_y < ret_y1);
            int ret_bar = s_ret && (cur_y < ret_y0 + 2 || cur_y >= ret_y1 - 2);
            uint32_t bx_fp = bx0_fp;

            for (int32_t ox0 = 0; ox0 < vw; ox0 += 64) {
                int32_t cnt = (ox0 + 64 <= vw) ? 64 : (vw - ox0);
                int32_t ax0 = vx0 + ox0;
                int32_t ax1 = ax0 + cnt;
                int hit_ex = (s_leg  && ax1 > leg_x0  && ax0 < leg_x1)
                          || (s_pill && ax1 > pill_x0 && ax0 < pill_x1)
                          || (s_wf   && ax1 > wbx0    && ax0 < wbx1);

                for (int32_t i = 0; i < cnt; i++) {
                    uint32_t bx = bx_fp >> 16;
                    bx_fp += step_bx_fp;
                    uint32_t v10 = ((uint32_t)h0[bx] + ((uint32_t)h1[bx] << 1) + (uint32_t)h2[bx] + 8u) >> 4;
                    chunk[i] = pal[cidx_lut[v10]];
                }

                if (s_ret && ax1 > ret_x0 && ax0 < ret_x1) {
                    int32_t r0 = (ret_x0 > ax0) ? (ret_x0 - ax0) : 0;
                    int32_t r1 = (ret_x1 < ax1) ? (ret_x1 - ax0) : cnt;
                    if (ret_bar) {
                        for (int32_t i = r0; i < r1; i++) chunk[i] = COL_WHITE;
                    } else {
                        for (int32_t i = r0; i < r1; i++) {
                            int32_t ax = ax0 + i;
                            if (ax < ret_x0 + 2 || ax >= ret_x1 - 2) chunk[i] = COL_WHITE;
                        }
                    }
                }

                if (!hit_ex) {
                    burst_copy_u32(dst + ox0, chunk, (uint32_t)cnt);
                } else {
                    for (int32_t i = 0; i < cnt; i++) {
                        int32_t ax = ax0 + i;
                        if ((s_leg && ax >= leg_x0 && ax < leg_x1)
                            || (s_pill && ax >= pill_x0 && ax < pill_x1)
                            || (s_wf && ax >= wbx0 && ax < wbx1)) {
                            continue;
                        }
                        dst[ox0 + i] = chunk[i];
                    }
                }
            }
        }
    } else {
        /* Fallback (Playback, MF Zoom, Selfie Flip, or linear YUV plane): 4x4px MEMOCON q_Y or linear Y */
        uint32_t step_sx_fp = div_u32(pl->w << 16, (uint32_t)vw);
        uint32_t step_sy_fp = div_u32(pl->h << 16, (uint32_t)vh);
        int32_t nblk = vw >> 2;
        if (nblk > 240) nblk = 240;
        int32_t leg_b0  = (leg_x0 > vx0) ? ((leg_x0 - vx0) >> 2) : 0;
        int32_t leg_b1  = (leg_x1 > vx0) ? ((leg_x1 - vx0 + 3) >> 2) : 0;
        int32_t pill_b0 = (pill_x0 > vx0) ? ((pill_x0 - vx0) >> 2) : 0;
        int32_t pill_b1 = (pill_x1 > vx0) ? ((pill_x1 - vx0 + 3) >> 2) : 0;
        int32_t wf_b0   = (wbx0 > vx0) ? ((wbx0 - vx0) >> 2) : 0;
        int32_t wf_b1   = (wbx1 > vx0) ? ((wbx1 - vx0 + 3) >> 2) : 0;
        uint8_t *row_y    = g_scope_tmp.u.fb.row_y;
        uint8_t *row_cidx = g_scope_tmp.u.fb.row_cidx;
        uint32_t nt       = pl->ntiles;

        for (int32_t oy = sy0; oy < sy1; oy += 4) {
            int32_t bh_cur = (oy + 4 <= sy1) ? 4 : (sy1 - oy);
            uint32_t py = (((uint32_t)(oy - vy0) * step_sy_fp) >> 16);
            uint32_t sx_fp = step_sx_fp << 1;

            if (pl->is_memocon != 0u) {
                uint32_t stripe = py >> 1;
                if (stripe >= pl->nstripes) stripe = pl->nstripes - 1u;
                read_memocon_stripe_y(pl, stripe, row_y);
                for (int32_t bi = 0; bi < nblk; bi++) {
                    uint32_t px = sx_fp >> 16;
                    if (px >= pl->w) px = pl->w - 1u;
                    sx_fp += (step_sx_fp << 2);
                    uint32_t t = px >> 5;
                    if (t >= nt) t = nt - 1u;
                    uint32_t t1 = (t + 1u < nt) ? (t + 1u) : t;
                    int32_t yl = (int32_t)row_y[t];
                    int32_t dy = (int32_t)row_y[t1] - yl;
                    uint8_t yv = (dy >= -18 && dy <= 18)
                               ? (uint8_t)(((yl << 5) + (int32_t)(px & 31u) * dy + 16) >> 5)
                               : (uint8_t)yl;
                    uint32_t ire = y_to_ire(yv, full_scale);
                    row_cidx[bi] = is_spec ? spectrum_idx_for_ire(ire, is_vlog)
                                           : false_color_idx_for_ire(ire, is_vlog);
                }
            } else {
                if (py >= pl->h) py = pl->h - 1u;
                const volatile uint8_t *yrow = pl->y_base + py * pl->byte_stride + pl->y_off;
                for (int32_t bi = 0; bi < nblk; bi++) {
                    uint32_t px = sx_fp >> 16;
                    if (px >= pl->w) px = pl->w - 1u;
                    sx_fp += (step_sx_fp << 2);
                    uint32_t ire = y_to_ire(yrow[px * pl->step_x], full_scale);
                    row_cidx[bi] = is_spec ? spectrum_idx_for_ire(ire, is_vlog)
                                           : false_color_idx_for_ire(ire, is_vlog);
                }
            }

            for (int32_t dy = 0; dy < bh_cur; dy++) {
                int32_t cur_y = oy + dy;
                volatile uint32_t *row_base = (volatile uint32_t *)(cv->base + cur_y * cv->stride);
                volatile uint32_t *dst = row_base + vx0;
                int s_leg  = has_leg && (cur_y >= leg_y0) && (cur_y < leg_y1);
                int s_pill = (cur_y >= pill_y0) && (cur_y < pill_y1);
                int s_wf   = has_wf_box && (cur_y >= wby0) && (cur_y < wby1);
                for (int32_t bi = 0; bi < nblk; bi++) {
                    if ((s_leg && bi >= leg_b0 && bi < leg_b1)
                        || (s_pill && bi >= pill_b0 && bi < pill_b1)
                        || (s_wf && bi >= wf_b0 && bi < wf_b1)) {
                        continue;
                    }
                    uint32_t col = pal[row_cidx[bi]];
                    int32_t x = bi << 2;
                    dst[x] = col; dst[x + 1] = col; dst[x + 2] = col; dst[x + 3] = col;
                }
                if (cur_y >= ret_y0 && cur_y < ret_y1) {
                    if (cur_y < ret_y0 + 2 || cur_y >= ret_y1 - 2) {
                        for (int32_t rx = ret_x0; rx < ret_x1; rx++) row_base[rx] = COL_WHITE;
                    } else {
                        row_base[ret_x0] = COL_WHITE;     row_base[ret_x0 + 1] = COL_WHITE;
                        row_base[ret_x1 - 2] = COL_WHITE; row_base[ret_x1 - 1] = COL_WHITE;
                    }
                }
            }
        }
    }

    /* Compact IRE scale legend on left edge (ARRI 6-swatch or Atomos 12-step vertical gradient) */
    int32_t lx = 8, ly = y_top + 12;
    if (ly + 164 <= y_bot) {
        uint32_t lbg = RGBA(0x0A, 0x0B, 0x0E, 0xE4);
        fill_rect(cv, lx, ly, 60, 164, lbg);
        draw_box(cv, lx, ly, 60, 164, 1, COL_STEEL);
        const char *hdr = is_spec ? (is_vlog ? "VL-SP" : "SPEC") : (is_vlog ? "V-LOG" : "R.709");
        draw_text_mid(cv, &FONT_SM, lx + 30, ly + 13, hdr, COL_WHITE, lbg);
        if (is_spec) {
            static const char *const SLBL_VLOG[6] = { "78+", "70", "52", "42", "20", " 9" };
            static const char *const SLBL_709[6]  = { "95+", "85", "68", "45", "18", " 4" };
            const char *const *sl = is_vlog ? SLBL_VLOG : SLBL_709;
            for (int i = 0; i < 12; i++) {
                fill_rect(cv, lx + 6, ly + 26 + i * 11, 14, 11, FC_SPEC_PAL[11 - i] | 0xFFu);
            }
            for (int i = 0; i < 6; i++) {
                draw_text(cv, &FONT_SM, lx + 24, ly + 31 + i * 22, sl[i], COL_TEXT, lbg);
            }
        } else {
            static const uint32_t FC_SWATCH[6] = {
                COL_FC_RED, COL_FC_YELLOW, COL_FC_PINK, COL_FC_GREEN, COL_FC_BLUE, COL_FC_PURPLE
            };
            static const char *const LBL_VLOG[6] = { "78+", "74", "52", "42", "15", " 9" };
            static const char *const LBL_709[6]  = { "95+", "90", "68", "45", "10", " 4" };
            const char *const *lbls = is_vlog ? LBL_VLOG : LBL_709;
            for (int i = 0; i < 6; i++) {
                int32_t sy = ly + 26 + i * 22;
                fill_rect(cv, lx + 6, sy, 14, 18, FC_SWATCH[i] | 0xFFu);
                draw_text(cv, &FONT_SM, lx + 24, sy + 9, lbls[i], COL_TEXT, lbg);
            }
        }
    }

    uint32_t sire = sample_center_spot_ire(pl, hd, full_scale);
    c->spot_ire = (uint8_t)sire;
    draw_spot_ire_pill(cv, sire, is_vlog, is_spec, y_top);
}

static void draw_waveform_overlay(const Canvas *cv, volatile OsdCtrl *c, const LiveYPlane *pl,
                                  const LiveHd10Plane *hd, int32_t y_top, int32_t y_bot) {
    uint8_t wf = c->waveform_mode;
    if (wf == WF_OFF || wf >= WF_COUNT) return;
    int raw_vlog = is_raw_vlog_plane();
    int is_vlog = raw_vlog || (c->false_color_mode == FC_VLOG_L && *(volatile uint8_t *)ADDR_EEP_VLOG_ASSIST == 0u);
    int full_scale = (!is_vlog) && (*(volatile uint8_t *)ADDR_EEP_LUMINANCE == 0u);
    uint32_t sire = sample_center_spot_ire(pl, hd, full_scale);
    c->spot_ire = (uint8_t)sire;

    if (wf == WF_SPOT) {
        if (!is_fc_overlay_mode(c->false_color_mode)) {
            draw_spot_ire_pill(cv, sire, is_vlog, 0, y_top);
        }
        return;
    }

    int32_t bw = 228, bh = 126;
    if (y_bot - y_top < bh + 12) return;
    int32_t bx = (wf == WF_BL) ? 12 : (cv->w - bw - 12);
    int32_t by = y_bot - bh - 8;
    uint32_t sbg = RGBA(0x0A, 0x0B, 0x0E, 0xE4);
    uint32_t pbg = RGBA(0x07, 0x08, 0x0A, 0xEE);

    /* Paint ONLY outer header/margins (never erase the 192x100 plot first -> zero front-buffer flash!) */
    int32_t px0 = bx + 28, py0 = by + 21;
    fill_rect(cv, bx, by, bw, 21, sbg);
    fill_rect(cv, bx, py0, 28, bh - 21, sbg);
    fill_rect(cv, px0 + 192, py0, bw - (28 + 192), bh - 21, sbg);
    fill_rect(cv, px0, py0 + 100, 192, bh - (21 + 100), sbg);
    draw_box(cv, bx, by, bw, bh, 1, COL_STEEL);

    /* Header strip (20px): "V-LOG WF" / "LUMA WF" + live "IRE XX%" */
    draw_text(cv, &FONT_SM, bx + 8, by + 11, is_vlog ? "V-LOG WF" : "LUMA WF", COL_CYAN, sbg);
    char sbuf[16];
    int sp = 0;
    sbuf[sp++] = 'I'; sbuf[sp++] = 'R'; sbuf[sp++] = 'E'; sbuf[sp++] = ' ';
    char nb[8];
    fmt_uint(sire, nb);
    for (int i = 0; nb[i]; i++) sbuf[sp++] = nb[i];
    sbuf[sp++] = '%'; sbuf[sp] = '\0';
    draw_text_right(cv, &FONT_SM, bx + bw - 8, by + 11, sbuf, COL_AMBER, sbg);

    /* Reference IRE axis labels */
    uint32_t mid_bin = is_vlog ? 21u : 25u;
    int32_t gy80  = py0 + 100 - 80;
    int32_t gymid = py0 + 100 - (is_vlog ? 42 : 50);
    draw_text(cv, &FONT_SM, bx + 4, gy80,  "80", COL_AMBER, sbg);
    draw_text(cv, &FONT_SM, bx + 4, gymid, is_vlog ? "42" : "50", COL_GREEN, sbg);
    draw_text(cv, &FONT_SM, bx + 8, py0 + 93, "0", COL_DIM, sbg);

    uint32_t clip_bin = is_vlog ? 40u : 47u;
    uint32_t col_g80  = RGBA(0x52, 0x39, 0x12, 0xEE);
    uint32_t col_gmid = RGBA(0x16, 0x48, 0x2A, 0xEE);

    if (pl->is_memocon != 0u && hd != (const LiveHd10Plane *)0 && hd->valid) {
        /* HD 96-column (2px) Waveform: 64-row scan over crop-aligned 10-bit PA_B + PAVA lut10 */
        for (uint32_t col = 0u; col < 96u; col++) {
            for (uint32_t b = 0u; b < 50u; b++) g_scope_tmp.u.wf_bins[col][b] = 0u;
        }
        uint32_t hdw = hd->w, hdh = hd->h;
        uint32_t step_qx_fp = div_u32(hd->crop_w << 16, 96u);
        uint32_t step_by_fp = div_u32(hd->crop_h << 16, 64u);
        uint16_t *prow10 = g_scope_tmp.prow10;
        const uint8_t *lut10 = g_scope_tmp.lut10;

        uint32_t by_fp = (hd->crop_y0 << 16) + (step_by_fp >> 1);
        for (uint32_t r = 0u; r < 64u; r++) {
            uint32_t ry = by_fp >> 16;
            if (ry >= hdh) ry = hdh - 1u;
            by_fp += step_by_fp;
            unpack_hd10_row(hd->base + ry * hd->stride, hdw, prow10);

            uint32_t qx_fp = (hd->crop_x0 << 16) + (step_qx_fp >> 1);
            for (uint32_t col = 0u; col < 96u; col++) {
                uint32_t qx = qx_fp >> 16;
                if (qx >= hdw) qx = hdw - 1u;
                qx_fp += step_qx_fp;
                uint32_t bin = y_to_ire(lut10[prow10[qx]], full_scale) >> 1;
                if (bin >= 50u) bin = 49u;
                g_scope_tmp.u.wf_bins[col][bin]++;
            }
        }

        for (uint32_t col = 0u; col < 96u; col++) {
            int32_t ox = px0 + (int32_t)(col << 1);
            for (uint32_t b = 0u; b < 50u; b++) {
                uint8_t cnt = g_scope_tmp.u.wf_bins[col][b];
                uint32_t ccol;
                if (cnt == 0u) {
                    ccol = (b == 40u) ? col_g80 : ((b == mid_bin) ? col_gmid : pbg);
                } else if (b >= clip_bin) {
                    ccol = (cnt >= 5u) ? COL_RED : COL_AMBER;
                } else if (cnt >= 8u) {
                    ccol = COL_WHITE;
                } else if (cnt >= 3u) {
                    ccol = COL_GREEN;
                } else {
                    ccol = RGBA(0x1E, 0x8E, 0x68, 0xEE);
                }
                int32_t oy = py0 + 98 - (int32_t)(b << 1);
                fill_rect(cv, ox, oy, 2, 2, ccol);
            }
        }
    } else if (pl->is_memocon != 0u) {
        /* Fallback MEMOCON tile anchors with q_Y decoding (Playback / Zoom / Selfie) */
        uint8_t bins[50];
        uint32_t nt = pl->ntiles;
        uint32_t tb = pl->tile_bytes;
        uint32_t step_s_fp = div_u32(pl->nstripes << 16, 64u);
        for (uint32_t t = 0u; t < nt; t++) {
            for (int b = 0; b < 50; b++) bins[b] = 0u;
            uint32_t toff = t * tb;
            uint32_t s_fp = step_s_fp >> 1;
            for (uint32_t r = 0u; r < 64u; r++) {
                uint32_t sy = s_fp >> 16;
                if (sy >= pl->nstripes) sy = pl->nstripes - 1u;
                s_fp += step_s_fp;
                uint8_t yv = memocon_tile_y_ptr(pl->y_base + sy * pl->byte_stride + toff, tb, (uint32_t *)0);
                uint32_t bin = y_to_ire(yv, full_scale) >> 1;
                if (bin >= 50u) bin = 49u;
                bins[bin]++;
            }
            int32_t x0 = px0 + (int32_t)div_u32(t * 192u, nt);
            int32_t x1 = px0 + (int32_t)div_u32((t + 1u) * 192u, nt);
            int32_t cw = (x1 > x0) ? (x1 - x0) : 1;
            for (uint32_t b = 0u; b < 50u; b++) {
                uint8_t cnt = bins[b];
                uint32_t ccol;
                if (cnt == 0u) {
                    ccol = (b == 40u) ? col_g80 : ((b == mid_bin) ? col_gmid : pbg);
                } else if (b >= clip_bin) {
                    ccol = (cnt >= 5u) ? COL_RED : COL_AMBER;
                } else if (cnt >= 8u) {
                    ccol = COL_WHITE;
                } else if (cnt >= 3u) {
                    ccol = COL_GREEN;
                } else {
                    ccol = RGBA(0x1E, 0x8E, 0x68, 0xEE);
                }
                int32_t oy = py0 + 98 - (int32_t)(b << 1);
                fill_rect(cv, x0, oy, cw, 2, ccol);
            }
        }
    } else {
        uint8_t bins[50];
        uint32_t step_x_fp = div_u32(pl->w << 16, 96u);
        uint32_t step_y_fp = div_u32(pl->h << 16, 32u);
        for (uint32_t col = 0u; col < 96u; col++) {
            for (int b = 0; b < 50; b++) bins[b] = 0u;
            uint32_t sx = (((col * step_x_fp) + (step_x_fp >> 1)) >> 16);
            if (sx >= pl->w) sx = pl->w - 1u;
            uint32_t xbyte = pl->y_off + sx * pl->step_x;

            uint32_t sy_fp = step_y_fp >> 1;
            for (uint32_t r = 0u; r < 32u; r++) {
                uint32_t sy = sy_fp >> 16;
                if (sy >= pl->h) sy = pl->h - 1u;
                sy_fp += step_y_fp;
                uint8_t yv = pl->y_base[sy * pl->byte_stride + xbyte];
                uint32_t bin = y_to_ire(yv, full_scale) >> 1;
                if (bin >= 50u) bin = 49u;
                bins[bin]++;
            }

            int32_t ox = px0 + (int32_t)(col << 1);
            for (uint32_t b = 0u; b < 50u; b++) {
                uint8_t cnt = bins[b];
                uint32_t ccol;
                if (cnt == 0u) {
                    ccol = (b == 40u) ? col_g80 : ((b == mid_bin) ? col_gmid : pbg);
                } else if (b >= clip_bin) {
                    ccol = (cnt >= 3u) ? COL_RED : COL_AMBER;
                } else if (cnt >= 5u) {
                    ccol = COL_WHITE;
                } else if (cnt >= 2u) {
                    ccol = COL_GREEN;
                } else {
                    ccol = RGBA(0x1E, 0x8E, 0x68, 0xEE);
                }
                int32_t oy = py0 + 98 - (int32_t)(b << 1);
                fill_rect(cv, ox, oy, 2, 2, ccol);
            }
        }
    }
    draw_box(cv, px0 - 1, py0 - 1, 194, 102, 1, COL_BORDER);
}

/* -------------------------------------------------------------------------
 * Yi Peng OS v5.1 — Frameless Glass LiveView HUD (LCD 46px & EVF 34px) + Live CCD Temp
 * ------------------------------------------------------------------------- */
/* ROM-verified smoothed IMX294 sensor thermistor (0x05FC9222, Kelvin) with body fallback (0x05FC9226).
 * Returns integer Celsius (-20..120), or -999 if sensor reading is outside plausible Kelvin bounds. */
static int32_t read_sensor_temp_c(void) {
    uint32_t k = (uint32_t)(*(volatile uint16_t *)ADDR_CCD_TEMP_K);
    if (k < 253u || k > 393u) {
        k = (uint32_t)(*(volatile uint16_t *)ADDR_BODY_TEMP_K);
    }
    if (k < 253u || k > 393u) return -999;
    return (int32_t)k - 273;
}

static const char *fmt_temp_badge(char *buf, uint32_t *out_col, uint32_t normal_col) {
    int32_t raw_tc = read_sensor_temp_c();
    if (raw_tc <= -900) {
        *out_col = COL_DIM;
        return "--\x86""C";
    }
    int32_t tc = raw_tc;
    int n = 0;
    if (tc < 0) {
        buf[n++] = '-';
        tc = -tc;
    }
    char num[8];
    fmt_uint((uint32_t)tc, num);
    for (int i = 0; num[i]; i++) buf[n++] = num[i];
    buf[n++] = '\x86';
    buf[n++] = 'C';
    buf[n] = '\0';
    *out_col = (raw_tc >= 55) ? COL_RED : ((raw_tc >= 45) ? COL_AMBER : normal_col);
    return buf;
}

static uint32_t compute_hud_hash(volatile OsdCtrl *c, int is_rec, uint8_t prof) {
    volatile OsdHist *hh = get_hist();
    uint32_t h = (c->flags & 0x3FFFu) ^ (c->cropmask << 12) ^ ((uint32_t)is_rec << 17);
    h ^= ((uint32_t)prof << 28) ^ ((uint32_t)c->last_lcdevf << 31);
    h ^= ((uint32_t)c->active_film_bank << 18) ^ ((uint32_t)c->false_color_mode << 22);
    h ^= ((uint32_t)c->waveform_mode << 26);
    h ^= ((uint32_t)(*(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO)) << 2;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_PHOTO_STYLE_CUR))  << 6;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_DUAL_ISO))     << 14;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_SS_GAIN))      << 10;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_MIC_GAIN))     << 20;
    h ^= (((*(volatile uint32_t *)ADDR_EEP_CUST_BITS) >> 26) & 7u) << 24;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_XLR_SETTING))  << 25;
    h ^= ((uint32_t)read_live_wb_mode())                           * 2654435761u;
    h ^= ((uint32_t)(*(volatile uint16_t *)ADDR_WB_K_TABLE))       * 40503u;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_WB_K_SLOT))        * 65537u;
    h ^= ((uint32_t)(read_sensor_temp_c() + 1000))                 * 2246822519u;
    if (is_rec) {
        h ^= ((uint32_t)hh->rec_sec * 131u) ^ ((uint32_t)hh->rec_min * 8191u);
    }
    volatile RawRecCtrl *rc = RAW_REC_PTR;
    if (c->raw_video_mode != RAW_MODE_OFF || (rc->magic == RAW_REC_MAGIC && (rc->ui_state != RAW_ST_IDLE || rc->toast_timer > 0u))) {
        h ^= ((uint32_t)c->raw_video_mode * 2654435761u)
           ^ (*(volatile uint32_t *)ADDR_LV_SENS_W)
           ^ ((uint32_t)(*(const volatile uint16_t *)ADDR_FS_VOL_A_TYPE) << 16)
           ^ ((uint32_t)(*(const volatile uint16_t *)ADDR_FS_VOL_B_TYPE));
        if (rc->magic == RAW_REC_MAGIC) {
            volatile VSyncRingCtrl *v = VSYNC_RING_PTR;
            h ^= ((uint32_t)rc->ui_state * 40503u)
               ^ ((uint32_t)rc->rec_sec * 65537u)
               ^ ((v->prod_frames - v->cons_frames) * 131u)
               ^ ((uint32_t)rc->active_clip_idx << 5)
               ^ ((rc->toast_timer > 0u) ? (0x5A000000u ^ ((uint32_t)rc->toast_kind << 16) ^ rc->toast_err) : 0u);
        }
    }
    return h;
}

static void draw_hires_photo_pill(const Canvas *cv, volatile OsdCtrl *c, volatile OsdHist *hh, int from_flip) {
    /* Clear full 196x36 pill zone on static front-buffer so shrinking labels leave 0 ghost pixels.
     * Positioned at y=52 (strictly below Panasonic's top Photo icon bar y=0..48 [M]/[AFS]/[RAW]). */
    if (!from_flip) {
        fill_rect(cv, 12, 52, 196, 36, 0x00000000u);
    }
    int32_t py = 52;
    int32_t cy = py + 14;
    char hbuf[24];
    uint32_t pbg = COL_HUD_PILL_BG;
    uint32_t pfg = COL_CYAN;
    uint32_t bdr = COL_STEEL;
    int32_t prog_num = 0, prog_den = 0;
    int sr_active = (hh->sr_state == 1u || hh->sr_state == 2u || hh->sr_state == 4u);

    if (sr_active) {
        uint32_t taken = hires_shots_taken(hh);
        uint32_t tgt   = (hh->sr_target > 0u) ? (uint32_t)hh->sr_target : 6u;
        if (taken > tgt) taken = tgt;
        char *p = hbuf;
        *p++ = 'H'; *p++ = 'I'; *p++ = '-'; *p++ = 'R'; *p++ = 'E'; *p++ = 'S'; *p++ = ' ';
        fmt_uint(taken, p); p += str_len(p);
        *p++ = '/';
        fmt_uint(tgt, p); p += str_len(p);
        if (hh->sr_burst_mode) { *p++ = ' '; *p++ = 'H'; }
        *p = '\0';
        pbg = COL_AMBER;
        pfg = COL_BG_PURE;
        bdr = COL_AMBER;
        prog_num = (int32_t)taken;
        prog_den = (int32_t)tgt;
    } else if (hh->sr_toast_timer > 0u) {
        uint32_t taken = (uint32_t)hh->sr_saved_rate;
        uint32_t tgt   = (hh->sr_target > 0u) ? (uint32_t)hh->sr_target : 6u;
        char *p = hbuf;
        *p++ = 'H'; *p++ = 'I'; *p++ = '-'; *p++ = 'R'; *p++ = 'E'; *p++ = 'S'; *p++ = ' ';
        fmt_uint(taken, p); p += str_len(p);
        *p++ = '/';
        fmt_uint(tgt, p); p += str_len(p);
        *p++ = ' ';
        if (hh->sr_toast_ok) { *p++ = 'O'; *p++ = 'K'; pbg = COL_GREEN; pfg = COL_BG_PURE; bdr = COL_GREEN; }
        else { *p++ = 'S'; *p++ = 'T'; *p++ = 'O'; *p++ = 'P'; pbg = COL_RED; pfg = COL_WHITE; bdr = COL_RED; }
        *p = '\0';
    } else {
        uint32_t tgt = (uint32_t)hires_target_frames(c->hires_burst_mode);
        int fast_h = (((*(volatile uint32_t *)ADDR_DRIVE_STATE_W) >> 4) & 0xFu) == 0u;
        char *p = hbuf;
        *p++ = 'H'; *p++ = 'R'; *p++ = ' ';
        fmt_uint(tgt, p); p += str_len(p);
        *p++ = ' '; *p++ = '['; *p++ = fast_h ? 'H' : 'S'; *p++ = ']'; *p = '\0';
        pbg = COL_HUD_PILL_BG;
        pfg = fast_h ? COL_CYAN : COL_TEXT;
        bdr = fast_h ? COL_CYAN : COL_STEEL;
    }

    int32_t bw = text_w(&FONT_SM, hbuf) + 18;
    if (bw > 194) bw = 194;
    fill_rect(cv, 12, py, bw, 28, pbg);
    draw_box(cv, 12, py, bw, 28, 1, bdr);
    draw_text_mid(cv, &FONT_SM, 12 + (bw >> 1), cy, hbuf, pfg, pbg);
    if (prog_den > 0) {
        fill_rect(cv, 12, py + 29, bw, 4, COL_VU_OFF);
        int32_t fw = (int32_t)div_u32((uint32_t)prog_num * (uint32_t)bw, (uint32_t)prog_den);
        if (fw > bw) fw = bw;
        if (fw > 0) fill_rect(cv, 12, py + 29, fw, 4, COL_GREEN);
    }
}

static const char *get_hud_iso_badge(int is_vlog, uint32_t *out_col) {
    uint8_t d = *(volatile uint8_t *)ADDR_EEP_DUAL_ISO;
    if (d == 2u) {
        *out_col = COL_GREEN;
        return is_vlog ? "HI 2500" : "HI 800";
    }
    if (d == 1u) {
        *out_col = COL_CYAN;
        return is_vlog ? "LO 400" : "LO 160";
    }
    *out_col = COL_MUTED;
    return "ISO AUTO";
}

static const char *get_hud_ar_short(void) {
    uint16_t ar = *(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO;
    uint32_t cfg = *(volatile uint32_t *)ADDR_G_CONFIG_FLAGS;
    int has_og  = (cfg != 0xFFFFFFFFu) && ((cfg & (1u << 5)) != 0u);
    int wide_og = (cfg != 0xFFFFFFFFu) && ((cfg & (1u << 6)) != 0u);
    if (ar == 0x0300u) return wide_og ? "3:2 OG" : (has_og ? "OG FULL" : "UHD 16:9");
    if (ar == 0x0200u) return "3:2 MFT";
    if (ar == 0x0100u) return "4:3 ANA";
    if (ar == 0x0400u) return "1:1 SQ";
    return "4K/A";
}

/* Verified live White Balance reader (ROM 0x063035CC / 0x0634A0F2: 0x08373910 mode + 0x08370C26 K1..K4) */
static const char *fmt_wb_badge(char *buf, uint32_t *out_col) {
    uint8_t m = read_live_wb_mode();
    if ((m >= 10u && m <= 13u) || (m >= 21u && m <= 24u)) {
        uint8_t slot = (m >= 21u) ? (uint8_t)(m - 21u)
                     : ((m == 10u) ? (*(volatile uint8_t *)ADDR_WB_K_SLOT & 3u) : (uint8_t)(m - 10u));
        uint32_t k = *(volatile uint16_t *)(ADDR_WB_K_TABLE + ((uint32_t)slot << 1));
        if (k >= 25u && k <= 100u) k *= 100u;
        if (k < 2500u || k > 10000u) k = 5600u;
        *out_col = COL_AMBER;
        if (k == 10000u) return "10000K";
        fmt_uint(k, buf);
        int l = str_len(buf);
        buf[l++] = 'K';
        buf[l] = '\0';
        return buf;
    }
    *out_col = COL_TEXT;
    switch (m) {
        case 0u:  *out_col = COL_MUTED; return "AWB";
        case 19u: *out_col = COL_MUTED; return "AWBc";
        case 20u: *out_col = COL_MUTED; return "AWBw";
        case 1u:  return "DAY";
        case 2u:  return "CLD";
        case 3u:  return "SHD";
        case 4u:  return "TUNG";
        case 5u:  return "FLSH";
        case 6u:
        case 7u:
        case 8u:
        case 9u:  return "WB SET";
        default:  *out_col = COL_MUTED; return "AWB";
    }
}

static void fmt_rec_badge(char *buf, int with_rec_word) {
    volatile OsdHist *hh = get_hist();
    int p = 0;
    buf[p++] = '\x8A';
    buf[p++] = ' ';
    if (with_rec_word) {
        buf[p++] = 'R'; buf[p++] = 'E'; buf[p++] = 'C'; buf[p++] = ' ';
    }
    fmt_u2(hh->rec_min, &buf[p]); p += 2;
    buf[p++] = ':';
    fmt_u2(hh->rec_sec, &buf[p]); p += 2;
    buf[p] = '\0';
}

static void draw_hud_sep(const Canvas *cv, int32_t x, int32_t cy) {
    fill_rect(cv, x + 1, cy - 6, 1, 14, COL_HUD_SHADOW);
    fill_rect(cv, x,     cy - 7, 1, 14, RGBA(0xFF, 0xFF, 0xFF, 0x5A));
}

static void draw_hud_top_42px(const Canvas *cv, volatile OsdCtrl *c, const UiStrings *s,
                              uint32_t vl, uint32_t vr, int is_rec, int show_mini_vu, int redraw_chrome) {
    int32_t cy = 20;
    if (redraw_chrome) {
        /* 1. LEFT ZONE: Status pill + Format · Bitrate */
        int32_t lx;
        if (is_rec) {
            char rbuf[16];
            fmt_rec_badge(rbuf, 1);
            int32_t bw = text_w(&FONT_SM, rbuf) + 16;
            fill_rect(cv, 12, 6, bw, 28, COL_RED);
            draw_text_mid(cv, &FONT_SM, 12 + (bw >> 1), cy, rbuf, COL_WHITE, COL_RED);
            lx = 12 + bw + 12;
        } else {
            int32_t bw = 80;
            fill_rect(cv, 12, 6, bw, 28, COL_HUD_PILL_BG);
            draw_box(cv, 12, 6, bw, 28, 1, COL_STEEL);
            draw_text_mid(cv, &FONT_SM, 12 + (bw >> 1), cy, "\x8A YP5.0", COL_CYAN, COL_HUD_PILL_BG);
            lx = 12 + bw + 12;
        }

        const char *ar_s = get_hud_ar_short();
        lx += draw_text_hud(cv, &FONT_SM, lx, cy, ar_s, COL_WHITE);
        lx += draw_text_hud(cv, &FONT_SM, lx, cy, " \x8B ", COL_MUTED);

        char mbuf[10];
        fmt_uint(get_alli_mbps(), mbuf);
        int ml = str_len(mbuf);
        mbuf[ml++] = 'M'; mbuf[ml] = '\0';
        lx += draw_text_hud(cv, &FONT_SM, lx, cy, mbuf, COL_TEXT);

        /* 2. RIGHT ZONE (thermal badge grouped with VU telemetry) */
        char tbuf[10];
        uint32_t t_col = COL_TEXT;
        const char *t_s = fmt_temp_badge(tbuf, &t_col, COL_TEXT);
        int32_t t_w = text_w(&FONT_SM, t_s);
        int32_t right_lim;
        if (show_mini_vu) {
            draw_hud_sep(cv, 699, cy);
            draw_text_hud_right(cv, &FONT_SM, 690, cy, t_s, t_col);
            right_lim = 690 - t_w - 14;
        } else {
            draw_text_hud_right(cv, &FONT_SM, cv->w - 14, cy, t_s, t_col);
            right_lim = cv->w - 14 - t_w - 14;
        }

        /* 3. CENTER ZONE: Dual ISO | WB | Film Profile (mathematically centered!) */
        uint8_t st_cur = *(volatile uint8_t *)ADDR_PHOTO_STYLE_CUR;
        int is_vlog = (st_cur == 14u);

        uint32_t iso_col = COL_GREEN;
        const char *iso_s = get_hud_iso_badge(is_vlog, &iso_col);
        if (iso_col == COL_MUTED) iso_col = COL_TEXT;

        char wbuf[12];
        uint32_t wb_col = COL_AMBER;
        const char *wb_s = fmt_wb_badge(wbuf, &wb_col);
        if (wb_col == COL_MUTED) wb_col = COL_TEXT;

        const char *film_s = get_film_label(c, 1, s);
        uint32_t fcol = is_vlog ? COL_WHITE : COL_ROSE;

        int32_t w_iso  = text_w(&FONT_SM, iso_s);
        int32_t w_wb   = text_w(&FONT_SM, wb_s);
        int32_t w_film = text_w(&FONT_SM, film_s);
        const int32_t sgap = 20; /* 9px + 1px sep + 10px */
        int32_t avail = right_lim - (lx + 14);
        int32_t tot_c = w_iso + sgap + w_wb + sgap + w_film;
        int32_t cx_start = (tot_c < avail) ? (lx + 14 + ((avail - tot_c) >> 1)) : (lx + 14);

        if (avail > 80) {
            int32_t x = cx_start;
            x += draw_text_hud(cv, &FONT_SM, x, cy, iso_s, iso_col);
            draw_hud_sep(cv, x + 9, cy);
            x += sgap;
            x += draw_text_hud(cv, &FONT_SM, x, cy, wb_s, wb_col);
            if (x + sgap + 24 < right_lim) {
                draw_hud_sep(cv, x + 9, cy);
                x += sgap;
                draw_text_hud_clip(cv, &FONT_SM, x, cy, right_lim, film_s, fcol);
            }
        }
    }

    if (show_mini_vu) {
        uint32_t vl8 = (vl + 1u) >> 1;
        uint32_t vr8 = (vr + 1u) >> 1;
        uint32_t pl8 = (c->vu_peak_l + 1u) >> 1;
        uint32_t pr8 = (c->vu_peak_r + 1u) >> 1;
        int32_t vx = cv->w - 190;
        for (uint32_t i = 0u; i < 8u; i++) {
            uint32_t cl = (i < vl8) ? ((i >= 7u) ? COL_RED : ((i >= 5u) ? COL_YELLOW : COL_GREEN))
                        : ((pl8 > 0u && i == (pl8 - 1u)) ? COL_WHITE : COL_HUD_VU_OFF);
            uint32_t cr = (i < vr8) ? ((i >= 7u) ? COL_RED : ((i >= 5u) ? COL_YELLOW : COL_GREEN))
                        : ((pr8 > 0u && i == (pr8 - 1u)) ? COL_WHITE : COL_HUD_VU_OFF);
            fill_rect(cv, vx + (int32_t)(i * 15u), 8,  12, 10, cl);
            fill_rect(cv, vx + (int32_t)(i * 15u), 22, 12, 10, cr);
        }
        int32_t cx_clip = cv->w - 62;
        if (c->vu_clip_timer > 0u) {
            fill_rect(cv, cx_clip, 7, 50, 26, COL_RED);
            draw_text_mid(cv, &FONT_SM, cx_clip + 25, cy, "CLIP", COL_WHITE, COL_RED);
        } else {
            fill_rect(cv, cx_clip, 7, 50, 26, COL_HUD_PILL_BG);
            draw_box(cv, cx_clip, 7, 50, 26, 1, COL_BORDER);
            draw_text_mid(cv, &FONT_SM, cx_clip + 25, cy, "CLIP", COL_MUTED, COL_HUD_PILL_BG);
        }
    }
}

static void draw_hud_bottom_42px(const Canvas *cv, volatile OsdCtrl *c, const UiStrings *s,
                                 uint32_t vl, uint32_t vr, int redraw_chrome) {
    int32_t y0 = cv->h - 46;
    int32_t cy = y0 + 23;
    if (redraw_chrome) {
        draw_text_hud(cv, &FONT_SM, 10, y0 + 13, "L", COL_WHITE);
        draw_text_hud(cv, &FONT_SM, 10, y0 + 32, "R", COL_WHITE);

        uint8_t g = *(volatile uint8_t *)ADDR_EEP_MIC_GAIN;
        if (g > 18u) g = 12u;
        char gstr[16];
        fmt_signed((int32_t)g - 12, " dB", gstr);
        draw_text_hud(cv, &FONT_MD, 326, cy, gstr, COL_WHITE);

        int lim = (((*(volatile uint32_t *)ADDR_EEP_CUST_BITS) >> 28) & 1u) ? 1 : 0;
        draw_text_hud(cv, &FONT_SM, 412, cy, lim ? "LIM ON" : "LIM OFF", lim ? COL_GREEN : COL_MUTED);

        char rinfo[48];
        int p = 0;
        const char *lp = get_lpcm_label(1, s);
        for (int i = 0; lp[i]; i++) rinfo[p++] = lp[i];
        rinfo[p++] = ' '; rinfo[p++] = '\x8B'; rinfo[p++] = ' ';
        for (int i = 0; s->hdr_hdmi[i]; i++) rinfo[p++] = s->hdr_hdmi[i];
        rinfo[p] = '\0';
        draw_text_hud_right(cv, &FONT_SM, cv->w - 12, cy, rinfo, COL_TEXT);
    }

    draw_vu_bar16_bg(cv, 30, y0 + 7,  vl, c->vu_peak_l, 16, 13, 2, COL_HUD_VU_OFF);
    draw_vu_bar16_bg(cv, 30, y0 + 25, vr, c->vu_peak_r, 16, 13, 2, COL_HUD_VU_OFF);
    fill_rect(cv, 30 + 10 * 18 - 1, y0 + 5, 2, 36, COL_YELLOW);

    if (c->vu_clip_timer > 0u) {
        fill_rect(cv, 502, y0 + 9, 60, 28, COL_RED);
        draw_text_mid(cv, &FONT_SM, 532, cy, "CLIP", COL_WHITE, COL_RED);
    } else {
        fill_rect(cv, 502, y0 + 9, 60, 28, COL_HUD_PILL_BG);
        draw_box(cv, 502, y0 + 9, 60, 28, 1, COL_BORDER);
        draw_text_mid(cv, &FONT_SM, 532, cy, "CLIP", COL_MUTED, COL_HUD_PILL_BG);
    }
}

static void draw_hud_evf_minimal_28px(const Canvas *cv, volatile OsdCtrl *c, const UiStrings *s,
                                      uint32_t vl, uint32_t vr, int is_rec, int redraw_chrome) {
    int32_t cy = 17;
    if (redraw_chrome) {
        int32_t lx;
        if (is_rec) {
            char rbuf[12];
            fmt_rec_badge(rbuf, 0);
            int32_t bw = text_w(&FONT_SM, rbuf) + 14;
            fill_rect(cv, 10, 4, bw, 26, COL_RED);
            draw_text_mid(cv, &FONT_SM, 10 + (bw >> 1), cy, rbuf, COL_WHITE, COL_RED);
            lx = 10 + bw + 10;
        } else {
            lx = 12 + draw_text_hud(cv, &FONT_SM, 12, cy, "\x8A YP5.0", COL_CYAN) + 10;
        }

        lx += draw_text_hud(cv, &FONT_SM, lx, cy, get_hud_ar_short(), COL_WHITE);

        char tbuf[10];
        uint32_t t_col = COL_TEXT;
        const char *t_s = fmt_temp_badge(tbuf, &t_col, COL_TEXT);
        int32_t t_w = text_w(&FONT_SM, t_s);
        draw_hud_sep(cv, 605, cy);
        draw_text_hud_right(cv, &FONT_SM, 596, cy, t_s, t_col);
        int32_t right_lim = 596 - t_w - 12;

        uint8_t st_cur = *(volatile uint8_t *)ADDR_PHOTO_STYLE_CUR;
        int is_vlog = (st_cur == 14u);

        uint32_t iso_col = COL_GREEN;
        const char *iso_s = get_hud_iso_badge(is_vlog, &iso_col);
        if (iso_col == COL_MUTED) iso_col = COL_TEXT;

        char wbuf[12];
        uint32_t wb_col = COL_AMBER;
        const char *wb_s = fmt_wb_badge(wbuf, &wb_col);
        if (wb_col == COL_MUTED) wb_col = COL_TEXT;

        const char *film_s = get_film_label(c, 1, s);
        uint32_t fcol = is_vlog ? COL_WHITE : COL_ROSE;

        const int32_t sgap = 18;
        int32_t tot_c = text_w(&FONT_SM, iso_s) + sgap + text_w(&FONT_SM, wb_s) + sgap + text_w(&FONT_SM, film_s);
        int32_t avail = right_lim - (lx + 12);
        int32_t x = (tot_c < avail) ? (lx + 12 + ((avail - tot_c) >> 1)) : (lx + 12);
        if (avail > 72) {
            x += draw_text_hud(cv, &FONT_SM, x, cy, iso_s, iso_col);
            draw_hud_sep(cv, x + 8, cy);
            x += sgap;
            x += draw_text_hud(cv, &FONT_SM, x, cy, wb_s, wb_col);
            if (x + sgap + 24 < right_lim) {
                draw_hud_sep(cv, x + 8, cy);
                x += sgap;
                draw_text_hud_clip(cv, &FONT_SM, x, cy, right_lim, film_s, fcol);
            }
        }

        draw_text_hud_right(cv, &FONT_SM, cv->w - 12, cy, (c->last_lcdevf != 0u) ? "EVF" : "LCD", COL_MUTED);
    }

    uint32_t vmax = (vl > vr) ? vl : vr;
    uint32_t pmax = (c->vu_peak_l > c->vu_peak_r) ? c->vu_peak_l : c->vu_peak_r;
    uint32_t v8   = (vmax + 1u) >> 1;
    uint32_t p8   = (pmax + 1u) >> 1;
    for (uint32_t i = 0u; i < 8u; i++) {
        uint32_t bcol = (i < v8) ? ((i >= 7u) ? COL_RED : ((i >= 5u) ? COL_YELLOW : COL_GREEN))
                      : ((p8 > 0u && i == (p8 - 1u)) ? COL_WHITE : COL_HUD_VU_OFF);
        fill_rect(cv, 616 + (int32_t)(i * 15u), 9, 12, 16, bcol);
    }

    if (c->vu_clip_timer > 0u) {
        fill_rect(cv, 746, 4, 54, 26, COL_RED);
        draw_text_mid(cv, &FONT_SM, 773, cy, "CLIP", COL_WHITE, COL_RED);
    } else {
        fill_rect(cv, 746, 4, 54, 26, COL_HUD_PILL_BG);
        draw_box(cv, 746, 4, 54, 26, 1, COL_BORDER);
        draw_text_mid(cv, &FONT_SM, 773, cy, "CLIP", COL_MUTED, COL_HUD_PILL_BG);
    }
}

static int draw_liveview_overlays(const Canvas *cv, volatile OsdCtrl *c, const UiStrings *s,
                                   uint32_t fb, int is_rec, int force_full, int from_flip) {
    uint8_t prof = (c->last_lcdevf != 0u) ? c->hud_evf_prof : c->hud_lcd_prof;
    if (prof >= HUD_PROF_COUNT) prof = HUD_PROF_TOP;

    uint32_t hhash = compute_hud_hash(c, is_rec, prof);
    int prof_changed = (prof != c->last_hud_prof);
    int redraw_chrome = force_full || from_flip || prof_changed || (fb != c->last_hud_fb) || (hhash != c->last_hud_hash);
    int wrote = 0;

    if (prof_changed && !from_flip) {
        fill_rect(cv, 0, 0, cv->w, 98, 0x00000000u);
        fill_rect(cv, 0, cv->h - 98, cv->w, 98, 0x00000000u);
        wrote = 1;
    }
    c->last_hud_prof = prof;

    /* Magic Lantern Global-Draw peripheral GE2D wipe on VSync back-buffer:
     * erases overlapping stock Panasonic LiveView icons while preserving the central AF box
     * AND preserving Panasonic's bottom exposure bar (F-stop / Shutter / Batt) in HUD_PROF_TOP! */
    if (from_flip && prof != HUD_PROF_OFF) {
        if (prof == HUD_PROF_TOP) {
            fill_rect(cv, 0, 46, cv->w, 52, 0x00000000u);
        } else if (prof == HUD_PROF_MINIMAL) {
            fill_rect(cv, 0, 34, cv->w, 64, 0x00000000u);
        } else if (prof == HUD_PROF_FULL) {
            fill_rect(cv, 0, 46, cv->w, 52, 0x00000000u);
            fill_rect(cv, 0, cv->h - 98, cv->w, 52, 0x00000000u);
            fill_rect(cv, 0, 98, 72, cv->h - 196, 0x00000000u);
            fill_rect(cv, cv->w - 72, 98, 72, cv->h - 196, 0x00000000u);
        } else if (prof == HUD_PROF_AUDIO) {
            fill_rect(cv, 0, cv->h - 98, cv->w, 52, 0x00000000u);
        }
        wrote = 1;
    }

    /* Clear active Glass HUD strip(s) BEFORE guides/cropmasks so letterbox masks & edge-to-edge
     * vertical guide lines stay intact underneath shadowed HUD text (zero transparent punch-out!). */
    if (redraw_chrome && prof != HUD_PROF_OFF) {
        uint32_t strip_bg = is_letterbox_mask(c->cropmask) ? COL_MASK_BLACK : COL_HUD_BG;
        if (prof == HUD_PROF_TOP || prof == HUD_PROF_FULL) {
            fill_rect(cv, 0, 0, cv->w, 46, strip_bg);
        } else if (prof == HUD_PROF_MINIMAL) {
            fill_rect(cv, 0, 0, cv->w, 34, strip_bg);
        }
        if (prof == HUD_PROF_FULL || prof == HUD_PROF_AUDIO) {
            fill_rect(cv, 0, cv->h - 46, cv->w, 46, strip_bg);
        }
        wrote = 1;
    }

    int fc_active = is_fc_overlay_mode(c->false_color_mode);
    int wf_active = (c->waveform_mode != WF_OFF && c->waveform_mode < WF_COUNT);
    int32_t scope_y_top = (prof == HUD_PROF_TOP || prof == HUD_PROF_FULL) ? 46
                        : ((prof == HUD_PROF_MINIMAL) ? 34 : 0);
    /* Preserve Panasonic's 56px bottom exposure bar (F/SS/ISO) in TOP, MINIMAL, and OFF! */
    int32_t scope_y_bot = (prof == HUD_PROF_FULL || prof == HUD_PROF_AUDIO) ? (cv->h - 46)
                        : (cv->h - 56);

    if (fc_active || wf_active) {
        LiveYPlane ypl;
        if (get_live_pic_plane(&ypl)) {
            LiveHd10Plane hd;
            (void)prepare_hd10_luma(&ypl, &hd);
            if (fc_active) {
                draw_false_color_overlay(cv, c, &ypl, &hd, scope_y_top, scope_y_bot);
                wrote = 1;
            }
            if (wf_active) {
                draw_waveform_overlay(cv, c, &ypl, &hd, scope_y_top, scope_y_bot);
                wrote = 1;
            }
            c->fc_dirty = 2u;
        }
    } else if (c->fc_dirty > 0u) {
        fill_rect(cv, 0, 0, cv->w, cv->h, 0x00000000u);
        c->fc_dirty--;
        redraw_chrome = 1;
        wrote = 1;
    }

    if ((from_flip || redraw_chrome || fc_active || wf_active) && c->cropmask != MASK_OFF) {
        draw_cropmasks(cv, c->cropmask);
        wrote = 1;
    } else if ((from_flip || redraw_chrome || fc_active || wf_active)
               && c->raw_video_mode == RAW_MODE_800P_SCOPE && c->cropmask == MASK_OFF) {
        draw_cropmasks(cv, MASK_239_LINES);
        wrote = 1;
    }

    /* Autonomous 12-bit RAW Video status pill, live ring-buffer gauge & safety toasts
     * (formatting runs in postboot4 @ 0x06AC6310 so postboot3 stays compact!) */
    volatile RawRecCtrl *rc = RAW_REC_PTR;
    int raw_need = (c->raw_video_mode != RAW_MODE_OFF)
                || (rc->magic == RAW_REC_MAGIC && (rc->ui_state != RAW_ST_IDLE || rc->toast_timer > 0u));
    if (raw_need) {
        char pbuf[24], tbuf[44];
        uint32_t meta[4];
        uint32_t rf = ((uint32_t (*)(uint32_t, uint32_t, char *, char *, uint32_t *))FN_RAW_FMT_STATUS)(
            (uint32_t)c->raw_video_mode, (get_lang_idx(c) == LANG_FR) ? 1u : 0u, pbuf, tbuf, meta);
        int32_t py = (prof == HUD_PROF_TOP || prof == HUD_PROF_FULL) ? 50
                   : ((prof == HUD_PROF_MINIMAL) ? 38 : 8);
        int32_t cy = py + 14;
        if ((rf & RAW_UI_F_BORDER) != 0u && (c->flags & FLAG_REC_FRAME) != 0u) {
            draw_box(cv, 0, 0, cv->w, cv->h, 4, COL_RED);
        }
        if (rf & RAW_UI_F_PILL) {
            static const uint32_t PBG[6] = { COL_HUD_PILL_BG, COL_HUD_PILL_BG, COL_HUD_PILL_BG, COL_HUD_PILL_BG, COL_RED, COL_AMBER };
            static const uint32_t PFG[6] = { COL_CYAN, COL_TEAL, COL_AMBER, COL_RED, COL_WHITE, COL_BG_PURE };
            uint32_t pk = (meta[1] < 6u) ? meta[1] : 0u;
            int32_t bw = text_w(&FONT_SM, pbuf) + 18;
            fill_rect(cv, 12, py, bw, 28, PBG[pk]);
            if (pk < 4u) draw_box(cv, 12, py, bw, 28, 1, PFG[pk]);
            draw_text_mid(cv, &FONT_SM, 12 + (bw >> 1), cy, pbuf, PFG[pk], PBG[pk]);
            if (rf & RAW_UI_F_RING) {
                uint32_t pct = meta[2];
                int32_t gx = 12 + bw + 8;
                char gbuf[12];
                gbuf[0] = 'R'; gbuf[1] = 'I'; gbuf[2] = 'N'; gbuf[3] = 'G'; gbuf[4] = ' ';
                fmt_uint(pct, &gbuf[5]);
                int gl = str_len(gbuf);
                gbuf[gl++] = '%'; gbuf[gl] = '\0';
                int32_t tw = text_w(&FONT_SM, gbuf);
                fill_rect(cv, gx, py, tw + 68, 28, COL_HUD_PILL_BG);
                draw_box(cv, gx, py, tw + 68, 28, 1, COL_STEEL);
                draw_text(cv, &FONT_SM, gx + 8, cy, gbuf, COL_WHITE, COL_HUD_PILL_BG);
                int32_t bx = gx + tw + 14;
                fill_rect(cv, bx, py + 9, 48, 10, COL_VU_OFF);
                int32_t fw = (int32_t)div_u32(pct * 48u, 100u);
                if (fw > 48) fw = 48;
                uint32_t bcol = (pct >= 80u) ? COL_RED : ((pct >= 50u) ? COL_AMBER : COL_GREEN);
                if (fw > 0) fill_rect(cv, bx, py + 9, fw, 10, bcol);
            }
            wrote = 1;
        }
        if (rf & RAW_UI_F_TOAST) {
            uint32_t tbg = (meta[3] == RAW_TOAST_SAVED) ? COL_GREEN
                         : ((meta[3] == RAW_TOAST_RING_FULL) ? COL_AMBER : COL_RED);
            uint32_t tfg = (meta[3] == RAW_TOAST_ERR) ? COL_WHITE : COL_BG_PURE;
            int32_t tw = text_w(&FONT_SM, tbuf) + 28;
            fill_rect(cv, (cv->w - tw) >> 1, py + 36, tw, 32, tbg);
            draw_text_mid(cv, &FONT_SM, cv->w >> 1, py + 52, tbuf, tfg, tbg);
            wrote = 1;
        }
    }

    if (prof == HUD_PROF_OFF) {
        c->last_hud_fb   = fb;
        c->last_hud_hash = hhash;
        return wrote;
    }

    uint32_t vl = 0u, vr = 0u;
    update_vu_peaks(c, &vl, &vr);

    if (prof == HUD_PROF_MINIMAL) {
        draw_hud_evf_minimal_28px(cv, c, s, vl, vr, is_rec, redraw_chrome);
    } else if (prof == HUD_PROF_TOP) {
        draw_hud_top_42px(cv, c, s, vl, vr, is_rec, 1, redraw_chrome);
    } else if (prof == HUD_PROF_FULL) {
        draw_hud_top_42px(cv, c, s, vl, vr, is_rec, 0, redraw_chrome);
        draw_hud_bottom_42px(cv, c, s, vl, vr, redraw_chrome);
    } else if (prof == HUD_PROF_AUDIO) {
        draw_hud_bottom_42px(cv, c, s, vl, vr, redraw_chrome);
    }

    c->last_hud_fb   = fb;
    c->last_hud_hash = hhash;
    return 1;
}

/* -------------------------------------------------------------------------
 * Yi Peng OS v4.4 — Option 1 ("A+" v3.0 Reborn Ultime) Menu & Zero-Overdraw Engine
 * ------------------------------------------------------------------------- */
static const char *get_exit_keycap(volatile OsdCtrl *c) {
    if (c->trig_mode == TRIG_FN4)  return "Fn4";
    if (c->trig_mode == TRIG_BOTH) return "Q.MENU/Fn4";
    return "Q.MENU";
}

static void draw_centered_footer_bg(const Canvas *cv, int32_t fy, int32_t fh,
                                    const char *const *keys, const char *const *labs, int count,
                                    uint32_t bg, int airy) {
    fill_rect(cv, 0, fy, cv->w, 1, airy ? COL_BORDER : COL_V6_FOOT_BD);
    fill_rect(cv, 0, fy + 1, cv->w, fh - 1, bg);

    int32_t kpad = 16, gap = 16;
    int32_t tot = 0;
    for (int i = 0; i < count; i++) {
        tot += measure_keycap_pair(keys[i], labs[i], kpad) + ((i + 1 < count) ? gap : 0);
    }
    if (tot > cv->w - 20) {
        kpad = 12;
        gap = 10;
        tot = 0;
        for (int i = 0; i < count; i++) {
            tot += measure_keycap_pair(keys[i], labs[i], kpad) + ((i + 1 < count) ? gap : 0);
        }
    }
    int32_t fx = (tot < cv->w - 16) ? ((cv->w - tot) >> 1) : 10;
    int32_t cy = fy + (fh >> 1);
    uint32_t kbg = airy ? COL_HUD_PILL_BG : COL_KEYCAP_BG;
    for (int i = 0; i < count; i++) {
        fx = draw_keycap_pair_bg(cv, fx, cy, keys[i], labs[i], kpad, gap, kbg, bg, airy);
    }
}

static inline void draw_centered_footer(const Canvas *cv, int32_t fy, int32_t fh,
                                        const char *const *keys, const char *const *labs, int count) {
    draw_centered_footer_bg(cv, fy, fh, keys, labs, count, COL_HDR_BG, 0);
}

/* Smooth 2-bit anti-aliased 5-pointed star sprites (15x15 header tab, 11x11 pinned row) */
static void draw_star_icon(const Canvas *cv, int32_t cx, int32_t cy, int large, uint32_t col, uint32_t bg) {
    static const uint32_t STAR_LG_ROWS[15] = {
        0x00000000u, 0x00008000u, 0x0001d000u, 0x0002e000u, 0x0003f000u,
        0x05abfa94u, 0x07fffff4u, 0x00bfff80u, 0x002ffe00u, 0x002ffe00u,
        0x002ffe00u, 0x003d1f00u, 0x00640640u, 0x00400040u, 0x00000000u
    };
    static const uint32_t STAR_SM_ROWS[11] = {
        0x00000000u, 0x00000800u, 0x00000c00u, 0x00001d00u, 0x000abfa8u,
        0x0002ffe0u, 0x0000bf80u, 0x0000bf80u, 0x0000e2c0u, 0x00014050u,
        0x00000000u
    };
    const uint32_t *rows = large ? STAR_LG_ROWS : STAR_SM_ROWS;
    int32_t sz = large ? 15 : 11;
    int32_t x0 = cx - (sz >> 1);
    int32_t y0 = cy - (sz >> 1);
    uint32_t pal[4];
    make_aa_pal(col, bg, pal);
    for (int32_t r = 0; r < sz; r++) {
        uint32_t bits = rows[r];
        if (!bits) continue;
        int32_t py = y0 + r;
        if (py < 0 || py >= cv->h) continue;
        volatile uint32_t *dst = (volatile uint32_t *)(cv->base + (uint32_t)py * cv->stride);
        for (int32_t x = 0; x < sz; x++) {
            uint32_t v = (bits >> (uint32_t)(x << 1)) & 3u;
            if (!v) continue;
            int32_t px = x0 + x;
            if (px >= 0 && px < cv->w) dst[px] = pal[v];
        }
    }
}

static inline const char *tab_short_label(const UiStrings *s, uint32_t t) {
    const char *lab = s->tabs[t];
    if (t != TAB_FAV && lab[0] >= '1' && lab[0] <= '5' && lab[1] == ' ') lab += 2;
    return lab;
}

static int32_t menu_tab_width(const UiStrings *s, uint32_t t) {
    return (t == TAB_FAV) ? 56 : (text_w(&FONT_MD, tab_short_label(s, t)) + 30);
}

static int32_t measure_tabs_end_x(const UiStrings *s) {
    int32_t x = 12;
    for (uint32_t t = 0u; t < NUM_TABS; t++) {
        x += menu_tab_width(s, t);
    }
    return x + 1;
}

static void draw_menu_hdr_right(const Canvas *cv, volatile OsdCtrl *c, uint32_t active_tab,
                                int info_open, const UiStrings *s, int clear_bg) {
    if (active_tab >= NUM_TABS) active_tab = 0u;
    uint32_t acc = TAB_ACCENTS[active_tab];
    volatile OsdHist *hh = get_hist();
    uint32_t rcnt_hdr = tab_row_count(active_tab);
    uint32_t cur_row_hdr = (c->menu_cursor & 0xFFFFu);
    if (cur_row_hdr == TAB_BAR_ROW || cur_row_hdr >= rcnt_hdr) cur_row_hdr = 0u;
    int32_t tabs_end = measure_tabs_end_x(s);

    if (clear_bg && tabs_end < cv->w) {
        fill_rect(cv, tabs_end, 0, cv->w - tabs_end, 55, COL_V6_HDR);
    }

    if (hh->fav_toast_timer > 0u) {
        const char *tlbl = (hh->fav_toast_added == 2u) ? "FAV MAX 12"
                         : ((hh->fav_toast_added == 1u) ? "+ FAVORIS" : "- FAVORIS");
        if (get_lang_idx(c) != LANG_FR) {
            tlbl = (hh->fav_toast_added == 2u) ? "FAV MAX 12"
                 : ((hh->fav_toast_added == 1u) ? "+ FAVORITE" : "- FAVORITE");
        }
        uint32_t tbg = (hh->fav_toast_added == 1u) ? COL_V6_DOM_HOME
                     : ((hh->fav_toast_added == 2u) ? COL_RED : COL_STEEL);
        uint32_t tfg = (hh->fav_toast_added == 1u) ? COL_BG_PURE : COL_WHITE;
        int32_t bw = text_w(&FONT_SM, tlbl) + 20;
        int32_t bx = cv->w - 12 - bw;
        fill_rect(cv, bx, 12, bw, 32, tbg);
        draw_text_mid(cv, &FONT_SM, bx + (bw >> 1), 28, tlbl, tfg, tbg);
        return;
    }

    int32_t rx = cv->w - 12;
    char tbuf[10];
    uint32_t t_col = COL_V6_VAL_IDLE;
    const char *t_s = fmt_temp_badge(tbuf, &t_col, COL_V6_VAL_IDLE);

    char br[20], n1[12], n2[12];
    int p = 0;
    fmt_uint(get_alli_mbps(), n1);
    fmt_uint(get_longg_mbps(), n2);
    for (int i = 0; n1[i]; i++) br[p++] = n1[i];
    br[p++] = 'A'; br[p++] = '/';
    for (int i = 0; n2[i]; i++) br[p++] = n2[i];
    br[p++] = 'L'; br[p] = '\0';

    draw_text_right(cv, &FONT_SM, rx, 27, br, COL_V6_TAB_IDLE, COL_V6_HDR);
    rx -= text_w(&FONT_SM, br);
    draw_text_right(cv, &FONT_SM, rx, 27, " \x8B ", COL_V6_BORDER, COL_V6_HDR);
    rx -= text_w(&FONT_SM, " \x8B ");
    draw_text_right(cv, &FONT_SM, rx, 27, t_s, t_col, COL_V6_HDR);
    rx -= text_w(&FONT_SM, t_s);

    uint32_t max_vis_hdr = (active_tab == TAB_FAV) ? 8u : ((active_tab == 3u) ? 4u : 6u);
    if (!info_open && (active_tab == TAB_FAV || rcnt_hdr > max_vis_hdr)) {
        char pg[16];
        int k = 0;
        if (active_tab == TAB_FAV) {
            const char *pfx = (rcnt_hdr > 8u && cur_row_hdr >= 8u) ? "P2 " : "";
            for (int i = 0; pfx[i]; i++) pg[k++] = pfx[i];
            char c1[6], c2[6];
            fmt_uint((rcnt_hdr > 0u) ? (cur_row_hdr + 1u) : 0u, c1);
            fmt_uint(rcnt_hdr, c2);
            for (int i = 0; c1[i]; i++) pg[k++] = c1[i];
            pg[k++] = '/';
            for (int i = 0; c2[i]; i++) pg[k++] = c2[i];
        } else {
            char c1[6], c2[6];
            fmt_uint(cur_row_hdr + 1u, c1);
            fmt_uint(rcnt_hdr, c2);
            for (int i = 0; c1[i]; i++) pg[k++] = c1[i];
            pg[k++] = '/';
            for (int i = 0; c2[i]; i++) pg[k++] = c2[i];
        }
        pg[k] = '\0';
        int32_t sep_w = text_w(&FONT_SM, " \x8B ");
        int32_t pg_w  = text_w(&FONT_SM, pg);
        if (rx - sep_w - pg_w >= tabs_end + 8) {
            draw_text_right(cv, &FONT_SM, rx, 27, " \x8B ", COL_V6_BORDER, COL_V6_HDR);
            rx -= sep_w;
            draw_text_right(cv, &FONT_SM, rx, 27, pg, acc, COL_V6_HDR);
        }
    }
}

static void draw_menu_chrome(const Canvas *cv, volatile OsdCtrl *c, uint32_t active_tab,
                             int tab_focused, const UiStrings *s) {
    if (active_tab >= NUM_TABS) active_tab = 0u;
    uint32_t acc = TAB_ACCENTS[active_tab];
    int info_open = (c->flags & FLAG_INFO_OPEN) != 0u;

    /* 56px ARRI MVF-2 Machined Tab Bar (y = 0..56, FONT_MD 26px tabs aligned x=12..888) */
    fill_rect(cv, 0, 0, cv->w, 55, COL_V6_HDR);
    fill_rect(cv, 0, 55, cv->w, 1, COL_V6_HDR_BD);

    int32_t x = 12;
    fill_rect(cv, x, 0, 1, 55, COL_V6_HAIRLINE);
    for (uint32_t t = 0u; t < NUM_TABS; t++) {
        int is_fav_tab = (t == TAB_FAV);
        const char *lab = tab_short_label(s, t);
        int32_t tw = menu_tab_width(s, t);
        int is_act = (t == active_tab);
        uint32_t t_acc = TAB_ACCENTS[t];
        uint32_t tbg = is_act ? COL_V6_TAB_ACT : COL_V6_HDR;

        if (is_act) {
            fill_rect(cv, x + 1, 0, tw - 1, 52, tbg);
            fill_rect(cv, x, 52, tw + 1, 3, tab_focused ? COL_WHITE : t_acc);
        }
        if (is_fav_tab) {
            uint32_t scol = is_act ? t_acc : ((tab_row_count(TAB_FAV) > 0u) ? COL_V6_HOME_DIM : COL_DIM);
            draw_star_icon(cv, x + (tw >> 1), 27, 1, scol, tbg);
        } else {
            uint32_t pip_col = is_act ? t_acc : blend_u8(t_acc, COL_V6_HDR, 145u);
            fill_rect(cv, x + 9, 24, 6, 6, pip_col);
            draw_text(cv, &FONT_MD, x + 21, 27, lab, is_act ? COL_WHITE : COL_V6_TAB_IDLE, tbg);
        }
        x += tw;
        fill_rect(cv, x, 0, 1, is_act ? 52 : 55, COL_V6_HAIRLINE);
    }

    draw_menu_hdr_right(cv, c, active_tab, info_open, s, 0);

    if (info_open) {
        fill_rect(cv, 0, 56, cv->w, 502, COL_V6_BG);
        draw_centered_footer_bg(cv, 558, 42, s->info_keys, s->info_labs, 3, COL_V6_FOOT, 0);
        return;
    }

    /* Uniform 12px outer body margins (y = 56..512, active inner box x=12..888, y=68..500, 432px exact!) */
    uint32_t rcnt_hdr = tab_row_count(active_tab);
    uint32_t cur_row_hdr = (c->menu_cursor & 0xFFFFu);
    if (cur_row_hdr == TAB_BAR_ROW || cur_row_hdr >= rcnt_hdr) cur_row_hdr = 0u;
    volatile OsdHist *hh = get_hist();
    uint32_t sc = sync_menu_scroll(hh, active_tab, cur_row_hdr, rcnt_hdr);

    fill_rect(cv, 0, 56, cv->w, 12, COL_V6_BG);
    fill_rect(cv, 0, 500, cv->w, 12, COL_V6_BG);
    fill_rect(cv, 0, 68, 12, 432, COL_V6_BG);
    fill_rect(cv, 888, 68, 12, 432, COL_V6_BG);

    if (active_tab == TAB_FAV) {
        /* ★ HOME Cockpit 2x4: strict 12px center & row gutters (432x99px tiles, 4*99+3*12=432px exact!) */
        fill_rect(cv, 444, 68, 12, 432, COL_V6_BG);
        for (int32_t gr = 0; gr < 3; gr++) {
            fill_rect(cv, 12, 68 + gr * 111 + 99, 876, 12, COL_V6_BG);
        }
        if (rcnt_hdr > 8u) {
            int on_p2 = (sc != 0u);
            fill_rect(cv, 893, 68,  3, 210, on_p2 ? COL_V6_HAIRLINE : acc);
            fill_rect(cv, 893, 290, 3, 210, on_p2 ? acc : COL_V6_HAIRLINE);
        }
    } else if (active_tab == 3u) {
        /* 4 AUDIO: IDENTICAL 72px row grid! 4x72px table (y=68..356) + 12px gap + 132px VU (y=368..500) */
        draw_box(cv, 12, 68, 876, 288, 1, COL_V6_BORDER);
        fill_rect(cv, 444, 69, 1, 286, COL_V6_COL_RULE);
        if (rcnt_hdr > 4u) {
            fill_rect(cv, 880, 69, 7, 286, COL_V6_TBL_BG);
            fill_rect(cv, 882, 74, 3, 276, COL_V6_HAIRLINE);
            uint32_t th = div_u32(276u * 4u, rcnt_hdr);
            if (th < 32u) th = 32u;
            uint32_t ty = 74u + div_u32((276u - th) * sc, rcnt_hdr - 4u);
            fill_rect(cv, 882, (int32_t)ty, 3, (int32_t)th, acc);
        }
        fill_rect(cv, 12, 356, 876, 12, COL_V6_BG);
    } else {
        /* List Tabs (0, 1, 2, 4): Framed 6x72px table (x=12..888, y=68..500, axis x=444!) */
        draw_box(cv, 12, 68, 876, 432, 1, COL_V6_BORDER);
        fill_rect(cv, 444, 69, 1, 430, COL_V6_COL_RULE);
        if (rcnt_hdr > 6u) {
            fill_rect(cv, 880, 69, 7, 430, COL_V6_TBL_BG);
            fill_rect(cv, 882, 74, 3, 420, COL_V6_HAIRLINE);
            uint32_t th = div_u32(420u * 6u, rcnt_hdr);
            if (th < 36u) th = 36u;
            uint32_t ty = 74u + div_u32((420u - th) * sc, rcnt_hdr - 6u);
            fill_rect(cv, 882, (int32_t)ty, 3, (int32_t)th, acc);
        }
    }
}

static inline int is_val_off(const char *val) {
    return (val[0] == 'O' && val[1] == 'F' && val[2] == 'F' && (val[3] == '\0' || val[3] == ' '));
}

/* Harmonized v6.2 ARRI MVF-2 Fixed Control Cell (435..443px right column, [DISP] header & Live Preview!)
 * Renders 100% of values in FONT_LG (32px SemiBold = 1.73mm cap) + 5px precision micro-rail underneath! */
static void draw_v61_control_cell(const Canvas *cv, int32_t rx0, int32_t ry0, int32_t rw, int32_t rh,
                                  const ItemView *iv, int selected, uint32_t acc,
                                  uint32_t idle_bg, int force_box) {
    int locked = (iv->widget == WIDGET_LOCKED);
    int is_off = is_val_off(iv->val_str);
    int active = (selected || force_box) && !locked;
    int show_arr = active && (iv->val_str[0] != '\x88');
    int has_rail = (!locked) && (iv->widget == WIDGET_CRANS || iv->widget == WIDGET_RING
                                 || iv->widget == WIDGET_BIP || iv->widget == WIDGET_LIN);

    uint32_t cbg = active ? COL_V6_VAL_SEL : idle_bg;
    uint32_t vfg = (locked || is_off) ? COL_V6_OFF : (active ? COL_WHITE : COL_V6_VAL_IDLE);

    fill_rect(cv, rx0, ry0, rw, rh, cbg);
    if (active) {
        draw_box(cv, rx0, ry0, rw, rh, 1, acc);
    }

    int32_t cy     = ry0 + (rh >> 1);
    int32_t val_cy = has_rail ? (cy - 6) : (cy - 1);
    int32_t rcx    = rx0 + (rw >> 1);
    int32_t lim_w  = rw - (show_arr ? 58 : 20);

    if (iv->widget == WIDGET_SWITCH && !locked) {
        const AaFont *vf = (rh >= 56 && text_w(&FONT_LG, iv->val_str) + 20 <= lim_w) ? &FONT_LG
                         : ((text_w(&FONT_MD, iv->val_str) + 18 <= lim_w) ? &FONT_MD : &FONT_SM);
        int32_t vw = text_w(vf, iv->val_str);
        int32_t sx = rcx - ((vw + 20) >> 1);
        int on = (iv->step_idx != 0);
        if (on) {
            fill_rect(cv, sx, val_cy - 5, 10, 10, acc);
        } else {
            draw_box(cv, sx, val_cy - 5, 10, 10, 1, COL_V6_LED_OFF);
        }
        draw_text(cv, vf, sx + 20, val_cy, iv->val_str, vfg, cbg);
    } else if (iv->widget == WIDGET_RING && !locked && iv->step_cnt > 0) {
        char tag[8];
        fmt_u2((uint32_t)(iv->step_idx + 1), &tag[0]);
        tag[2] = '/';
        fmt_u2((uint32_t)iv->step_cnt, &tag[3]);
        tag[5] = '\0';
        int32_t tw_tag = text_w(&FONT_SM, tag);
        int32_t w_lg   = text_w(&FONT_LG, iv->val_str);
        if (rh >= 56 && (w_lg + 10 + tw_tag) <= lim_w) {
            int32_t sx = rcx - ((w_lg + 10 + tw_tag) >> 1);
            draw_text(cv, &FONT_LG, sx, val_cy, iv->val_str, vfg, cbg);
            draw_text(cv, &FONT_SM, sx + w_lg + 10, val_cy + 2, tag,
                      active ? acc : COL_V6_RING_DIM, cbg);
        } else if (rh >= 56 && w_lg <= lim_w) {
            /* Keep full FONT_LG crisp legibility even on widest 19-char film title */
            draw_text_mid(cv, &FONT_LG, rcx, val_cy, iv->val_str, vfg, cbg);
        } else {
            int32_t w_md = text_w(&FONT_MD, iv->val_str);
            const AaFont *vf = ((w_md + 8 + tw_tag) <= lim_w) ? &FONT_MD : &FONT_SM;
            int32_t vw = text_w(vf, iv->val_str);
            int32_t sx = rcx - ((vw + 8 + tw_tag) >> 1);
            draw_text(cv, vf, sx, val_cy, iv->val_str, vfg, cbg);
            draw_text(cv, &FONT_SM, sx + vw + 8, val_cy + 1, tag,
                      active ? acc : COL_V6_RING_DIM, cbg);
        }
    } else {
        const AaFont *vf = (rh >= 56 && text_w(&FONT_LG, iv->val_str) <= lim_w) ? &FONT_LG
                         : ((text_w(&FONT_MD, iv->val_str) <= lim_w) ? &FONT_MD : &FONT_SM);
        draw_text_mid(cv, vf, rcx, val_cy, iv->val_str, vfg, cbg);
    }

    if (show_arr) {
        int32_t asz = (rh >= 62) ? 7 : 5;
        draw_tri_left(cv, rx0 + 15, cy, asz, acc);
        draw_tri_right(cv, rx0 + rw - 16, cy, asz, acc);
    }

    /* Integrated Bottom Precision Micro-Rail (5px tall = 0.38mm, crisp at 338 ppi!) */
    if (has_rail) {
        int32_t rail_x = rx0 + 48;
        int32_t rail_w = rw - 96;
        int32_t rail_y = ry0 + rh - ((rh >= 62) ? 12 : 9);
        int32_t rail_h = (rh >= 62) ? 5 : 4;
        uint32_t lit_c = active ? acc : COL_V6_RAIL_IDLE;

        if (iv->widget == WIDGET_CRANS || iv->widget == WIDGET_RING) {
            int n = (iv->step_cnt > 0) ? iv->step_cnt : 1;
            int k = iv->step_idx;
            int32_t gap = (n > 12) ? 3 : 4;
            int32_t avail = rail_w - (n - 1) * gap;
            int32_t sw = (avail > n) ? (int32_t)div_u32((uint32_t)avail, (uint32_t)n) : 3;
            if (sw < 3) sw = 3;
            int32_t tot_w = n * sw + (n - 1) * gap;
            int32_t sx = rcx - (tot_w >> 1);
            for (int j = 0; j < n; j++) {
                fill_rect(cv, sx + j * (sw + gap), rail_y, sw, rail_h, (j == k) ? lit_c : COL_V6_RAIL_OFF);
            }
        } else if (iv->widget == WIDGET_BIP) {
            int n = (iv->step_cnt > 0) ? iv->step_cnt : 11;
            int v = iv->step_idx;
            int z = iv->zero_idx;
            int32_t gap = 3;
            int32_t avail = rail_w - (n - 1) * gap;
            int32_t sw = (avail > n) ? (int32_t)div_u32((uint32_t)avail, (uint32_t)n) : 5;
            int32_t tot_w = n * sw + (n - 1) * gap;
            int32_t sx = rcx - (tot_w >> 1);
            for (int j = 0; j < n; j++) {
                int on = (v < z) ? (j >= v && j < z) : (j > z && j <= v);
                int head = on && (j == v) && (v != z);
                uint32_t col = head ? COL_WHITE : (on ? lit_c : COL_V6_RAIL_OFF);
                fill_rect(cv, sx + j * (sw + gap), rail_y, sw, rail_h, col);
            }
            int32_t zx = sx + z * (sw + gap) + (sw >> 1) - 1;
            fill_rect(cv, zx, rail_y - 2, 2, rail_h + 4, COL_WHITE);
        } else if (iv->widget == WIDGET_LIN) {
            fill_rect(cv, rail_x, rail_y, rail_w, rail_h, COL_V6_RAIL_OFF);
            int32_t fw = (iv->step_cnt > 0)
                ? (int32_t)div_u32((uint32_t)iv->step_idx * (uint32_t)rail_w, (uint32_t)iv->step_cnt)
                : 0;
            if (fw > rail_w) fw = rail_w;
            if (fw > 0) fill_rect(cv, rail_x, rail_y, fw, rail_h, lit_c);
        }
    }
}

static int is_item_modified(uint32_t item_id, const ItemView *iv) {
    if (iv->widget == WIDGET_LOCKED || iv->widget == WIDGET_ACTION) return 0;
    if (iv->widget == WIDGET_BIP) return (iv->step_idx != iv->zero_idx);
    if (iv->widget == WIDGET_SWITCH) return (iv->step_idx != 0);
    if (item_id == ITEM_SENSOR_FMT || item_id == ITEM_FILM_STYLE
        || item_id == ITEM_LV_OVERLAYS || item_id == ITEM_LANG) return 1;
    return (iv->step_idx != 0);
}

/* v6.2 "ARRI MVF-2 True 3.2\" Scale" 72px Row (432px label | x=444 axis | 444px control, 100% FONT_LG!) */
static void draw_card_row(const Canvas *cv, int32_t y_top, int32_t y_bot, int draw_div, int scrollable,
                          uint32_t item_id, const char *title, const ItemView *iv,
                          int selected, uint32_t accent) {
    int32_t rh = y_bot - y_top;
    int32_t cy = y_top + (rh >> 1);
    uint32_t row_bg = selected ? COL_V6_ROW_SEL : COL_V6_TBL_BG;
    int locked = (iv->widget == WIDGET_LOCKED);
    int is_mod = is_item_modified(item_id, iv);

    /* Left Label Cell (x = 13..444, 431px wide) */
    if (selected) {
        fill_rect(cv, 13, y_top, 4, rh, accent);
        fill_rect(cv, 17, y_top, 427, rh, row_bg);
    } else {
        fill_rect(cv, 13, y_top, 431, rh, row_bg);
    }

    /* Wide Star Gutter (x = 17..64, center x = 40 -> 56px / 4.2mm touch target!) */
    if (is_item_fav(item_id)) {
        draw_star_icon(cv, 40, cy, 1, COL_V6_DOM_HOME, row_bg);
    } else {
        fill_rect(cv, 37, cy - 3, 6, 6, (is_mod && !locked) ? accent : COL_V6_PIP_OFF);
    }

    /* 100% FONT_LG (32px SemiBold = 1.73mm cap) title optically centered in left cell (x = 68..434) */
    uint32_t tcol = locked ? COL_V6_OFF : (selected ? COL_WHITE : (is_mod ? COL_V6_TITLE_MOD : COL_V6_TITLE_IDLE));
    const AaFont *tf = (text_w(&FONT_LG, title) <= 366) ? &FONT_LG : &FONT_MD;
    draw_text_clip(cv, tf, 68, cy - 1, 434, title, tcol, row_bg);

    /* Continuous 1px machined vertical column rule at x = 444 (exact Cockpit center axis!) */
    fill_rect(cv, 444, y_top, 1, rh, COL_V6_COL_RULE);

    /* Right Fixed Control Cell (x = 445..880 when scrollable, else 445..887) */
    int32_t rw_c = scrollable ? 435 : 442;
    draw_v61_control_cell(cv, 445, y_top, rw_c, rh, iv, selected, accent, row_bg, 0);

    /* Bottom 1px row divider inside frame */
    if (draw_div) {
        fill_rect(cv, 13, y_bot, scrollable ? 867 : 874, 1, COL_V6_HAIRLINE);
    }
}

/* v6.2 ★ HOME Cockpit 2x4 Tile (432x99px — strict 12px gaps, FONT_MD title + FONT_LG value & all mini-gauges!) */
static void draw_cockpit_tile(const Canvas *cv, int32_t tx, int32_t ty,
                              uint32_t item_id, const UiStrings *s, const ItemView *iv,
                              int selected) {
    int32_t tw = 432, th = 99;
    uint32_t src_t = item_native_tab(item_id);
    uint32_t t_acc = TAB_ACCENTS[src_t];
    uint32_t bg = selected ? COL_V6_TILE_SEL : COL_V6_TILE_BG;
    int locked = (iv->widget == WIDGET_LOCKED);
    int is_off = is_val_off(iv->val_str);

    fill_rect(cv, tx + 1, ty + 1, tw - 2, th - 2, bg);
    draw_box(cv, tx, ty, tw, th, 1, selected ? t_acc : COL_V6_BORDER);
    fill_rect(cv, tx, ty, selected ? 5 : 3, th,
              selected ? t_acc : blend_u8(t_acc, bg, 165u));

    /* Top row: 6x6 domain mineral dot + category name (FONT_SM) + gold ★ star */
    const char *cat = tab_short_label(s, src_t);
    fill_rect(cv, tx + 16, ty + 12, 6, 6, t_acc);
    draw_text_clip(cv, &FONT_SM, tx + 28, ty + 15, tx + tw - 42, cat, COL_V6_TAB_IDLE, bg);
    draw_star_icon(cv, tx + tw - 18, ty + 15, 0, COL_V6_DOM_HOME, bg);

    /* Middle row: Item title promoted to FONT_MD (26px = 1.35mm!) */
    draw_text_clip(cv, &FONT_MD, tx + 16, ty + 41, tx + tw - 16, s->items[item_id].title,
                   selected ? COL_WHITE : COL_V6_TITLE_MOD, bg);

    /* Bottom row: Big crisp FONT_LG value on left + wide 48x32 ‹ › buttons (selected) or 5px mini-gauge (idle) */
    uint32_t vfg = (locked || is_off) ? COL_V6_OFF : COL_WHITE;
    int32_t val_lim = (selected && !locked) ? (tx + tw - 122) : (tx + tw - 16);
    int32_t avail_v = val_lim - (tx + 16);
    const AaFont *vf = (text_w(&FONT_LG, iv->val_str) <= avail_v) ? &FONT_LG
                     : ((text_w(&FONT_MD, iv->val_str) <= avail_v) ? &FONT_MD : &FONT_SM);
    int32_t vw_drawn = draw_text_clip(cv, vf, tx + 16, ty + 74, val_lim, iv->val_str, vfg, bg);

    if (selected && !locked && iv->val_str[0] != '\x88') {
        /* Wide 48x32px ‹ / › buttons (lx = 318..366 & 370..418, exact split at lx = 368) */
        int32_t bx1 = tx + tw - 114, bx2 = tx + tw - 62, by = ty + 58;
        fill_rect(cv, bx1, by, 48, 32, COL_V6_STEP_BG);
        draw_box(cv, bx1, by, 48, 32, 1, COL_V6_STEP_BD);
        draw_tri_left(cv, bx1 + 20, by + 16, 6, t_acc);
        fill_rect(cv, bx2, by, 48, 32, COL_V6_STEP_BG);
        draw_box(cv, bx2, by, 48, 32, 1, COL_V6_STEP_BD);
        draw_tri_right(cv, bx2 + 27, by + 16, 6, t_acc);
    } else if (!locked && (tx + 16 + vw_drawn + 14) < (tx + tw - 104)) {
        /* Idle tile bottom-right 5px mini-gauges (crans / ring / switch / bipolar / linear!) */
        int32_t mx = tx + tw - 104, mw = 88, my = ty + 72;
        if (iv->widget == WIDGET_CRANS || iv->widget == WIDGET_RING) {
            int n_src = (iv->step_cnt > 0) ? iv->step_cnt : 1;
            int n = (n_src <= 6) ? n_src : 6;
            int k = (n_src <= 6) ? iv->step_idx : (int)div_u32((uint32_t)iv->step_idx * 6u, (uint32_t)n_src);
            if (k >= n) k = n - 1;
            int32_t gap = 3;
            int32_t sw = (int32_t)div_u32((uint32_t)(mw - (n - 1) * gap), (uint32_t)n);
            for (int j = 0; j < n; j++) {
                fill_rect(cv, mx + j * (sw + gap), my, sw, 5, (j == k) ? t_acc : COL_V6_RAIL_OFF);
            }
        } else if (iv->widget == WIDGET_SWITCH) {
            if (iv->step_idx != 0) fill_rect(cv, tx + tw - 26, my - 3, 10, 10, t_acc);
            else                   draw_box(cv, tx + tw - 26, my - 3, 10, 10, 1, COL_V6_LED_OFF);
        } else if (iv->widget == WIDGET_BIP && iv->step_cnt > 1) {
            fill_rect(cv, mx, my, mw, 5, COL_V6_RAIL_OFF);
            uint32_t span = (uint32_t)(iv->step_cnt - 1);
            int32_t zx = mx + (int32_t)div_u32((uint32_t)iv->zero_idx * (uint32_t)mw, span);
            int32_t vx = mx + (int32_t)div_u32((uint32_t)iv->step_idx * (uint32_t)mw, span);
            if (vx < zx)      fill_rect(cv, vx, my, zx - vx, 5, t_acc);
            else if (vx > zx) fill_rect(cv, zx, my, vx - zx, 5, t_acc);
            fill_rect(cv, zx - 1, my - 2, 2, 9, COL_WHITE);
        } else if (iv->widget == WIDGET_LIN && iv->step_cnt > 0) {
            fill_rect(cv, mx, my, mw, 5, COL_V6_RAIL_OFF);
            int32_t fw = (int32_t)div_u32((uint32_t)iv->step_idx * (uint32_t)mw, (uint32_t)iv->step_cnt);
            if (fw > mw) fw = mw;
            if (fw > 0) fill_rect(cv, mx, my, fw, 5, t_acc);
        }
    }
}

static void draw_audio_tab_vu(const Canvas *cv, volatile OsdCtrl *c, const UiStrings *s, int full_chrome) {
    static const int8_t VU_STEP_DB[17] = {
        -42, -38, -35, -31, -28, -24, -22, -20, -18, -15, -12, -10, -8, -6, -3, -1, 0
    };
    /* Occupies exact modular footprint of rows #5..6 (y=368..500, 132px tall, 12px below 4x72px table!) */
    int32_t px = 12, py = 368, pw = 876, ph = 132;

    if (full_chrome) {
        fill_rect(cv, px + 1, py + 29, pw - 2, ph - 30, COL_V6_TBL_BG);
        fill_rect(cv, px + 1, py + 1, pw - 2, 27, COL_V6_HDR);
        draw_box(cv, px, py, pw, ph, 1, COL_V6_BORDER);
        fill_rect(cv, px, py, 4, 28, COL_V6_DOM_AUDIO);
        fill_rect(cv, px + 1, py + 28, pw - 2, 1, COL_V6_HDR_BD);
        draw_text(cv, &FONT_SM, px + 14,  py + 14, s->vu_hdr, COL_V6_TITLE_MOD, COL_V6_HDR);
        draw_text(cv, &FONT_SM, px + 482, py + 14, "HIST 8s (L / R)", COL_V6_TAB_IDLE, COL_V6_HDR);
        draw_text(cv, &FONT_SM, px + 14,  py + 47, "L", COL_WHITE, COL_V6_TBL_BG);
        draw_text(cv, &FONT_SM, px + 14,  py + 69, "R", COL_WHITE, COL_V6_TBL_BG);
    }

    uint32_t vl = 0u, vr = 0u;
    update_vu_peaks(c, &vl, &vr);

    draw_vu_bar16(cv, px + 36, py + 39, vl, c->vu_peak_l, 24, 16, 3);
    draw_vu_bar16(cv, px + 36, py + 61, vr, c->vu_peak_r, 24, 16, 3);
    fill_rect(cv, px + 36 + 10 * 27 - 1, py + 36, 2, 44, COL_V6_DOM_HOME);

    int32_t hx = px + 482, hy = py + 38, hw = 380, hh = 84;
    int32_t mid_y = hy + (hh >> 1);
    fill_rect(cv, hx, hy, hw, hh, COL_V6_BG);
    draw_box(cv, hx, hy, hw, hh, 1, COL_V6_HDR_BD);

    volatile OsdHist *hhst = get_hist();
    uint32_t head = hhst->head;
    if (head >= VU_HIST_COLS) head = 0u;
    uint32_t max_8s = (vl > vr) ? vl : vr;
    for (uint32_t i = 0u; i < VU_HIST_COLS; i++) {
        if (hhst->hist_l[i] > max_8s && hhst->hist_l[i] <= 16u) max_8s = hhst->hist_l[i];
        if (hhst->hist_r[i] > max_8s && hhst->hist_r[i] <= 16u) max_8s = hhst->hist_r[i];
    }

    uint32_t idx = (head >= 184u) ? (head - 184u) : (head + VU_HIST_COLS - 184u);
    for (uint32_t col_i = 0u; col_i < 92u; col_i++) {
        uint8_t lv_l = hhst->hist_l[idx];
        uint8_t lv_r = hhst->hist_r[idx];
        if (lv_l > 16u) lv_l = 16u;
        if (lv_r > 16u) lv_r = 16u;
        int32_t bl = (int32_t)((lv_l * 9u) >> 2) + 2;
        int32_t br = (int32_t)((lv_r * 9u) >> 2) + 2;
        uint32_t cl = (lv_l >= 15u) ? COL_RED : ((lv_l >= 11u) ? COL_V6_DOM_COLOR : COL_GREY_BAR);
        uint32_t cr = (lv_r >= 15u) ? COL_RED : ((lv_r >= 11u) ? COL_V6_DOM_COLOR : COL_GREY_BAR);
        int32_t px_c = hx + 6 + (int32_t)(col_i << 2);
        fill_rect(cv, px_c, mid_y - bl, 3, bl, cl);
        fill_rect(cv, px_c, mid_y + 1,  3, br, cr);
        idx = (idx + 2u >= VU_HIST_COLS) ? (idx + 2u - VU_HIST_COLS) : (idx + 2u);
    }
    fill_rect(cv, hx + 1, mid_y, hw - 2, 1, COL_V6_RAIL_OFF);

    char pk_s[16];
    fmt_signed((int32_t)VU_STEP_DB[max_8s], " dB", pk_s);
    fill_rect(cv, px + 36, py + 86, 330, 38, COL_V6_TBL_BG);
    int32_t pkw = draw_text(cv, &FONT_SM, px + 36, py + 106, s->vu_peak_lbl, COL_V6_TAB_IDLE, COL_V6_TBL_BG);
    draw_text(cv, &FONT_MD, px + 36 + pkw + 6, py + 105, pk_s, (max_8s >= 15u) ? COL_RED : COL_WHITE, COL_V6_TBL_BG);

    if (c->vu_clip_timer > 0u) {
        fill_rect(cv, px + 382, py + 90, 84, 30, COL_RED);
        draw_text_mid(cv, &FONT_SM, px + 424, py + 105, "CLIP", COL_WHITE, COL_RED);
    } else {
        fill_rect(cv, px + 382, py + 90, 84, 30, COL_V6_TAG_BG);
        draw_box(cv, px + 382, py + 90, 84, 30, 1, COL_V6_BORDER);
        draw_text_mid(cv, &FONT_SM, px + 424, py + 105, "CLIP", COL_V6_OFF, COL_V6_TAG_BG);
    }
}

/* Dynamic per-value explanation for the [DISP] Active-Option Spotlight Card (FR + EN).
 * Compact indexed tables keep Thumb-2 code & .rodata well under the 131,040 B postboot3 ceiling
 * while updating LIVE on every LEFT/RIGHT click! */
static const char *get_active_option_help(uint32_t item_id, volatile OsdCtrl *c, const ItemView *iv, int fr) {
    if (iv->widget == WIDGET_LOCKED && item_id != ITEM_REC_CODEC) {
        return fr ? "Verrouill" G_e_ac " par le profil couleur actif (V-Log L / HLG)."
                  : "Locked by active Picture Profile (V-Log L / HLG).";
    }
    switch (item_id) {
        case ITEM_SENSOR_FMT: {
            uint16_t ar = *(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO;
            uint32_t cfg = *(volatile uint32_t *)ADDR_G_CONFIG_FLAGS;
            int wide = (cfg != 0xFFFFFFFFu) && ((cfg & (1u << 6)) != 0u);
            if (!is_creative_video_mode()) {
                if (ar == 0x0100u || (wide && ar == 0x0200u))
                    return fr ? "RAW 14b 4128" G_mul "2752 (11,36 MP) " G_mid " Crop 1,88" G_mul " FF (stock 2,02" G_mul ")."
                              : "14b RAW 4128" G_mul "2752 (11.36 MP) " G_mid " 1.88" G_mul " FF crop (stock 2.02" G_mul ").";
                if (ar == 0x0200u) return fr ? "Photo 3:2 3840" G_mul "2560 " G_mid " Crop 2,02" G_mul " FF (cercle MFT stock)."
                                             : "Standard 3:2 3840" G_mul "2560 " G_mid " 2.02" G_mul " FF crop (stock MFT circle).";
                if (ar == 0x0300u) return fr ? "Photo 16:9 4016" G_mul "2256 " G_mid " Crop 2,03" G_mul " FF (1,94" G_mul " larg.)."
                                             : "Photo 16:9 4016" G_mul "2256 " G_mid " 2.03" G_mul " FF crop (1.94" G_mul " horiz.).";
                return fr ? "Photo carr" G_e_ac "e 1:1 2752" G_mul "2752 (7,6 MP) " G_mid " Crop 2,40" G_mul " FF."
                          : "Native 1:1 2752" G_mul "2752 (7.6 MP) " G_mid " 2.40" G_mul " FF crop.";
            }
            if (ar == 0x0300u) {
                return wide
                    ? (fr ? "4080" G_mul "2720 -> 3744" G_mul "2496 (10b 4:2:2) " G_mid " Crop 1,91" G_mul " FF (stock 2,02" G_mul ")."
                          : "4080" G_mul "2720 -> 3744" G_mul "2496 (10b 4:2:2) " G_mid " 1.91" G_mul " FF crop (stock 2.02" G_mul ").")
                    : (fr ? "4080" G_mul "2768 -> 3680" G_mul "2496 (99,2%) " G_mid " Crop 1,90" G_mul " FF (stock 2,02" G_mul ")."
                          : "4080" G_mul "2768 -> 3680" G_mul "2496 (99.2%) " G_mid " 1.90" G_mul " FF crop (stock 2.02" G_mul ").");
            }
            if (ar == 0x0200u) return fr ? "3840" G_mul "2560 -> 3744" G_mul "2496 " G_mid " Crop 2,02" G_mul " FF (cercle MFT stock)."
                                         : "3840" G_mul "2560 -> 3744" G_mul "2496 " G_mid " 2.02" G_mul " FF crop (stock MFT circle).";
            if (ar == 0x0100u) return fr ? "3680" G_mul "2760 -> 3328" G_mul "2496 " G_mid " Crop 2,03" G_mul " FF (anamo 2" G_mul ")."
                                         : "3680" G_mul "2760 -> 3328" G_mul "2496 " G_mid " 2.03" G_mul " FF crop (2" G_mul " anamo).";
            return fr ? "2752" G_mul "2752 -> 2496" G_mul "2496 " G_mid " Crop 2,40" G_mul " FF (carr" G_e_ac " / 16:9+9:16)."
                      : "2752" G_mul "2752 -> 2496" G_mul "2496 " G_mid " 2.40" G_mul " FF crop (square / dual).";
        }
        case ITEM_REC_CODEC:
            if (is_creative_video_mode()) {
                uint16_t mq = ((uint16_t (*)(uint32_t))FN_GET_MOVIE_QUAL)(0u);
                int is_ai = 0;
                int pidx = find_movie_10b_pair(mq, &is_ai);
                if (pidx < 0)
                    return fr ? "Mode 8-bit (50/60p, VFR ou 100M) : choisissez MOV / MP4-LPCM 10-bit pour ALL-I & Open Gate."
                              : "8-bit mode (50/60p, VFR or 100M): pick MOV / MP4-LPCM 10-bit for ALL-I & Open Gate.";
                if (is_ai)
                    return fr ? "ALL-I 10-bit 4:2:2 : montage ultra-fluide, chaque image ind" G_e_ac "pendante."
                              : "ALL-I 10-bit 4:2:2: silky editing, every frame intra-coded.";
                return fr ? "LongGOP 10-bit 4:2:2 : m" G_e_cf "me qualit" G_e_ac " 10-bit, fichiers ~2x plus l" G_e_ac "gers."
                          : "LongGOP 10-bit 4:2:2: same 10-bit color, ~2x smaller SD files.";
            } else {
                static const char *const T[5][2] = {
                    { "Pure 14-bit .RW2 RAW: max grading latitude & High-Res Burst.",
                      "RAW .RW2 pur (14-bit) : latitude max & id" G_e_ac "al Rafale High-Res." },
                    { "14-bit .RW2 + Fine JPEG: instant preview & full RAW archive.",
                      "RAW .RW2 + JPEG Fine : partage rapide + archive RAW compl" G_e_gr "te." },
                    { "14-bit .RW2 + Standard JPEG: compact preview + RAW archive.",
                      "RAW .RW2 + JPEG Std : aper" G_c_cd "u l" G_e_ac "ger + archive RAW compl" G_e_gr "te." },
                    { "JPEG Fine only: ready to share, lightweight (no .RW2 file).",
                      "JPEG Fine seul : l" G_e_ac "ger et pr" G_e_cf "t " G_a_gr " partager (sans fichier .RW2)." },
                    { "JPEG Standard only: smallest file size (no .RW2 file).",
                      "JPEG Standard seul : taille minimale sur carte SD (sans RAW)." }
                };
                int qi = get_still_qual_idx(*(volatile uint8_t *)ADDR_STILL_QUAL);
                return T[qi][fr];
            }
        case ITEM_HIRES_BURST: {
            static const char *const T[4][2] = {
                { "Off: normal single shutter capture.",
                  "D" G_e_ac "sactiv" G_e_ac " : d" G_e_ac "clenchement photo normal." },
                { "6 RAW -> 25.6 MP (~1.5s on [H] burst, ~3s on [S]).",
                  "6 RAW -> 25,6 MP (~1,5s en rafale [H], ~3s en [S])." },
                { "8 RAW -> 45.4 MP (2x) (~2.1s on [H], ~4s on [S]).",
                  "8 RAW -> 45,4 MP (2x) (~2,1s sur [H], ~4s sur [S])." },
                { "12 RAW -> -10 dB low-light (~3.3s [H], ~6s [S]).",
                  "12 RAW -> -10 dB nuit (~3,3s sur [H], ~6s sur [S])." }
            };
            uint32_t m = c->hires_burst_mode;
            return T[m < 4u ? m : 0u][fr];
        }
        case ITEM_RAW_VIDEO: {
            static const char *const T[3][2] = {
                { "Off: standard Panasonic H.264 / MOV video recording.",
                  "Coup" G_e_ac " : enregistrement vid" G_e_ac "o H.264 / MOV d'origine." },
                { "1920x1080 12b RAW (59.7 MB/s @ 24p, 534 MiB ring, exFAT).",
                  "1920x1080 RAW 12b (59,7 Mo/s @ 24p, ring 534 Mio, exFAT)." },
                { "1920x800 2.40 Scope centered (44.2 MB/s): UHS-I unlimited!",
                  "1920x800 2.40 Scope centr" G_e_ac " (44,2 Mo/s) : illimit" G_e_ac " UHS-I !" }
            };
            uint32_t m = c->raw_video_mode;
            return T[m < 3u ? m : 0u][fr];
        }
        case ITEM_ISP_ORGANIC: {
            static const char *const T[3][2] = {
                { "Stock ISP: digital sharpening active (even in V-Log L).",
                  "ISP d'origine : accentuation num" G_e_ac "rique active (+ NR)." },
                { "Cuts all 6 sharpening filters (-35% halos), keeps NR. Best!",
                  "Coupe la nettet" G_e_ac " (-35% halos), garde le NR. Top en V-Log !" },
                { "Cuts sharpening + forced NR: raw cinema grain for grading.",
                  "Coupe nettet" G_e_ac " + NR forc" G_e_ac " : grain capteur pur (post-prod)." }
            };
            uint32_t m = *(volatile uint32_t *)ADDR_G_ISP_ORGANIC_UNC;
            return T[m < 3u ? m : 0u][fr];
        }
        case ITEM_DUAL_ISO: {
            static const char *const T[3][2] = {
                { "Auto switches between Low and High native ISO circuits.",
                  "Bascule auto entre circuit bas et haut selon l'ISO." },
                { "Locks Low circuit (ISO 400 V-Log / 160 Std): max daylight.",
                  "Circuit bas forc" G_e_ac " (ISO 400 V-Log / 160) : dynamique jour max." },
                { "Locks High circuit (ISO 2500 V-Log / 800 Std): clean night!",
                  "Circuit haut natif (ISO 2500 V-Log / 800) : nuit ultra-propre !" }
            };
            uint32_t v = *(volatile uint8_t *)ADDR_EEP_DUAL_ISO;
            return T[v < 3u ? v : 0u][fr];
        }
        case ITEM_SS_GAIN: {
            static const char *const T[4][2] = {
                { "Standard photo readout: shutter in seconds + ISO.",
                  "Affichage photo classique : vitesse (1/50s) + ISO." },
                { "Cinema 180" G_deg " shutter angle (auto motion blur) + ISO.",
                  "Angle 180" G_deg " cin" G_e_ac " (flou mouvement constant) + ISO." },
                { "Shutter speed in seconds + broadcast gain in dB.",
                  "Vitesse en secondes + gain broadcast en dB." },
                { "Cinema 180" G_deg " shutter angle + broadcast gain in dB.",
                  "Angle 180" G_deg " cin" G_e_ac " + gain broadcast en dB." }
            };
            uint32_t v = *(volatile uint8_t *)ADDR_EEP_SS_GAIN;
            return T[v < 4u ? v : 0u][fr];
        }
        case ITEM_LUMINANCE: {
            static const char *const T[3][2] = {
                { "Full range 0-1023 (10b) / 0-255 (8b): full code values (check NLE levels).",
                  "Plage compl" G_e_gr "te 0-1023 (10b) / 0-255 (8b) : amplitude max en 8b et 10b." },
                { "Legal video 64-940 (10b) / 16-235 (8b): universal Rec.709 standard.",
                  "Plage l" G_e_ac "gale 64-940 (10b) / 16-235 (8b) : standard universel Rec.709." },
                { "Super-white 64-1023 (10b) / 16-255 (8b): keeps highlights & video black.",
                  "Super-blanc 64-1023 (10b) / 16-255 (8b) : garde hautes lumi" G_e_gr "res." }
            };
            uint32_t v = *(volatile uint8_t *)ADDR_EEP_LUMINANCE;
            return T[v < 3u ? v : 1u][fr];
        }
        case ITEM_SILENT:
            return (*(volatile uint8_t *)ADDR_EEP_SILENT_MODE)
                ? (fr ? "Obturateur " G_e_ac "lectronique 100% muet, z" G_e_ac "ro vibration ni bip."
                      : "100% silent electronic shutter, zero shake or beeps.")
                : (fr ? "Obturateur m" G_e_ac "canique : z" G_e_ac "ro banding, 14-bit plein & flash."
                      : "Mechanical shutter: zero banding, full 14-bit & flash.");
        case ITEM_STEALTH_REC:
            return (c->flags & FLAG_STEALTH_REC)
                ? (fr ? "Noircit le LCD d" G_e_gr "s REC (discret / batterie). HDMI intact !"
                      : "Blacks out LCD during REC (stealth/battery). HDMI intact!")
                : (fr ? "Affichage LCD normal actif pendant l'enregistrement."
                      : "Normal LCD display stays active during recording.");
        case ITEM_FILM_STYLE: {
            uint8_t st = *(volatile uint8_t *)ADDR_PHOTO_STYLE_CUR;
            if (st == 14u) return fr ? "V-Log L 12 stops : courbe plate pour " G_e_ac "talonnage (+1 EV)."
                                     : "12-stop V-Log L flat log curve for grading (ETTR +1 EV).";
            if (st == 15u) return fr ? "HLG HDR (Rec.2020) : grande dynamique pour HDR ou SDR."
                                     : "HLG HDR (Rec.2020): wide dynamic range for HDR or SDR.";
            if (st == 13u) return fr ? "Like709 : rendu Rec.709 " G_e_ac "quilibr" G_e_ac " avec roulement doux des blancs."
                                     : "Like709: balanced Rec.709 look with smooth highlight roll-off.";
            if (st == 11u) return fr ? "Cin" G_e_ac "-D : dynamique " G_e_ac "tendue douce, sans LUT obligatoire."
                                     : "Cine-D: wide dynamic range & soft highlights, no LUT needed.";
            if (st == 6u || st == 5u || st == 1u || st == 12u)
                return fr ? "LUT 3D 9" G_mul "9" G_mul "9 mat" G_e_ac "rielle Venus Engine (rendu pellicule !)."
                          : "Hardware 9" G_mul "9" G_mul "9 Venus 3D LUT (baked film emulation!).";
            if (st == 3u || st == 4u || st == 16u)
                return fr ? "Noir & Blanc mat" G_e_ac "riel contrast" G_e_ac " directement en bo" G_i_cf "tier."
                          : "Hardware monochrome look with rich tonal contrast.";
            return fr ? "Profil couleur Panasonic natif (SET = aper" G_c_cd "u nu 86%)."
                      : "Native Panasonic color profile (SET = 86% naked preview).";
        }
        case ITEM_WB_MODE: {
            uint8_t wb = *(volatile uint8_t *)ADDR_WB_MODE;
            if (wb == 0u || wb == 19u || wb == 20u)
                return fr ? "Balance auto (AWB) : rapide mais peut d" G_e_ac "river en vid" G_e_ac "o."
                          : "Auto White Balance: fast, may shift during video clips.";
            if (wb >= 10u && wb <= 13u)
                return fr ? "Kelvin fixe (K1..K4) : couleurs 100% stables entre plans !"
                          : "Locked Kelvin (K1..K4): 100% consistent color across cuts!";
            return fr ? "Pr" G_e_ac "r" G_e_ac "glage fixe (Soleil/Nuage/Tungst" G_e_gr "ne) : z" G_e_ac "ro d" G_e_ac "rive."
                      : "Fixed preset (Daylight/Shade/Tungsten): zero color drift.";
        }
        case ITEM_VLOG_ASSIST:
            return (*(volatile uint8_t *)ADDR_EEP_VLOG_ASSIST)
                ? (fr ? "Affiche une LUT Rec.709 " G_a_gr " l'" G_e_ac "cran sans alt" G_e_ac "rer le V-Log L."
                      : "Previews Rec.709 LUT on screen without altering V-Log L.")
                : (fr ? "Affiche le V-Log L brut plat (sans LUT de pr" G_e_ac "visualisation)."
                      : "Shows raw flat V-Log L image without preview LUT.");
        case ITEM_FALSE_COLOR: {
            static const char *const T[5][2] = {
                { "False Color off: normal full-color LiveView.",
                  "False Color coup" G_e_ac " : LiveView couleur normal." },
                { "V-Log L: Pink=skin (50-56%), Green=18%, Red=clip >78%.",
                  "V-Log L : Rose=peau (50-56%), Vert=18%, Rouge=clip >78%." },
                { "Rec.709: Pink=skin (64-72%), Green=42%, Red=clip >95%.",
                  "Rec.709 : Rose=peau (64-72%), Vert=42%, Rouge=clip >95%." },
                { "Pure B&W viewfinder (records color) to judge contrast.",
                  "Viseur N&B pur (enregistre en couleur) pour le contraste." },
                { "12-zone thermal exposure map (Atomos/SmallHD, auto VLog/709).",
                  "Carte thermique 12 zones (Atomos/SmallHD, auto VLog/709)." }
            };
            uint32_t fc = c->false_color_mode;
            return T[fc < FC_COUNT ? fc : 0u][fr];
        }
        case ITEM_WAVEFORM: {
            static const char *const T[4][2] = {
                { "Luma Waveform & Spotmeter disabled.",
                  "Oscilloscope Luma & Spotm" G_e_gr "tre d" G_e_ac "sactiv" G_e_ac "s." },
                { "60 fps Luma Waveform bottom-right: monitor blacks & clip.",
                  "Oscillo Luma 60 fps bas-droite : surveille noirs & clip." },
                { "60 fps Luma Waveform bottom-left: keeps right side clear.",
                  "Oscillo Luma 60 fps bas-gauche : laisse la droite libre." },
                { "Center IRE Spotmeter: exact luminance % under crosshair.",
                  "Spotm" G_e_gr "tre IRE central : % luminance exact sous la croix." }
            };
            uint32_t wf = c->waveform_mode;
            return T[wf < 4u ? wf : 0u][fr];
        }
        case ITEM_CROPMASK: {
            uint32_t m = c->cropmask;
            if (m == MASK_OFF) return fr ? "Aucun guide de cadrage superpos" G_e_ac " sur le LiveView."
                                         : "No frame guide overlay on LiveView.";
            if (m == MASK_M43_3_2)
                return fr ? "Cadre Lumix 3:2 (3840" G_mul "2560) : +7,5% de marge optique 4 c" G_o_cf "t" G_e_ac "s !"
                          : "Stock Lumix 3:2 (3840" G_mul "2560): +7.5% optical overscan all around!";
            if (m == MASK_M43_4_3)
                return fr ? "Cadre 4:3 int" G_e_ac "rieur (3413" G_mul "2560) : marge stab. 4 c" G_o_cf "t" G_e_ac "s."
                          : "4-sided 4:3 safe box (3413" G_mul "2560) matching +7.5% V stab margin.";
            if (m == MASK_M43_16_9)
                return fr ? "Cadre UHD 16:9 (3840" G_mul "2160) : +7,5% H & +27% V d'overscan !"
                          : "Stock UHD 16:9 (3840" G_mul "2160): +7.5% H & +27% V overscan!";
            if (m == MASK_16_9 || m == MASK_OG_4_3)
                return fr ? "D" G_e_ac "coupe plein bord (100% largeur/hauteur) dans l'Open Gate."
                          : "Full-extent 16:9 or 4:3 extraction inside Open Gate.";
            if (m == MASK_ANA_20X || m == MASK_ANA_15X || m == MASK_ANA_133X)
                return fr ? "Cadre 2.39:1 calcul" G_e_ac " pour ton objectif anamorphique."
                          : "2.39:1 target frame for your anamorphic squeeze ratio.";
            if (m == MASK_9_16_VERT || m == MASK_4_5_VERT)
                return fr ? "Cadrage vertical (Reels/Portrait) dans ton Open Gate !"
                          : "Vertical social crop inside your horizontal Open Gate!";
            if (m == MASK_239_PLUS_9_16)
                return fr ? "Double guide simultan" G_e_ac " 2.39:1 Scope + 9:16 vertical !"
                          : "Dual simultaneous 2.39:1 Scope + 9:16 vertical guides!";
            return fr ? "Guide sur LCD/EVF uniquement (jamais grav" G_e_ac " dans le fichier)."
                      : "LCD/EVF guide only (never burned into files or HDMI).";
        }
        case ITEM_AF_MODE: {
            uint8_t af = *(volatile uint8_t *)ADDR_AF_MODE;
            if (af == 1u) return fr ? "AFS : verrouille la MAP sur sujet fixe (top photo & High-Res)."
                                    : "AFS: single focus lock for static subjects & High-Res.";
            if (af == 5u) return fr ? "AFF : verrouille puis suit si le sujet se met " G_a_gr " bouger."
                                    : "AFF: locks focus then tracks if subject moves.";
            if (af == 8u) return fr ? "AFC : suivi autofocus continu en mouvement."
                                    : "AFC: continuous autofocus tracking for motion.";
            return fr ? "Mise au point manuelle pure (MF) - id" G_e_ac "al avec Peaking."
                      : "Pure Manual Focus (MF) - pair with Focus Peaking.";
        }
        case ITEM_PEAKING: {
            static const char *const T[3][2] = {
                { "Focus Peaking disabled.", "Focus Peaking d" G_e_ac "sactiv" G_e_ac "." },
                { "Peaking LOW: thin precise outline for wide-open lenses.",
                  "Peaking BAS : trait fin et pr" G_e_ac "cis (grande ouverture)." },
                { "Peaking HIGH: strong highlight, legible in bright sun.",
                  "Peaking HAUT : surlignage fort, lisible en plein soleil." }
            };
            uint32_t p = *(volatile uint8_t *)ADDR_EEP_PEAK_LVL;
            return T[p < 3u ? p : 0u][fr];
        }
        case ITEM_ZEBRA: {
            static const char *const T[3][2] = {
                { "Zebra stripes disabled.", "Motif Zebra d" G_e_ac "sactiv" G_e_ac "." },
                { "Zebra 1 active: stripes areas above threshold 1.",
                  "Zebra 1 actif : hachure au-dessus du seuil 1 (peau/hauts)." },
                { "Zebra 2 active: highlight clipping alert on threshold 2.",
                  "Zebra 2 actif : alerte d'" G_e_ac "cr" G_e_cf "tage (clipping) seuil 2." }
            };
            uint32_t z = *(volatile uint8_t *)ADDR_EEP_ZEBRA;
            return T[z < 3u ? z : 0u][fr];
        }
        case ITEM_LPCM: {
            static const char *const T[4][2] = {
                { "Stock Panasonic 16-bit audio.", "Audio standard 16-bit Panasonic." },
                { "Uncompressed 48 kHz / 16-bit LPCM.", "LPCM 48 kHz / 16-bit non compress" G_e_ac "." },
                { "Native 48k/24-bit LPCM on int. & 3.5mm mic (no XLR1!).",
                  "LPCM 48k/24-bit natif micro interne & 3,5mm (sans XLR1 !)." },
                { "96 kHz / 24-bit LPCM (requires physical DMW-XLR1).",
                  "LPCM 96 kHz / 24-bit (n" G_e_ac "cessite le module DMW-XLR1)." }
            };
            uint32_t x = *(volatile uint8_t *)ADDR_EEP_XLR_SETTING;
            return T[x < 4u ? x : 0u][fr];
        }
        case ITEM_AUDIO_MON:
            return (*(volatile uint8_t *)ADDR_EEP_AUDIO_MON == 2u)
                ? (fr ? "Son enregistr" G_e_ac " : retour casque fid" G_e_gr "le au fichier (l" G_e_ac "g" G_e_gr "re latence)."
                      : "Recorded sound: post-codec audio (slight delay, true file).")
                : (fr ? "Temps r" G_e_ac "el : retour casque z" G_e_ac "ro latence direct pr" G_e_ac "ampli."
                      : "Real-time: zero-latency headphone feed from mic preamp.");
        case ITEM_LV_OVERLAYS: {
            static const char *const T[3][2] = {
                { "Q.MENU opens Yi Peng OS (Delete stays stock).",
                  "Q.MENU ouvre Yi Peng OS (Corbeille reste d'origine)." },
                { "Delete / Fn4 opens Yi Peng OS (Q.MENU stays stock).",
                  "Corbeille / Fn4 ouvre Yi Peng OS (Q.MENU reste d'origine)." },
                { "Both Q.MENU and Delete/Fn4 open Yi Peng OS.",
                  "Q.MENU et Corbeille/Fn4 ouvrent tous les deux Yi Peng OS." }
            };
            uint32_t tm = c->trig_mode;
            return T[tm < 3u ? tm : 0u][fr];
        }
        case ITEM_USER_MODE:
            return (c->flags & FLAG_USER_PERSO)
                ? (fr ? "Profil PERSO : raccourcis rapides & r" G_e_ac "glages sauvegard" G_e_ac "s sur SD."
                      : "PERSONAL profile: solo shortcuts & prefs saved on SD.")
                : (fr ? "Profil PUBLIC : comportement standard et neutre."
                      : "PUBLIC profile: neutral universal workflow.");
        case ITEM_CONST_PREV:
            return iv->step_idx
                ? (fr ? "Pr" G_e_ac "visualise l'effet r" G_e_ac "el de la vitesse & ouverture en M."
                      : "Previews true shutter speed & aperture blur in M mode.")
                : (fr ? "Aper" G_c_cd "u standard : " G_e_ac "cran toujours lumineux pour cadrer facilement."
                      : "Standard bright LiveView for easy framing in dark scenes.");
        case ITEM_LV_BOOST: {
            static const char *const T[3][2] = {
                { "Normal LiveView brightness.", "Luminosit" G_e_ac " LiveView normale." },
                { "Mode 1: smooth night boost (~30 fps) for dark scenes.",
                  "Mode 1 : boost nuit fluide (~30 fps) pour cadrer dans le noir." },
                { "Mode 2: maximum night gain (15 fps) for astro / starlight.",
                  "Mode 2 : gain nuit maximal (15 fps) pour astro & tr" G_e_gr "s basse lumi" G_e_gr "re." }
            };
            uint32_t b = (uint32_t)iv->step_idx;
            return T[b < 3u ? b : 0u][fr];
        }
        case ITEM_MIC_LIMITER:
            return iv->step_idx
                ? (fr ? "Limiteur actif : prot" G_e_gr "ge automatiquement contre la saturation."
                      : "Limiter ON: prevents sudden audio clipping on loud peaks.")
                : (fr ? "Limiteur coup" G_e_ac " : dynamique micro brute non compress" G_e_ac "e."
                      : "Limiter OFF: full uncompressed mic dynamic range.");
        case ITEM_WIND_CUT: {
            static const char *const T[4][2] = {
                { "Wind filter off: full bass response preserved.",
                  "Filtre vent coup" G_e_ac " : bande passante grave 100% pr" G_e_ac "serv" G_e_ac "e." },
                { "LOW: gentle sub-bass cut for light breeze.",
                  "BAS : coupe-bas doux pour l" G_e_ac "g" G_e_gr "re brise." },
                { "STD: balanced wind rumble reduction outdoors.",
                  "STD : r" G_e_ac "duction " G_e_ac "quilibr" G_e_ac "e du bruit de vent en ext" G_e_ac "rieur." },
                { "HIGH: strong wind cut (thins out low voices).",
                  "HAUT : coupure vent forte (all" G_e_gr "ge les voix graves)." }
            };
            uint32_t w = (uint32_t)iv->step_idx;
            return T[w < 4u ? w : 0u][fr];
        }
        case ITEM_HUD_MODE:
        case ITEM_EVF_HUD: {
            static const char *const T[5][2] = {
                { "100% stock Panasonic LiveView (zero Yi Peng HUD bars).",
                  "LiveView 100% Panasonic d'origine (z" G_e_ac "ro barre HUD Yi Peng)." },
                { "Cinema top bar (format/codec/ISO) + stock bottom expo bar.",
                  "Bandeau cin" G_e_ac " haut (format/ISO) + barre d'expo bas Panasonic." },
                { "Full cinema HUD: top info bar + bottom 16-step studio VU.",
                  "HUD cin" G_e_ac " complet : bandeau haut + VU-m" G_e_gr "tre studio 16 segments." },
                { "Bottom 16-step stereo audio VU meter only.",
                  "VU-m" G_e_gr "tre audio st" G_e_ac "r" G_e_ac "o 16 segments en bas uniquement." },
                { "Compact 28px OLED EVF top ribbon (uncluttered eyepiece).",
                  "Ruban EVF fin 28px en haut (viseur " G_e_ac "pur" G_e_ac ")." }
            };
            uint32_t p = (uint32_t)iv->step_idx;
            return T[p < 5u ? p : 0u][fr];
        }
        case ITEM_SD_LUT:
            return fr ? "Choisissez le slot LUT1..4 (GAUCHE/DROITE) puis SET pour charger."
                      : "Pick LUT1..4 slot (LEFT/RIGHT) then press SET to load from SD.";
        case ITEM_SD_CFG:
            return fr ? "Appuyez sur SET pour sauver/recharger vos r" G_e_ac "glages dans YIPENG.CFG."
                      : "Press SET to save or reload your Yi Peng settings on SD card.";
        case ITEM_WIFI_AP:
            return is_wifi_active()
                ? (fr ? "Wi-Fi actif : connexion t" G_e_ac "l" G_e_ac "phone/PC ouverte (SET pour couper)."
                      : "Wi-Fi active: phone/PC remote link open (SET to toggle).")
                : (fr ? "Wi-Fi coup" G_e_ac " : appuyez sur SET pour lancer le point d'acc" G_e_gr "s."
                      : "Wi-Fi off: press SET to launch the camera access point.");
        case ITEM_LANG:
            return fr ? "Change instantan" G_e_ac "ment la langue de tous les menus & aides Yi Peng."
                      : "Instantly switches language across all Yi Peng menus & help cards.";
        default:
            break;
    }
    if (iv->widget == WIDGET_BIP || iv->widget == WIDGET_LIN) {
        if (item_id == ITEM_MIC_GAIN)
            return fr ? "Pr" G_e_ac "ampli micro (-12 " G_a_gr " +6 dB). Visez -12/-6 dB au VU-m" G_e_gr "tre !"
                      : "Mic preamp (-12 to +6 dB). Aim for -12 to -6 dB peaks!";
        if (item_id == ITEM_HP_VOL)
            return fr ? "Volume casque seul (ne change jamais le niveau enregistr" G_e_ac ")."
                      : "Headphone volume only (never affects recorded level).";
        if (iv->step_idx == iv->zero_idx)
            return fr ? "Valeur neutre (0) : r" G_e_ac "glage usine du profil actif."
                      : "Neutral (0): factory baseline of active profile.";
        return (iv->step_idx > iv->zero_idx)
            ? (fr ? "Augment" G_e_ac " (+) : renforce cet effet (SET = aper" G_c_cd "u 86%)."
                  : "Boosted (+): strengthens effect (SET = 86% preview).")
            : (fr ? "R" G_e_ac "duit (-) : adoucit pour un rendu organique (SET = aper" G_c_cd "u)."
                  : "Reduced (-): softens for gentler look (SET = 86% preview).");
    }
    return 0;
}

/* Unified Bottom Live Contextual INFO + Action Bar (y = 512..588, 76px + 12px bottom margin = 600px exact!)
 * Live help in FONT_MD (26px = 1.35mm, 100% fits 1-2 lines) + 2 big tactile buttons (DISP & EXIT/Fn4). */
static void draw_menu_help_strip(const Canvas *cv, volatile OsdCtrl *c, uint32_t tab,
                                 uint32_t row, const UiStrings *s) {
    uint32_t acc = TAB_ACCENTS[tab];
    fill_rect(cv, 0, 512, 12, 88, COL_V6_BG);
    fill_rect(cv, 888, 512, 12, 88, COL_V6_BG);
    fill_rect(cv, 12, 588, 876, 12, COL_V6_BG);

    /* Machined 876x76px Bottom INFO + Touch Action Bar (x=12..888, y=512..588) */
    fill_rect(cv, 15, 513, 872, 74, COL_V6_HELP_BG);
    draw_box(cv, 12, 512, 876, 76, 1, COL_V6_BORDER);
    fill_rect(cv, 12, 512, 3, 76, acc);

    /* Left "INFO" badge (x=24..78, y=534..566) */
    fill_rect(cv, 24, 534, 54, 32, COL_V6_TAG_BG);
    draw_box(cv, 24, 534, 54, 32, 1, COL_V6_STEP_BD);
    draw_text_mid(cv, &FONT_SM, 51, 550, "INFO", acc, COL_V6_TAG_BG);

    /* Right 2 big 78x52px (5.9x3.9mm) tactile hardware buttons: [DISP +] & [Fn4 / EXIT] */
    int is_fr = (get_lang_idx(c) == LANG_FR);
    fill_rect(cv, 714, 524, 78, 52, COL_V6_TAG_BG);
    draw_box(cv, 714, 524, 78, 52, 1, COL_V6_STEP_BD);
    draw_text_mid(cv, &FONT_SM, 753, 550, "DISP +", COL_V6_TITLE_MOD, COL_V6_TAG_BG);

    fill_rect(cv, 798, 524, 78, 52, COL_V6_TAG_BG);
    draw_box(cv, 798, 524, 78, 52, 1, COL_V6_STEP_BD);
    draw_text_mid(cv, &FONT_SM, 837, 540, (c->trig_mode == TRIG_QMENU) ? "Q.M" : "Fn4", COL_V6_TAB_IDLE, COL_V6_TAG_BG);
    draw_text_mid(cv, &FONT_SM, 837, 562, is_fr ? "SORTIR" : "EXIT", COL_WHITE, COL_V6_TAG_BG);

    uint32_t rcnt = tab_row_count(tab);
    if (rcnt == 0u) {
        const char *empty_h = is_fr
            ? "Touchez l'" G_e_ac "toile d'une ligne ou maintenez SET (0,5s) pour l'" G_e_ac "pingler."
            : "Tap any row star gutter or hold SET (0.5s) to pin here.";
        draw_text_wrap2(cv, &FONT_MD, 90, 550, 616, 28, empty_h, str_len(empty_h), COL_MUTED, COL_V6_HELP_BG);
        return;
    }

    uint32_t eff_row = (row < rcnt) ? row : 0u;
    uint32_t iid = flat_item_id(tab, eff_row);
    char vtmp[28];
    ItemView iv;
    query_item_view(iid, c, s, vtmp, &iv);
    const char *dyn = get_active_option_help(iid, c, &iv, is_fr);
    const char *txt = dyn ? dyn : s->items[iid].info;
    int32_t len = 0;
    while (txt[len] && txt[len] != '\n') len++;
    draw_text_wrap2(cv, &FONT_MD, 90, 550, 616, 28, txt, len, COL_V6_TITLE_MOD, COL_V6_HELP_BG);
}

/* Harmonized v6.2 [DISP] Spotlight Help Card (876x480px @ x=12..888, y=68..548):
 * Uses the exact same x=444 axis & FONT_LG right control cell + 5px micro-rail! */
static __attribute__((noinline)) void draw_disp_info_card(const Canvas *cv, volatile OsdCtrl *c, uint32_t tab, uint32_t row, const UiStrings *s) {
    uint32_t item_id = flat_item_id(tab, row);
    uint32_t src_tab = item_native_tab(item_id);
    uint32_t acc     = TAB_ACCENTS[src_tab];
    const ItemText *it = &s->items[item_id];
    int is_fr = (get_lang_idx(c) == LANG_FR);

    char vtmp[28];
    ItemView iv;
    query_item_view(item_id, c, s, vtmp, &iv);

    int32_t cx = 12, cy = 68, cw = 876, ch = 480;
    fill_rect(cv, cx + 1, cy + 92, cw - 2, ch - 93, COL_V6_TILE_BG);
    fill_rect(cv, cx + 1, cy + 3,  cw - 2, 88,      COL_V6_HDR);
    draw_box(cv, cx, cy, cw, ch, 1, COL_V6_BORDER);
    fill_rect(cv, cx, cy, cw, 3, acc);
    fill_rect(cv, cx + 1, cy + 91, cw - 2, 1, COL_V6_HDR_BD);

    char sub[56];
    int sp = 0;
    const char *cat = tab_short_label(s, src_tab);
    for (int i = 0; cat[i]; i++) sub[sp++] = cat[i];
    sub[sp++] = ' '; sub[sp++] = '\x8B'; sub[sp++] = ' ';
    for (int i = 0; s->help_sub[i] && sp < 54; i++) sub[sp++] = s->help_sub[i];
    sub[sp] = '\0';
    draw_text(cv, &FONT_SM, cx + 20, cy + 24, sub, acc, COL_V6_HDR);
    draw_text_clip(cv, &FONT_LG, cx + 20, cy + 60, 434, it->title, COL_WHITE, COL_V6_HDR);

    /* Harmonized Right Control Cell aligned to exact Cockpit axis x = 444..887 */
    fill_rect(cv, 444, cy + 3, 1, 88, COL_V6_COL_RULE);
    draw_v61_control_cell(cv, 445, cy + 12, 432, 68, &iv, 1, acc, COL_V6_HDR, 1);

    /* Split static it->info into up to 4 lines */
    const char *ln_ptr[4] = { 0, 0, 0, 0 };
    int32_t     ln_len[4] = { 0, 0, 0, 0 };
    int         ln_cnt    = 0;
    const char *p = it->info;
    while (*p && ln_cnt < 4) {
        const char *eol = p;
        while (*eol && *eol != '\n') eol++;
        ln_ptr[ln_cnt] = p;
        ln_len[ln_cnt] = (int32_t)(eol - p);
        ln_cnt++;
        p = (*eol == '\n') ? (eol + 1) : eol;
    }

    /* --- HERO BLOCK 1: ACTIVE-OPTION SPOTLIGHT CARD --- */
    const char *dyn = get_active_option_help(item_id, c, &iv, is_fr);
    int32_t sy = cy + 104;
    int32_t sh = 132;
    uint32_t hero_bg = COL_V6_TILE_SEL;
    fill_rect(cv, cx + 16, sy, cw - 32, sh, hero_bg);
    draw_box(cv, cx + 16, sy, cw - 32, sh, 1, acc);
    fill_rect(cv, cx + 16, sy, 4, sh, acc);

    char badge[44];
    int bp = 0;
    const char *b_pfx = is_fr ? "ACTIF : " : "ACTIVE: ";
    for (int i = 0; b_pfx[i]; i++) badge[bp++] = b_pfx[i];
    for (int i = 0; iv.val_str && iv.val_str[i] && bp < 42; i++) badge[bp++] = iv.val_str[i];
    badge[bp] = '\0';
    int32_t bw = text_w(&FONT_SM, badge) + 20;
    if (bw > cw - 80) bw = cw - 80;
    fill_rect(cv, cx + 32, sy + 12, bw, 26, acc);
    draw_text_clip(cv, &FONT_SM, cx + 42, sy + 25, cx + 32 + bw - 8, badge, COL_BG_PURE, acc);

    const char *hero_txt = dyn ? dyn : (ln_cnt > 0 ? ln_ptr[0] : "");
    int32_t hero_len = dyn ? str_len(dyn) : (ln_cnt > 0 ? ln_len[0] : 0);
    draw_text_wrap2(cv, &FONT_MD, cx + 34, sy + 85, cw - 68, 32, hero_txt, hero_len, COL_WHITE, hero_bg);

    /* --- BLOCK 2: OVERVIEW / PRINCIPLE CARD --- */
    int32_t oy = sy + sh + 12;
    int32_t oh = 110;
    fill_rect(cv, cx + 16, oy, cw - 32, oh, COL_V6_BG);
    draw_box(cv, cx + 16, oy, cw - 32, oh, 1, COL_V6_BORDER);
    fill_rect(cv, cx + 16, oy, 4, oh, COL_STEEL);
    draw_text(cv, &FONT_SM, cx + 34, oy + 20, is_fr ? "PRINCIPE" : "OVERVIEW", COL_MUTED, COL_V6_BG);
    int ov_idx = (dyn != 0 || ln_cnt <= 1) ? 0 : 1;
    if (ov_idx < ln_cnt) {
        draw_text_wrap2(cv, &FONT_MD, cx + 34, oy + 68, cw - 68, 30,
                        ln_ptr[ov_idx], ln_len[ov_idx], COL_TEXT, COL_V6_BG);
    }

    /* --- BLOCK 3: TIP / SHORTCUT BAR --- */
    int32_t ty = oy + oh + 12;
    int32_t th = 96;
    fill_rect(cv, cx + 16, ty, cw - 32, th, COL_V6_HDR);
    draw_box(cv, cx + 16, ty, cw - 32, th, 1, COL_V6_BORDER);
    fill_rect(cv, cx + 16, ty, 4, th, acc);
    draw_text(cv, &FONT_SM, cx + 34, ty + 18, is_fr ? "ASTUCE / RACCOURCI" : "TIP / SHORTCUT", acc, COL_V6_HDR);
    int tip_idx = (ln_cnt >= 2) ? (ln_cnt - 1) : 0;
    if (tip_idx < ln_cnt) {
        draw_text_wrap2(cv, &FONT_SM, cx + 34, ty + 59, cw - 68, 24,
                        ln_ptr[tip_idx], ln_len[tip_idx], COL_TEXT, COL_V6_HDR);
    }
}

static void draw_menu_content(const Canvas *cv, volatile OsdCtrl *c, uint32_t tab, uint32_t row,
                              const UiStrings *s, uint32_t prev_row, int force_all) {
    uint32_t acc  = TAB_ACCENTS[tab];
    uint32_t rcnt = tab_row_count(tab);
    int info_open = (c->flags & FLAG_INFO_OPEN) != 0u;

    if (rcnt == 0u) {
        fill_rect(cv, 12, 68, 876, 432, COL_V6_BG);
        fill_rect(cv, 100, 196, 700, 176, COL_V6_TILE_BG);
        draw_box(cv, 100, 196, 700, 176, 1, COL_V6_BORDER);
        fill_rect(cv, 100, 196, 700, 3, acc);
        draw_star_icon(cv, 450, 236, 1, acc, COL_V6_TILE_BG);
        int is_fr = (get_lang_idx(c) == LANG_FR);
        draw_text_mid(cv, &FONT_LG, 450, 284,
                      is_fr ? "Aucun favori " G_e_ac "pingl" G_e_ac : "No pinned favorites yet",
                      COL_WHITE, COL_V6_TILE_BG);
        draw_text_mid(cv, &FONT_MD, 450, 332,
                      is_fr ? "Touchez l'" G_e_ac "toile ou maintenez SET (0,5s)."
                            : "Tap star gutter or hold SET (0.5s) to pin.",
                      COL_MUTED, COL_V6_TILE_BG);
        draw_menu_help_strip(cv, c, tab, 0u, s);
        c->last_info_open = 0u;
        c->last_menu_row  = 0u;
        return;
    }
    if (info_open) {
        draw_disp_info_card(cv, c, tab, (row < rcnt) ? row : 0u, s);
        c->last_info_open = 1u;
        c->last_menu_row  = row;
        return;
    }

    uint32_t eff_row = (row < rcnt) ? row : 0u;
    volatile OsdHist *hh = get_hist();
    uint32_t sc = sync_menu_scroll(hh, tab, eff_row, rcnt);
    int surgical = (!force_all) && (c->last_info_open == 0u);

    if (tab == TAB_FAV) {
        /* 2x4 Cockpit Tile Grid (432x99px, strict 12px margins & gaps, per-domain mineral color) */
        uint32_t p_start = sc * 8u;
        uint32_t p_end   = (p_start + 8u < rcnt) ? (p_start + 8u) : rcnt;
        for (uint32_t r = p_start; r < p_end; r++) {
            if (surgical && r != row && r != prev_row) continue;
            uint32_t slot = r - p_start;
            uint32_t col  = slot & 1u;
            uint32_t rrow = slot >> 1;
            int32_t tx = 12 + (int32_t)(col * 444u);
            int32_t ty = 68 + (int32_t)(rrow * 111u);
            uint32_t iid = flat_item_id(tab, r);
            char vtmp[28];
            ItemView iv;
            query_item_view(iid, c, s, vtmp, &iv);
            draw_cockpit_tile(cv, tx, ty, iid, s, &iv, (r == row));
        }
        if (!surgical && (p_end - p_start) < 8u) {
            for (uint32_t slot = (p_end - p_start); slot < 8u; slot++) {
                uint32_t col  = slot & 1u;
                uint32_t rrow = slot >> 1;
                fill_rect(cv, 12 + (int32_t)(col * 444u), 68 + (int32_t)(rrow * 111u), 432, 99, COL_V6_BG);
            }
        }
    } else {
        /* Unified 72px Framed Table across ALL 5 list tabs (6x72=432px, or Audio 4x72=288px + 12 + 132 VU) */
        int32_t rh       = 72;
        uint32_t max_vis = (tab == 3u) ? 4u : 6u;
        int scrollable   = (rcnt > max_vis);
        uint32_t p_start = sc;
        uint32_t p_end   = (p_start + max_vis < rcnt) ? (p_start + max_vis) : rcnt;
        int32_t tbl_bot  = (tab == 3u) ? 355 : 499;

        for (uint32_t r = p_start; r < p_end; r++) {
            if (surgical && r != row && r != prev_row) continue;
            uint32_t slot = r - p_start;
            int32_t y_top = (slot == 0u) ? 69 : (68 + (int32_t)(slot * (uint32_t)rh));
            int32_t y_bot = (slot + 1u == max_vis) ? tbl_bot : (68 + (int32_t)((slot + 1u) * (uint32_t)rh) - 1);
            int draw_div  = (slot + 1u < max_vis);
            uint32_t iid  = flat_item_id(tab, r);
            char vtmp[28];
            ItemView iv;
            query_item_view(iid, c, s, vtmp, &iv);
            draw_card_row(cv, y_top, y_bot, draw_div, scrollable,
                          iid, s->items[iid].title, &iv, (r == row), acc);
        }
        if (!surgical && (p_end - p_start) < max_vis) {
            for (uint32_t slot = (p_end - p_start); slot < max_vis; slot++) {
                int32_t y_top = (slot == 0u) ? 69 : (68 + (int32_t)(slot * (uint32_t)rh));
                int32_t y_bot = (slot + 1u == max_vis) ? tbl_bot : (68 + (int32_t)((slot + 1u) * (uint32_t)rh) - 1);
                fill_rect(cv, 13, y_top, 431, y_bot - y_top, COL_V6_TBL_EMPTY);
                fill_rect(cv, 444, y_top, 1, y_bot - y_top, COL_V6_COL_RULE);
                fill_rect(cv, 445, y_top, scrollable ? 435 : 442, y_bot - y_top, COL_V6_TBL_EMPTY);
                if (slot + 1u < max_vis) fill_rect(cv, 13, y_bot, scrollable ? 867 : 874, 1, COL_V6_HAIRLINE);
            }
        }
        if (tab == 3u) {
            draw_audio_tab_vu(cv, c, s, force_all ? 1 : 0);
        }
    }

    draw_menu_help_strip(cv, c, tab, eff_row, s);
    c->last_info_open = 0u;
    c->last_menu_row  = row;
}

/* -------------------------------------------------------------------------
 * Compact 104px Clean Live-Preview Strip (82.7% Naked LiveView, FONT_LG Harmonized Cell!)
 * ------------------------------------------------------------------------- */
static int is_item_live_previewable(uint32_t item_id) {
    switch (item_id) {
        case ITEM_SENSOR_FMT:
        case ITEM_DUAL_ISO:
        case ITEM_LUMINANCE:
        case ITEM_FILM_STYLE:
        case ITEM_WB_MODE:
        case ITEM_CONTRAST:
        case ITEM_SHARPNESS:
        case ITEM_NR:
        case ITEM_ISP_ORGANIC:
        case ITEM_SATURATION:
        case ITEM_VLOG_ASSIST:
        case ITEM_CROPMASK:
        case ITEM_FALSE_COLOR:
        case ITEM_WAVEFORM:
        case ITEM_PEAKING:
        case ITEM_ZEBRA:
        case ITEM_CONST_PREV:
        case ITEM_LV_BOOST:
            return 1;
        default:
            return 0;
    }
}

static void draw_live_preview_strip(const Canvas *cv, volatile OsdCtrl *c, uint32_t tab,
                                    uint32_t item_id, const UiStrings *s) {
    (void)tab;
    int32_t by   = cv->h - PREV_STRIP_H;
    uint32_t acc = TAB_ACCENTS[item_native_tab(item_id)];
    char vtmp[28];
    ItemView iv;
    query_item_view(item_id, c, s, vtmp, &iv);

    uint32_t sbg = COL_PREV_STRIP_BG;
    fill_rect(cv, 0, by, cv->w, 2, acc);
    fill_rect(cv, 0, by + 2, cv->w, 66, sbg);

    int32_t cy = by + 35;
    draw_text_hud_clip(cv, &FONT_LG, 16, cy - 1, 436, s->items[item_id].title, COL_WHITE);
    /* Harmonized v6.2 FONT_LG right control cell aligned to exact axis x=445..888 */
    draw_v61_control_cell(cv, 445, by + 4, 443, 62, &iv, 1, acc, COL_V6_VAL_SEL, 1);

    const char *pkeys[4];
    for (int i = 0; i < 3; i++) pkeys[i] = s->prev_keys[i];
    pkeys[3] = get_exit_keycap(c);
    draw_centered_footer_bg(cv, by + 68, 36, pkeys, s->prev_labs, 4, COL_PREV_FOOT_BG, 1);
}

/* -------------------------------------------------------------------------
 * Zero-Flicker State Hash & Render Engine
 * ------------------------------------------------------------------------- */
static uint32_t compute_menu_state(volatile OsdCtrl *c) {
    uint32_t h = (c->flags & 0x3FFFu) ^ (c->cropmask << 13) ^ (c->menu_cursor * 2654435761u);
    h ^= ((uint32_t)c->hud_lcd_prof << 2) ^ ((uint32_t)c->hud_evf_prof << 8) ^ ((uint32_t)c->last_lcdevf << 30);
    h ^= ((uint32_t)c->trig_mode * 2246822519u);
    h ^= ((uint32_t)c->spot_ire * 40503u);
    h ^= ((uint32_t)c->active_film_bank * 73856093u) ^ ((uint32_t)c->false_color_mode << 6);
    h ^= ((uint32_t)c->waveform_mode * 19349663u);
    h ^= ((uint32_t)c->sd_lut_slot << 12) ^ ((uint32_t)c->sd_status << 18) ^ ((c->status_timer > 0u) ? 0x55AAu : 0u);
    h ^= ((uint32_t)is_wifi_active()) << 29;
    h ^= ((uint32_t)(*(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO)) << 3;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_DUAL_ISO))     << 7;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_SS_GAIN))      << 9;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_LUMINANCE))    << 11;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_SILENT_MODE))  << 14;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_PHOTO_STYLE_CUR))  << 16;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_ISP_CONTRAST))     << 20;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_ISP_SHARPNESS))    << 24;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_ISP_NR))           << 28;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_ISP_SATURATION))   * 2246822519u;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_VLOG_ASSIST))  << 5;
    h ^= (((*(volatile uint32_t *)ADDR_EEP_CUST_BITS) >> 26) & 7u) << 17;
    h ^= ((*(volatile uint32_t *)ADDR_EEP_CONST_PREVIEW) >> 31)    << 19;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_ZEBRA))        << 21;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_MONO_LV))      << 23;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_LV_BOOST))     << 25;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_XLR_SETTING))  << 27;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_MIC_GAIN))     * 3266489917u;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_WIND_CUT))     << 2;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_HP_VOL))       << 10;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_AUDIO_MON))    << 15;
    h ^= ((uint32_t)read_live_wb_mode())                           * 83492791u;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_AF_MODE))          * 2971215073u;
    h ^= ((uint32_t)(*(volatile uint8_t  *)ADDR_EEP_PEAK_LVL))     << 4;
    h ^= get_isp_organic_mode()                                    * 1597334677u;
    h ^= ((uint32_t)c->hires_burst_mode)                           * 2246822519u;
    h ^= ((uint32_t)c->raw_video_mode)                             * 3266489917u;
    h ^= ((uint32_t)(*(volatile uint8_t *)ADDR_STILL_QUAL))        << 1;
    h ^= ((uint32_t)((uint16_t (*)(uint32_t))FN_GET_MOVIE_QUAL)(0u)) * 40503u;
    h ^= ((uint32_t)(*(volatile uint8_t *)ADDR_RAM_A4K_MODE)) * 65521u;
    h ^= ((uint32_t)is_creative_video_mode() << 31)
       ^ ((uint32_t)(*(volatile uint8_t *)ADDR_PIPE_MODE) * 65537u)
       ^ ((uint32_t)(*(volatile uint8_t *)ADDR_EXP_MODE) << 8)
       ^ ((uint32_t)(read_sensor_temp_c() + 1000) * 1597334677u);
    volatile OsdHist *hh = get_hist();
    h ^= hh->fav_lo ^ (hh->fav_hi * 2654435761u)
       ^ ((hh->fav_toast_timer > 0u) ? (0xA5000000u ^ ((uint32_t)hh->fav_toast_added << 20)) : 0u);
    if (!is_creative_video_mode()) {
        uint32_t drive_fast = (((*(volatile uint32_t *)ADDR_DRIVE_STATE_W) >> 4) & 0xFu) == 0u ? 1u : 0u;
        h ^= ((uint32_t)c->hires_burst_mode * 2654435761u)
           ^ ((uint32_t)hh->sr_state << 11)
           ^ ((uint32_t)hh->sr_target << 15)
           ^ ((hh->sr_state != 0u) ? (hires_shots_taken(hh) * 40503u) : 0u)
           ^ ((hh->sr_toast_timer > 0u) ? (0x3C000000u ^ ((uint32_t)hh->sr_toast_ok << 8) ^ hh->sr_saved_rate) : 0u)
           ^ (drive_fast << 29);
    }
    return h;
}

static int render_osd_inner(volatile OsdCtrl *c, const Canvas *cv, uint32_t fb, uint16_t scr,
                            int force_full, int from_flip) {
    int is_any_lv = is_any_shooting_screen(scr);
    int is_vid_lv = is_video_liveview_screen(scr);
    int is_rec    = is_movie_recording();

    if ((c->flags & FLAG_MENU_OPEN) && (scr < 0x1000u || scr >= 0x3000u)) {
        c->flags &= ~(FLAG_MENU_OPEN | FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
    }

    if (c->flags & FLAG_MENU_OPEN) {
        volatile OsdHist *hh = get_hist();
        uint32_t tab = (c->menu_cursor >> 16);
        if (tab >= NUM_TABS) tab = 0u;
        uint32_t rcnt = tab_row_count(tab);
        uint32_t row = (c->menu_cursor & 0xFFFFu);
        int tab_focused = (row == TAB_BAR_ROW);
        if (!tab_focused && (rcnt == 0u || row >= rcnt)) row = 0u;
        uint32_t eff_row = tab_focused ? 0u : row;
        uint32_t iid = (rcnt > 0u) ? flat_item_id(tab, eff_row) : ITEM_SENSOR_FMT;
        uint32_t lang = get_lang_idx(c);
        const UiStrings *s = &UI_LANGS[lang];
        uint32_t st_hash = compute_menu_state(c);
        uint32_t sc = sync_menu_scroll(hh, tab, eff_row, rcnt);
        int info_open = (rcnt > 0u) && ((c->flags & FLAG_INFO_OPEN) != 0u);
        int is_prev = (rcnt > 0u) && (!tab_focused) && ((c->flags & FLAG_LIVE_PREVIEW) != 0u) && !info_open
                   && is_item_live_previewable(iid);
        uint32_t toast_k = (hh->fav_toast_timer > 0u) ? ((uint32_t)hh->fav_toast_added + 1u) : 0u;
        uint32_t mode_key = (tab & 7u)
                          | (tab_focused ? (1u << 3) : 0u)
                          | (is_prev ? (1u << 4) : 0u)
                          | (info_open ? (1u << 5) : 0u)
                          | ((lang & 7u) << 6)
                          | (((uint32_t)c->trig_mode & 3u) << 9)
                          | ((sc & 0xFu) << 11)
                          | (is_prev ? ((iid & 0x3Fu) << 15) : 0u)
                          | ((toast_k & 3u) << 21)
                          | (is_creative_video_mode() ? (1u << 30) : 0u);

        c->last_hud_fb = 0u; /* Force fresh HUD chrome when returning to LiveView */

        if (is_prev) {
            int fc_on = is_fc_overlay_mode(c->false_color_mode);
            int wf_on = (c->waveform_mode != WF_OFF && c->waveform_mode < WF_COUNT);
            volatile uint32_t *sent_tl = (volatile uint32_t *)(cv->base + 16 * cv->stride) + 4;
            volatile uint32_t *sent_tr = (volatile uint32_t *)(cv->base + 16 * cv->stride) + (cv->w - 20);
            int stock_bleed = (!fc_on && c->cropmask != MASK_239_BLACK && c->cropmask != MASK_XPAN_65_24
                               && c->cropmask != MASK_185_FLAT)
                           && (*sent_tl != PREV_CLEAR_SENTINEL || *sent_tr != PREV_CLEAR_SENTINEL);

            int need_base = from_flip || force_full || fb != c->last_menu_fb || mode_key != c->last_menu_tab
                         || st_hash != c->last_menu_state || stock_bleed;
            if (need_base || fc_on || wf_on) {
                /* Only wipe preview viewport when False Color is NOT overwriting it in-place AND
                 * base state changed (never wipe before FC/WF ticks on live front-buffer -> ZERO strobe!) */
                if (!fc_on && need_base) {
                    fill_rect(cv, 0, 0, cv->w, cv->h - PREV_STRIP_H, 0x00000000u);
                }
                if (fc_on || wf_on) {
                    LiveYPlane ypl;
                    if (get_live_pic_plane(&ypl)) {
                        LiveHd10Plane hd;
                        (void)prepare_hd10_luma(&ypl, &hd);
                        if (fc_on) draw_false_color_overlay(cv, c, &ypl, &hd, 0, cv->h - PREV_STRIP_H);
                        if (wf_on) draw_waveform_overlay(cv, c, &ypl, &hd, 0, cv->h - PREV_STRIP_H);
                        c->fc_dirty = 2u;
                    }
                }
                if (c->cropmask != MASK_OFF && (is_any_lv || is_rec || iid == ITEM_CROPMASK)) {
                    draw_cropmasks(cv, c->cropmask);
                }
                if (!fc_on && c->cropmask != MASK_239_BLACK && c->cropmask != MASK_XPAN_65_24
                    && c->cropmask != MASK_185_FLAT) {
                    *sent_tl = PREV_CLEAR_SENTINEL;
                    *sent_tr = PREV_CLEAR_SENTINEL;
                }
                if (need_base) {
                    draw_live_preview_strip(cv, c, tab, iid, s);
                }
                c->last_menu_fb = fb;
                c->last_menu_tab = mode_key;
                c->last_menu_state = st_hash;
                c->clear_pending_fb = fb;
                return 1;
            }
            return 0;
        } else {
            c->clear_pending_fb = 0u;
            int need_full = force_full || (fb != c->last_menu_fb) || (mode_key != c->last_menu_tab);
            if (need_full) {
                draw_menu_chrome(cv, c, tab, tab_focused, s);
                draw_menu_content(cv, c, tab, row, s, 0xFFFEu, 1);
                c->last_menu_fb = fb;
                c->last_menu_tab = mode_key;
                c->last_menu_state = st_hash;
                return 1;
            } else if (st_hash != c->last_menu_state) {
                /* Surgical 2-card diff redraw (~1 ms = zero flicker even on front buffer!) */
                int closing_info = (c->last_info_open != 0u) && !(c->flags & FLAG_INFO_OPEN);
                if (closing_info) {
                    draw_menu_chrome(cv, c, tab, tab_focused, s);
                } else {
                    draw_menu_hdr_right(cv, c, tab, info_open, s, 1);
                }
                draw_menu_content(cv, c, tab, row, s, c->last_menu_row, closing_info ? 1 : 0);
                c->last_menu_state = st_hash;
                return 1;
            } else if (tab == 3u && !(c->flags & FLAG_INFO_OPEN)) {
                /* Zero-flicker in-place VU segment update only (zero box erase!) */
                draw_audio_tab_vu(cv, c, s, 0);
                return 1;
            }
            return 0;
        }
    } else {
        int raw_rec_now = (RAW_REC_PTR->magic == RAW_REC_MAGIC) && (RAW_REC_PTR->ui_state == RAW_ST_RECORDING);
        int stealth_on = ((is_rec || raw_rec_now) && (c->flags & FLAG_STEALTH_REC) && (scr < 0x3000u));
        if (stealth_on) {
            if (force_full || fb != c->last_menu_fb || c->last_menu_tab != 0xFEu
                || ((volatile uint32_t *)cv->base)[0] != RGBA(0x00, 0x00, 0x00, 0xFF)) {
                fill_rect(cv, 0, 0, cv->w, cv->h, RGBA(0x00, 0x00, 0x00, 0xFF));
                c->last_menu_fb = fb;
                c->last_menu_tab = 0xFEu;
                return 1;
            }
            return 0;
        }
        int just_closed = 0;
        int drew = 0;
        if (c->last_menu_fb != 0u) {
            if (!from_flip && (is_any_lv || is_rec)) {
                fill_rect(cv, 0, 0, cv->w, cv->h, 0x00000000u);
                c->clear_pending_fb = fb;
                drew = 1;
            } else {
                c->clear_pending_fb = 0u;
            }
            c->last_menu_fb = 0u;
            c->last_menu_tab = 0xFFu;
            c->last_menu_row = 0xFFFEu;
            c->last_info_open = 0u;
            c->last_hud_fb = 0u;
            c->rec_border_fb = 0u;
            c->rec_clear_fb = 0u;
            just_closed = 1;
        } else if (c->clear_pending_fb != 0u && c->clear_pending_fb != fb) {
            if (!from_flip && (is_any_lv || is_rec)) {
                fill_rect(cv, 0, 0, cv->w, cv->h, 0x00000000u);
                drew = 1;
            }
            c->clear_pending_fb = 0u;
            c->last_hud_fb = 0u;
            just_closed = 1;
        }

        int opaque   = is_opaque_stock_screen(cv);
        int pic_vis  = is_vou0_pic_visible();
        int rec_ok   = is_rec && (*(volatile uint8_t *)ADDR_PLAYBACK_SUBSTATE != 2u)
                    && (scr >= 0x1000u && scr < 0x3000u) && !opaque;
        int live_ok  = rec_ok || (is_any_lv && pic_vis && !opaque);
        if (live_ok && (is_vid_lv || is_rec)) {
            const UiStrings *s = &UI_LANGS[get_lang_idx(c)];
            if (draw_liveview_overlays(cv, c, s, fb, is_rec, force_full || just_closed, from_flip)) {
                drew = 1;
            }
        } else if (live_ok) {
            volatile OsdHist *hh = get_hist();
            int sr_active = (hh->sr_state == 1u || hh->sr_state == 2u || hh->sr_state == 4u);
            int hr_need = sr_active || (hh->sr_toast_timer > 0u) || (c->hires_burst_mode != HIRES_OFF);
            if (c->cropmask != MASK_OFF || hr_need) {
                uint32_t drive_fast = (((*(volatile uint32_t *)ADDR_DRIVE_STATE_W) >> 4) & 0xFu) == 0u ? 1u : 0u;
                uint32_t phash = (c->cropmask << 16)
                               ^ ((uint32_t)(*(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO))
                               ^ ((uint32_t)c->hires_burst_mode * 2654435761u)
                               ^ ((uint32_t)hh->sr_state << 11)
                               ^ ((uint32_t)hh->sr_target << 15)
                               ^ ((hh->sr_state != 0u) ? (hires_shots_taken(hh) * 40503u) : 0u)
                               ^ ((hh->sr_toast_timer > 0u) ? (0x3C000000u ^ ((uint32_t)hh->sr_toast_ok << 8) ^ hh->sr_saved_rate) : 0u)
                               ^ (drive_fast << 29)
                               ^ 0x50484F54u;
                if (from_flip || force_full || just_closed || fb != c->last_hud_fb || phash != c->last_hud_hash) {
                    if (c->cropmask != MASK_OFF) draw_cropmasks(cv, c->cropmask);
                    if (hr_need) {
                        draw_hires_photo_pill(cv, c, hh, from_flip);
                    } else if (!from_flip) {
                        fill_rect(cv, 12, 52, 196, 36, 0x00000000u);
                    }
                    c->last_hud_fb = fb;
                    c->last_hud_hash = phash;
                    drew = 1;
                }
            } else {
                if (!from_flip && c->last_hud_fb == fb) {
                    fill_rect(cv, 12, 52, 196, 36, 0x00000000u);
                    drew = 1;
                }
                c->last_hud_fb   = 0u;
                c->last_hud_hash = 0u;
                c->fc_dirty      = 0u;
            }
        } else {
            /* Left LiveView or entered LUMIX shutdown/opaque screen: never paint overlays; if we
             * still own an unflipped transparent front-buffer, wipe our stale marker cleanly. */
            if (!from_flip && c->last_hud_fb == fb && (!opaque || c->fc_dirty > 0u)) {
                fill_rect(cv, 0, 0, cv->w, cv->h, 0x00000000u);
                drew = 1;
            }
            c->last_hud_fb   = 0u;
            c->last_hud_hash = 0u;
            c->fc_dirty      = 0u;
        }
        return drew;
    }
}

/* CPSR-preserving, IRQ-safe ARMv7 Cortex-A9 L1 D-cache clean by MVA (true 32B L1 cache line stride).
 * NEVER calls ROM 0x06395B8A (whose Thumb-2 `mrs r0, apsr` + `bic #128` unmasked IRQs mid-spinlock!). */
static void clean_dcache_fb(uint32_t fb, uint32_t w, uint32_t h, uint32_t st) {
    uint32_t row_bytes = (w << 2);
    __asm__ volatile("dmb sy" ::: "memory");
    for (uint32_t y = 0u; y < h; y++) {
        uint32_t start = (fb + y * st) & ~31u;
        uint32_t end   = (fb + y * st + row_bytes + 31u) & ~31u;
        for (uint32_t va = start; va < end; va += 32u) {
            __asm__ volatile("mcr p15, 0, %0, c7, c10, 1" :: "r"(va) : "memory");
        }
    }
    __asm__ volatile("dsb sy" ::: "memory");
}

static void render_osd_to(volatile OsdCtrl *c, uint32_t fb, uint32_t w, uint32_t h, uint32_t st, int force_full, int from_flip) {
    if (fb < 0x0A000000u || fb >= 0x10000000u || w < 320u || w > 1920u || h < 200u || h > 1200u || st < (w << 2)) {
        return;
    }

    uint16_t scr = *(volatile uint16_t *)ADDR_UI_SCREEN_ID;
    int menu_open = (c->flags & FLAG_MENU_OPEN) != 0u;
    if (scr != (uint16_t)c->last_ui_screen) {
        c->last_ui_screen = scr;
        if (!from_flip && !menu_open && c->last_hud_fb == fb && !is_movie_recording()
            && (scr < 0x1000u || scr >= 0x3000u || !is_vou0_pic_visible())) {
            Canvas cv_clr;
            cv_clr.base   = (uint8_t *)(fb | 0x80000000u);
            cv_clr.w      = (int32_t)w;
            cv_clr.h      = (int32_t)h;
            cv_clr.stride = (int32_t)st;
            if (!is_opaque_stock_screen(&cv_clr) || c->fc_dirty > 0u) {
                fill_rect(&cv_clr, 0, 0, cv_clr.w, cv_clr.h, 0x00000000u);
            }
        }
        c->last_hud_fb = 0u;
        c->fc_dirty    = 0u;
        if (menu_open && (scr < 0x1000u || scr >= 0x3000u)) {
            c->flags &= ~(FLAG_MENU_OPEN | FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
            c->last_menu_fb = 0u;
            c->clear_pending_fb = 0u;
            c->ui_settle = 12u;
            return;
        }
        if (!menu_open) {
            c->ui_settle = 12u;
            return;
        }
        /* While Yi Peng menu is open (0x1000..0x2FFF), NEVER skip painting during ISP commits -> ZERO strobe! */
    }
    if (!menu_open && c->ui_settle > 0u) {
        if (from_flip) c->ui_settle--;
        return;
    }

    /* Zero-touch fast path: when menu/HUD/cropmask/scopes/stealth are all OFF and no clear is pending,
     * touch ZERO framebuffer bytes and execute ZERO cache instructions! */
    int scopes_on = (is_fc_overlay_mode(c->false_color_mode)
                     || (c->waveform_mode != WF_OFF && c->waveform_mode < WF_COUNT));
    int raw_hud_on = (c->raw_video_mode != RAW_MODE_OFF) || is_raw_rec_active()
                  || (RAW_REC_PTR->magic == RAW_REC_MAGIC && RAW_REC_PTR->toast_timer > 0u);
    if (!menu_open && c->last_menu_fb == 0u && c->clear_pending_fb == 0u
        && !(c->flags & FLAG_STEALTH_REC) && c->cropmask == MASK_OFF
        && !scopes_on && c->fc_dirty == 0u && !raw_hud_on) {
        uint8_t prof = (c->last_lcdevf != 0u) ? c->hud_evf_prof : c->hud_lcd_prof;
        if (prof == HUD_PROF_OFF && c->last_hud_prof == HUD_PROF_OFF) {
            return;
        }
    }

    /* Always render through the uncached 0x80000000 DRAM alias so external PL310 L2 & Cortex-A9 L1
     * never hold dirty sub-lines over VOU0 DMA (eliminates "griffées" glyph scratches immediately,
     * including on live --ram-hotswap without reboot). */
    (void)clean_dcache_fb;
    Canvas cv;
    cv.base   = (uint8_t *)(fb | 0x80000000u);
    cv.w      = (int32_t)w;
    cv.h      = (int32_t)h;
    cv.stride = (int32_t)st;

    (void)render_osd_inner(c, &cv, fb, scr, force_full, from_flip);
}

/* -------------------------------------------------------------------------
 * Hook #1: AVIO_PLANE_SetGfxDisplaySource (0x062DE8C8 — Cold Mode Setup)
 *   Records display geometry only; never stalls or touches pixels mid-transition.
 * ------------------------------------------------------------------------- */
void osd_gfx_hook_impl(uint32_t *fb_addr_ptr) {
    GfxSrc *src = (GfxSrc *)((uintptr_t)fb_addr_ptr - 8u);
    uint32_t addr = *fb_addr_ptr;
    uint32_t clean_fb = addr & 0x7FFFFFFFu;

    if (src->output == 0u && src->width >= 640u && src->height >= 400u) {
        volatile OsdCtrl *c = get_ctrl();
        c->last_output    = src->output;
        c->last_selPlane  = src->selPlane;
        c->last_fb_addr   = clean_fb;
        c->last_stride    = src->stride;
        c->last_x         = src->x;
        c->last_y         = src->y;
        c->last_w         = src->width;
        c->last_h         = src->height;
        c->last_lcdevf    = src->lcdevf;
        c->last_hud_fb    = 0u;
        c->last_menu_fb   = 0u;
    }

    if (addr >= 0x80000000u) {
        *fb_addr_ptr = clean_fb;
    }
}

/* -------------------------------------------------------------------------
 * Hook #3: AVIO_PLANE_ChangeGfxDisplayAddress (0x062DE844 — legacy flip)
 * ------------------------------------------------------------------------- */
void osd_flip_hook_impl(uint32_t *fb_addr_ptr, uint32_t output, uint32_t selPlane) {
    uint32_t addr = *fb_addr_ptr;
    uint32_t clean_fb = addr & 0x7FFFFFFFu;

    if (output == 0u && selPlane == 6u) {
        volatile OsdCtrl *c = get_ctrl();
        uint32_t w  = *(volatile uint32_t *)ADDR_VOU0_GFX_W;
        uint32_t h  = *(volatile uint32_t *)ADDR_VOU0_GFX_H;
        uint32_t st = *(volatile uint32_t *)ADDR_VOU0_GFX_STRIDE;
        if (st < 2560u || st > 8192u) st = c->last_stride ? c->last_stride : 5120u;
        if (w < 640u || w > 1920u) w = c->last_w ? c->last_w : 900u;
        if (h < 400u || h > 1200u) h = c->last_h ? c->last_h : 600u;
        c->frame_cnt++;
        c->last_output    = output;
        c->last_selPlane  = selPlane;
        c->last_fb_addr   = clean_fb;
        c->last_stride    = st;

        if (try_lock_flip_ctx(c)) {
            c->last_flip_tick = c->tick_cnt;
            render_osd_to(c, clean_fb, w, h, st, 1, 1);
            unlock_flip_ctx(c);
        } else {
            /* Missed off-screen flip due to Task 240 contention: 1-shot idle recovery! */
            c->last_flip_tick = c->tick_cnt - 45u;
        }
    }

    if (addr >= 0x80000000u) {
        *fb_addr_ptr = clean_fb;
    }
}

/* -------------------------------------------------------------------------
 * Hook #4: AVIO_PLANE_SetGfxDisplayParam (0x062DE63C — Fast Plane Update!)
 *   ROM struct layout (0x062DE660..0x062DE696): p[6]=width, p[7]=height!
 * ------------------------------------------------------------------------- */
void osd_param_hook_impl(uint32_t *fb_addr_ptr) {
    const volatile uint32_t *p = (const volatile uint32_t *)((uintptr_t)fb_addr_ptr - 8u);
    uint32_t addr = *fb_addr_ptr;
    uint32_t clean_fb = addr & 0x7FFFFFFFu;

    if (p[0] == 0u && p[1] == 6u && p[6] >= 640u && p[7] >= 400u) {
        volatile OsdCtrl *c = get_ctrl();
        c->last_output    = p[0];
        c->last_selPlane  = p[1];
        c->last_fb_addr   = clean_fb;
        c->last_stride    = p[3];
        c->last_w         = p[6];
        c->last_h         = p[7];
        c->last_lcdevf    = p[10];
        c->last_hud_fb    = 0u;
        c->last_menu_fb   = 0u;
        if (try_lock_flip_ctx(c)) {
            c->last_flip_tick = c->tick_cnt;
            render_osd_to(c, clean_fb, p[6], p[7], p[3], 1, 1);
            unlock_flip_ctx(c);
        } else {
            c->last_flip_tick = c->tick_cnt - 45u;
        }
    }

    if (addr >= 0x80000000u) {
        *fb_addr_ptr = clean_fb;
    }
}

/* -------------------------------------------------------------------------
 * Hook #5: AVIO_PLANE_ChangeGfxDisplayAddress2 (0x062DEBFE — REAL 30/60Hz GUI Flip!)
 *   Called by postboot1 (0x06BDCD2C) right after GE2D finishes rendering onto the
 *   off-screen back-buffer (0x0cba9800 <-> 0x0d059800) and right before VOU0 arms
 *   the hardware VSync latch ([0x081BB344] = 1). Zero tearing, zero LiveView flash!
 * ------------------------------------------------------------------------- */
void osd_flip2_hook_impl(uint32_t *fb_addr_ptr, uint32_t output, uint32_t selPlane) {
    uint32_t addr = *fb_addr_ptr;
    uint32_t clean_fb = addr & 0x7FFFFFFFu;

    if (output == 0u && selPlane == 6u) {
        volatile OsdCtrl *c = get_ctrl();
        uint32_t w  = *(volatile uint32_t *)ADDR_VOU0_GFX_W;
        uint32_t h  = *(volatile uint32_t *)ADDR_VOU0_GFX_H;
        uint32_t st = *(volatile uint32_t *)ADDR_VOU0_GFX_STRIDE;
        if (st < 2560u || st > 8192u) st = c->last_stride ? c->last_stride : 5120u;
        if (w < 640u || w > 1920u) w = c->last_w ? c->last_w : 900u;
        if (h < 400u || h > 1200u) h = c->last_h ? c->last_h : 600u;
        c->frame_cnt++;
        c->last_output    = output;
        c->last_selPlane  = selPlane;
        c->last_fb_addr   = clean_fb;
        c->last_stride    = st;

        if (try_lock_flip_ctx(c)) {
            c->last_flip_tick = c->tick_cnt;
            render_osd_to(c, clean_fb, w, h, st, 1, 1);
            unlock_flip_ctx(c);
        } else {
            /* Missed off-screen flip due to Task 240 contention: 1-shot idle recovery! */
            c->last_flip_tick = c->tick_cnt - 45u;
        }
    }

    if (addr >= 0x80000000u) {
        *fb_addr_ptr = clean_fb;
    }
}

/* -------------------------------------------------------------------------
 * 30-Item Live Hardware & Modular Setter Dispatcher (Task 240 Safe!)
 * ------------------------------------------------------------------------- */
static inline void notify_ui_refresh(void) {
    ((void (*)(void))FN_UI_REFRESH_1)();
    ((void (*)(void))FN_UI_REFRESH_2)();
}

/* Native Live Shooting Venus Engine ISP Photo Style & Tone commit (ROM 0x06444C24 / 0x06444ECC / 0x06445DAA):
 * Commits 0x08370014..0x08370026 + 3D LUT descriptors to both LiveView/Video AND Still Photo capture
 * with ZERO Playback RAW-Development ("Lancer traitem.") screen popups! */
static void set_isp_tone_param(uint32_t param_idx, uint32_t val_0_10) {
    uint32_t ui_st = *(volatile uint8_t *)ADDR_PHOTO_STYLE_UI;
    ((void (*)(uint32_t, uint32_t, uint32_t))FN_SET_PHOTO_STYLE_PARAM)(ui_st, param_idx, val_0_10);
    uint32_t exp_m = *(volatile uint8_t *)ADDR_EXP_MODE;
    *(volatile uint8_t *)ADDR_TONE_MOD_FLAG =
        (uint8_t)((uint32_t (*)(uint32_t))FN_CHECK_TONE_MOD)(exp_m);
}

static void commit_isp_style(void) {
    ((void (*)(void))FN_RECALC_SETTINGS)();
    ((void (*)(void))FN_ISP_REFRESH_NOTIFY)();
    ((void (*)(void))FN_LV_NOTIFY)();
    notify_ui_refresh();
}

static void set_isp_organic_mode(uint32_t m) {
    if (m > 2u) m = 0u;
    *(volatile uint32_t *)ADDR_G_ISP_ORGANIC_UNC = m;
    *(volatile uint32_t *)ADDR_G_ISP_ORGANIC     = m;
    clean_dcache_range(ADDR_G_ACTIVE_A4K_W, 32u);
    commit_isp_style();
}

static inline uint8_t default_vid_aspect_code(void) {
    uint32_t cfg = *(volatile uint32_t *)ADDR_G_CONFIG_FLAGS;
    /* 3:2 OG / Open Gate (0x0300 -> 3) when enabled, else 3:2 MFT (0x0200 -> 2) */
    return ((cfg != 0xFFFFFFFFu) && ((cfg & (1u << 5)) != 0u)) ? 3u : 2u;
}

static inline uint8_t default_pho_aspect_code(void) {
    uint32_t cfg = *(volatile uint32_t *)ADDR_G_CONFIG_FLAGS;
    uint32_t pwh = *(volatile uint32_t *)ADDR_G_PHOTO_RAW_WH;
    int has_p_og = (pwh != 0u && pwh != 0xFFFFFFFFu && (pwh & 0xFFFFu) >= 4000u);
    if (has_p_og) {
        /* Wide 3:2 OG (4128x2752) uses 3:2 (0x0200 -> 2); 4080x2768 OG uses 4:3 (0x0100 -> 1) */
        return ((cfg != 0xFFFFFFFFu) && ((cfg & (1u << 6)) != 0u)) ? 2u : 1u;
    }
    return 2u;
}

/* Native Live Aspect Ratio setter (ROM 0x0638AC3E):
 * Updates BOTH RAM mirror (0x08373510) + EEPROM (0x05FCF0D0) + Live shooting ratio (0x0836FFE8),
 * Picture Size, remaining shots, and LiveView crop in both Video AND Still Photo modes! */
static void set_sensor_aspect_ratio(uint16_t ar) {
    uint16_t prev_ar = *(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO;
    uint32_t exp_m = *(volatile uint8_t *)ADDR_EXP_MODE;
    ((void (*)(uint32_t, uint32_t))FN_SET_ASPECT_RATIO)(exp_m, (uint32_t)ar);
    ((void (*)(void))FN_RECALC_SETTINGS)();
    /* 3:2 OG (0x0300) and 3:2 MFT (0x0200) share lv_aspect=0x021B & profile_w=3744 under --wide-open-gate:
     * lightweight FN_LV_NOTIFY (0x000CA000) skips ISP crop 0x061C3246 unless FN_QMENU_QUAL_NOTIFY(1)
     * (ROM 0x061B2F60 -> 0x061B2CE4 -> 0x000CA003) forces a full LiveView/ISP pipeline reconfigure! */
    if (is_creative_video_mode()
        && ((prev_ar == 0x0300u && ar == 0x0200u) || (prev_ar == 0x0200u && ar == 0x0300u))) {
        ((void (*)(uint32_t))FN_QMENU_QUAL_NOTIFY)(1u);
    }
    ((void (*)(void))FN_LV_NOTIFY)();
    notify_ui_refresh();
}

/* Maps 10-bit 4K/A quality codes (.MOV 0x96..0x9D, MP4-LPCM 0x45..0x4C) to Panasonic's official
 * Anamorphic (4:3) enum at 0x083736A1 / EEPROM 0x05FCF261 (ROM 0x062B7B16 & 0x062B7D0C):
 *   11/15 = 29.97p LongG/ALL-I, 12/16 = 25.00p LongG/ALL-I,
 *   13/17 = 24.00p LongG/ALL-I, 14/18 = 23.98p LongG/ALL-I (0 = non-A4K). */
static uint8_t a4k_enum_for_10b_code(uint8_t c8, uint8_t cur_a4k) {
    int is_pal_25 = (cur_a4k == 12u || cur_a4k == 16u);
    switch (c8) {
        case 0x96u: case 0x45u: return is_pal_25 ? 12u : 11u;
        case 0x97u: case 0x46u: return is_pal_25 ? 16u : 15u;
        case 0x9Cu: case 0x4Bu: return 13u;
        case 0x9Du: case 0x4Cu: return 17u;
        case 0x99u: case 0x48u: return 14u;
        case 0x9Au: case 0x49u: return 18u;
        default:                return 0u;
    }
}

/* Native Live Movie Rec Quality commit (ROM 0x06357294 + 0x063055F0..0x0630560A + 0x064402CC):
 *   1. When Anamorphic (4:3) / Open Gate 4K/A mode is active ([0x083736A1] in 11..18), updates
 *      Panasonic's master 4K/A enum via FN_SET_ANAMORPHIC_4K (0x06357294 -> [0x083736A1] +
 *      EEPROM [0x05FCF261/328] + FN_RECALC_SETTINGS) so 0x062B7E9A/0x062B7D0C never revert to 0x9D!
 *   2. Runs FN_SET_MOVIE_QUAL(nxt) + VFR flag sync + PreSync/SyncMovieRecQualPipeline(1, 1) +
 *      Q.Menu encoder dirty notify (0x061B2F60(1)) WITHOUT a trailing FN_RECALC_SETTINGS call,
 *      so both Creative Video M AND Custom Modes C1..C3 switch ALL-I 10b <-> LongG 10b live! */
static void set_live_movie_qual(uint16_t nxt_qual) {
    if (is_movie_recording()) return;
    uint8_t c8 = (uint8_t)(nxt_qual & 0xFFu);
    uint8_t cur_a4k = *(volatile uint8_t *)ADDR_RAM_A4K_MODE;
    uint8_t nxt_a4k = a4k_enum_for_10b_code(c8, cur_a4k);
    if (nxt_a4k != 0u && cur_a4k != 0u) {
        ((void (*)(uint32_t))FN_SET_ANAMORPHIC_4K)((uint32_t)nxt_a4k);
    }
    ((void (*)(uint32_t))FN_SET_MOVIE_QUAL)((uint32_t)nxt_qual);
    if (nxt_a4k != 0u) {
        *(volatile uint16_t *)ADDR_RAM_A4K_QUAL = nxt_qual;
        if (cur_a4k != 0u) {
            *(volatile uint8_t *)ADDR_RAM_A4K_MODE = nxt_a4k;
        }
    }
    ((void (*)(uint32_t))FN_CLEAR_MOVIE_VFR)((uint32_t)((nxt_qual >> 15) & 1u));
    if (((uint32_t (*)(void))FN_MOVIE_QUAL_PRESYNC)() == 0u) {
        ((void (*)(uint32_t, uint32_t))FN_MOVIE_QUAL_SYNC)(1u, 1u);
    }
    ((void (*)(uint32_t))FN_QMENU_QUAL_NOTIFY)(1u);
    notify_ui_refresh();
}

static int wrap_ring(int cur, int delta, int count) {
    int nxt = cur + delta;
    if (nxt < 0) nxt = count - 1;
    if (nxt >= count) nxt = 0;
    return nxt;
}

static int clamp_range(int cur, int delta, int lo, int hi) {
    int nxt = cur + delta;
    if (nxt < lo) nxt = lo;
    if (nxt > hi) nxt = hi;
    return nxt;
}

static void select_film_ring_entry(volatile OsdCtrl *c, int idx) {
    if (idx < 0 || idx >= FILM_RING_LEN) idx = 0;
    uint8_t st = FILM_RING[idx].style_id;
    uint8_t bk = FILM_RING[idx].bank_id;
    if (st == 6u && bk != 0xFFu) {
        route_slot27_bank(c, bk);
    }
    ((void (*)(uint32_t))FN_APPLY_PHOTO_STYLE)((uint32_t)st);
    commit_isp_style();
}

/* Direct ROM-verified White Balance Mode setter (0x0630356C..0x063035E2 + 0x0634A0F2, Wi-Fi independent) */
static void set_live_wb_mode(uint8_t wb_mode) {
    uint8_t sep_vid = *(volatile uint8_t *)ADDR_RAM_SEP_VID_WB;
    *(volatile uint8_t *)ADDR_WB_MODE = wb_mode;
    if (is_creative_video_mode() && sep_vid == 1u) {
        *(volatile uint8_t *)ADDR_EEP_WB_MOVIE = wb_mode;
        ((void (*)(uint32_t))FN_APPLY_WB_MODE)(1u);
    } else {
        *(volatile uint8_t *)ADDR_EEP_WB_MODE = wb_mode;
        if (sep_vid == 0u) {
            ((void (*)(uint32_t))FN_APPLY_WB_MODE)(0u);
            *(volatile uint8_t *)ADDR_RAM_WB_SUB1 = wb_mode;
        }
    }
    ((void (*)(uint32_t))FN_CAM_PROP_SYNC8)(8u);
    ((void (*)(void))FN_LV_NOTIFY)();
    notify_ui_refresh();
}

/* Direct ROM-verified 3-step Focus Peaking setter (0=OFF, 1=LOW, 2=HIGH @ 0x063034D6..0x06303506) */
static void set_live_peaking_level(uint8_t lvl) {
    if (lvl > 2u) lvl = 0u;
    *(volatile uint8_t *)ADDR_RAM_PEAK_LVL = lvl;
    *(volatile uint8_t *)ADDR_EEP_PEAK_LVL = lvl;
    uint32_t bits = (lvl == 0u) ? 0u : ((lvl == 2u) ? 0x0C000000u : 0x08000000u);
    uint32_t eep = (*(volatile uint32_t *)ADDR_EEP_CUST_BITS & ~0x0C000000u) | bits;
    uint32_t ram = (*(volatile uint32_t *)ADDR_RAM_CUST_BITS & ~0x0C000000u) | bits;
    *(volatile uint32_t *)ADDR_EEP_CUST_BITS = eep;
    *(volatile uint32_t *)ADDR_RAM_CUST_BITS = ram;
    ((void (*)(uint32_t))FN_CAM_PROP_SYNC8)(8u);
    ((void (*)(void))FN_LV_NOTIFY)();
    notify_ui_refresh();
}

/* Direct ROM-verified Focus Mode setter (1=AFS, 5=AFF, 8=AFC @ 0x0630340E..0x06303460) */
static void set_live_af_mode(uint8_t af_val) {
    uint8_t mir = (af_val == 8u) ? 10u : af_val;
    *(volatile uint8_t *)ADDR_AF_MODE       = af_val;
    *(volatile uint8_t *)ADDR_RAM_AF_MIRROR = mir;
    if (af_val != 8u) {
        *(volatile uint8_t *)ADDR_EEP_AF_STILL = af_val;
    }
    uint32_t eff1 = ((uint32_t (*)(uint32_t))FN_AF_RESOLVE_SUB1)((uint32_t)af_val);
    *(volatile uint8_t *)ADDR_RAM_AF_EFF1 = (uint8_t)eff1;
    uint32_t eff0 = ((uint32_t (*)(uint32_t, uint32_t, uint32_t, uint32_t))FN_AF_RESOLVE_SUB2)(
        (uint32_t)af_val, (uint32_t)mir, (uint32_t)(*(volatile uint8_t *)ADDR_WB_K_SLOT), eff1);
    *(volatile uint8_t *)ADDR_RAM_AF_EFF0 = (uint8_t)eff0;
    ((void (*)(uint32_t))FN_CAM_PROP_SYNC8)(8u);
    ((void (*)(void))FN_LV_NOTIFY)();
    notify_ui_refresh();
}

static void save_sd_cfg(volatile OsdCtrl *c) {
    YiPengCfgFile cfg;
    uint8_t *raw = (uint8_t *)(void *)&cfg;
    for (uint32_t i = 0; i < sizeof(cfg); i++) raw[i] = 0u;

    cfg.magic            = CFG_FILE_MAGIC;
    cfg.version          = 0x00050000u;
    cfg.flags_saved      = c->flags & (FLAG_HUD_ENABLED | FLAG_REC_FRAME | FLAG_VU_ENABLED
                                     | FLAG_HUD_LARGE | FLAG_STEALTH_REC | FLAG_LANG_MASK | FLAG_USER_PERSO);
    cfg.cropmask         = c->cropmask;
    cfg.film_ring_idx    = (uint8_t)get_film_ring_idx(c);
    cfg.false_color_mode = c->false_color_mode;
    cfg.sd_lut_slot      = c->sd_lut_slot;
    cfg.dual_iso         = *(volatile uint8_t *)ADDR_EEP_DUAL_ISO;
    cfg.ss_gain          = *(volatile uint8_t *)ADDR_EEP_SS_GAIN;
    cfg.contrast         = *(volatile uint8_t *)ADDR_ISP_CONTRAST;
    cfg.sharpness        = *(volatile uint8_t *)ADDR_ISP_SHARPNESS;
    cfg.nr               = *(volatile uint8_t *)ADDR_ISP_NR;
    cfg.saturation       = *(volatile uint8_t *)ADDR_ISP_SATURATION;
    cfg.mic_gain         = *(volatile uint8_t *)ADDR_EEP_MIC_GAIN;
    cfg.hp_vol           = *(volatile uint8_t *)ADDR_EEP_HP_VOL;
    cfg.lpcm_mode        = *(volatile uint8_t *)ADDR_EEP_XLR_SETTING;
    cfg.aspect_ratio     = *(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO;
    cfg.reserved_h       = (uint16_t)((c->hud_lcd_prof + 1u) | ((uint16_t)(c->hud_evf_prof + 1u) << 8));
    cfg.reserved[0]      = (uint32_t)c->trig_mode + 1u;
    cfg.reserved[1]      = (uint32_t)c->waveform_mode + 1u;
    cfg.reserved[2]      = get_isp_organic_mode() + 1u;
    cfg.reserved[3]      = (uint32_t)c->hires_burst_mode + 1u;
    volatile OsdHist *hh = get_hist();
    cfg.reserved[4]      = hh->fav_lo;
    cfg.reserved[5]      = (hh->fav_hi & 0x00FFFFFFu) | 0x80000000u;
    cfg.reserved[6]      = ((uint32_t)c->vid_aspect_code) | ((uint32_t)c->pho_aspect_code << 8);
    cfg.crc32            = calc_crc32(raw, 60u);

    int ok = (sd_write_exact("A:\\YIPENG.CFG", &cfg, 64u) == 0)
          || (sd_write_exact("B:\\YIPENG.CFG", &cfg, 64u) == 0);
    c->sd_status    = ok ? SD_STAT_CFG_SAVED : SD_STAT_NO_FILE;
    c->status_timer = 75u;
}

static void load_sd_cfg(volatile OsdCtrl *c) {
    YiPengCfgFile cfg;
    int ok = (sd_read_exact("A:\\YIPENG.CFG", &cfg, 64u) == 0)
          || (sd_read_exact("B:\\YIPENG.CFG", &cfg, 64u) == 0);
    if (!ok || cfg.magic != CFG_FILE_MAGIC) {
        c->sd_status    = SD_STAT_NO_FILE;
        c->status_timer = 60u;
        return;
    }
    if (calc_crc32((const uint8_t *)(const void *)&cfg, 60u) != cfg.crc32) {
        c->sd_status    = SD_STAT_BAD_CRC;
        c->status_timer = 60u;
        return;
    }

    uint32_t keep = FLAG_MENU_OPEN | FLAG_KEY_INTERCEPT | FLAG_INFO_OPEN | FLAG_LIVE_PREVIEW;
    c->flags            = (c->flags & keep) | (cfg.flags_saved & ~keep);
    c->cropmask         = (cfg.cropmask < MASK_COUNT) ? cfg.cropmask : MASK_OFF;
    c->sd_lut_slot      = cfg.sd_lut_slot & 3u;
    c->false_color_mode = (cfg.false_color_mode < FC_COUNT) ? cfg.false_color_mode : FC_OFF;
    ((void (*)(uint32_t))FN_SET_MONO_LV)((c->false_color_mode == FC_MONO_BW) ? 1u : 0u);

    if (cfg.film_ring_idx == 8u) {
        sd_load_yp3_slot(c, c->sd_lut_slot);
    }
    if (cfg.film_ring_idx < FILM_RING_LEN) {
        select_film_ring_entry(c, (int)cfg.film_ring_idx);
    }
    if (cfg.dual_iso <= 2u) ((void (*)(uint32_t))FN_SET_DUAL_ISO)(cfg.dual_iso);
    if (cfg.ss_gain <= 3u)  ((void (*)(uint32_t))FN_SET_SS_GAIN)(cfg.ss_gain);
    if (!is_isp_tone_locked()) {
        if (cfg.contrast  <= 10u) set_isp_tone_param(ISP_PARAM_CONTRAST,  cfg.contrast);
        if (cfg.sharpness <= 10u) set_isp_tone_param(ISP_PARAM_SHARPNESS, cfg.sharpness);
        if (cfg.nr        <= 10u) set_isp_tone_param(ISP_PARAM_NR,        cfg.nr);
    }
    if (!is_isp_sat_locked() && cfg.saturation <= 10u) {
        set_isp_tone_param(ISP_PARAM_SATURATION, cfg.saturation);
    }
    commit_isp_style();
    if (cfg.mic_gain <= 18u) ((void (*)(uint32_t))FN_SET_MIC_GAIN)(cfg.mic_gain);
    if (cfg.hp_vol <= 15u) {
        *(volatile uint8_t *)ADDR_EEP_HP_VOL        = cfg.hp_vol;
        *(volatile uint8_t *)ADDR_RAM_HP_VOL_MIRROR = cfg.hp_vol;
        ((void (*)(uint32_t))FN_HEADPHONE_SET_VOL)(cfg.hp_vol);
    }
    uint32_t saved_vid_ar = cfg.reserved[6] & 0xFFu;
    uint32_t saved_pho_ar = (cfg.reserved[6] >> 8) & 0xFFu;
    if (saved_vid_ar >= 1u && saved_vid_ar <= 4u) c->vid_aspect_code = (uint8_t)saved_vid_ar;
    if (saved_pho_ar >= 1u && saved_pho_ar <= 4u) c->pho_aspect_code = (uint8_t)saved_pho_ar;
    if (is_creative_video_mode() && saved_vid_ar >= 1u && saved_vid_ar <= 4u) {
        set_sensor_aspect_ratio((uint16_t)(saved_vid_ar << 8));
    } else if (!is_creative_video_mode() && saved_pho_ar >= 1u && saved_pho_ar <= 4u) {
        set_sensor_aspect_ratio((uint16_t)(saved_pho_ar << 8));
    } else if (cfg.aspect_ratio >= 0x0100u && cfg.aspect_ratio <= 0x0400u) {
        uint8_t ac = (uint8_t)(cfg.aspect_ratio >> 8);
        if (ac >= 1u && ac <= 4u) {
            if (is_creative_video_mode()) c->vid_aspect_code = ac;
            else                          c->pho_aspect_code = ac;
        }
        set_sensor_aspect_ratio(cfg.aspect_ratio);
    }
    uint32_t saved_lcd = cfg.reserved_h & 0xFFu;
    uint32_t saved_evf = (cfg.reserved_h >> 8) & 0xFFu;
    if (saved_lcd >= 1u && saved_lcd <= HUD_PROF_COUNT) {
        c->hud_lcd_prof = (uint8_t)(saved_lcd - 1u);
    }
    if (saved_evf >= 1u && saved_evf <= HUD_PROF_COUNT) {
        c->hud_evf_prof = (uint8_t)(saved_evf - 1u);
    }
    if (cfg.reserved[0] >= 1u && cfg.reserved[0] <= TRIG_COUNT) {
        c->trig_mode = (uint8_t)(cfg.reserved[0] - 1u);
    }
    if (cfg.reserved[2] >= 1u && cfg.reserved[2] <= 3u) {
        set_isp_organic_mode(cfg.reserved[2] - 1u);
    }
    if (cfg.reserved[1] >= 1u && cfg.reserved[1] <= WF_COUNT) {
        c->waveform_mode = (uint8_t)(cfg.reserved[1] - 1u);
    }
    if (cfg.reserved[3] >= 1u && cfg.reserved[3] <= HIRES_COUNT) {
        c->hires_burst_mode = (uint8_t)(cfg.reserved[3] - 1u);
        sync_hires_drive_mode(c->hires_burst_mode);
    }
    if ((cfg.reserved[5] & 0x80000000u) != 0u) {
        volatile OsdHist *hh = get_hist();
        hh->fav_lo = cfg.reserved[4];
        hh->fav_hi = cfg.reserved[5] & 0x7Fu;
        c->last_menu_tab = 0xFFFFFFFFu;
    }
    notify_ui_refresh();
    c->sd_status    = SD_STAT_CFG_LOADED;
    c->status_timer = 75u;
}

/* Returns 1 if caller should forward a mutated KEY_WIFI message to stock UI dispatch */
static int apply_menu_delta(volatile OsdCtrl *c, int delta) {
    uint32_t tab = (c->menu_cursor >> 16);
    if (tab >= NUM_TABS) tab = 0u;
    uint32_t rcnt = tab_row_count(tab);
    if (rcnt == 0u) return 0;
    uint32_t row = (c->menu_cursor & 0xFFFFu);
    if (row >= rcnt) row = 0u;
    uint32_t item_id = flat_item_id(tab, row);

    switch (item_id) {
        /* --- TAB 1: SENSOR --- */
        case ITEM_SENSOR_FMT: {
            static const uint16_t AR_VID[4]      = { 0x0300u, 0x0200u, 0x0100u, 0x0400u };
            static const uint16_t AR_PHO[4]      = { 0x0100u, 0x0200u, 0x0300u, 0x0400u };
            static const uint16_t AR_PHO_WIDE[3] = { 0x0200u, 0x0300u, 0x0400u };
            int is_vid   = is_creative_video_mode();
            int wide_pho = (!is_vid && is_photo_wide_3x2());
            const uint16_t *ring = is_vid ? AR_VID : (wide_pho ? AR_PHO_WIDE : AR_PHO);
            int cnt = wide_pho ? 3 : 4;
            int idx = wrap_ring(get_aspect_ring_idx(), delta, cnt);
            uint16_t nxt_ar = ring[idx];
            if (is_vid) c->vid_aspect_code = (uint8_t)(nxt_ar >> 8);
            else        c->pho_aspect_code = (uint8_t)(nxt_ar >> 8);
            set_sensor_aspect_ratio(nxt_ar);
            break;
        }
        case ITEM_REC_CODEC: {
            if (is_creative_video_mode()) {
                uint16_t mq = ((uint16_t (*)(uint32_t))FN_GET_MOVIE_QUAL)(0u);
                int is_ai = 0;
                int pidx = find_movie_10b_pair(mq, &is_ai);
                if (pidx >= 0) {
                    uint8_t ncode = is_ai ? MOVIE_10B_PAIRS[pidx].longg : MOVIE_10B_PAIRS[pidx].alli;
                    uint16_t nxt = (uint16_t)((mq & 0x8000u) | ncode);
                    set_live_movie_qual(nxt);
                }
            } else {
                int qi = wrap_ring(get_still_qual_idx(*(volatile uint8_t *)ADDR_STILL_QUAL), delta, 5);
                ((void (*)(uint32_t, uint32_t))FN_SET_STILL_QUAL)((uint32_t)STILL_QUAL_RING[qi], 1u);
                ((void (*)(void))FN_RECALC_SETTINGS)();
                ((void (*)(void))FN_LV_NOTIFY)();
                notify_ui_refresh();
            }
            break;
        }
        case ITEM_HIRES_BURST: {
            uint8_t cur = (c->hires_burst_mode < HIRES_COUNT) ? c->hires_burst_mode : HIRES_OFF;
            uint8_t nxt = (uint8_t)wrap_ring((int)cur, delta, (int)HIRES_COUNT);
            c->hires_burst_mode = nxt;
            sync_hires_drive_mode(nxt);
            break;
        }
        case ITEM_RAW_VIDEO: {
            if (!is_raw_rec_active()) {
                uint8_t cur = (c->raw_video_mode < RAW_MODE_COUNT) ? c->raw_video_mode : RAW_MODE_OFF;
                c->raw_video_mode = (uint8_t)wrap_ring((int)cur, delta, (int)RAW_MODE_COUNT);
            }
            break;
        }
        case ITEM_DUAL_ISO: {
            uint8_t cur = *(volatile uint8_t *)ADDR_EEP_DUAL_ISO;
            if (cur > 2u) cur = 0u;
            ((void (*)(uint32_t))FN_SET_DUAL_ISO)((uint32_t)wrap_ring((int)cur, delta, 3));
            notify_ui_refresh();
            break;
        }
        case ITEM_SS_GAIN: {
            uint8_t cur = *(volatile uint8_t *)ADDR_EEP_SS_GAIN;
            if (cur > 3u) cur = 0u;
            ((void (*)(uint32_t))FN_SET_SS_GAIN)((uint32_t)wrap_ring((int)cur, delta, 4));
            notify_ui_refresh();
            break;
        }
        case ITEM_LUMINANCE: {
            if (is_luminance_locked()) break;
            static const uint8_t LUM_RING[3] = { 1u, 2u, 0u }; /* 1=Legal, 2=Superwhite, 0=Full */
            uint8_t cur = *(volatile uint8_t *)ADDR_EEP_LUMINANCE;
            int idx = (cur == 2u) ? 1 : ((cur == 0u) ? 2 : 0);
            uint8_t cont = *(volatile uint8_t *)ADDR_RAM_CONTAINER;
            int cnt = (cont == 0u || cont == 5u) ? 2 : 3; /* AVCHD/MP4-AAC disallow Full 0-255 */
            idx = wrap_ring(idx, delta, cnt);
            ((void (*)(uint32_t))FN_SET_LUMINANCE)(LUM_RING[idx]);
            notify_ui_refresh();
            break;
        }
        case ITEM_SILENT: {
            uint8_t nxt = (*(volatile uint8_t *)ADDR_EEP_SILENT_MODE == 0u) ? 1u : 0u;
            *(volatile uint8_t *)ADDR_RAM_SILENT_MIRROR = nxt;
            *(volatile uint8_t *)ADDR_EEP_SILENT_MODE   = nxt;
            notify_ui_refresh();
            break;
        }
        case ITEM_STEALTH_REC:
            c->flags ^= FLAG_STEALTH_REC;
            break;

        /* --- TAB 2: COLOR --- */
        case ITEM_FILM_STYLE: {
            int idx = get_film_ring_idx(c);
            int is_vid = is_creative_video_mode();
            for (int tries = 0; tries < 4; tries++) {
                idx = wrap_ring(idx, delta, FILM_RING_LEN);
                /* HLG (style_id=15) is video-only on GH5S: skip cleanly in Still Photo mode */
                if (!is_vid && FILM_RING[idx].style_id == 15u) continue;
                select_film_ring_entry(c, idx);
                if (*(volatile uint8_t *)ADDR_PHOTO_STYLE_CUR == FILM_RING[idx].style_id) break;
            }
            break;
        }
        case ITEM_WB_MODE: {
            int idx = wrap_ring(get_wb_ring_idx(), delta, WB_RING_LEN);
            set_live_wb_mode(WB_RING[idx]);
            break;
        }
        case ITEM_CONTRAST: {
            if (is_isp_tone_locked()) break;
            uint8_t cur = *(volatile uint8_t *)ADDR_ISP_CONTRAST;
            if (cur > 10u) cur = 5u;
            set_isp_tone_param(ISP_PARAM_CONTRAST, (uint32_t)clamp_range((int)cur, delta, 0, 10));
            commit_isp_style();
            break;
        }
        case ITEM_SHARPNESS: {
            if (is_isp_tone_locked()) break;
            uint8_t cur = *(volatile uint8_t *)ADDR_ISP_SHARPNESS;
            if (cur > 10u) cur = 5u;
            set_isp_tone_param(ISP_PARAM_SHARPNESS, (uint32_t)clamp_range((int)cur, delta, 0, 10));
            commit_isp_style();
            break;
        }
        case ITEM_NR: {
            if (is_isp_tone_locked()) break;
            uint8_t cur = *(volatile uint8_t *)ADDR_ISP_NR;
            if (cur > 10u) cur = 5u;
            set_isp_tone_param(ISP_PARAM_NR, (uint32_t)clamp_range((int)cur, delta, 0, 10));
            commit_isp_style();
            break;
        }
        case ITEM_ISP_ORGANIC: {
            uint32_t nxt = (uint32_t)wrap_ring((int)get_isp_organic_mode(), delta, 3);
            set_isp_organic_mode(nxt);
            break;
        }
        case ITEM_SATURATION: {
            if (is_isp_sat_locked()) break;
            uint8_t cur = *(volatile uint8_t *)ADDR_ISP_SATURATION;
            if (cur > 10u) cur = 5u;
            set_isp_tone_param(ISP_PARAM_SATURATION, (uint32_t)clamp_range((int)cur, delta, 0, 10));
            commit_isp_style();
            break;
        }
        case ITEM_VLOG_ASSIST: {
            uint32_t nxt = (*(volatile uint8_t *)ADDR_EEP_VLOG_ASSIST == 0u) ? 1u : 0u;
            ((void (*)(uint32_t))FN_SET_VLOG_ASSIST)(nxt);
            notify_ui_refresh();
            break;
        }

        /* --- TAB 3: ASSIST --- */
        case ITEM_CROPMASK:
            c->cropmask = (uint32_t)wrap_ring((int)c->cropmask, delta, (int)MASK_COUNT);
            break;
        case ITEM_FALSE_COLOR: {
            uint8_t cur = (c->false_color_mode < FC_COUNT) ? c->false_color_mode : FC_OFF;
            if (cur == FC_OFF && *(volatile uint8_t *)ADDR_EEP_MONO_LV != 0u) cur = FC_MONO_BW;
            int step = wrap_ring(fc_mode_to_step(cur), delta, (int)FC_COUNT);
            uint8_t nxt = FC_RING_ORDER[step];
            c->false_color_mode = nxt;
            ((void (*)(uint32_t))FN_SET_MONO_LV)((nxt == FC_MONO_BW) ? 1u : 0u);
            notify_ui_refresh();
            break;
        }
        case ITEM_WAVEFORM: {
            uint8_t cur = (c->waveform_mode < WF_COUNT) ? c->waveform_mode : WF_OFF;
            c->waveform_mode = (uint8_t)wrap_ring((int)cur, delta, (int)WF_COUNT);
            ((void (*)(void))FN_UI_REFRESH_2)();
            break;
        }
        case ITEM_AF_MODE: {
            static const uint8_t AF_RING[3] = { 1u, 5u, 8u };
            uint8_t af = *(volatile uint8_t *)ADDR_AF_MODE;
            int idx = (af == 5u) ? 1 : ((af == 8u) ? 2 : 0);
            idx = wrap_ring(idx, delta, 3);
            set_live_af_mode(AF_RING[idx]);
            break;
        }
        case ITEM_PEAKING: {
            uint8_t cur = read_peaking_level();
            uint8_t nxt = (uint8_t)wrap_ring((int)cur, delta, 3);
            set_live_peaking_level(nxt);
            break;
        }
        case ITEM_ZEBRA: {
            uint8_t cur = *(volatile uint8_t *)ADDR_EEP_ZEBRA;
            if (cur > 2u) cur = 0u;
            ((void (*)(uint32_t))FN_SET_ZEBRA)((uint32_t)wrap_ring((int)cur, delta, 3));
            ((void (*)(void))FN_UI_REFRESH_1)();
            break;
        }
        case ITEM_CONST_PREV: {
            uint32_t cur = ((*(volatile uint32_t *)ADDR_EEP_CONST_PREVIEW) >> 31) & 1u;
            ((void (*)(uint32_t))FN_SET_CONST_PREVIEW)(cur ^ 1u);
            notify_ui_refresh();
            break;
        }
        case ITEM_LV_BOOST: {
            uint8_t cur = *(volatile uint8_t *)ADDR_EEP_LV_BOOST;
            if (cur > 2u) cur = 0u;
            ((void (*)(uint32_t))FN_SET_LV_BOOST)((uint32_t)wrap_ring((int)cur, delta, 3));
            notify_ui_refresh();
            break;
        }

        /* --- TAB 4: AUDIO --- */
        case ITEM_LPCM: {
            int max_c = (*(volatile uint8_t *)ADDR_RAM_XLR_EFF_FMT != 0u) ? 4 : 3;
            uint8_t cur = *(volatile uint8_t *)ADDR_EEP_XLR_SETTING;
            ((void (*)(uint8_t))FN_SET_XLR_SETTING)((uint8_t)wrap_ring((int)cur, delta, max_c));
            break;
        }
        case ITEM_MIC_GAIN: {
            uint8_t cur = *(volatile uint8_t *)ADDR_EEP_MIC_GAIN;
            if (cur > 18u) cur = 12u;
            ((void (*)(uint32_t))FN_SET_MIC_GAIN)((uint32_t)clamp_range((int)cur, delta, 0, 18));
            break;
        }
        case ITEM_MIC_LIMITER: {
            uint32_t cur = ((*(volatile uint32_t *)ADDR_EEP_CUST_BITS) >> 28) & 1u;
            ((void (*)(uint32_t))FN_SET_MIC_LIMITER)(cur ^ 1u);
            ((void (*)(void))FN_UI_REFRESH_1)();
            break;
        }
        case ITEM_WIND_CUT: {
            uint8_t cur = *(volatile uint8_t *)ADDR_EEP_WIND_CUT;
            if (cur > 3u) cur = 0u;
            ((void (*)(uint32_t))FN_SET_WIND_CUT)((uint32_t)wrap_ring((int)cur, delta, 4));
            break;
        }
        case ITEM_HP_VOL: {
            uint8_t cur = *(volatile uint8_t *)ADDR_EEP_HP_VOL;
            if (cur > 15u) cur = 15u;
            uint8_t nxt = (uint8_t)clamp_range((int)cur, delta, 0, 15);
            *(volatile uint8_t *)ADDR_EEP_HP_VOL        = nxt;
            *(volatile uint8_t *)ADDR_RAM_HP_VOL_MIRROR = nxt;
            ((void (*)(uint32_t))FN_HEADPHONE_SET_VOL)(nxt);
            break;
        }
        case ITEM_AUDIO_MON: {
            uint8_t cur = *(volatile uint8_t *)ADDR_EEP_AUDIO_MON;
            ((void (*)(uint32_t))FN_SET_AUDIO_MON)((cur == 2u) ? 1u : 2u);
            break;
        }

        /* --- TAB 5: SYSTEM --- */
        case ITEM_HUD_MODE: {
            int cur = (c->hud_lcd_prof < HUD_PROF_COUNT) ? (int)c->hud_lcd_prof : (int)HUD_PROF_TOP;
            c->hud_lcd_prof = (uint8_t)wrap_ring(cur, delta, (int)HUD_PROF_COUNT);
            break;
        }
        case ITEM_EVF_HUD: {
            int cur = (c->hud_evf_prof < HUD_PROF_COUNT) ? (int)c->hud_evf_prof : (int)HUD_PROF_MINIMAL;
            c->hud_evf_prof = (uint8_t)wrap_ring(cur, delta, (int)HUD_PROF_COUNT);
            break;
        }
        case ITEM_LV_OVERLAYS: {
            int cur = (c->trig_mode < TRIG_COUNT) ? (int)c->trig_mode : (int)TRIG_QMENU;
            c->trig_mode = (uint8_t)wrap_ring(cur, delta, (int)TRIG_COUNT);
            break;
        }
        case ITEM_SD_LUT: {
            int nxt = wrap_ring((int)(c->sd_lut_slot & 3u), delta, 4);
            c->sd_lut_slot = (uint8_t)nxt;
            if (sd_load_yp3_slot(c, (uint32_t)nxt) == 0) {
                select_film_ring_entry(c, 8); /* Activate bank[8] SD Custom LUT live! */
            }
            break;
        }
        case ITEM_SD_CFG:
            if (delta > 0) save_sd_cfg(c);
            else           load_sd_cfg(c);
            break;
        case ITEM_WIFI_AP:
            return 1; /* Signal caller to forward native KEY_WIFI (0x1000) to Task 240! */
        case ITEM_LANG: {
            int lang = wrap_ring((int)get_lang_idx(c), delta, (int)NUM_LANGS);
            c->flags = (c->flags & ~FLAG_LANG_MASK) | ((uint32_t)lang << FLAG_LANG_SHIFT);
            break;
        }
        case ITEM_USER_MODE: {
            c->flags ^= FLAG_USER_PERSO;
            if ((c->flags & FLAG_USER_PERSO) != 0u) {
                /* PERSONAL operator rig profile: arm Stealth REC LCD blackout by default */
                c->flags |= FLAG_STEALTH_REC;
            } else {
                c->flags &= ~FLAG_STEALTH_REC;
            }
            break;
        }
        default:
            break;
    }
    return 0;
}

/* Contextual OK / MENU-SET action (toggle Clean 86% Live Preview on visual controls, reset Mic Gain, run SD/Wi-Fi) */
static int apply_menu_ok_action(volatile OsdCtrl *c) {
    uint32_t tab = (c->menu_cursor >> 16);
    if (tab >= NUM_TABS) tab = 0u;
    uint32_t rcnt = tab_row_count(tab);
    uint32_t row = (c->menu_cursor & 0xFFFFu);
    if (row >= rcnt) return 0;
    uint32_t item_id = flat_item_id(tab, row);

    /* If a tone/luminance item is locked (e.g. V-Log L), MENU/SET opens the [DISP] explanation sheet */
    if ((item_id == ITEM_CONTRAST || item_id == ITEM_SHARPNESS || item_id == ITEM_NR) && is_isp_tone_locked()) {
        c->flags ^= FLAG_INFO_OPEN;
        return 0;
    }
    if (item_id == ITEM_SATURATION && is_isp_sat_locked()) {
        c->flags ^= FLAG_INFO_OPEN;
        return 0;
    }
    if (item_id == ITEM_LUMINANCE && is_luminance_locked()) {
        c->flags ^= FLAG_INFO_OPEN;
        return 0;
    }

    /* All 17 visual/exposure/color/assist items enter unobstructed 86% Naked LiveView Preview on MENU/SET!
     * (Double-click MENU/SET within 450ms still resets any item to factory neutral/default!) */
    if (is_item_live_previewable(item_id)) {
        c->flags ^= FLAG_LIVE_PREVIEW;
        c->last_menu_fb = 0u;
        ((void (*)(void))FN_UI_REFRESH_2)();
        return 0;
    }

    switch (item_id) {
        case ITEM_MIC_GAIN:
            if (*(volatile uint8_t *)ADDR_EEP_MIC_GAIN == 12u) { c->flags ^= FLAG_INFO_OPEN; }
            else { ((void (*)(uint32_t))FN_SET_MIC_GAIN)(12u); }
            return 0;

        /* Direct execution on SD LUT hot-reload, SD Config save, and Wi-Fi launcher */
        case ITEM_SD_LUT:
            if (sd_load_yp3_slot(c, c->sd_lut_slot & 3u) == 0) {
                select_film_ring_entry(c, 8);
            }
            return 0;
        case ITEM_SD_CFG:
            save_sd_cfg(c);
            return 0;
        case ITEM_WIFI_AP:
            return 1;

        /* All other toggles and discrete selectors step forward cleanly on OK */
        default:
            return apply_menu_delta(c, +1);
    }
}

/* Universal Double-Click MENU/SET -> Restore Factory / Recommended Default for active row! */
static void apply_menu_reset_default(volatile OsdCtrl *c) {
    uint32_t tab = (c->menu_cursor >> 16);
    if (tab >= NUM_TABS) tab = 0u;
    uint32_t rcnt = tab_row_count(tab);
    uint32_t row = (c->menu_cursor & 0xFFFFu);
    if (row >= rcnt) return;
    uint32_t item_id = flat_item_id(tab, row);

    switch (item_id) {
        case ITEM_SENSOR_FMT: {
            int is_vid = is_creative_video_mode();
            uint8_t def_code = is_vid ? default_vid_aspect_code() : default_pho_aspect_code();
            if (is_vid) c->vid_aspect_code = def_code;
            else        c->pho_aspect_code = def_code;
            set_sensor_aspect_ratio((uint16_t)def_code << 8);
            break;
        }
        case ITEM_REC_CODEC:
            if (is_creative_video_mode()) {
                uint16_t mq = ((uint16_t (*)(uint32_t))FN_GET_MOVIE_QUAL)(0u);
                int is_ai = 0;
                int pidx = find_movie_10b_pair(mq, &is_ai);
                if (pidx >= 0 && is_ai != 0) {
                    uint16_t nxt = (uint16_t)((mq & 0x8000u) | MOVIE_10B_PAIRS[pidx].longg);
                    set_live_movie_qual(nxt);
                }
            } else {
                ((void (*)(uint32_t, uint32_t))FN_SET_STILL_QUAL)(5u, 1u);
                ((void (*)(void))FN_RECALC_SETTINGS)();
                ((void (*)(void))FN_LV_NOTIFY)();
                notify_ui_refresh();
            }
            break;
        case ITEM_HIRES_BURST:
            c->hires_burst_mode = HIRES_OFF;
            sync_hires_drive_mode(HIRES_OFF);
            break;
        case ITEM_RAW_VIDEO:
            if (!is_raw_rec_active()) c->raw_video_mode = RAW_MODE_OFF;
            break;
        case ITEM_DUAL_ISO:
            ((void (*)(uint32_t))FN_SET_DUAL_ISO)(0u);
            notify_ui_refresh();
            break;
        case ITEM_SS_GAIN:
            ((void (*)(uint32_t))FN_SET_SS_GAIN)(0u);
            notify_ui_refresh();
            break;
        case ITEM_LUMINANCE:
            if (!is_luminance_locked()) {
                ((void (*)(uint32_t))FN_SET_LUMINANCE)(1u); /* 1=Legal (64-940 / 16-235) */
                notify_ui_refresh();
            }
            break;
        case ITEM_SILENT:
            *(volatile uint8_t *)ADDR_RAM_SILENT_MIRROR = 0u;
            *(volatile uint8_t *)ADDR_EEP_SILENT_MODE   = 0u;
            notify_ui_refresh();
            break;
        case ITEM_STEALTH_REC:
            c->flags &= ~FLAG_STEALTH_REC;
            break;
        case ITEM_FILM_STYLE:
            select_film_ring_entry(c, 9); /* Standard */
            break;
        case ITEM_WB_MODE:
            set_live_wb_mode(0u); /* AWB */
            break;
        case ITEM_CONTRAST:
            if (!is_isp_tone_locked()) { set_isp_tone_param(ISP_PARAM_CONTRAST, 5u); commit_isp_style(); }
            break;
        case ITEM_SHARPNESS:
            if (!is_isp_tone_locked()) { set_isp_tone_param(ISP_PARAM_SHARPNESS, 5u); commit_isp_style(); }
            break;
        case ITEM_NR:
            if (!is_isp_tone_locked()) { set_isp_tone_param(ISP_PARAM_NR, 5u); commit_isp_style(); }
            break;
        case ITEM_ISP_ORGANIC:
            set_isp_organic_mode(0u);
            break;
        case ITEM_SATURATION:
            if (!is_isp_sat_locked()) { set_isp_tone_param(ISP_PARAM_SATURATION, 5u); commit_isp_style(); }
            break;
        case ITEM_VLOG_ASSIST:
            ((void (*)(uint32_t))FN_SET_VLOG_ASSIST)(0u);
            notify_ui_refresh();
            break;
        case ITEM_CROPMASK:
            c->cropmask = MASK_OFF;
            break;
        case ITEM_FALSE_COLOR:
            c->false_color_mode = FC_OFF;
            ((void (*)(uint32_t))FN_SET_MONO_LV)(0u);
            notify_ui_refresh();
            break;
        case ITEM_WAVEFORM:
            c->waveform_mode = WF_OFF;
            ((void (*)(void))FN_UI_REFRESH_2)();
            break;
        case ITEM_AF_MODE:
            set_live_af_mode(1u); /* AFS */
            break;
        case ITEM_PEAKING:
            set_live_peaking_level(0u);
            break;
        case ITEM_ZEBRA:
            ((void (*)(uint32_t))FN_SET_ZEBRA)(0u);
            ((void (*)(void))FN_UI_REFRESH_1)();
            break;
        case ITEM_CONST_PREV:
            ((void (*)(uint32_t))FN_SET_CONST_PREVIEW)(0u);
            notify_ui_refresh();
            break;
        case ITEM_LV_BOOST:
            ((void (*)(uint32_t))FN_SET_LV_BOOST)(0u);
            notify_ui_refresh();
            break;
        case ITEM_LPCM:
            ((void (*)(uint8_t))FN_SET_XLR_SETTING)(0u);
            break;
        case ITEM_MIC_GAIN:
            ((void (*)(uint32_t))FN_SET_MIC_GAIN)(12u); /* 0 dB */
            break;
        case ITEM_MIC_LIMITER:
            ((void (*)(uint32_t))FN_SET_MIC_LIMITER)(0u);
            ((void (*)(void))FN_UI_REFRESH_1)();
            break;
        case ITEM_WIND_CUT:
            ((void (*)(uint32_t))FN_SET_WIND_CUT)(0u);
            break;
        case ITEM_HP_VOL:
            *(volatile uint8_t *)ADDR_EEP_HP_VOL        = 10u;
            *(volatile uint8_t *)ADDR_RAM_HP_VOL_MIRROR = 10u;
            ((void (*)(uint32_t))FN_HEADPHONE_SET_VOL)(10u);
            break;
        case ITEM_AUDIO_MON:
            ((void (*)(uint32_t))FN_SET_AUDIO_MON)(1u); /* Realtime */
            break;
        case ITEM_HUD_MODE:
            c->hud_lcd_prof = HUD_PROF_OFF;
            break;
        case ITEM_EVF_HUD:
            c->hud_evf_prof = HUD_PROF_OFF;
            break;
        case ITEM_LV_OVERLAYS:
            c->trig_mode = TRIG_FN4;
            break;
        case ITEM_USER_MODE:
            c->flags &= ~(FLAG_USER_PERSO | FLAG_STEALTH_REC);
            break;
        default:
            break;
    }
}

static inline int is_vou0_idle(volatile OsdCtrl *c) {
    /* Live GH5S tick_cnt runs at ~52 Hz (~19 ms/tick):
     *  - 10 ticks (~190 ms) when live scopes (False Color / Waveform) are active
     *    (prevents an 865 ms freeze after a single Panasonic icon update while staying
     *     clear of active 30-60 Hz GUI animations!)
     *  - 24 ticks (~460 ms) for static HUD/cropmask fallback. */
    int scopes_on = (is_fc_overlay_mode(c->false_color_mode)
                     || (c->waveform_mode != WF_OFF && c->waveform_mode < WF_COUNT));
    uint32_t idle_ticks = scopes_on ? 10u : 24u;
    return ((uint32_t)(c->tick_cnt - c->last_flip_tick) >= idle_ticks)
        && (*(volatile uint32_t *)ADDR_VOU0_GFX_DIRTY == 0u);
}

/* Immediately wipes any stale LiveView marker/HUD we painted onto the currently displayed GFX
 * front-buffer when LiveView stops (LUMIX shutdown screen, sleep, Playback/Menu) without ever
 * touching an opaque stock Panasonic screen (LUMIX logo, Info screen, Menu). */
static void clear_stale_overlay_fb(volatile OsdCtrl *c) {
    if (*(volatile uint32_t *)ADDR_VOU0_GFX_DIRTY != 0u) return;
    if (!try_lock_task_ctx(c)) return;
    if (*(volatile uint32_t *)ADDR_VOU0_GFX_DIRTY == 0u) {
        uint32_t fb = (*(volatile uint32_t *)ADDR_VOU0_GFX_FB) & 0x7FFFFFFFu;
        uint32_t w  = *(volatile uint32_t *)ADDR_VOU0_GFX_W;
        uint32_t h  = *(volatile uint32_t *)ADDR_VOU0_GFX_H;
        uint32_t st = *(volatile uint32_t *)ADDR_VOU0_GFX_STRIDE;
        if (st < 2560u || st > 8192u) st = c->last_stride ? c->last_stride : 5120u;
        if (fb == c->last_hud_fb && fb >= 0x0A000000u && fb < 0x10000000u
            && w >= 320u && w <= 1920u && h >= 200u && h <= 1200u && st >= (w << 2)) {
            Canvas cv;
            cv.base   = (uint8_t *)(fb | 0x80000000u);
            cv.w      = (int32_t)w;
            cv.h      = (int32_t)h;
            cv.stride = (int32_t)st;
            if (!is_opaque_stock_screen(&cv) || c->fc_dirty > 0u) {
                fill_rect(&cv, 0, 0, cv.w, cv.h, 0x00000000u);
            }
        }
        c->last_hud_fb   = 0u;
        c->last_hud_hash = 0u;
        c->fc_dirty      = 0u;
    }
    unlock_task_ctx(c);
}

static inline void draw_front_if_vou0_idle(volatile OsdCtrl *c, int force_full) {
    if (c->ui_settle > 0u) return;
    if (!is_vou0_idle(c)) return;
    if (!try_lock_task_ctx(c)) return;
    if (*(volatile uint32_t *)ADDR_VOU0_GFX_DIRTY == 0u) {
        uint32_t fb = *(volatile uint32_t *)ADDR_VOU0_GFX_FB;
        uint32_t w  = *(volatile uint32_t *)ADDR_VOU0_GFX_W;
        uint32_t h  = *(volatile uint32_t *)ADDR_VOU0_GFX_H;
        uint32_t st = *(volatile uint32_t *)ADDR_VOU0_GFX_STRIDE;
        if (st < 2560u || st > 8192u) st = c->last_stride ? c->last_stride : 5120u;
        render_osd_to(c, fb, w, h, st, force_full, 0);
    }
    unlock_task_ctx(c);
}

/* Hides secondary VOU0 GFX planes (bits 0..2: AF/MF reticle & overlays, +0x84/+0xE4) via the 100%
 * unused AVIO visibility slot 0x10 (0x082D425C) with stock Panasonic mask 0xF8 (keeping bit 3 =
 * main 900x600 OSD menu plane +0x1C8 ON!), and restores slot 0x10 = 0xFF in LiveView / Live-Preview.
 * MUST only be called from Task 240 (osd_key_hook_impl), never from AVIO flip hooks. */
static void sync_menu_gfx1_visibility(volatile OsdCtrl *c) {
    volatile OsdHist *hh = get_hist();
    int want_hide = ((c->flags & FLAG_MENU_OPEN) != 0u) && ((c->flags & FLAG_LIVE_PREVIEW) == 0u);
    uint8_t cur_slot = *(volatile uint8_t *)0x082D425Cu;
    if (want_hide && (hh->gfx1_hidden == 0u || cur_slot != 0xF8u)) {
        ((uint32_t (*)(uint32_t, uint32_t, uint32_t, uint32_t))FN_AVIO_SET_VISIBILITY)(
            0u, 0x10u, 0xF8u, FN_AVIO_VIS_NOOP_CB);
        hh->gfx1_hidden = 1u;
    } else if (!want_hide && (hh->gfx1_hidden != 0u || cur_slot != 0xFFu)) {
        ((uint32_t (*)(uint32_t, uint32_t, uint32_t, uint32_t))FN_AVIO_SET_VISIBILITY)(
            0u, 0x10u, 0xFFu, FN_AVIO_VIS_NOOP_CB);
        hh->gfx1_hidden = 0u;
    }
}

/* Instant 60Hz Menu Front-Buffer Paint (<2ms cached L1/L2, zero 250ms 4Hz postboot1 wait!):
 * When FLAG_MENU_OPEN is set, our menu owns 100% of the 900x600 screen (opaque), so we can
 * paint surgical 2-card diffs (0.4 ms) or full tabs (2 ms) directly to the live front-buffer
 * on every dial click without waiting for postboot1's 4Hz idle flip! */
static inline void wake_ui_frame(volatile OsdCtrl *c, int force_full) {
    sync_menu_gfx1_visibility(c);
    if ((c->flags & FLAG_MENU_OPEN) != 0u) {
        if (*(volatile uint32_t *)ADDR_VOU0_GFX_DIRTY == 0u && try_lock_task_ctx(c)) {
            if (*(volatile uint32_t *)ADDR_VOU0_GFX_DIRTY == 0u) {
                uint32_t fb = *(volatile uint32_t *)ADDR_VOU0_GFX_FB;
                uint32_t w  = *(volatile uint32_t *)ADDR_VOU0_GFX_W;
                uint32_t h  = *(volatile uint32_t *)ADDR_VOU0_GFX_H;
                uint32_t st = *(volatile uint32_t *)ADDR_VOU0_GFX_STRIDE;
                if (st < 2560u || st > 8192u) st = c->last_stride ? c->last_stride : 5120u;
                render_osd_to(c, fb, w, h, st, force_full, 0);
            }
            unlock_task_ctx(c);
        }
    } else {
        ((void (*)(void))FN_UI_REFRESH_2)();
        draw_front_if_vou0_idle(c, force_full);
    }
}

static inline uint32_t get_trigger_key_mask(volatile OsdCtrl *c) {
    if (c->trig_mode == TRIG_FN4)  return c->menu_toggle_key | KEY_FN4;
    if (c->trig_mode == TRIG_BOTH) return KEY_Q_MENU | c->menu_toggle_key | KEY_FN4;
    return KEY_Q_MENU;
}

/* Thin Task 240 dispatch trampolines into postboot4 RAW engine (0x06AC6300) */
static inline void raw_rec_try_start(volatile OsdCtrl *c) {
    if (((uint32_t (*)(uint32_t))FN_RAW_TRY_START)((uint32_t)c->raw_video_mode) != 0u) {
        c->last_hud_fb = 0u;
        wake_ui_frame(c, 1);
    }
}

static inline void raw_rec_tick_100hz(volatile OsdCtrl *c) {
    uint32_t act = ((uint32_t (*)(void))FN_RAW_TICK_100HZ)();
    if (act == 1u) {
        c->last_hud_fb = 0u;
    } else if (act == 2u) {
        c->last_hud_fb = 0u;
        wake_ui_frame(c, 1);
    }
}

/* Direct Task 240 native Wi-Fi launcher via ROM ExecuteFnFunction(0x35) -> OpenScreen(0x36, 0):
 * 100% independent of Fn1 assignment, with full stock recording/mode guards + active-Wi-Fi menu! */
static void launch_wifi_native(volatile OsdCtrl *c) {
    c->flags &= ~(FLAG_MENU_OPEN | FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
    c->last_menu_fb = 0u;
    c->last_hud_fb  = 0u;
    sync_menu_gfx1_visibility(c);
    ((void (*)(void))FN_UI_REFRESH_2)();
    (void)((uint32_t (*)(uint32_t))FN_EXEC_FN_FUNC)(0x35u);
}

static void handle_menu_touch_tap(volatile OsdCtrl *c, int32_t px, int32_t py) {
    volatile OsdHist *hh = get_hist();
    uint32_t tab = (c->menu_cursor >> 16);
    if (tab >= NUM_TABS) tab = 0u;
    uint32_t rcnt = tab_row_count(tab);
    uint32_t row = (c->menu_cursor & 0xFFFFu);
    if (rcnt == 0u || row >= rcnt) row = 0u;
    const UiStrings *s = &UI_LANGS[get_lang_idx(c)];

    hh->set_holding = 0u;
    hh->set_long_fired = 0u;

    /* 1. 83% Live-Preview Strip active (huge 16.7mm thumb halves on x=444..888) */
    if (c->flags & FLAG_LIVE_PREVIEW) {
        if (py < (600 - PREV_STRIP_H)) {
            c->flags &= ~FLAG_LIVE_PREVIEW;
            c->last_menu_fb = 0u;
            ((void (*)(void))FN_UI_REFRESH_2)();
        } else if (py < (600 - 36) && px >= 444) {
            (void)apply_menu_delta(c, (px < 666) ? -1 : +1);
        } else {
            c->flags &= ~FLAG_LIVE_PREVIEW;
            c->last_menu_fb = 0u;
            ((void (*)(void))FN_UI_REFRESH_2)();
        }
        wake_ui_frame(c, 0);
        return;
    }

    /* 2. Top Tab Bar (y < 56): contiguous FONT_MD tabs starting at x = 12 */
    if (py < 56) {
        int32_t tx = 12;
        for (uint32_t t = 0u; t < NUM_TABS; t++) {
            int32_t tw = menu_tab_width(s, t);
            if (px >= tx && px < tx + tw) {
                c->flags &= ~(FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
                c->menu_cursor = (t << 16) | 0u;
                hh->menu_scroll = 0u;
                wake_ui_frame(c, 0);
                return;
            }
            tx += tw;
        }
        return;
    }

    /* 3. Full [DISP] Technical Sheet open (live 16.7mm control cell at x=444..888, y=68..160) */
    if (c->flags & FLAG_INFO_OPEN) {
        if (py >= 68 && py < 160 && px >= 444 && px < 888) {
            if (apply_menu_delta(c, (px < 666) ? -1 : +1)) {
                launch_wifi_native(c);
                return;
            }
        } else {
            c->flags &= ~FLAG_INFO_OPEN;
        }
        wake_ui_frame(c, 0);
        return;
    }

    /* 4. Bottom Unified INFO + Touch Action Bar (y >= 512): right button exits, rest opens [DISP] */
    if (py >= 512) {
        if (px >= 794) {
            c->flags &= ~(FLAG_MENU_OPEN | FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
            wake_ui_frame(c, 1);
        } else if (rcnt > 0u) {
            c->flags |= FLAG_INFO_OPEN;
            wake_ui_frame(c, 0);
        }
        return;
    }

    /* 5. Main Content Area (y = 68..500, 432px exact!) */
    if (rcnt == 0u || py < 68 || py >= 500) return;

    if (tab == TAB_FAV) {
        if (px >= 886 && rcnt > 8u) {
            row = (row >= 8u) ? 0u : 8u;
            c->menu_cursor = (tab << 16) | row;
            wake_ui_frame(c, 0);
            return;
        }
        if (px < 12 || px >= 888) return;
        uint32_t col = (px >= 450) ? 1u : 0u;
        uint32_t rrow = div_u32((uint32_t)(py - 68), 111u);
        if (rrow > 3u) return;
        uint32_t pg = (row >= 8u) ? 1u : 0u;
        uint32_t target = pg * 8u + rrow * 2u + col;
        if (target >= rcnt) return;

        int32_t tile_x = 12 + (int32_t)(col * 444u);
        int32_t tile_y = 68 + (int32_t)(rrow * 111u);
        int32_t lx = px - tile_x;
        int32_t ly = py - tile_y;
        uint32_t iid = flat_item_id(tab, target);

        /* Top-right star corner unpins immediately */
        if (lx >= 384 && ly <= 34) {
            toggle_item_fav(c, iid);
            wake_ui_frame(c, 1);
            return;
        }
        if (target == row) {
            if (iid == ITEM_WIFI_AP) {
                launch_wifi_native(c);
                return;
            }
            /* Wide thumb targets aligned with ‹ (318..366) and › (370..418) buttons (split lx=368) */
            if (lx >= 230 && ly >= 34) {
                (void)apply_menu_delta(c, (lx < 368) ? -1 : +1);
            } else {
                (void)apply_menu_ok_action(c);
            }
        } else {
            c->menu_cursor = (tab << 16) | target;
        }
        wake_ui_frame(c, 0);
        return;
    }

    /* Unified 72px Framed 2-Column List hit-test (ALL 5 tabs including 4 AUDIO!) */
    if (px < 12 || px >= 888) return;
    if (tab == 3u && py >= 356) return; /* Audio Studio VU panel below 4x72px table */
    uint32_t max_vis = (tab == 3u) ? 4u : 6u;
    int32_t  mid_y   = (tab == 3u) ? 212 : 284;
    if (rcnt > max_vis && px >= 878) {
        /* Tap internal right scrollbar rail: jump to top or bottom of list */
        uint32_t new_row = (py < mid_y) ? 0u : (rcnt - 1u);
        c->menu_cursor = (tab << 16) | new_row;
        wake_ui_frame(c, 0);
        return;
    }
    uint32_t slot = div_u32((uint32_t)(py - 68), 72u);
    if (slot >= max_vis) return;
    uint32_t sc = sync_menu_scroll(hh, tab, row, rcnt);
    uint32_t target = sc + slot;
    if (target >= rcnt) return;

    uint32_t iid = flat_item_id(tab, target);
    if (px < 68) {
        /* Wide 56px (4.2mm) left star gutter (x=12..68): 1-tap pin/unpin ★ Favorite! */
        toggle_item_fav(c, iid);
        wake_ui_frame(c, 1);
        return;
    }
    if (target == row) {
        if (iid == ITEM_WIFI_AP) {
            launch_wifi_native(c);
            return;
        }
        if (px >= 444) {
            /* Huge 16.7mm thumb halves: left half (444..666) = -1, right half (666..888) = +1 */
            (void)apply_menu_delta(c, (px < 666) ? -1 : +1);
        } else {
            (void)apply_menu_ok_action(c);
        }
    } else {
        c->menu_cursor = (tab << 16) | target;
    }
    wake_ui_frame(c, 0);
}

/* -------------------------------------------------------------------------
 * Hook #2: Task 240 UI Input & 100Hz Tick Hook (0x0608B904)
 * ------------------------------------------------------------------------- */
int osd_key_hook_impl(UiMsg *msg) {
    volatile OsdCtrl *c = get_ctrl();
    uint32_t mid = msg->msg_id;

    if (mid == MSG_ID_TICK) {
        c->tick_cnt++;
        if (c->status_timer > 0u) c->status_timer--;
        raw_rec_tick_100hz(c);
        volatile OsdHist *hh = get_hist();
        if (is_movie_recording()) {
            if (!hh->was_rec) {
                hh->rec_min = 0u;
                hh->rec_sec = 0u;
                hh->rec_sub100 = 0u;
                hh->was_rec = 1u;
            } else if (++hh->rec_sub100 >= 100u) {
                hh->rec_sub100 = 0u;
                if (++hh->rec_sec >= 60u) {
                    hh->rec_sec = 0u;
                    hh->rec_min++;
                }
            }
        } else {
            hh->was_rec = 0u;
        }
        if (hh->sr_toast_timer > 0u) {
            hh->sr_toast_timer--;
            if (hh->sr_toast_timer == 0u) {
                c->last_hud_fb = 0u;
                wake_ui_frame(c, 0);
            }
        }
        if (hh->sr_state != 0u) {
            uint32_t taken = hires_shots_taken(hh);
            int bad_mode = is_creative_video_mode() || is_movie_recording()
                        || (*(volatile uint8_t *)ADDR_PLAYBACK_SUBSTATE == 2u);
            if (hh->sr_state == 1u) {
                /* SR_WAIT_READY: supports both fast native [H] burst (~300ms/shot) and [S] single! */
                if (bad_mode) {
                    stop_hires_burst_now(hh, 0);
                } else if (taken >= (uint32_t)hh->sr_target) {
                    stop_hires_burst_now(hh, 1);
                    wake_ui_frame(c, 0);
                } else {
                    if (hh->sr_phys_held > 0u) hh->sr_phys_held--;
                    uint32_t phys_shtr = *(volatile uint32_t *)ADDR_PHYS_HELD_W0
                                       & (KEY_SHUTTER_FULL | KEY_SHUTTER_HALF);
                    if (phys_shtr != 0u) {
                        /* Never time out while user holds physical shutter (long AF-S / long exposure) */
                        if (hh->sr_timer < 250u) hh->sr_timer = 250u;
                        hh->sr_drive_overridden = 0u;
                    } else {
                        if (hh->sr_timer > 0u) hh->sr_timer--;
                        if (hh->sr_burst_mode != 0u && hh->sr_phys_held == 0u && taken >= 1u && !is_still_capture_busy()) {
                            /* Fallback if physical release bypassed HW_KEY hook: re-latch Burst [H] */
                            hh->sr_saved_drive      = (uint8_t)(*(volatile uint16_t *)ADDR_STILL_SHOT_SEQ);
                            hh->sr_drive_overridden = 0u;
                            hh->sr_phys_held        = 5u;
                            hh->sr_timer            = 200u; /* 2.00s per-frame stall watchdog */
                            hh->sr_state            = 4u;   /* SR_BURST_HOLD */
                            ((void (*)(uint32_t, uint32_t))FN_INJECT_KEY_W0)(KEY_SHUTTER_FULL, 0u);
                            wake_ui_frame(c, 0);
                        } else if (hh->sr_phys_held == 0u && !is_still_capture_busy()) {
                            if (taken == 0u) {
                                /* Give slow AF-S / release lag 250ms (25 idle ticks) before aborting */
                                if (++hh->sr_drive_overridden >= 25u) {
                                    stop_hires_burst_now(hh, 0);
                                    wake_ui_frame(c, 0);
                                }
                            } else if (++hh->sr_drive_overridden >= 2u) {
                                hh->sr_saved_drive      = (uint8_t)(*(volatile uint16_t *)ADDR_STILL_SHOT_SEQ);
                                hh->sr_drive_overridden = 0u;
                                hh->sr_phys_held        = 3u;   /* 30ms min S1+S2 hold */
                                hh->sr_timer            = 150u; /* 1.50s max hold for AF + shutter start */
                                hh->sr_state            = 2u;   /* SR_HOLD_UNTIL_FIRED */
                                ((void (*)(uint32_t, uint32_t))FN_INJECT_KEY_W0)(KEY_SHUTTER_FULL, 0u);
                                wake_ui_frame(c, 0);
                            }
                        } else {
                            hh->sr_drive_overridden = 0u;
                            if (hh->sr_timer == 0u) {
                                stop_hires_burst_now(hh, 0);
                                wake_ui_frame(c, 0);
                            }
                        }
                    }
                }
            } else if (hh->sr_state == 2u) {
                /* SR_HOLD_UNTIL_FIRED ([S] Single): hold S1+S2 until ADDR_STILL_SHOT_SEQ advances */
                if (hh->sr_phys_held > 0u) hh->sr_phys_held--;
                if (hh->sr_timer > 0u) hh->sr_timer--;
                uint16_t cur_seq = *(volatile uint16_t *)ADDR_STILL_SHOT_SEQ;
                int shot_fired = ((uint8_t)cur_seq != hh->sr_saved_drive);
                if (bad_mode) {
                    stop_hires_burst_now(hh, 0);
                } else if ((shot_fired && hh->sr_phys_held == 0u) || hh->sr_timer == 0u) {
                    ((void (*)(uint32_t, uint32_t))FN_INJECT_KEY_W0)(KEY_SHUTTER_FULL | KEY_SHUTTER_HALF, 2u);
                    taken = hires_shots_taken(hh);
                    if (taken >= (uint32_t)hh->sr_target) {
                        stop_hires_burst_now(hh, 1);
                        wake_ui_frame(c, 0);
                    } else if (shot_fired) {
                        hh->sr_release_sent     = 0u;
                        hh->sr_drive_overridden = 0u;
                        hh->sr_phys_held        = 4u;   /* 40ms settle so new shot enters busy state */
                        hh->sr_timer            = 500u; /* 5.00s per-shot watchdog */
                        hh->sr_state            = 1u;   /* SR_WAIT_READY */
                        wake_ui_frame(c, 0);
                    } else if (++hh->sr_release_sent >= 3u) {
                        stop_hires_burst_now(hh, 0);
                        wake_ui_frame(c, 0);
                    } else {
                        hh->sr_drive_overridden = 0u;
                        hh->sr_phys_held        = 12u;  /* 120ms backoff before retry */
                        hh->sr_timer            = 500u;
                        hh->sr_state            = 1u;
                    }
                }
            } else if (hh->sr_state == 4u) {
                /* SR_BURST_HOLD ([H] Burst): keep logical S2 latched continuously and cut pile at target! */
                if (hh->sr_phys_held > 0u) hh->sr_phys_held--;
                if (bad_mode) {
                    stop_hires_burst_now(hh, 0);
                } else if (taken >= (uint32_t)hh->sr_target) {
                    stop_hires_burst_now(hh, 1);
                    wake_ui_frame(c, 0);
                } else {
                    uint8_t cur_seq8 = (uint8_t)(*(volatile uint16_t *)ADDR_STILL_SHOT_SEQ);
                    if (cur_seq8 != hh->sr_saved_drive) {
                        hh->sr_saved_drive = cur_seq8;
                        hh->sr_timer       = 200u; /* reset 2.00s stall watchdog on every shot */
                        wake_ui_frame(c, 0);
                    } else if (hh->sr_timer > 0u) {
                        hh->sr_timer--;
                    } else {
                        stop_hires_burst_now(hh, 0);
                        wake_ui_frame(c, 0);
                    }
                }
            } else if (hh->sr_state == 3u) {
                if (hh->sr_timer > 0u) hh->sr_timer--;
                if (hh->sr_timer == 0u) {
                    hh->sr_state            = 0u;
                    hh->sr_burst_mode       = 0u;
                    hh->sr_phys_held        = 0u;
                    hh->sr_release_sent     = 0u;
                    hh->sr_drive_overridden = 0u;
                }
            }
        }
        if (hh->fav_toast_timer > 0u) {
            hh->fav_toast_timer--;
            if (hh->fav_toast_timer == 0u && (c->flags & FLAG_MENU_OPEN)) {
                c->last_menu_tab = 0xFFFFFFFFu;
                wake_ui_frame(c, 1);
            }
        }
        if ((c->flags & FLAG_MENU_OPEN) && hh->set_holding && !hh->set_long_fired) {
            if ((uint32_t)(c->tick_cnt - hh->set_hold_start) >= 50u) {
                hh->set_long_fired = 1u;
                hh->last_set_tick  = 0u;
                hh->last_set_item  = 0xFFFFFFFFu;
                c->flags &= ~(FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
                toggle_item_fav(c, hh->set_hold_item);
                wake_ui_frame(c, 1);
            }
        } else if (!(c->flags & FLAG_MENU_OPEN)) {
            hh->set_holding     = 0u;
            hh->set_long_fired  = 0u;
        }
        /* Native Capacitive Touchscreen polling — Finger #0 (LCD only, EVF nose-tap guarded!)
         * Instant zero-lag press on non-scrollable views; smooth vertical drag (>=28px) + crisp tap
         * on release for scrollable body views (1 CAPTEUR 9 rows & 2-page ★ HOME). */
        if (hh->touch_cooldown > 0u) hh->touch_cooldown--;
        if ((c->flags & FLAG_MENU_OPEN) && c->last_lcdevf == 0u) {
            uint16_t tph = *(volatile uint16_t *)ADDR_TPL_PHASE;
            int touching = (tph == 1u || tph == 3u);
            if (!touching) {
                if (hh->touch_was_down && !hh->touch_dragged && hh->touch_cooldown == 0u) {
                    hh->touch_cooldown = 12u;
                    handle_menu_touch_tap(c, (int32_t)hh->touch_down_x, (int32_t)hh->touch_down_y);
                }
                hh->touch_was_down = 0u;
                hh->touch_dragged  = 0u;
            } else {
                uint32_t rx = *(volatile uint16_t *)ADDR_TPL_X;
                uint32_t ry = *(volatile uint16_t *)ADDR_TPL_Y;
                if (rx < 640u && ry < 480u) {
                    int32_t px = (int32_t)((rx * 45u) >> 5);
                    int32_t py = (int32_t)((ry * 5u) >> 2);
                    uint32_t t_tab = (c->menu_cursor >> 16);
                    if (t_tab >= NUM_TABS) t_tab = 0u;
                    uint32_t t_rcnt    = tab_row_count(t_tab);
                    uint32_t t_max_vis = (t_tab == TAB_FAV) ? 8u : ((t_tab == 3u) ? 4u : 6u);
                    int32_t  t_bot_y   = (t_tab == 3u) ? 356 : 500;
                    int scrollable_tab  = ((c->flags & (FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN)) == 0u)
                                       && (t_rcnt > t_max_vis);
                    int scrollable_body = scrollable_tab && (py >= 68 && py < t_bot_y);
                    if (!hh->touch_was_down) {
                        hh->touch_was_down = 1u;
                        hh->touch_down_x   = (int16_t)px;
                        hh->touch_down_y   = (int16_t)py;
                        hh->touch_dragged  = 0u;
                        if (!scrollable_body && hh->touch_cooldown == 0u) {
                            hh->touch_dragged  = 1u;
                            hh->touch_cooldown = 14u;
                            handle_menu_touch_tap(c, px, py);
                        }
                    } else if (tph == 3u && scrollable_tab
                               && hh->touch_down_y >= 68 && hh->touch_down_y < t_bot_y) {
                        int32_t dy = py - (int32_t)hh->touch_down_y;
                        if (dy <= -28 || dy >= 28) {
                            uint32_t cur_r = (c->menu_cursor & 0xFFFFu);
                            if (cur_r >= t_rcnt) cur_r = 0u;
                            int moved = 0;
                            if (t_tab == TAB_FAV) {
                                uint32_t want_r = (dy <= -28) ? 8u : 0u;
                                if ((want_r == 8u && cur_r < 8u) || (want_r == 0u && cur_r >= 8u)) {
                                    cur_r = want_r;
                                    moved = 1;
                                }
                            } else {
                                uint32_t sc = sync_menu_scroll(hh, t_tab, cur_r, t_rcnt);
                                uint32_t max_sc = t_rcnt - t_max_vis;
                                if (dy <= -28 && sc < max_sc) {
                                    sc++;
                                    if (cur_r < sc) cur_r = sc;
                                    hh->menu_scroll = (uint8_t)sc;
                                    moved = 1;
                                } else if (dy >= 28 && sc > 0u) {
                                    sc--;
                                    if (cur_r >= sc + t_max_vis) cur_r = sc + t_max_vis - 1u;
                                    hh->menu_scroll = (uint8_t)sc;
                                    moved = 1;
                                }
                            }
                            hh->touch_dragged = 1u;
                            hh->touch_down_y  = (int16_t)py;
                            if (moved) {
                                c->menu_cursor = (t_tab << 16) | cur_r;
                                wake_ui_frame(c, 0);
                            }
                        }
                    }
                }
            }
        } else {
            hh->touch_was_down = 0u;
            hh->touch_dragged  = 0u;
        }
        if (!(c->flags & FLAG_MENU_OPEN) && hh->fn4_hold > 0u && hh->fn4_hold < 200u) {
            hh->fn4_hold++;
            if (hh->fn4_hold == 38u) {
                if (is_video_liveview_screen(*(volatile uint16_t *)ADDR_UI_SCREEN_ID)) {
                    if (c->last_lcdevf != 0u) {
                        int cur = (c->hud_evf_prof < HUD_PROF_COUNT) ? (int)c->hud_evf_prof : (int)HUD_PROF_MINIMAL;
                        c->hud_evf_prof = (uint8_t)wrap_ring(cur, +1, (int)HUD_PROF_COUNT);
                    } else {
                        int cur = (c->hud_lcd_prof < HUD_PROF_COUNT) ? (int)c->hud_lcd_prof : (int)HUD_PROF_TOP;
                        c->hud_lcd_prof = (uint8_t)wrap_ring(cur, +1, (int)HUD_PROF_COUNT);
                    }
                    c->last_hud_fb = 0u;
                    c->last_menu_tab = 0xFFFFFFFFu;
                    wake_ui_frame(c, 1);
                }
                hh->fn4_hold = 250u;
            }
        }
        uint16_t scr = *(volatile uint16_t *)ADDR_UI_SCREEN_ID;
        if (!(c->flags & FLAG_MENU_OPEN) && c->last_hud_fb != 0u && !is_movie_recording() && !is_raw_rec_active()) {
            int lv_gone = (!is_vou0_pic_visible()) || (scr < 0x1000u) || (scr >= 0x3000u)
                       || (*(volatile uint8_t *)ADDR_PLAYBACK_SUBSTATE == 2u);
            if (lv_gone) {
                clear_stale_overlay_fb(c);
            }
        }
        if (scr != (uint16_t)c->last_ui_screen) {
            c->last_ui_screen = scr;
            c->last_hud_fb = 0u;
            hh->fn4_hold = 0u;
            if ((c->flags & FLAG_MENU_OPEN) && (scr < 0x1000u || scr >= 0x3000u)) {
                c->flags &= ~(FLAG_MENU_OPEN | FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
                c->last_menu_fb = 0u;
                c->clear_pending_fb = 0u;
                c->ui_settle = 12u;
            } else if (c->flags & FLAG_MENU_OPEN) {
                if (scr == 0x1001u) {
                    c->last_menu_tab = 0xFFFFFFFFu;
                    wake_ui_frame(c, 1);
                }
            } else {
                c->ui_settle = 12u;
            }
        } else if (c->ui_settle > 0u) {
            c->ui_settle--;
        }

        /* Fast 20ms (50Hz) Mode-Dial Independent Video <-> Photo Aspect Ratio Sync:
         * Panasonic shares one EEPROM slot (0x05FCF0D0) where 0x0300 means 3:2 OG in Video
         * but 16:9 crop in Photo. Remembering Video & Photo ratios independently ensures
         * switching the Mode Dial never corrupts the other mode (defaulting both to 3:2 OG
         * so framing stays locked 1.500:1 across Video <-> Photo unless customized!). */
        if ((c->tick_cnt & 1u) == 0u && is_any_shooting_screen(scr) && !is_movie_recording()
            && *(volatile uint8_t *)ADDR_MODE_SW_BUSY == 0u) {
            uint32_t cfg = *(volatile uint32_t *)ADDR_G_CONFIG_FLAGS;
            uint32_t pwh = *(volatile uint32_t *)ADDR_G_PHOTO_RAW_WH;
            int has_both_og = (cfg != 0xFFFFFFFFu) && ((cfg & (1u << 5)) != 0u)
                           && (pwh != 0u && pwh != 0xFFFFFFFFu && (pwh & 0xFFFFu) >= 4000u);
            uint8_t cur_vid = is_creative_video_mode() ? 1u : 0u;
            uint16_t ar     = *(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO;
            uint16_t ram_ar = *(volatile uint16_t *)ADDR_RAM_ASPECT_MIRROR;
            uint8_t ar_code = ((ar & 0xFFu) == 0u && (ar >> 8) >= 1u && (ar >> 8) <= 4u)
                            ? (uint8_t)(ar >> 8) : 0u;
            int need_init = (!hh->mode_init)
                         || (c->vid_aspect_code < 1u || c->vid_aspect_code > 4u)
                         || (c->pho_aspect_code < 1u || c->pho_aspect_code > 4u);
            if (need_init) {
                uint8_t def_v = default_vid_aspect_code();
                uint8_t def_p = default_pho_aspect_code();
                if (cur_vid) {
                    c->vid_aspect_code = (ar_code != 0u) ? ar_code : def_v;
                    if (c->pho_aspect_code < 1u || c->pho_aspect_code > 4u) c->pho_aspect_code = def_p;
                } else {
                    if (c->vid_aspect_code < 1u || c->vid_aspect_code > 4u) c->vid_aspect_code = def_v;
                    /* If Photo booted/hotswapped with 0x0300 (16:9) left over in shared EEPROM from
                     * Video 3:2 OG, snap Photo cleanly back to its default full-sensor OG ratio! */
                    if (has_both_og && ar_code == 3u) {
                        c->pho_aspect_code = def_p;
                        set_sensor_aspect_ratio((uint16_t)def_p << 8);
                    } else {
                        c->pho_aspect_code = (ar_code != 0u) ? ar_code : def_p;
                    }
                }
                hh->mode_init      = 1u;
                hh->last_is_vid    = cur_vid;
                hh->og_pair_active = 1u;
                hh->og_sw_cnt      = 0u;
            } else if (cur_vid != hh->last_is_vid) {
                hh->og_sw_cnt++;
                if ((hh->og_sw_cnt & 3u) == 1u) {
                    /* Apply immediately on tick 1 (~20ms) and re-verify on ticks 5 (~100ms) & 9 (~180ms) */
                    uint8_t tgt_code   = cur_vid ? c->vid_aspect_code : c->pho_aspect_code;
                    uint16_t target_ar = (uint16_t)tgt_code << 8;
                    if (tgt_code >= 1u && tgt_code <= 4u && (ar != target_ar || ram_ar != target_ar)) {
                        set_sensor_aspect_ratio(target_ar);
                    }
                    uint16_t post_eep = *(volatile uint16_t *)ADDR_EEP_ASPECT_RATIO;
                    uint16_t post_ram = *(volatile uint16_t *)ADDR_RAM_ASPECT_MIRROR;
                    int settled = (tgt_code < 1u || tgt_code > 4u)
                               || (post_eep == target_ar && post_ram == target_ar && hh->og_sw_cnt >= 9u)
                               || (hh->og_sw_cnt >= 21u);
                    if (settled) {
                        hh->last_is_vid = cur_vid;
                        hh->og_sw_cnt   = 0u;
                    }
                    if (c->flags & FLAG_MENU_OPEN) {
                        c->last_menu_tab = 0xFFFFFFFFu;
                        wake_ui_frame(c, 1);
                    }
                }
            } else {
                hh->og_sw_cnt = 0u;
                /* Adopt changes made via Panasonic's stock menu / Q.Menu into the active mode's slot */
                if (ar_code != 0u && ar == ram_ar) {
                    if (cur_vid) c->vid_aspect_code = ar_code;
                    else         c->pho_aspect_code = ar_code;
                }
            }
        }

        if (c->ui_settle == 0u && (c->tick_cnt & 1u) == 0u) {
            if ((c->tick_cnt & 3u) == 0u) {
                int is_lv = is_any_shooting_screen(scr);
                if ((c->flags & FLAG_MENU_OPEN) && is_lv) {
                    uint32_t cur_vid_bit = is_creative_video_mode() ? 1u : 0u;
                    if (((c->last_menu_tab >> 30) & 1u) != cur_vid_bit) {
                        c->last_menu_tab = 0xFFFFFFFFu;
                        wake_ui_frame(c, 1);
                    } else if (compute_menu_state(c) != c->last_menu_state) {
                        wake_ui_frame(c, 0);
                    }
                }
                sync_menu_gfx1_visibility(c);
                uint32_t vl = *(volatile uint32_t *)ADDR_VU_LEVEL_L;
                uint32_t vr = *(volatile uint32_t *)ADDR_VU_LEVEL_R;
                if (vl > 16u) vl = 0u;
                if (vr > 16u) vr = 0u;
                hh->hist_l[hh->head] = (uint8_t)vl;
                hh->hist_r[hh->head] = (uint8_t)vr;
                hh->head = (uint16_t)((hh->head + 1u >= VU_HIST_COLS) ? 0u : (hh->head + 1u));
                if ((c->flags & FLAG_NEED_LUT_SYNC) && is_lv) {
                    c->flags &= ~FLAG_NEED_LUT_SYNC;
                    commit_isp_style();
                }
                if (c->wifi_cmd != 0u && is_lv) {
                    uint32_t wcmd = c->wifi_cmd;
                    c->wifi_cmd = 0u;
                    if (wcmd == WIFI_CMD_UPLOAD_YP3) {
                        volatile const uint32_t *src_u = (volatile const uint32_t *)(ADDR_CUSTOM_LUT_BASE | 0x80000000u);
                        volatile uint32_t *dst_c = (volatile uint32_t *)ADDR_CUSTOM_LUT_BASE;
                        for (uint32_t i = 0; i < (0x8ECu >> 2); i++) dst_c[i] = src_u[i];
                        clean_dcache_range(ADDR_CUSTOM_LUT_BASE, 0x8ECu);
                        c->active_film_bank = 8u;
                        route_slot27_bank(c, 8u);
                        ((void (*)(uint32_t))FN_APPLY_PHOTO_STYLE)(6u);
                        commit_isp_style();
                    } else if (wcmd == WIFI_CMD_COMMIT_BANK) {
                        route_slot27_bank(c, c->active_film_bank);
                        ((void (*)(uint32_t))FN_APPLY_PHOTO_STYLE)(6u);
                        commit_isp_style();
                    } else if (wcmd == WIFI_CMD_COMMIT_ISP) {
                        uint32_t m = *(volatile uint32_t *)ADDR_G_ISP_ORGANIC_UNC;
                        if (m <= 2u) {
                            *(volatile uint32_t *)ADDR_G_ISP_ORGANIC = m;
                            clean_dcache_range(ADDR_G_ISP_ORGANIC, 4u);
                            commit_isp_style();
                        }
                    }
                    c->last_hud_fb = 0u;
                    c->last_menu_tab = 0xFFFFFFFFu;
                    wake_ui_frame(c, 1);
                }
                c->last_tick_frame_cnt = c->frame_cnt;
                draw_front_if_vou0_idle(c, 0);
            } else if (is_fc_overlay_mode(c->false_color_mode)
                       || (c->waveform_mode != WF_OFF && c->waveform_mode < WF_COUNT)) {
                /* High-speed ~26 Hz idle scope refresh when False Color or Waveform is active */
                draw_front_if_vou0_idle(c, 0);
            }
        }
        return ((int (*)(UiMsg *))FN_STOCK_UI_DISPATCH)(msg);
    }

    if ((c->flags & FLAG_MENU_OPEN) && msg->src_id == SRC_ID_TOUCH_PANEL && msg->payload != 0) {
        /* Exact ROM Task 240 touch cleanup & state-machine sync (0x0608B9DA..0x0608BA34):
         * frees both RTOS touch pool blocks and acknowledges the touch flag identically to ROM,
         * while bypassing 0x062B2788 / 0x062C806C so zero phantom Touch-AF / Q.Menu clicks leak
         * onto LiveView underneath the Yi Peng menu! */
        int rc = ((int (*)(UiMsg *))FN_STOCK_UI_DISPATCH)(msg);
        if (rc != 0) return rc;
        uint32_t raw[4], out[4];
        raw[0] = msg->payload[0];
        raw[1] = msg->payload[1];
        raw[2] = msg->payload[2];
        raw[3] = msg->payload[3];
        out[0] = raw[0]; out[1] = raw[1]; out[2] = raw[2]; out[3] = raw[3];
        ((void (*)(void *))FN_FREE_TOUCH_POOL)(msg->payload);
        ((void (*)(uint32_t, uint32_t))FN_ACK_TOUCH_EVT)(raw[1], 1u);
        uint32_t tag = raw[0] & 0xFFu;
        if (tag == 0u) {
            ((void (*)(const uint32_t *, uint32_t *))FN_PARSE_TOUCH_EVT)(raw, out);
        } else if (tag == 1u) {
            ((void (*)(uint32_t, uint32_t))FN_TOUCH_RAW1_EVT)(raw[1], raw[2]);
        }
        return 1;
    }

    if ((c->flags & FLAG_KEY_INTERCEPT) && mid == MSG_ID_HW_KEY && (msg->src_id & 0xFFFFu) == 0x0012u && msg->payload != 0) {
        /* Exact ROM-verified 84-byte MSG_ID_HW_KEY struct (0x0627BC5E..0x0627BDF8):
         *   payload[1]       : initial button press (Word 0)
         *   payload[1|2]     : press + repeat + Control Wheel detents (0x04000000/0x08000000)
         *   payload[3]       : button release (Word 0)
         *   payload[5|6]     : Front Dial (0x01/0x02) + Rear Dial (0x04/0x08) + Grip Dials!
         *   payload[9|10]    : 8-Way AF Joystick (0x01..0x08) + Joystick Center Push (0x10)!
         */
        uint32_t w0_press = msg->payload[1];
        uint32_t w0_step  = msg->payload[1] | msg->payload[2];
        uint32_t w0_rel   = msg->payload[3];
        uint32_t w1_dials = msg->payload[5] | msg->payload[6];
        uint32_t w2_joy   = msg->payload[9] | msg->payload[10];
        uint32_t w2_jpress= msg->payload[9];
        uint32_t trig     = get_trigger_key_mask(c);
        uint32_t tab_jump = (c->trig_mode == TRIG_FN4) ? KEY_Q_MENU
                          : ((c->trig_mode == TRIG_QMENU) ? (c->menu_toggle_key | KEY_FN4) : 0u);
        uint16_t scr      = *(volatile uint16_t *)ADDR_UI_SCREEN_ID;
        int is_lv         = is_any_shooting_screen(scr);

        uint32_t idx = c->key_event_cnt & 3u;
        c->key_event_cnt++;
        c->key_log[idx][0] = (msg->src_id & 0xFFFFu) | ((uint32_t)scr << 16);
        c->key_log[idx][1] = w0_step;
        c->key_log[idx][2] = w1_dials;
        c->key_log[idx][3] = w2_joy;

        {
            volatile OsdHist *hh = get_hist();
            uint8_t hr_n = hires_target_frames(c->hires_burst_mode);
            uint32_t shtr_mask = (KEY_SHUTTER_FULL | KEY_SHUTTER_HALF);
            if (hh->sr_state != 0u) {
                if (hh->sr_state != 3u && ((w0_press & ~shtr_mask) != 0u
                    || ((hh->sr_state == 1u || hh->sr_state == 4u) && hh->sr_phys_held == 0u
                        && (w0_press & KEY_SHUTTER_FULL) != 0u))) {
                    /* Any non-shutter button (or a 2nd full-shutter press mid-burst) immediately aborts */
                    stop_hires_burst_now(hh, 0);
                    wake_ui_frame(c, 0);
                    ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
                    return 1;
                }
                if (hh->sr_state == 1u && hh->sr_burst_mode != 0u && (w0_rel & shtr_mask) != 0u) {
                    /* Seamless native [H] Burst: swallow physical finger release during Shot #1 so
                     * ROM logical S2 ([0x08374040+3]) NEVER drops to 0 between Shot #1 and Shot #N! */
                    if (hires_shots_taken(hh) >= (uint32_t)hh->sr_target) {
                        stop_hires_burst_now(hh, 1);
                        wake_ui_frame(c, 0);
                        return ((int (*)(UiMsg *))FN_STOCK_UI_DISPATCH)(msg);
                    }
                    hh->sr_saved_drive      = (uint8_t)(*(volatile uint16_t *)ADDR_STILL_SHOT_SEQ);
                    hh->sr_drive_overridden = 0u;
                    hh->sr_phys_held        = 5u;   /* 50ms bounce guard before 2nd-press abort */
                    hh->sr_timer            = 200u; /* 2.00s per-shot stall watchdog */
                    hh->sr_state            = 4u;   /* SR_BURST_HOLD */
                    wake_ui_frame(c, 0);
                    ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
                    return 1;
                }
                if ((hh->sr_state == 2u || hh->sr_state == 4u)
                    && ((w0_step & shtr_mask) != 0u || (w0_rel & shtr_mask) != 0u)) {
                    /* Protect in-flight synthetic S1+S2 hold from stray physical shutter bounce */
                    ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
                    return 1;
                }
                if (hh->sr_state == 3u) {
                    /* Cooldown: let releases pass, ignore any queued shutter press */
                    if (w0_rel & shtr_mask) {
                        return ((int (*)(UiMsg *))FN_STOCK_UI_DISPATCH)(msg);
                    }
                    if (w0_step & shtr_mask) {
                        ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
                        return 1;
                    }
                }
            } else if (hr_n != 0u && !(c->flags & FLAG_MENU_OPEN) && is_lv
                       && !is_creative_video_mode() && !is_movie_recording()
                       && (w0_press & KEY_SHUTTER_FULL) != 0u) {
                /* Let Shot #1 fire 100% natively (zero Drive Dial mutation!). If physical Drive Dial
                 * is on Burst [H]/[M]/[L] (nibble==0), use native ~300ms/shot continuous hold cut at N;
                 * otherwise in [S] Single use fast ready-gated & seq-confirmed shutter steps. */
                uint32_t drive_nib = ((*(volatile uint32_t *)ADDR_DRIVE_STATE_W) >> 4) & 0xFu;
                hh->sr_start_seq        = *(volatile uint16_t *)ADDR_STILL_SHOT_SEQ;
                hh->sr_target           = hr_n;
                hh->sr_burst_mode       = (drive_nib == 0u) ? 1u : 0u;
                hh->sr_toast_timer      = 0u;
                hh->sr_phys_held        = 5u;   /* 50ms initial settle so Shot #1 enters busy state */
                hh->sr_release_sent     = 0u;   /* retry counter = 0 */
                hh->sr_drive_overridden = 0u;   /* idle-debounce counter = 0 */
                hh->sr_saved_drive      = (uint8_t)hh->sr_start_seq;
                hh->sr_timer            = 500u; /* 5.00s per-shot watchdog */
                hh->sr_state            = 1u;   /* SR_WAIT_READY */
                wake_ui_frame(c, 0);
            }
        }

        /* Autonomous FHD 12-bit RAW Video trigger & lockout (swallows stock H.264 REC!) */
        if (is_raw_rec_active()) {
            if (w0_press & (KEY_MOVIE | KEY_SHUTTER_FULL)) {
                ((void (*)(void))FN_RAW_REQUEST_STOP)();
                ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
                return 1;
            }
            uint32_t lock_m = KEY_MOVIE | KEY_SHUTTER_FULL | KEY_SHUTTER_HALF | KEY_PLAY
                            | KEY_Q_MENU | KEY_DELETE | KEY_FN4 | KEY_WIFI;
            if (((w0_step | w0_rel) & lock_m) != 0u) {
                ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
                return 1;
            }
        } else if (c->raw_video_mode != RAW_MODE_OFF && is_lv && is_creative_video_mode()) {
            if (w0_press & (KEY_MOVIE | KEY_SHUTTER_FULL)) {
                if (c->flags & FLAG_MENU_OPEN) {
                    c->flags &= ~(FLAG_MENU_OPEN | FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
                    sync_menu_gfx1_visibility(c);
                }
                raw_rec_try_start(c);
                ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
                return 1;
            }
            if (((w0_rel | msg->payload[2]) & KEY_MOVIE) != 0u) {
                ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
                return 1;
            }
        }

        if (w0_press & (KEY_PLAY | KEY_SHUTTER_HALF | KEY_SHUTTER_FULL | KEY_MOVIE)) {
            if (c->flags & FLAG_MENU_OPEN) {
                c->flags &= ~(FLAG_MENU_OPEN | FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
                sync_menu_gfx1_visibility(c);
            }
            return ((int (*)(UiMsg *))FN_STOCK_UI_DISPATCH)(msg);
        }

        if ((is_lv || (c->flags & FLAG_MENU_OPEN)) && ((w0_press & trig) || (w0_rel & trig) || ((msg->payload[2] & trig)))) {
            volatile OsdHist *hh = get_hist();
            if (w0_press & trig) {
                hh->fn4_hold = 0u;
                if (c->flags & FLAG_MENU_OPEN) {
                    c->flags &= ~(FLAG_MENU_OPEN | FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
                } else if (is_lv) {
                    c->flags |= FLAG_MENU_OPEN;
                    c->flags &= ~(FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
                }
                wake_ui_frame(c, 1);
            }
            ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
            return 1;
        }

        if (c->flags & FLAG_MENU_OPEN) {
            volatile OsdHist *hh = get_hist();
            uint32_t tab = (c->menu_cursor >> 16);
            if (tab >= NUM_TABS) tab = 0u;
            uint32_t rcnt = tab_row_count(tab);
            uint32_t row = (c->menu_cursor & 0xFFFFu);
            if (rcnt == 0u || row >= rcnt) row = 0u;

            if (w0_press & KEY_DISPLAY) {
                hh->set_holding = 0u;
                hh->set_long_fired = 0u;
                if (rcnt > 0u) {
                    c->flags &= ~FLAG_LIVE_PREVIEW;
                    c->flags ^= FLAG_INFO_OPEN;
                    wake_ui_frame(c, 0);
                }
                ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
                return 1;
            }

            uint32_t w2_jrel = msg->payload[11];
            int launch_wifi = 0;
            int handled = 1;

            if (tab_jump != 0u && (w0_press & tab_jump)) {
                /* Quick 1-thumb Tab Jump across Tabs 1..5 + FAV using the complementary button */
                hh->set_holding = 0u; hh->set_long_fired = 0u;
                c->flags &= ~(FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
                tab = (tab + 1u >= NUM_TABS) ? 0u : (tab + 1u);
                row = 0u;
            } else if (w1_dials & DIAL_FRONT_RIGHT) {
                /* Front Dial Right -> Next Tab */
                hh->set_holding = 0u; hh->set_long_fired = 0u;
                c->flags &= ~(FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
                tab = (tab + 1u >= NUM_TABS) ? 0u : (tab + 1u);
                row = 0u;
            } else if (w1_dials & DIAL_FRONT_LEFT) {
                /* Front Dial Left -> Previous Tab */
                hh->set_holding = 0u; hh->set_long_fired = 0u;
                c->flags &= ~(FLAG_LIVE_PREVIEW | FLAG_INFO_OPEN);
                tab = (tab == 0u) ? (NUM_TABS - 1u) : (tab - 1u);
                row = 0u;
            } else if ((w0_step & (KEY_DOWN | KEY_CTRL_DIAL_R)) || (w2_joy & JOY_DOWN)) {
                hh->set_holding = 0u; hh->set_long_fired = 0u;
                if (c->flags & FLAG_LIVE_PREVIEW) {
                    c->flags &= ~FLAG_LIVE_PREVIEW;
                    c->last_menu_fb = 0u;
                    ((void (*)(void))FN_UI_REFRESH_2)();
                } else if (rcnt > 0u) {
                    row = (row + 1u >= rcnt) ? 0u : (row + 1u);
                }
            } else if ((w0_step & (KEY_UP | KEY_CTRL_DIAL_L)) || (w2_joy & JOY_UP)) {
                hh->set_holding = 0u; hh->set_long_fired = 0u;
                if (c->flags & FLAG_LIVE_PREVIEW) {
                    c->flags &= ~FLAG_LIVE_PREVIEW;
                    c->last_menu_fb = 0u;
                    ((void (*)(void))FN_UI_REFRESH_2)();
                } else if (rcnt > 0u) {
                    row = (row == 0u) ? (rcnt - 1u) : (row - 1u);
                }
            } else if ((w0_press & KEY_CENTER) || (w2_jpress & JOY_CENTER)) {
                uint32_t cur_iid = (rcnt > 0u) ? flat_item_id(tab, row) : ITEM_SENSOR_FMT;
                if (c->flags & FLAG_INFO_OPEN) {
                    c->flags &= ~FLAG_INFO_OPEN;
                    hh->last_set_tick = 0u;
                    hh->set_holding = 0u; hh->set_long_fired = 0u;
                } else if (rcnt > 0u && hh->last_set_item == cur_iid && hh->last_set_tick != 0u
                           && (uint32_t)(c->tick_cnt - hh->last_set_tick) <= 45u) {
                    hh->last_set_tick = 0u;
                    hh->last_set_item = 0xFFFFFFFFu;
                    hh->set_holding = 0u; hh->set_long_fired = 0u;
                    c->flags &= ~FLAG_LIVE_PREVIEW;
                    apply_menu_reset_default(c);
                } else if (c->flags & FLAG_LIVE_PREVIEW) {
                    c->flags &= ~FLAG_LIVE_PREVIEW;
                    c->last_menu_fb = 0u;
                    hh->last_set_tick = 0u;
                    hh->set_holding = 0u; hh->set_long_fired = 0u;
                    ((void (*)(void))FN_UI_REFRESH_2)();
                } else if (rcnt > 0u) {
                    /* Arm long-press (500ms -> Pin/Unpin Favorite); short release runs OK/Live-Preview! */
                    hh->set_holding    = 1u;
                    hh->set_long_fired = 0u;
                    hh->set_hold_start = c->tick_cnt;
                    hh->set_hold_item  = (uint8_t)cur_iid;
                }
            } else if (((w0_rel & KEY_CENTER) || (w2_jrel & JOY_CENTER)) && hh->set_holding) {
                int was_long = hh->set_long_fired;
                hh->set_holding    = 0u;
                hh->set_long_fired = 0u;
                if (!was_long && rcnt > 0u) {
                    uint32_t cur_iid = flat_item_id(tab, row);
                    hh->last_set_tick = c->tick_cnt ? c->tick_cnt : 1u;
                    hh->last_set_item = cur_iid;
                    launch_wifi = apply_menu_ok_action(c);
                }
            } else if ((w0_step & KEY_RIGHT) || (w1_dials & DIAL_REAR_RIGHT) || (w2_joy & JOY_RIGHT)) {
                hh->set_holding = 0u; hh->set_long_fired = 0u;
                launch_wifi = apply_menu_delta(c, +1);
            } else if ((w0_step & KEY_LEFT) || (w1_dials & DIAL_REAR_LEFT) || (w2_joy & JOY_LEFT)) {
                hh->set_holding = 0u; hh->set_long_fired = 0u;
                launch_wifi = apply_menu_delta(c, -1);
            } else {
                handled = 0;
            }

            if (!handled) {
                /* Forward physical rotary switch events in payload[12..20] (Mode Dial M <-> M Video <-> C1..C3,
                 * Drive Dial, AF/MF lever, EVF eye sensor) to stock UI dispatch so mode changes execute live
                 * while Yi Peng OS stays open, while still swallowing stray ISO/WB button presses or releases! */
                uint32_t btn_any = w0_step | w0_rel | w1_dials | msg->payload[7] | w2_joy | msg->payload[11];
                if (btn_any == 0u) {
                    return ((int (*)(UiMsg *))FN_STOCK_UI_DISPATCH)(msg);
                }
                ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
                return 1;
            }
            c->menu_cursor = (tab << 16) | row;

            if (launch_wifi) {
                launch_wifi_native(c);
                ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
                return 1;
            }

            /* Immediate VSync wake (<16ms flip!) + front-buffer fallback if VOU0 idle */
            wake_ui_frame(c, 0);

            ((void (*)(int, void *))FN_FREE_KEY_POOL)(6, msg->payload);
            return 1;
        }
    }

    return ((int (*)(UiMsg *))FN_STOCK_UI_DISPATCH)(msg);
}

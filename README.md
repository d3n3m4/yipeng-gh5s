# Yi Peng (`yipeng-gh5s`)

Open-source firmware mod for the **Panasonic Lumix DC-GH5S (V2.5)**: true **Open Gate Video (`4080×2768` → `3680×2496`, 99.3% of the sensor)**, **Full-Sensor Still Photo 14-bit RAW (`4080×2768` `.RW2`, `11.29 MP`, 99.3% of the sensor)**, dynamic **`3:2` (`3744×2496`)**, **`4:3` (`3328×2496`)**, and **`1:1` Square (`2496×2496`)** 10-bit 4:2:2 internal video, **8+1 Hardware `9×9×9` 3D LUT Film Bank & Modular SD `.YP3` LUTs (`--film-sim`)**, **Yi Peng OS v4.9 (`--osd-cinema`, XL `32/26/20 px` anti-aliased `Noto Sans`, `< 16 ms` L1/L2 cached `60 Hz` rendering, 5 tabs × 6 rows = 30 live controls, native live shooting Photo Style & Tone ISP engine, double-click `SET` reset, 10 Cinema Guides, SD `YIPENG.CFG`, 5 languages, clean LiveView & HDMI)**, **5 GHz Wi-Fi Studio (`tools/yipeng_wifi_studio.py` + `wifi_web/`)**, native **24-bit LPCM** without the XLR1 adapter, **SD bitrate profiles**, **Video Guide Lines** in all aspect modes, and the **in-camera playback green-stripe fix**.

![Yi Peng GH5S 3:2 3744x2496 Low-Light Still](assets/yipeng_hero_3x2.jpg)
*Unedited `3744×2496` `24p` 10-bit 4:2:2 `V-Log L` frame grab (V-Log L → Rec.709 preview) from a 58 GB / 51.8 min real-world night shoot (113 consecutive clips, 0 decode errors).*

> **Legal Notice:** Independent open-source project, not affiliated with Panasonic. LUMIX and GH5S are trademarks of Panasonic Holdings Corporation. Contains **zero Panasonic firmware binaries, zero decrypted partitions, and zero keys** — supply your own official `GH5S_V25.bin`.

---

## Why the GH5S Is Uniquely Suited for Open Gate

Unlike standard 4:3 Micro Four Thirds cameras (GH5, GH6, GH7, G9 II — `17.3 × 13.0 mm`, `225 mm²`), the **DC-GH5S** uses Panasonic's oversized **multi-aspect Sony IMX294CJK** sensor (`4096 × 2778` active illuminated pixels, `4.63 µm` pitch, **`18.96 × 12.86 mm` = `243.9 mm²`**):

* **Larger than standard MFT Open Gate:** Stock Panasonic firmware only ever crops *inside* the `Ø 21.63 mm` MFT image circle (`16:9` uses width `4016` but sacrifices height `2256`; `4:3` uses height `2760` but sacrifices width `3680`). Unlocking **`4080 × 2768`** (`18.89 × 12.82 mm`, **`242 mm²`**) reads **99.3%** of the active sensor — **`+7.6%` larger than GH7 / G9 II 4:3 Open Gate** and **`+21%` larger than GH7 cropped to 3:2**.
* **Near-1:1 native pixel readout (no pixel binning, no line skipping):** `4080×2768` downscales by just `1.109×` to `3680×2496` (and `3840×2560` by `1.026×` to `3744×2496`) in a single hardware Venus Engine ISP pass — keeping native detail, fast ~15 ms rolling shutter, and **Dual Native ISO 400 / 2500** with **`+0.20 EV`** more total light gathered in Open Gate.
* **Fixed sensor (no IBIS stage) & cinema body:** No IBIS shift pushing the frame into the edge of the lens image circle, paired with 10-bit 4:2:2 internal MOV, pre-installed V-Log L, Timecode IN/OUT, and dual UHS-II SD slots.

![GH5S Multi-Aspect Sensor — Stock vs Yi Peng 3:2 vs Open Gate](assets/yipeng_sensor_open_gate.png)

---

## Features

### 1. Dynamic `4:3` ↔ `3:2` ↔ `Open Gate` ↔ `1:1` (Video Menu Page 1)
Relocates the 34-item Motion Picture menu (`0x081831c8 → 0x06AA1800` inside `program`, zero `postboot1` edits) to add Panasonic's native multilingual **`Aspect Ratio`** selector right under `Rec Quality`:

| Motion Picture → Aspect Ratio | 10-bit 4K/A Video (`23.98p / 24p / 25p`) | Sensor Readout | Active Area | LiveView / OSD / HDMI | Playback / Thumb |
|---|---|---|---|---|---|
| **`4:3`** | **`3328 × 2496`** *(stock Anamorphic)* | `3680 × 2760` | `218 mm²` (89.3%) | `4:3` | `1440×1080` / `320×240` |
| **`3:2`** *(or `16:9` by default)* | **`3744 × 2496`** *(3:2, `1.500:1`)* | `3840 × 2560` | `211 mm²` (86.4%) | `3:2` | `1620×1080` / `352×240` |
| **`16:9`** *(`--enable-open-gate`)* | **`3680 × 2496`** *(Open Gate, `1.474:1`)* | **`4080 × 2768`** | **`242 mm²` (99.3%)** | `3:2` *(full readout)* | `1620×1080` / `352×240` |
| **`1:1`** *(`--enable-1x1`)* | **`2496 × 2496`** *(Square 1:1)* | `2752 × 2752` | `162 mm²` (66.5%) | `1:1` | `1080×1080` / `240×240` |

![Dynamic Aspect Switching 4:3 vs 3:2 vs 1:1](assets/yipeng_modes_comparison.jpg)

#### Why Two Wide Modes (`3:2` and `Open Gate`)?
In Yi Peng **v1.0**, the `3:2` mode (`3840×2560 → 3744×2496`) was loosely called "Open Gate". In **v1.1**, the terminology is split cleanly (`--open-gate` is now **`--aspect-modes`**, with the old flag still accepted as a deprecated alias), and both modes coexist on the camera because each has a distinct optical trade-off:

| | **`3:2` (Yi Peng)** | **`Open Gate` (`--enable-open-gate`)** |
|---|---|---|
| **Sensor readout** | `3840 × 2560` (86.4% of IMX294) | **`4080 × 2768` (99.3% of IMX294)** |
| **Encoded 10-bit MOV** | `3744 × 2496` (`1.500:1`, `36,504` MBs) | `3680 × 2496` (`1.474:1`, `35,880` MBs) |
| **35mm crop factor** | `2.02×` (`25 mm → 50.6 mm` eq.) | **`1.90×`** (`25 mm → 47.4 mm`, `12 mm → 22.8 mm` eq.) |
| **MFT image circle (`Ø 21.63 mm`)** | **100% inside** (`Ø 21.37 mm`) — zero corner vignetting | `Ø 22.83 mm` — **`0.60 mm` overhang per corner** |
| **Best suited for** | Strict wide-angle MFT lenses, ready-to-deliver `3:2`, max horizontal pixel density (`3744 px`) | **+15.0% sensor area** (`+6.25%` W, `+8.13%` H, `+0.20 EV` total light), wider FOV (with a `0.71×` speedbooster on FF/APS-C glass, effective crop drops to **`1.35×`** — wider than Super 35!), post-stabilization margin, multi-aspect reframing (`3:2` / `16:9` / `2.39:1` / `9:16`) |

#### Why Does the **`16:9`** Menu Slot Activate `Open Gate` (or `3:2`)?
* On the GH5S, standard `16:9` video (**UHD 4K `3840×2160`** and **C4K `4096×2160`**) already has its own dedicated `Rec Quality` modes — so inside **10-bit 4K/A (Anamorphic)** mode, the `16:9` option of Panasonic's native `Aspect Ratio` menu is completely unused.
* Reusing Panasonic's built-in 4-entry `Aspect Ratio` selector (`4:3` / `3:2` / `16:9` / `1:1`) lets Yi Peng put all four modes on **Motion Picture Menu Page 1** without adding custom strings, breaking any menu language, or touching `postboot1`:
  * **Default (`--aspect-modes` only):** `16:9` maps to **`3:2`** (`3744×2496`) as a safe fallback with zero corner vignetting.
  * **With `--enable-open-gate`:** `16:9` switches to true **`Open Gate`** (`4080×2768 → 3680×2496`), while `3:2` remains `3744×2496` — letting you jump between zero-vignette `3:2` and full-sensor `Open Gate` in two clicks.

#### Hardware Limits & Safety Isolation
1. **H.264 Level 5.1 ceiling (`36,864` MB/frame):** `3744×2496` = `36,504` MB (**99.0%**) and Open Gate `3680×2496` = `35,880` MB (**97.3%**); `3792×2528` (`37,446`) and `3840×2560` (`38,400`) exceed L5.1.
2. **Fixed `84.00 MiB` `GaiaWork` DRAM partition:** `StartEnc` MV + Ref pools fit inside **`82.28 / 84.00 MiB`** (**98.0%**, `1.72 MiB` spare) with zero extra DRAM required.
3. **16×16-aligned sensor crop + underflow guards:** `4080×2768` avoids Panasonic's `(H+3)&~3` overflow at `2778 → 2780`, while saturating clamps at `0x061C4488`/`0x061C449A` prevent unsigned underflow in `4016 - W` / `2760 - H`.
4. **Mode isolation:** `29.97p` (`> L5.1`, unless `--allow-2997p`), `50p/60p` 8-bit, and **stock Still Photo RAW (`4:3` / `3:2` / `16:9` / `1:1`)** remain untouched.
5. **Green-stripe playback fix included:** Resizes `StartDec` MV (`0x110000 → 0x120000`) and `DPB[5]` (`0x07391f2c`, `37.22 MiB` headroom); plays back `4:3`, `3:2`, `Open Gate`, and `1:1` clips seamlessly on-camera.

### 2. SD Card Bitrate Profiles (`patches/bitrates.py`)
Use `--sd-profile` or override `--longg-bitrate` (`100–300` Mbps) / `--alli-bitrate` (`200–600` Mbps) (add `--scale-all-4k` to include C4K & UHD 4K). Because Open Gate encodes `3680×2496` (`9.19 MP`, `1.7%` fewer pixels than `3:2`), no extra bitrate overhead is required:

| `--sd-profile` | SD Card | 10-bit LongGOP | 10-bit ALL-Intra | Notes |
|---|---|---|---|---|
| **`v30-eco`** | Light UHS-I V30 | **`100 Mbps`** | **`200 Mbps`** | Smallest files |
| **`v30`** | Standard UHS-I V30 | **`150 Mbps`** *(stock)* | **`200 Mbps`** | **Verified on V30 SD** (`209.7 Mbps`, 0 errors, no speed warning) |
| **`v60`** *(default)* | UHS-II V60 | **`200 Mbps`** | **`400 Mbps`** *(stock)* | **Verified** (`31s` / `68.5s` clips + permanent NAND flash) |
| **`v90`** *(exp.)* | UHS-II V90 | **`250 Mbps`** | **`500 Mbps`** | Test in volatile RAM first |

### 3. Native `16-bit ↔ 24-bit` LPCM Audio (`--lpcm24-menu`)
Unlocks **`XLR Mic Adaptor Setting`** without spoofing DMW-XLR1 hardware detection (all internal/3.5 mm mic menus stay active):
* **`OFF` / `48kHz/16bit`**: 100% stock 16-bit LPCM (preserves 4ch Wind Cut ZNC).
* **`48kHz/24bit` (MOV)**: True 24-bit / 48 kHz LPCM (`pcm_s24be`) on internal & 3.5 mm mics via conditional 2ch DMA + TDM routing.
* **`96kHz/24bit`**: Greyed out without a physical DMW-XLR1; automatically re-enabled if one is attached.

### 4. Video Guide Line Unlock (`--gh7-extras`)
Removes the stock `16:9`-only check (`0x06357248`) so Panasonic's built-in **Video Guide Line** (`2.39:1` / `2.35:1`, etc.) works in `3:2`, `Open Gate`, `4:3`, and `1:1`.

### 5. Full-Sensor Still Photo 14-bit RAW (`--photo-full-raw`)
Overrides the Still Photo **`4:3`** slot (`3680×2760`, `10.16 MP`) to capture **99.3% of the oversized IMX294CJK sensor** in native 14-bit (mechanical) and 12-bit (electronic) **`.RW2`** — matching Open Gate video (`1.90×` 35mm crop, `+11.2%` vs stock `4:3`, `+14.9%` vs stock `3:2`) while leaving **`3:2`**, **`16:9`**, **`1:1`**, and **4K/A `4:3` Video** 100% stock:

* **Lifting Panasonic's `18.00 MiB` single-chunk DRAM cap (2 instructions):** At boot (`0x0618EBFC`), Panasonic slices free DRAM into `18.00 MiB` (`0x01200000`) chunks, and single-shot Still RAW DMA (`0x061ED8EE`) allocates from `Pool #2` (`Group 1`, `can_coalesce = 0`), causing any RAW `> 18.00 MiB` (`> ~10.3 MP`) to fail allocation. Redirecting `0x061ED95A` & `0x061ED956` to **`Pool #1`** (`Group 4`, `can_coalesce = 1`, already used inside `0x061ED8EE` up to `64.00 MiB`) unlocks full-sensor `19.72 MiB` 14-bit `.RW2` captures cleanly across single shots, `RAW+JPEG`, 12-bit `ESHTR`, and bursts.
* **Automatic `.RW2` metadata & wide LiveView:** Panasonic's `postboot2` RW2 writer (`0x073E2758`) automatically emits the full `SensorWidth` (`4104`), `SensorHeight` (`2784`), and `SensorBorders` (`4080×2768`) directly from `0x069B4C60` / `0x069B4D00` with zero `postboot2` edits, while `G_PHOTO_RAW_WH` widens Still Photo `4:3` LiveView framing.
* **Profiles:** `--photo-full-raw` defaults to **`4080x2768`** (`11.29 MP`, `4080×2784` in Darktable / `4104×2784` in LibRaw, zero Optical Black edges); optional **`4080x2760`** (`11.26 MP`) and **`4000x2760`** (`11.04 MP`).
* **In-camera `RAW+JPEG` note:** In `RAW+JPEG` mode, the accompanying `.JPG` stays stock `3680×2760` (`4:3`) while the `.RW2` contains the full `4080×2768` (`11.29 MP`) sensor frame.

### 6. Extended 8+1 Hardware `9×9×9` 3D LUT Film Bank & Modular SD `.YP3` LUTs (`--film-sim`)
Wires 4 unused entries (`slots 27..30`) in Panasonic's Venus Engine ISP 3D LUT table (`0x069C88A8`) plus a 9-entry descriptor bank (`0x06AA3080`) dynamically routed at 60 fps through `slot 27` using native **`b8 = 15` 8-bit signed-delta precision** (`program`-only, zero `postboot1`/`postboot2` edits):
* **4 Direct PhotoStyle Slots:** **`Portrait` → Kodak Portra 400** (or active Yi Peng LUT bank) · **`Scenery` → Fuji Classic Chrome** · **`Vivid` → Kodak Kodachrome 64** · **`Cinelike V` → CineStill 800T**.
* **4 Extended Fujifilm & Print Cinema Stocks (`0x06AC8000`):** **`Fuji ETERNA Cinema`** (soft cinematographic toe/shoulder, muted cyan/skin) · **`Fuji Classic Neg.`** (Superia filmic contrast, cool cyan shadows / warm highlights) · **`Fuji Nostalgic Neg.`** (New Color amber highlights, deep emerald shadows) · **`Kodak Vision3 2383 Print`** (classic theatrical print S-curve & split-tone).
* **Modular SD Card `.YP3` 3D LUT Hot-Loading (`tools/cube_to_yp3.py`):** Convert any standard `17³ / 33³ / 65³` `.cube` LUT into a CRC-32 verified `2,304`-byte `.YP3` hardware LUT (`LUT1.YP3` .. `LUT4.YP3` at SD root or `/YIPENG/`, Slot 1 `A:\` or Slot 2 `B:\`) and hot-swap it live from **`5. SYSTEM → SD Custom LUT`** with zero reflashing and zero reboot!
* Runs at 60 fps in LiveView, EVF, SOOC JPEG, and internal 10-bit video at base ISO 160 while keeping 14-bit `.RW2` RAW **100% unmodified** and preserving all stock Creative Controls, Monochrome filters, `Standard`, `Natural`, `Cinelike D`, `V-Log L`, `HLG`, `Like709`, and `L.Monochrome D`.

### 7. Yi Peng OS v4.9 Custom Camera & Cinema OS (`--osd-cinema`)
Freestanding Thumb-2 C engine (`osd_c/osd_cinema.c`, `116.5 KiB` inside `program`'s `768 KiB` `0xFF` trailing cave at `0x06AA6000`) opened instantaneously via **`Fn4 / Delete`** on the LiveView shooting screen (`0x1001` — while keeping `Delete` 100% native in Playback, Stock Menus, and WB/ISO pickers via live `0x08196D68` screen-ID tracking, and resetting Panasonic's Auto-Sleep timer on every key/dial input):

![Yi Peng OS v4.9 XL Cinema Interface](assets/yipeng_os_v46.jpg)

* **XL Anti-Aliased Typography & `< 16 ms` (`60 Hz`) Cached Rendering:** Smooth 2-bit anti-aliased proportional **`Noto Sans`** in three XL broadcast sizes (`32 px` SemiBold titles/values, `26 px` Medium tabs/docs, `20 px` Bold keycaps) rendered into ARMv7 Write-Back Write-Allocate L1/L2 cached framebuffer memory (`L1[0x0CB] = 0x0cb15c06` + `FN_CLEAN_DCACHE_ALL`) with surgical 2-card dial updates (`~0.4 ms`).
* **Uniform 5-Tab × 6-Row = 30-Control Cinema Layout (zero sub-pages, clean row wrap):**
  1. **`1. SENSOR`:** Sensor Format (`Open Gate / 3:2 / 4:3 / 1:1`), **Dual Native ISO** (`AUTO / LOW 400 / HIGH 2500`), **Shutter / Gain** (`SEC/ISO`, `180° ANGLE/ISO`, `SEC/dB`, `ANGLE/dB`), **Luminance Range** (`16-235 / 16-255 / 0-255`), **Silent Mode**, and **Stealth REC** (pure black LCD during video recording).
  2. **`2. COLOR`:** 17-item **3D Film / Photo Style** ring (`Portra 400`, `Fuji Classic Chrome`, `Fuji Eterna`, `Fuji Classic Neg.`, `Fuji Nostalgic Neg`, `Kodachrome 64`, `CineStill 800T`, `Kodak 2383 Print`, `SD Custom LUT` + `Standard / Natural / Cinelike D / Like709 / V-Log L / HLG / L.Monochrome D / Monochrome`), live **Venus ISP bipolar `-5..0..+5` sliders** (`Contrast`, `Sharpness`, `Noise Reduction`, `Saturation`, auto-locked in Log/B&W), and **V-Log View Assist**.
  3. **`3. ASSIST`:** 10 **Cinema Guides** (`XPan 65:24`, `2.39:1 Black/Lines/+9:16`, `1.85:1 Flat`, `9:16 Vertical`, `Golden Ratio Phi 1.618`, `Grid 3×3`, `Center +`), instant hardware **Monochrome B&W Viewfinder**, **Focus Peaking**, **Zebra Pattern** (`OFF / 1 / 2`), **Constant Preview**, and **Night LV Boost** (`OFF / MODE 1 / MODE 2`).
  4. **`4. AUDIO`:** Native **LPCM Bit Depth** (`16/24-bit`, auto-exposing `96kHz` with DMW-XLR1), live **Mic Preamp Gain (`-12..+6 dB`)** right above the calibrated **16-Step Stereo Peak-Hold dBFS VU Meter + 8s History Waveform**, **Mic Limiter**, **Low-Cut / Wind**, live **Headphone Volume (`0..15`)**, and **Audio Monitor** (`REALTIME / REC SOUND`).
  5. **`5. OSD`:** **LiveView HUD** (`OFF` by default for 0% overlap with native Panasonic `DISP.` screens; optional `Cinema Top` / `Full` / `Minimal` HUDs), **Menu Trigger** (`Fn4 / Q.MENU / Both`), **SD Custom LUT** (`LUT1..4.YP3` hot-loader), **SD Preset Config** (CRC-32 verified `A:\YIPENG.CFG` save/load with zero EEPROM wear), **5 GHz Wi-Fi Studio** 1-click native Wi-Fi launcher, and **Menu Language**.
* **Double-Click `MENU/SET` Default Reset, Full-Body `26 px` `[DISP]` Sheet & Live-Preview Strip:** Double-clicking **`MENU/SET`** (`< 0.45 s`) restores the factory/recommended default on any row; pressing **`DISP.`** opens a full-screen `26 px` auto-wrapped technical guide; pressing **`SET`** on `Film / Style` or `Cinema Guides` enters the unobstructed Live-Preview strip.
* **Matte Hardware Carbon Palette & 5 Built-in Languages (`--osd-lang {en,fr,es,de,it}`):** Neutral broadcast-calibrated dark surfaces eliminate retinal color-adaptation bias before judging film LUTs; switchable live anytime between `English`, `Français`, `Español`, `Deutsch`, and `Italiano`. **HDMI (`output != 0`) is never touched.**

### 8. 5 GHz Wi-Fi Cinema Studio & Handheld Super-Res (`tools/`)
* **Zero-Flash Wireless Cinema Studio (`tools/yipeng_wifi_studio.py`):** Pure Python 3 stdlib companion bridging any browser (`http://127.0.0.1:8085` or iPhone/iPad Safari) to the GH5S 5 GHz 802.11ac AP (`192.168.54.1`) with rate-limited `/cam.cgi` control, live UDP `49152` MJPEG viewfinder (`/stream.mjpg`), real-time IRE Waveform / 32-bin Histogram, Film Simulation / Dual Native ISO / REC control, and `4×` / `8×` Handheld Super-Res RAW burst triggers (`--demo` available offline).
* **Optional In-Camera `rootfs1` Web App (`wifi_web/`):** Ultra-compact `3.0 KiB` freestanding static ARMv7 Linux `/dev/mem` CGI (`wifi_web/yipeng_cgi.c`, zero libc) + responsive mobile page (`wifi_web/index.html`) mapping shared DRAM `0x86AA5000` for direct Safari `http://192.168.54.1/yipeng.html` control of all 9 LUT banks, Cropmasks, and wireless `.YP3` LUT upload (`python3 wifi_web/build_wifi_web.py`).
* **Handheld `.RW2` Super-Resolution Stacker (`tools/superres_rw2.py`):** Aligns handheld GH5S `.RW2` bursts via multi-tile sub-pixel phase correlation onto a `1.5×` (`~25.7 MP`) or `2.0×` (`~45 MP`) `16-bit` linear TIFF grid.

---

## Quick Start

**Prerequisites:** Python 3.10+ (stdlib only for offline build/verify). Optional: `pyusb` (`pip install -r requirements.txt`) for USB Service Mode RAM testing, `clang` + `lld` to rebuild `osd_c/osd_cinema.bin` (`Pillow` + `Noto Sans` only if regenerating `osd_c/fonts_noto.h`), `llvm-mc` for disassembly tests.

```bash
# 1. Standalone ARM32/Thumb-2 assembly, 8B stack alignment & CPB bounds test (needs no firmware files)
python3 tests/test_offline.py --caves-only

# 2. Full verification against decrypted stock V2.5 partitions (incl. mid-instruction branch-collision audit)
export GH5S_FW_DIR=/path/to/GH5S_V25_decrypted
python3 tests/test_offline.py

# 3. Test safely in 100% volatile RAM first (USB Service Mode 04da:2370; remove battery 5s to revert)
#    (Use --ram-hotswap or tools/turbo_hotswap.py if an older Yi Peng build is already flashed in NAND)
python3 gh5s_patcher.py --all --enable-open-gate --photo-full-raw --film-sim --osd-cinema --osd-lang en \
  --sd-profile v60 --ram-apply --confirm-ram-only

# 4. Build roundtrip-verified GH5S_V26.bin + stock rollback GH5S_V27.bin (use --sd-profile v30 for UHS-I V30)
python3 gh5s_patcher.py --all --enable-open-gate --photo-full-raw --film-sim --osd-cinema --osd-lang en \
  --sd-profile v60 \
  --orig-fw /path/to/GH5S_V25.bin \
  --key-file /path/to/gh5s_aes5_key.bin \
  --aes5-lib /path/to/libpana_aes5.so \
  --build-upd builds/GH5S_V26.bin \
  --rollback-out builds/GH5S_V27.bin
```

### Flashing & Rollback
* **45/47 partitions** stay bit-for-bit stock (`loader1/2/3`, Linux/SD updater, and `postboot1` are never modified).
* Because `0x0603801a` remains `0x0000` in flash (never patched in UPD builds), **Panasonic's RSA signature check stays ON across reboots**.
  * **Flash `GH5S_V26.bin` (or `GH5S_V27.bin`):** copy `.bin` to the root of a **single SD card in Slot 1** (Slot 2 empty, **fully charged battery**), set `0x0603801a = 1` in volatile RAM via USB Service Mode with an **SMP-broadcast `DCCIMVAC`** cache flush (so all 4 CPU cores see the flag immediately), unplug USB **without powering off**, and press Playback (`▶`).
  * **Factory rollback (recommended):** copy official signed `GH5S_V25.bin` to SD root (Slot 1), set only `0x0603801c = 1` (same-version update, RSA stays ON) in volatile RAM, unplug USB without powering off, and press Playback (`▶`).

---

## Hardware Qualification Status

| Feature / Profile | Offline | Hardware Verified (`ffprobe` + On-Camera) |
|---|---|---|
| Dynamic `4:3 ↔ 3:2 ↔ 1:1` + Video Menu `Aspect Ratio` + Dynamic SPS + Green-Stripe Playback Fix | Yes | **Verified** — 113 consecutive real-world clips (`51.8 min`, `58 GB`, max take `4m26s` / `5.06 GB`), `0` decode errors, native `V-LogL/V-Gamut` XML metadata & mixed playback |
| **Open Gate Video** (`--enable-open-gate`, `16:9` slot → `4080×2768` sensor → `3680×2496` `1.474:1`) | Yes | **Verified (RAM & NAND)** — fixed-camera registration vs `3:2` (`+15.0%` sensor area, `1.064× W` / `1.081× H`, `MAE 0.87/255`), `150M` LongGOP & `200M` ALL-I (`0` decode errors, 24-bit LPCM, stock Still Photo RAW intact) |
| **Full-Sensor Still Photo RAW** (`--photo-full-raw`, `4:3` slot → `4080×2768` `11.29 MP` 14-bit `.RW2`) | Yes | **Verified (RAM & NAND)** — 11 consecutive captures (`19.72 MiB` 14-bit RAW, `RAW+JPEG`, 12-bit `ESHTR`, burst) + `4080×2760` & `4000×2760`; decoded cleanly by **Darktable** (`4080×2784`) & **LibRaw** (`4104×2784`), zero Optical Black borders |
| **8+1 Hardware `9×9×9` 3D LUT Film Bank & `.YP3` Loader** (`--film-sim`) | Yes | **Verified (RAM & NAND)** — 60 fps Venus Engine ISP `b8 = 15` 3D LUT switching across all 8 Kodak/Fuji film stocks + SD `.YP3` slot, zero `.RW2` RAW modification |
| **Yi Peng OS v4.9 XL Cinema OS** (`--osd-cinema`, 5 languages) | Yes | **Verified (RAM)** — `900×600` L1/L2 cached `< 16 ms` rendering, instant `Fn4` toggle, double-click `SET` reset, live Video & Still Photo ISP Photo Style/Tone/Audio/Assist controls, clean native `DISP.` LiveView & HDMI |
| `v30` Profile (`150M LongGOP / 200M ALL-I`) | Yes | **Verified** — `11.50s` @ `209.7 Mbps` ALL-I (`12/12K`), `0` errors on UHS-I V30 SD |
| `v60` Profile (`200M LongGOP / 400M ALL-I`) | Yes | **Verified (RAM & NAND)** — `31s` & `68.5s` continuous clips + permanent NAND flash on UHS-II V60 |
| `16-bit ↔ 24-bit` LPCM Toggle (`lpcm24_menu`) | Yes | **Verified** — `pcm_s24be` (`90.6%` non-zero LSBs) + clean 16-bit toggle |
| Video Guide Line Unlock (`gh7_extras`) | Yes | **Verified** in `3:2` |
| `v30-eco`, `v90`, custom bitrates, `--scale-all-4k`, `23.98p`/`25p` | Yes | Offline verified — test in volatile RAM first |

---

## Disclaimer
Always test in **volatile RAM** first and use a **fully charged battery** before flashing NAND. Provided AS-IS under the [MIT License](LICENSE); use at your own risk.

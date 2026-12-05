# Yi Peng — Cinema Firmware for Lumix GH5S

Open-source firmware mod for the **Panasonic Lumix DC-GH5S (V2.5)** unlocking full-sensor **Open Gate** (10-bit 4:2:2 video & 14-bit `.RW2` photo), **LCD/EVF Frame Markers** for widescreen and vertical delivery, a custom **on-camera Cinema Menu**, **8+1 hardware 3D film LUTs**, native **24-bit LPCM audio**, **SD bitrate profiles**, and a **5 GHz Wi-Fi Studio**.

[![Two young people holding a lit sky lantern before release](assets/yipeng_hero.jpg)](https://d3n3m4.github.io/yipeng-gh5s/media/yi-peng-lantern-lighting.mp4)

*Yi Peng. Graded frame. Shot on the Panasonic Lumix DC-GH5S with the Lumix G X Vario 12–35 mm f/2.8 II at 23 mm, f/2.8, 1/50 s, ISO 5000. Recorded in 3:2 at 3744 × 2496, 24p, 10-bit 4:2:2 V-Log L.*

[Watch the full shot · lighting, release and rise, 42 s with location sound (MP4)](https://d3n3m4.github.io/yipeng-gh5s/media/yi-peng-lantern-lighting.mp4)

> **Try it in RAM:** Open the **[1-Click Chrome WebUSB Installer](https://d3n3m4.github.io/yipeng-gh5s/)** in Chrome or Edge to load Yi Peng directly into temporary camera RAM over USB-C — no Python, no Panasonic files, and no flash writes (remove the battery for 5 s to clear the RAM session).
>
> **Legal Notice:** Independent open-source project, not affiliated with Panasonic. LUMIX and GH5S are trademarks of Panasonic Holdings Corporation. The repository excludes complete Panasonic firmware images, decrypted partitions and encryption keys. [Permanent installation availability](#permanent-installation-availability).

---

## Frame Markers

Open Gate records a 1.47:1 frame. Each delivery format is a crop from it, drawn here to scale:

![Delivery crops inside the GH5S Open Gate frame, to scale](assets/yipeng_frame_markers_open_gate.svg)

*The 3:2 cut is shown for reference only: it removes under 2% of the height, so it needs no guide. 16:9, 2.39:1, 4:5 and 9:16 each have a guide in the Cinema Menu.*

Compose a widescreen master and a vertical cut in the same take. With the Yi Peng Cinema Menu enabled, open **Fn4 → ASSIST → Cinema Guides** and select **2.39:1 + 9:16**. The horizontal guides frame the scope cut and the vertical guides frame the portrait cut. Both appear on the LCD and EVF while the camera records the full selected frame and keeps HDMI clean.

![2.39:1 lines and 9:16 guides over the lantern-lighting frame](assets/yipeng_frame_markers.jpg)

*2.39:1 + 9:16 over the cover frame, redrawn at the Cinema Menu positions on the 900 × 600 LCD canvas.*

Other choices include 16:9, 4:5, XPan 65:24, 2.39:1 lines or matte, 1.85:1, vertical 9:16, the golden ratio, a thirds grid and a center cross.

## What's Unlocked

* **Full-Sensor Open Gate Video & Dynamic Aspects (`--aspect-modes --enable-open-gate`):** Uses **99.3%** of the oversized Sony IMX294CJK sensor (`4080×2768 → 3680×2496`, `1.474:1`, `1.90×` crop) alongside switchable **`3:2`** (`3744×2496`), **`4:3`** (`3328×2496`), and **`1:1`** (`2496×2496`) 10-bit 4:2:2 MOV modes — plus the in-camera green-stripe playback fix and Video Guide Lines in every aspect.
* **11.3 MP Full-Sensor 14-bit RAW Photo (`--photo-full-raw`):** Captures `4080×2768` native 14-bit (mechanical) and 12-bit (electronic) `.RW2` stills on the `4:3` slot (`+14.9%` area vs stock `3:2`, zero Optical Black borders).
* **On-Camera Cinema Menu (`--osd-cinema`):** Instant **`Fn4`** menu (`5` tabs × `6` rows = `30` live controls, `5` languages `EN/FR/ES/DE/IT`), double-click `MENU/SET` default reset, 11 Cinema Guides plus Off (`XPan 65:24`, `2.39:1`, `1.85:1`, `16:9`, `9:16`, `4:5`, Golden Ratio), live stereo VU meter, CRC-32 `YIPENG.CFG` presets — with 100% clean native `DISP.` LiveView and untouched HDMI.
* **8+1 Hardware 3D Film LUTs & SD `.YP3` Hot-Loading (`--film-sim`):** 60 fps Venus Engine ISP film simulations (**Kodak Portra 400**, **Fuji Classic Chrome**, **Eterna Cinema**, **Classic Neg.**, **Nostalgic Neg.**, **Kodachrome 64**, **CineStill 800T**, **Kodak 2383 Print**) plus 4 hot-swappable SD `.YP3` slots converted from any `.cube` LUT (`tools/cube_to_yp3.py`). `.RW2` RAW stays 100% untouched.
* **Native 24-bit LPCM & SD Bitrate Profiles (`--lpcm24-menu`, `--sd-profile`):** True `48 kHz / 24-bit` MOV audio on internal and 3.5 mm mics without the DMW-XLR1 adapter, plus `v30-eco` (`100M/200M`), `v30` (`150M/200M`), `v60` (`200M/400M`), and `v90` (`250M/500M`) bitrate presets.
* **5 GHz Wi-Fi Cinema Studio & Handheld Super-Res (`tools/`):** Browser-based live MJPEG viewfinder, IRE waveform, LUT/ISO/REC control (`tools/yipeng_wifi_studio.py`), optional in-camera web app (`wifi_web/`), and handheld `.RW2` burst super-resolution stacker (`tools/superres_rw2.py`).

---

## Full-Sensor Open Gate on the GH5S

Unlike standard 4:3 Micro Four Thirds bodies (GH5 / GH6 / GH7 / G9 II — `225 mm²`), the GH5S uses an oversized multi-aspect **IMX294CJK** sensor (`18.96 × 12.86 mm` = `243.9 mm²`). Unlocking `4080×2768` (`242 mm²`) gives **`+7.6%` more active sensor area than standard MFT 4:3 Open Gate** (GH7 / G9 II) with near-1:1 readout, fast ~15 ms rolling shutter, and Dual Native ISO `400 / 2500`.

![GH5S Multi-Aspect Sensor — Stock vs Yi Peng](assets/yipeng_sensor_open_gate.svg)

| Mode (Menu / `Fn4`) | 10-bit 4K/A Video (`23.98 / 24 / 25p`) | Sensor Readout | Active Area | Optical Notes |
|---|---|---|---|---|
| **Open Gate** (`16:9` slot) | **`3680 × 2496`** (`1.474:1`) | **`4080 × 2768`** | **`242 mm²` (99.3%)** | `1.90×` crop (`1.35×` w/ `0.71×` speedbooster), `0.60 mm` MFT corner overhang |
| **`3:2`** (`3:2` slot) | **`3744 × 2496`** (`1.500:1`) | `3840 × 2560` | `211 mm²` (86.4%) | `2.02×` crop, **0% MFT corner vignette**, max horizontal resolution |
| **`4:3`** (`4:3` slot) | **`3328 × 2496`** *(stock)* | `3680 × 2760` | `218 mm²` (89.3%) | Stock 4K Anamorphic (`4:3` Still Photo slot → **`4080×2768` 14-bit `.RW2`**) |
| **`1:1`** (`1:1` slot) | **`2496 × 2496`** (`1.000:1`) | `2752 × 2752` | `162 mm²` (66.5%) | Native Square 1:1 video |

---

## On-Camera Cinema Menu

Press **`Fn4`** (or `Q.MENU`, configurable) on the LiveView screen to open Yi Peng's 5-tab interface (`< 16 ms` cached 60 Hz rendering, live Video & Photo ISP engine, 5 built-in languages). Double-click **`MENU/SET`** on any row to restore its default, press **`DISP.`** for built-in help, or click **`SET`** on Film / Guides for an unobstructed Live Preview.

![Yi Peng Cinema Menu — Sensor & Color Tabs](assets/yipeng_menu.jpg)

1. **`1. SENSOR`:** Sensor Format (`Open Gate / 3:2 / 4:3 / 1:1`), Dual Native ISO (`AUTO / LOW / HIGH`), Shutter / Gain (`180° Angle / SEC / ISO / dB`), Luminance Range, Silent Mode, Dark-Set / Stealth REC.
2. **`2. COLOR`:** 17-entry 3D Film & Photo Style ring (`Portra 400`, `Classic Chrome`, `Eterna`, `Classic Neg.`, `Nostalgic Neg.`, `Kodachrome 64`, `CineStill 800T`, `Kodak 2383`, `SD Custom LUT` + stock styles), live ISP `-5..+5` sliders (`Contrast`, `Sharpness`, `NR`, `Saturation`), V-Log View Assist.
3. **`3. ASSIST`:** 11 Cinema Guides plus Off (`XPan 65:24`, `2.39:1`, `1.85:1`, `16:9`, `9:16`, `4:5`, `Phi 1.618`, `3×3`, `Center +`), B&W Viewfinder, Focus Peaking, Zebra, Constant Preview, Night LV Boost.
4. **`4. AUDIO`:** `16/24-bit` LPCM (`96 kHz` auto-exposed with DMW-XLR1), Mic Gain (`-12..+6 dB`), calibrated 16-step stereo Peak-Hold VU + 8s waveform, Limiter, Wind Cut, Headphone Volume, Audio Monitor.
5. **`5. OSD`:** LiveView HUD (`OFF` by default / `Top` / `Full` / `Minimal`), Menu Trigger, SD `.YP3` LUT hot-loader (`LUT1..4.YP3`), SD `YIPENG.CFG` save/load, 5 GHz Wi-Fi AP launcher, Language.

---

## Quick Start

### Permanent installation availability

Yi Peng has run from internal storage on a GH5S and survives battery removal when installed permanently. The public project currently offers a temporary browser installer and a separate command-line tool for preparing a permanent image. There is no ready-to-install Yi Peng SD image or permanent browser install.

| What you have | What you can do |
|---|---|
| GH5S running V2.5, a USB cable and a WebUSB browser | Try Yi Peng in RAM with Option A below. |
| The official Panasonic V2.5 download alone | Keep it as the original firmware. Preparing a permanent Yi Peng image also requires an external AES-5 key file and a compatible AES-5 library. |
| All three build inputs | Prepare the image locally with Option B. Writing it to the camera is a separate step. |

The published `osd_cinema.bin` is the Cinema Menu module. The camera cannot install it as an SD firmware update. **Restore Stock (RAM)** affects only the current session. It cannot uninstall a permanent build.

### Option A — Temporary browser installation
Open **[https://d3n3m4.github.io/yipeng-gh5s/](https://d3n3m4.github.io/yipeng-gh5s/)** in **Chrome, Chromium, Brave, or Edge** (macOS, Windows, Linux, or Android USB-OTG):
1. Power on your GH5S (official **V2.5**) in **USB Service Mode**, and connect USB-C.
2. Click **Connect GH5S** → **Check Compatibility (Read-Only)** → **Install Temporary (RAM)**.
3. Unplug USB and press **`Fn4`** to open the Yi Peng Cinema Menu. Removing the battery for 5 s clears the RAM session. On the next boot the GH5S loads its installed firmware, including any permanent Yi Peng installation. **Restore Stock (RAM)** applies to the running session only. *(Source: `docs/index.html` + `tools/export_webusb_bundle.py`.)*

### Option B — Python CLI (Volatile RAM & Permanent `.UPD` Flash)
**Prerequisites:** Python 3.10+ (stdlib only for offline build/verify). Optional: `pyusb` (`pip install -r requirements.txt`) for USB Service Mode RAM testing, `clang` + `lld` to rebuild `osd_c/osd_cinema.bin`, `llvm-mc` for disassembly checks.

```bash
# 1. Standalone ARM32/Thumb-2 cave & math self-test (needs no firmware files)
python3 tests/test_offline.py --caves-only

# 2. Full verification against decrypted stock V2.5 partitions
export GH5S_FW_DIR=/path/to/GH5S_V25_decrypted
python3 tests/test_offline.py

# 3. Test safely in 100% volatile RAM first (USB Service Mode 04da:2370; pull battery 5s to revert)
#    (Use --ram-hotswap or tools/turbo_hotswap.py if an older Yi Peng build is already on NAND)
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
* **45/47 partitions stay bit-for-bit stock** (`loader1/2/3`, Linux/SD updater, and `postboot1` are untouched) and Panasonic's RSA check (`0x0603801a`) remains **ON** across reboots.
* **Install `.UPD`:** copy `GH5S_V26.bin` to the root of a **single SD card in Slot 1** (Slot 2 empty, **fully charged battery**), arm `0x0603801a = 1` in volatile RAM via USB Service Mode (`tools/turbo_hotswap.py --unlock-upd` with SMP-broadcast `DCCIMVAC`), unplug USB **without powering off**, and press Playback (`▶`).
* **Factory rollback:** copy official signed `GH5S_V25.bin` to SD Slot 1, set only `0x0603801c = 1` (same-version update, RSA stays ON), unplug USB without powering off, and press Playback (`▶`).

---

## Hardware Qualification

| Feature / Profile | Offline | Hardware Verified on GH5S V2.5 |
|---|---|---|
| Dynamic `4:3 ↔ 3:2 ↔ 1:1` + Video `Aspect Ratio` + Playback Fix | Yes | **Verified** — 113 clips (`51.8 min` / `58 GB`), `0` decode errors, native V-Log L metadata |
| **Open Gate Video** (`4080×2768 → 3680×2496`) | Yes | **Verified (RAM & NAND)** — `+15.0%` sensor area vs `3:2` (`MAE 0.87/255`), `150M` LongGOP & `200M` ALL-I |
| **Full-Sensor Still Photo 14-bit RAW** (`4080×2768` `.RW2`) | Yes | **Verified (RAM & NAND)** — `19.72 MiB` 14-bit RAW, `RAW+JPEG`, 12-bit `ESHTR`, Darktable & LibRaw clean |
| **8+1 Hardware 3D Film LUTs & `.YP3` Loader** (`--film-sim`) | Yes | **Verified (RAM & NAND)** — 60 fps Venus Engine ISP switching, zero `.RW2` modification |
| **Yi Peng Cinema Menu v4.9** (`--osd-cinema`, 5 languages) | Yes | **Verified (RAM)** — `< 16 ms` cached rendering, `Fn4`, double-click `SET` reset, live Video & Photo ISP controls |
| `v30` (`150M/200M`) & `v60` (`200M/400M`) Bitrate Profiles | Yes | **Verified (RAM & NAND)** — `209.7 Mbps` on UHS-I V30 & `400M` continuous on UHS-II V60 |
| `16-bit ↔ 24-bit` LPCM & Video Guide Line Unlock | Yes | **Verified** — `pcm_s24be` (`90.6%` non-zero LSBs) + Guide Lines in `3:2` |
| `v30-eco`, `v90`, custom bitrates, `--scale-all-4k`, `23.98p`/`25p` | Yes | Offline verified — test in volatile RAM first |

---

<details>
<summary><strong>Technical Architecture, Bitrate Profiles &amp; Hardware Limits</strong></summary>

### SD Card Bitrate Profiles (`patches/bitrates.py`)
Use `--sd-profile` or override `--longg-bitrate` (`100–300` Mbps) / `--alli-bitrate` (`200–600` Mbps) (add `--scale-all-4k` to include C4K & UHD 4K):

| `--sd-profile` | SD Card | 10-bit LongGOP | 10-bit ALL-Intra |
|---|---|---|---|
| **`v30-eco`** | Light UHS-I V30 | `100 Mbps` | `200 Mbps` |
| **`v30`** | Standard UHS-I V30 | `150 Mbps` *(stock)* | `200 Mbps` |
| **`v60`** *(default)* | UHS-II V60 | `200 Mbps` | `400 Mbps` *(stock)* |
| **`v90`** *(exp.)* | UHS-II V90 | `250 Mbps` | `500 Mbps` |

### Video Open Gate & Playback Limits (`patches/open_gate.py`)
* **H.264 Level 5.1 ceiling (`36,864` MB/frame):** `3744×2496` = `36,504` MB (99.0%) and Open Gate `3680×2496` = `35,880` MB (97.3%).
* **Fixed `84.00 MiB` `GaiaWork` DRAM partition:** `StartEnc` MV + Ref pools fit inside `82.28 / 84.00 MiB` (98.0%) with zero extra DRAM.
* **16×16-aligned sensor crop + underflow guards:** `4080×2768` avoids Panasonic's `(H+3)&~3` overflow at `2778 → 2780`, while saturating clamps at `0x061C4488` / `0x061C449A` prevent unsigned underflow in `4016 - W` / `2760 - H`.
* **Green-stripe playback fix:** Resizes `StartDec` MV (`0x110000 → 0x120000`) and `DPB[5]` (`0x07391f2c`, `37.22 MiB` headroom) so `4:3`, `3:2`, `Open Gate`, and `1:1` play back cleanly on-camera.
* **Why `16:9` activates Open Gate:** Inside 10-bit 4K/A mode, standard `16:9` video already has dedicated UHD/C4K Rec Quality entries, so reusing the unused `16:9` slot of Panasonic's native `Aspect Ratio` menu (relocated `0x081831c8 → 0x06AA1800`) preserves all menu languages with zero `postboot1` edits.

### Full-Sensor Still Photo 14-bit RAW (`patches/photo_full_raw.py`)
* Redirects Still RAW single-shot DMA allocation (`0x061ED95A` & `0x061ED956`) from `Pool #2` (`18.00 MiB` non-coalescing chunks) to `Pool #1` (`Group 4`, coalescing up to `64.00 MiB`), unlocking `19.72 MiB` 14-bit `.RW2` captures cleanly with zero `postboot2` edits (`postboot2` emits `4104×2784` / `4080×2768` borders automatically).
* Profiles: `4080x2768` (default), `4080x2760`, `4000x2760`. In `RAW+JPEG`, `.JPG` stays stock `3680×2760` while `.RW2` holds the full `4080×2768` sensor frame.

### Hardware 3D LUT Bank & Yi Peng Engine (`patches/film_sim.py`, `osd_c/`)
* Uses 4 unused entries (`slots 27..30`) in Panasonic's Venus Engine ISP 3D LUT table (`0x069C88A8`) + a 9-entry bank (`0x06AA3080`) dynamically routed at 60 fps through `slot 27` (`b8 = 15` 8-bit signed-delta precision). Convert `.cube` LUTs via `tools/cube_to_yp3.py` and place `LUT1.YP3`..`LUT4.YP3` at SD root or `/YIPENG/`.
* Freestanding Thumb-2 C engine (`osd_c/osd_cinema.c`, `116.5 KiB` inside `program`'s `0xFF` trailing cave at `0x06AA6000`) using L1/L2 cached framebuffer rendering (`L1[0x0CB] = 0x0cb15c06` + `DCCMVAC`), native live shooting Photo Style & Tone setters (`0x06444C24` / `0x063BC21C`), and live screen-ID gating (`0x08196D68 == 0x1001`).
* **LPCM (`--lpcm24-menu`):** Unlocks `XLR Mic Adaptor Setting` without spoofing DMW-XLR1 detection (`OFF` / `48k/16b` keep stock 4ch ZNC; `48k/24b` routes 2ch 24-bit TDM; `96k/24b` activates only when a physical XLR1 is attached).
* **In-camera Wi-Fi Web App (`wifi_web/`):** Optional `3.0 KiB` static ARMv7 `/dev/mem` CGI (`wifi_web/yipeng_cgi.c`, zero libc) + mobile UI (`wifi_web/index.html`) mapping shared DRAM `0x86AA5000` (`python3 wifi_web/build_wifi_web.py`).

</details>

---

## Disclaimer & License
Always test in **volatile RAM** first and use a **fully charged battery** before flashing NAND. Provided AS-IS under the [MIT License](LICENSE); use at your own risk. Embedded bitmap menu glyphs (`osd_c/fonts_noto.h`) are derived from Google **Noto Sans**, licensed under the **SIL Open Font License 1.1 (OFL-1.1)**.

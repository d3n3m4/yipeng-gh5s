# Yi Peng — Open-Source Cinema Firmware for Lumix DC-GH5S (V2.5)

<p align="center">
  <img src="assets/yipeng_hero.jpg" alt="Yi Peng sky lantern shot on Panasonic Lumix DC-GH5S" width="100%">
</p>

<p align="center">
  <a href="https://d3n3m4.github.io/yipeng-gh5s/"><strong>Open 1-Click WebUSB Installer</strong></a>
  &nbsp;·&nbsp;
  <a href="#multi-aspect-sensor-modes-video--14-bit-still-raw">Sensor Modes</a>
  &nbsp;·&nbsp;
  <a href="#yi-peng-cinema-os-v50-38-live-controls">Cinema OS v5.0</a>
  &nbsp;·&nbsp;
  <a href="#installation--factory-uninstall">Install &amp; Uninstall</a>
  &nbsp;·&nbsp;
  <a href="#hardware-qualification-status-gh5s-v25">Qualification</a>
  &nbsp;·&nbsp;
  <a href="#roadmap--support-independent-rd">Roadmap &amp; Support</a>
</p>

**Yi Peng** turns the **Panasonic Lumix DC-GH5S (firmware V2.5)** into a full-sensor multi-aspect cinema and still RAW camera — installable in one click from Chrome/Edge over WebUSB either **temporarily in volatile RAM** (0% flash writes) or **permanently ("Always On")** across battery swaps, with **zero external firmware files, zero `.UPD` SD updates, and zero encryption keys**.

* **[Open 1-Click WebUSB Installer](https://d3n3m4.github.io/yipeng-gh5s/)** *(Chrome, Chromium, Brave, or Edge on macOS, Windows, Linux, or Android USB-OTG)*
* **100% Free & MIT Open-Source — Support Independent R&D:** **[Ko-fi (one-time coffee)](https://ko-fi.com/denema)** · **[Patreon](https://www.patreon.com/cw/d3n3m4)** — *Hundreds of hours of clean-room ARM / Venus 10 reverse engineering shared with zero paywalls, zero license keys, and zero subscriptions. Voluntary tips directly fund R&D time and test bodies (S5IIX, GH5, G9…).*

---

## Major Highlights (v5.0)

* **Temporary (RAM) & Permanent ("Always On") WebUSB Install:** Test safely in volatile DRAM first (pull the battery for 5 s to revert), or install **Always On** into the GH5S's two unused 128 KiB `postboot3` / `postboot4` `"LOAD"` partitions. **45 of 47 flash partitions remain 100% bit-for-bit factory stock**, and 1-click **Remove Always On** restores pure factory state anytime.
* **Open Gate, Wide `3:2` Open Gate & Multi-Aspect 10-bit 4:2:2 Video:** Record the oversized IMX294CJK sensor in **Open Gate** (`4080×2768 → 3680×2496`), **Wide `3:2` Open Gate** (`4080×2720 → 3744×2496`, exact `1.500:1` LDC-safe), **`3:2` MFT** (`3840×2560 → 3744×2496`), **`4:3` Anamorphic** (`3328×2496`), or **`1:1` Square** (`2496×2496`) at `23.98p / 24.00p / 25.00p` 10-bit 4:2:2, with clean on-camera playback (green-stripe decoder fix included).
* **Full-Sensor & `3:2` Open Gate 14-bit Still Photo `.RW2` + Handheld Super-Res:** Capture up to **`4080×2768` (`11.29 MP`)**, **`4128×2752` (`11.36 MP`, exact `3:2` Open Gate)**, or **`4144×2768` (`11.47 MP`)** `.RW2` stills (`+11–13%` over stock `3680×2760`), plus **1-Press High-Res RAW Burst** (`6 / 8 / 12` frames) that fuses into **`25.6 MP` / `45.4 MP`** 16-bit linear TIFFs via `tools/superres_rw2.py`.
* **Yi Peng Cinema OS v5.0 (`Fn4` / `Q.MENU`, 38 Live Controls):** 5 scrollable tabs + **`★` Favorites** in 5 languages (`EN / FR / ES / DE / IT`), **Autonomous FHD 12-bit RAW Video** (`1920×1080` & centered `1920×800` 2.40:1 Scope `.YPR` directly from the REC button to exFAT SD, unlimited even on UHS-I), live Mode-Dial refresh (`M ↔ Video M ↔ C1..C3`), instant 20 ms Video ↔ Photo Open Gate auto-bridge, **Live Codec / Quality switching** (`ALL-I 10b ↔ LongG 10b` & Still `RAW/JPG`), **`[DISP]` Spotlight Help**, and an **86% Naked LiveView `MENU/SET` Preview**.
* **Organic Venus ISP Bypass, 3D Film LUTs & Live YUV Scopes:** Defeat forced `V-Log L` digital edge sharpening (`Stock` / `Organic 0-Sharp` / `Pure 0-Sharp+0-NR`) for an S1H / OLPF roll-off, switch **8+1 hardware 3D Film LUTs** (+ SD `.YP3` loader) at 60 fps, and monitor with **Real-Time YUV False Color** (`V-Log L` & `Rec.709`), **60 fps Luma Waveform + Spot `IRE %`**, **Live WB / AF / Peaking**, and **18 Cinema / Overscan Guides** (HDMI stays 100% clean).
* **Native 24-bit / 48 kHz LPCM Audio & V30–V90 SD Bitrate Profiles:** Record uncompressed 24-bit LPCM on internal and 3.5 mm microphones without a DMW-XLR1 (preserving 96 kHz when a physical XLR1 is attached), and run `200 Mbps` 10-bit ALL-Intra reliably on UHS-I V30 cards or up to `400 / 500 Mbps` on UHS-II V60/V90.

---

## Multi-Aspect Sensor Modes (Video & 14-bit Still RAW)

Unlike standard 4:3 Micro Four Thirds sensors (`17.3 × 13.0 mm` = `225 mm²`), the GH5S uses Sony's oversized multi-aspect **IMX294CJK** (`18.96 × 12.86 mm` active silicon, `4176` clocked horizontal columns in 4K/A & Still RAW modes, Dual Native ISO `400 / 2500`). Factory firmware crops top/bottom in `16:9` and left/right in `4:3`; Yi Peng unlocks the entire chip simultaneously.

![What Yi Peng Unlocks on the GH5S Multi-Aspect Sensor](assets/yipeng_sensor_open_gate.svg)

### 10-bit 4:2:2 Video Modes (`23.98p / 24.00p / 25.00p` in 4K/A)

| Aspect Slot | Encoded Video | Sensor Readout | Ratio | FF Crop (Diag.) | Active Area & Optical Notes |
|---|---|---|---|---|---|
| **Open Gate** (`16:9` slot, default) | **`3680 × 2496`** | **`4080 × 2768`** | `1.474:1` | **`1.90×`** *(stock `2.03×`)* | **`242 mm²` (99.3% of 4096 env)** — `+24.7%` vs Stock 16:9, `+11.2%` vs Stock 4:3 |
| **Wide `3:2` Open Gate** (`16:9` slot + `--wide-open-gate`) | **`3744 × 2496`** | **`4080 × 2720`** | **`1.500:1`** | **`1.91×`** *(12 mm = 22.9 mm FF)* | **`238 mm²` (LDC-safe full width)** — exact `3:2` homothetic scaling (`99.0%` of H.264 L5.1) |
| **`3:2` MFT** (`3:2` slot) | **`3744 × 2496`** | `3840 × 2560` | `1.500:1` | `2.02×` | `211 mm²` — widest `3:2` strictly inside the `Ø 21.63 mm` MFT circle (0% corner vignette) |
| **`4:3` Anamorphic** (`4:3` slot) | **`3328 × 2496`** *(stock)* | `3680 × 2760` | `1.333:1` | `2.03×` | `218 mm²` — native 4:3 anamorphic capture |
| **`1:1` Square** (`1:1` slot) | **`2496 × 2496`** | `2752 × 2752` | `1.000:1` | `2.40×` | `162 mm²` — native 1:1 square capture |

### Still Photo 14-bit / 12-bit `.RW2` Modes (`--photo-full-raw`)

| Profile | `.RW2` Active Dimensions | Resolution | Aspect Ratio | FF Crop (Diag.) | Slot Mapping |
|---|---|---|---|---|---|
| **`4080x2768`** *(default)* | **`4080 × 2768`** | **`11.29 MP`** | `1.474:1` | **`1.90×`** | `4:3` Still Photo slot (`RAW` & `RAW+JPEG`) — exact match with Full Open Gate video |
| **`4128x2752`** *(`--wide-open-gate` / `--photo-3x2-og`)* | **`4128 × 2752`** | **`11.36 MP`** | **`1.500:1` (`3:2`)** | **`1.88×`** *(12 mm = 22.6 mm FF)* | `4:3` slot (+ `3:2` slot with `--photo-3x2-og`); uses `+24 px`/side lateral bus columns (no real-time LDC warp in RAW) |
| **`4144x2768`** *(max silicon)* | **`4144 × 2768`** | **`11.47 MP`** | `1.497:1` | **`1.87×`** | `4:3` Still Photo slot (maximum 4176-bus horizontal readout) |

* **Handheld `25.6 MP` / `45.4 MP` Photo Super-Resolution (`1-Press High-Res Burst v2` + `tools/superres_rw2.py`):** Enable **`1. SENSOR → High-Res Burst`** (`6 / 8 / 12 RAW`) with live HUD counter (`HI-RES 2/6` / `OK`): a single shutter press lets shot #1 fire natively (zero Drive Dial mutation, zero LiveView crop jump) and automatically completes the stack — either at full native **`~300 ms/shot` (`~1.5 s` for 6 RAW)** when the physical Drive Dial is set to Burst `[H]`, or via ROM-ready & seq-confirmed (`0x081AC706`) stepping in `[S]` Single. Run `python3 tools/superres_rw2.py <DCIM_folder_or_RW2s> -o out_16bit.tiff` (`--scale auto` selects `1.5×` = **`25.6 MP`** for `<8` frames or `2.0×` = **`45.4 MP`** for `≥8` frames) to align exact `SensorBorders` tiles via band-pass FFT phase correlation + self-verified 2D homography/affine warp into a 16-bit linear TIFF ready for Darktable / Lightroom. Remote control, scopes, Organic ISP, 19 guides, and wireless `.YP3` LUT uploads work natively via the Always-On RTOS Wi-Fi bridge (`tools/yipeng_wifi_studio.py`, zero `rootfs1` flash; on Linux with UFW enabled, allow LiveView UDP via `sudo ufw allow from 192.168.54.0/24 to any port 49152 proto udp`).

---

## Yi Peng Cinema OS v5.0 (38 Live Controls)

From shooting LiveView, press **`Fn4` (Delete / Trash)** (configurable to **`Q.MENU`** or **Both**) to open Yi Peng Cinema OS:
* **Front Dial:** switch tabs (`1 SENSOR` .. `5 OSD` + **`★` Favorites**) · **Rear Dial / `◄ ►`:** adjust live · **`▲ ▼` / Wheel:** scroll (`P1/2 ▼` + right scroll rail) · **Mode Dial (`M ↔ Video M ↔ C1..C3`):** live refresh while open.
* **`MENU/SET`:** **86% Naked LiveView Preview** (wipes 100% of Panasonic's stock HUD icons to judge LUTs, WB, False Color, Waveform, and framing cleanly).
* **Double-press `MENU/SET`:** reset the highlighted control to its factory default · **Hold `MENU/SET` (`0.5 s`):** pin/unpin to **`★` Favorites** (`A:\YIPENG.CFG`).
* **`DISP.`:** open the live **`[DISP]` Active-Option Spotlight** technical help card tailored to the currently highlighted value.

![Yi Peng Cinema OS v5.0 — Sensor & Color Tabs](assets/yipeng_menu.jpg)

1. **`1. SENSOR` (9, scrollable):** Sensor Format (`3:2 OG / Open Gate / 3:2 / 4:3 / 1:1`, independent Video & Still Photo aspect memory persisted in `YIPENG.CFG` with instant 20 ms Mode Dial switching), **Codec / Quality** (`ALL-I 10b ↔ LongG 10b` in `.MOV` & `MP4-LPCM` + `8b/10b`; Still `RAW / RAW+Fine / RAW+Std / Fine / Std`), **RAW 12-Bit Video** (`OFF / 1080p 12b (16:9) / 800p 12b (2.40)` autonomous continuous `.YPR` recorder on exFAT SD via `REC` button, `534 MiB` ring gauge, hardware `crop_sub_A` vertical centering, convert via `tools/ypr2dng.py`), **High-Res Burst** (`OFF / 6 / 8 / 12 RAW`), Dual Native ISO (`AUTO / LOW 400 / HIGH 2500`), Shutter/Gain (`SEC` or `180° Angle` / `ISO` or `dB`), Luminance (`64-940 / 64-1023 / 0-1023` in 10-bit; `16-235 / 16-255 / 0-255` in 8-bit), Silent Mode, Stealth REC (blackout LCD during REC while keeping HDMI clean).
2. **`2. COLOR` (8, scrollable):** 17-entry 3D Film & Photo Style ring (`Kodak Portra 400`, `Fuji Classic Chrome`, `Fuji Eterna`, `Fuji Classic Neg.`, `Fuji Nostalgic Neg.`, `Kodachrome 64`, `CineStill 800T`, `Kodak 2383 Print`, `SD Custom LUT` + stock styles), **Live White Balance** (`AWB / AWBc / AWBw / Daylight / Cloudy / Shade / Tungsten 3200K / K1..K4 Kelvin`), live `-5..+5` ISP sliders (`Contrast`, `Sharpness`, `NR`, `Saturation`), **ISP Detail Bypass** (`STOCK` / `ORGANIC 0-SHP` / `PURE 0-SHP/NR`, live even in `V-Log L` & `HLG`), V-Log View Assist.
3. **`3. ASSIST` (8, scrollable):** **18 Cinema, Open Gate & M43 Overscan Guides** (`XPan 65:24`, `2.39:1` matte/lines, `2.39 + 9:16`, `1.85:1`, `OG 16:9`, `OG 4:3`, `M43 3:2`, `M43 4:3`, `M43 16:9`, `9:16`, `4:5`, `Golden Phi`, `3×3`, `Center +`, plus **`Ana 2.0× / 1.5× / 1.33× → 2.39`** — active in Photo & Video and auto-cleared on shutdown), **Hardware YUV False Color** (`V-Log L` `42%/52%/80%`, `Rec.709`, `Mono B&W`), **60 fps YUV Luma Waveform & Spot `IRE %`**, **Focus Mode** (`AFS / AFF / AFC`), **3-Step Focus Peaking**, Zebra, Constant Preview, Night LV Boost.
4. **`4. AUDIO` (6 + live 8s stereo graph):** `16 / 24-bit` LPCM (`96 kHz` auto-exposed with DMW-XLR1), Mic Preamp Gain (`-12..+6 dB`), Limiter, Wind Cut, Headphone Volume (`0..15`), Audio Monitor (`Realtime / Rec Sound`), plus calibrated 16-step Peak-Hold stereo VU & 8-second history.
5. **`5. OSD` (7, scrollable):** LiveView HUD (`OFF` by default / `Cinema Top` / `Full Rig` / `Audio` / `EVF Minimal`), Menu Trigger (`Fn4 / Q.MENU / Both`), Operator Profile (`PUBLIC / PERSONAL`), SD `.YP3` 3D LUT hot-loader (`LUT1..4.YP3`), SD `YIPENG.CFG` save/load, 5 GHz Wi-Fi AP launcher, 5-language selector.

![Open Gate Delivery Crop Guides — Widescreen & Vertical](assets/yipeng_frame_markers_open_gate.svg)

---

## Installation & Factory Uninstall

### Option A — 1-Click Browser Installer (Recommended)

Open **[https://d3n3m4.github.io/yipeng-gh5s/](https://d3n3m4.github.io/yipeng-gh5s/)** in **Chrome, Chromium, Brave, or Edge**:

1. Ensure your GH5S is on official Panasonic firmware **V2.5** with a charged battery (`> 50%` for Always On), enter **USB Service Mode** (`04da:2370`), and connect via USB-C.
2. Click **Connect GH5S** → **Check Compatibility (Read-Only)**.
3. Pick your features & SD bitrate profile, then choose your installation mode:
   * **Temporary (RAM):** writes exclusively to volatile DRAM in ~2 seconds. Pull the battery for 5 s to return to stock.
   * **Always On (Permanent):** writes a self-verifying boot loader (`PB4_LOADER`) and `osd_cinema.bin` exclusively into the two unused 128 KiB `postboot3` (`0x40BC0000`) and `postboot4` (`0x40BE0000`) partitions with 100% readback verification and transactional sector-0 commit. Survives power-off and battery swaps.
   * **Remove Always On (Factory Stock):** restores factory `postboot3` / `postboot4` headers in one click, returning all 47 flash partitions to 100% stock V2.5 behavior.

### Option B — Python CLI (Offline Verify, Volatile RAM & Permanent Always On)

Requires Python 3.10+ (`pip install -r requirements.txt` for `pyusb` live USB commands; `clang` + `lld` only if recompiling `osd_c/osd_cinema.c`).

```bash
# 1. Offline ARM32/Thumb-2 cave, budget & WebUSB bundle self-test (no firmware binary required)
python3 tests/test_offline.py --caves-only

# 2. Test in 100% volatile RAM over USB Service Mode (zero flash writes)
python3 gh5s_patcher.py --all --enable-open-gate --wide-open-gate --photo-full-raw \
  --film-sim --organic-isp --osd-cinema --osd-lang en --sd-profile v60 \
  --ram-apply --confirm-ram-only

# 3. Read-only inspection of internal postboot3 / postboot4 flash partitions
python3 tools/persistent_flasher.py --probe-ro

# 4. Install Always On permanently (transactional write to postboot3/postboot4 only)
python3 tools/persistent_flasher.py --install --confirm-flash \
  --all --enable-open-gate --wide-open-gate --photo-full-raw \
  --film-sim --organic-isp --osd-cinema --sd-profile v60

# 5. Remove Always On (restore 100% factory stock postboot3/postboot4 headers)
python3 tools/persistent_flasher.py --uninstall --confirm-flash
```

---

## Hardware Qualification Status (GH5S V2.5)

| Subsystem | Offline Suite | Live GH5S V2.5 Qualification |
|---|---|---|
| Dynamic `4:3 ↔ 3:2 ↔ 1:1` + Video `Aspect Ratio` + Green-Stripe Playback Fix | Verified | **Hardware Verified** — 113+ clips (`51.8 min`), `0` decode errors, V-Log L metadata intact |
| **Open Gate Video** (`4080×2768 → 3680×2496`) & **Full-Sensor `.RW2`** (`4080×2768`) | Verified | **Hardware Verified (RAM & Flash)** — `19.72 MiB` 14-bit `.RW2`, `RAW+JPEG`, 12-bit `ESHTR`, Darktable/LibRaw clean |
| **8+1 Hardware 3D Film LUTs** (`--film-sim`) & `.YP3` SD Hot-Loader | Verified | **Hardware Verified** — 60 fps Venus Engine ISP switching, zero `.RW2` alteration |
| **`v30` (`150M/200M`) & `v60` (`200M/400M`)** Bitrates + **24-bit LPCM** (`--lpcm24-menu`) | Verified | **Hardware Verified** — sustained `200M` ALL-I on UHS-I V30 & `400M` on UHS-II V60; true `pcm_s24be` |
| **Always On (`postboot3`/`postboot4`)**, **Wide `3:2` OG** (`4080×2720` vid / `4128×2752` `.RW2`), **Organic ISP Bypass**, **Yi Peng OS v5.0** | Verified | **Hardware Verified (GH5S V2.5)** — cold-boot Always On, LDC-safe `4080×2720` video & `4128×2752` photo OG, live ALL-I/LongG switch, discrete High-Res burst, dynamic Photo+Video overscan guides |
| **Experimental — Phase-1 Internal RAW Video Kit** (`tools/raw_video_probe.py`, `tools/ypr2dng.py`) | Verified | **Experimental (Phase 1 R&D)** — hardware-validated VFE DMA `4080×2720` 12-bit RAW burst (`YPRW v2`, `44.3 MB/s`) & Dual-UHS-II `bench-sd` + offline `.YPR`/`.RW2` → 16-bit CinemaDNG 1.4 converter (not continuous in-camera RAW recording yet) |

---

<details>
<summary><strong>Technical Architecture &amp; Safety Invariants</strong></summary>

### 1. Transactional `postboot3` / `postboot4` "Always On" Boot Loader (`tools/persistent_builder.py`)
* At every cold boot, stock `program` (`0x0614882A → 0x06148706 → 0x0614BE30`, partition table `@ 0x0695382C`) loads `postboot3` (`0x40BC0000 → 0x07720000`, `128 KiB`) and `postboot4` (`0x40BE0000 → 0x07740000`, `128 KiB`), both 100% unused in factory V2.5.
* **`postboot3`** carries `osd_cinema.bin` (`~119.7 KiB`, ceiling `131,040 B`), scatter-copied natively by Panasonic's `"LOAD"` handler straight to `0x06AA6000` with hardware D/I-cache maintenance.
* **`postboot4`** carries `PB4_LOADER` (`584 B`), passive caves/LUTs, and the coalesced hook table, planting an 8-byte one-shot trampoline at `Task 240` (`0x0608B8F8`, post-boot UI task — completely decoupled from `postboot5` USB Service Mode). On entry, `PB4_LOADER` immediately restores the 8 stock bytes at `0x0608B8F8`, verifies 32-bit DJB2-XOR digests of both partitions, and pre-flights **every** stock halfword before mutating any RAM (aborting to a 100% stock boot on any mismatch).
* **`FLASH_HELPER` (`0x06AA2000`)** enforces a hardcoded Thumb-2 machine-code address whitelist `[0x40BC0000 .. 0x40C00000)` and disarms `postboot4` sector 0 first, writing the `"LOAD"` magic **last** only after 100% readback verification of every data sector.

### 2. Wide `3:2` Open Gate & IMX294CJK Lateral Envelope (`patches/photo_full_raw.py`, `patches/open_gate.py`)
* GH5S V2.5 sensor modes `0` (`0x069B67B8`), `1/2` (`0x069B68AC`), `5` (`0x069B74E0`), and `10` (`0x069B77C8`) already clock `4176` horizontal columns (`4 × 1044` SLVS-EC lanes), with all `32` physical Optical Black columns on the left (`0..31`).
* **Video (`--wide-open-gate`):** reads **`4080 × 2720`** (`255×16 × 170×16`, exact `1.500:1`) inside stock `active_w = 4096` so Venus Engine's real-time Lens Distortion Correction (**LDC**) retains its factory `44 px` right margin on electronically corrected MFT lenses, scaling homothetically via `0x062E576C` (`UDIV` 16.16 YC resizer) to **`3744 × 2496` `3:2` 10-bit 4:2:2** (`36,504 / 36,864` H.264 L5.1 macroblocks, `82.28 / 84.00 MiB` `GaiaWork` DRAM).
* **Still Photo `.RW2` (`--photo-full-raw 4128x2752` / `--photo-3x2-og`):** because Bayer RAW bypasses real-time LDC warp, widening `(left_margin, right_margin, active_w)` from `(36, 44, 4096)` to `(34, 14, 4128)` exposes an exact **`4128 × 2752` (`11.36 MP`, `1.500:1`)** array whose `.RW2` DMA row pitch `align_up(4128 + 24, 72) = 4176` fits the existing SLVS-EC line width without overflow.
* Still RAW single-shot allocations (`0x061ED95A` / `0x061ED956`) route from non-coalescing `Pool #2` (`18 MiB` cap) to coalescing `Pool #1` (`64 MiB`), handling `19.8–20.1 MiB` 14-bit `.RW2` frames with zero `postboot2` edits.

### 3. Hardware 3D LUTs, Organic ISP Bypass & VOU0 YUV Scopes (`patches/film_sim.py`, `patches/isp_organic.py`, `osd_c/osd_cinema.c`)
* **Venus Engine `9×9×9` 3D LUT Router:** populates unused master table slots `27..30` (`0x069C88A8`) + a 9-entry LUT descriptor bank (`0x06AA3080`) dynamically switched at 60 fps (`tools/cube_to_yp3.py` converts `.cube` files into CRC-checked SD `LUT1..4.YP3` packets).
* **Live Venus ISP Digital Sharpness & Forced NR Bypass (`--organic-isp`):** hooks `0x061CF33C` (`bl 0x061E0AC8`) after `0x061BB9E4` to invoke Panasonic's own hardware block-disable helpers (`0x061BBBEC`) on all 6 2D edge/aperture/halo sharpening filters (`+0xBDC` incl. forced `V-Log L` preset `0xDD0E` at `0x061E29C8`, `+0xD1C`, `+0xBB8`, `+0x116C`, `+0x1120`, `+0x11BC`), plus all 5 YC NR blocks and 3 forced `{88..168}/128` Bayer Pre-NR words (`[r6+0x4C/58/5C]`) in `pure` mode, while leaving Color Matrices (`+0x1248`), 3D LUTs (`+0x1570`), Gamma/V-Log L (`+0x155C`), and `.RW2` stills 100% untouched.
* **Real-Time VOU0 `PicSrc` Scopes:** reads live unmuted VOU0 LCD/EVF YUV luma (`0x082D46FC` / `0x082D474C`, tracking flipped live frame pointer `+0x40`) via uncached fixed-point sampling to render 60 fps V-Log L (`42%` grey / `52%` skin / `80%` clip) & Rec.709 False Color contours and a 96×50 Luma Waveform scope without touching HDMI (`output != 0`).

### 4. SD Card Bitrate Profiles (`patches/bitrates.py`)

| `--sd-profile` | Target Card | 10-bit LongGOP | 10-bit ALL-Intra |
|---|---|---|---|
| **`v30-eco`** | Entry UHS-I V30 | `100 Mbps` | `200 Mbps` |
| **`v30`** | Standard UHS-I V30 | `150 Mbps` *(stock)* | `200 Mbps` |
| **`v60`** *(default)* | UHS-II V60 | `200 Mbps` | `400 Mbps` *(stock)* |
| **`v90`** *(exp.)* | Fast UHS-II V90 | `250 Mbps` | `500 Mbps` |

### 5. Experimental: Phase-1 Internal RAW Video R&D Kit (`tools/raw_video_probe.py`, `tools/ypr2dng.py`)
* **Status:** Experimental Phase-1 research tooling (kept separate from the main release installer; **not** continuous in-camera RAW video recording yet).
* **`tools/raw_video_probe.py`:** 100% flash-safe USB Service Mode probe (`inspect-ro` & `snap-bayer-ro` strictly read-only on Venus ISP Bayer/`CMP` DMA descriptors; `capture-burst` validates zero-CPU VFE DMA `4080×2720` 12-bit RAW bursts into `COLD_FREE` DRAM; `bench-sd --confirm-ram-only` runs a volatile Task-240 sequential write benchmark on Slot 1, Slot 2, and Dual-UHS-II RAID-0 Ping-Pong and restores all RAM hooks on exit).
* **`tools/ypr2dng.py`:** Offline converter turning `.YPR` / `YPRW` snapshots or GH5S `.RW2` files (`NOCMP` 12/14-bit or lossless Panasonic `CMP` v4/v5) into standard 16-bit Bayer CinemaDNG 1.4 sequences for DaVinci Resolve, Darktable, and RawTherapee.

</details>

---

## Roadmap & Support Independent R&D

All stable releases of Yi Peng are — and will always remain — **100% free and open-source (MIT)**. Building this took hundreds of hours of clean-room ARM / Venus Engine 10 reverse engineering, live hardware qualification, and offline verification — shared openly with **zero paywalls, zero license keys, and zero subscriptions**.

* **GH5S Internal RAW Video (Active R&D):** Phase-1 tooling is already live in this repository (`tools/raw_video_probe.py` for hardware-validated VFE DMA `4080×2720` 12-bit RAW bursts & Dual-UHS-II `bench-sd`, and `tools/ypr2dng.py` for offline `.YPR`/`.RW2` → 16-bit Bayer **CinemaDNG 1.4** conversion in `NOCMP` 12/14-bit and lossless Panasonic `CMP` v4/v5 for DaVinci Resolve). Phase-2 research is actively exploring continuous internal RAW recording (12-bit / lossless `CMP` v4/v5) to **Dual UHS-II SD** or the camera's free **`1.74 GiB` `Pool #1` DRAM** burst buffer — targeting **`3:2` Open Gate (`4080×2720` / `4128×2752 @ 23.976p`)**, **`16:9` UHD**, and **`2.39:1` scope** crops depending on sustained UHS-II throughput.
* **Next Planned Body — Panasonic Lumix S5IIX (`Yi Peng OS`):** Bringing Yi Peng OS to the **Lumix S5IIX** is the next personal hardware target once GH5S v5.x / RAW R&D settles.
* **Supporting Other Lumix Bodies (GH5, GH5 II, G9, BGH1, S5, S1H…):** Every firmware port is tested and qualified on real hardware — nothing is shipped blind without a physical body on the bench. Because I don't own other Lumix models, there are two ways to help expand support:
  * **Community contributors & testers:** If you own another Lumix body and want to collaborate on firmware analysis, testing, or lending a spare body, feel free to open a GitHub Issue.
  * **Fund R&D & test bodies:** If Yi Peng unlocked your GH5S or saved you from buying a newer camera, a one-time coffee on **[Ko-fi](https://ko-fi.com/denema)** or a monthly pledge on **[Patreon](https://www.patreon.com/cw/d3n3m4)** goes directly toward R&D time and used Lumix bodies to port Yi Peng to.

---

## Disclaimer & License

Yi Peng is an independent open-source project unaffiliated with Panasonic. LUMIX and GH5S are trademarks of Panasonic Holdings Corporation. This repository contains **zero** Panasonic firmware binaries, decrypted partitions, or cryptographic keys.

Always test new configurations in **Temporary (RAM)** mode first and use a **charged battery (`> 50%`)** before running **Always On** flash operations. Provided AS-IS under the [MIT License](LICENSE); use at your own risk. Anti-aliased menu glyphs (`osd_c/fonts_noto.h`) are derived from Google **Noto Sans** under the **SIL Open Font License 1.1 (OFL-1.1)**.

#!/usr/bin/env python3
"""
GH5S Pro Mod — Modular Firmware Patcher & Volatile RAM Tester for Panasonic Lumix DC-GH5S (V2.5).

Features:
  --aspect-modes      Dynamic 3:2 (3744x2496) <-> Anamorphic 4:3 (3328x2496) across
                      23.98p (NTSC), 24.00p (Cinema), and 25.00p (PAL) + Video Menu Aspect Ratio
                      + Dual Playback + Green Stripe Fix. 3:2 reads 3840x2560 (86% of the sensor,
                      widest 3:2 inside the MFT image circle).
                      (Formerly --open-gate: still accepted, with a deprecation warning.)
  --fixed-3x2         Lock 10-bit 4K/A to 3:2 (3744x2496) instead of switching via Aspect Ratio menu.
  --enable-1x1        Also enable Square 1:1 (2496x2496) when Aspect Ratio == 1:1.
  --enable-open-gate  Map Aspect Ratio == 16:9 to Open Gate: 99.2% of the sensor
                      (4080x2768 16x16 sensor field -> 3680x2496 10-bit 4:2:2, ratio 1.474:1).
                      Requires --aspect-modes. (Alias: --enable-full-og.)
  --allow-2997p       [Experimental] Allow 3744x2496 at 29.97p (1.09M MB/s > H.264 L5.1).
  --sd-profile P      SD card speed preset: v30-eco (100M/200M), v30 (150M/200M),
                      v60 (200M/400M, default), v90 (250M/500M, experimental).
  --longg-bitrate N   Override 10-bit LongGOP hardware bitrate (100/120/150/200/250/300 Mbps).
  --alli-bitrate N    Override 10-bit ALL-I hardware bitrate (200/250/300/350/400/500/600 Mbps).
  --scale-all-4k      Also apply LongGOP/ALL-I bitrate scaling to C4K (4096x2160) & UHD 4K (3840x2160).
  --lpcm24-menu       Unlock native 16-bit / 24-bit LPCM menu toggle (XLR Mic Adaptor Setting)
                      for internal & 3.5mm mics without DMW-XLR1 (preserves real XLR1 & 16-bit Wind Cut).
  --gh7-extras        Unlock Video Guide Line / Aspect Marker inside 3:2, Open Gate & 4:3 Anamorphic.
  --organic-isp [M]   Live Venus Engine hardware digital sharpness & forced NR bypass:
                      organic (default: 0-sharpness, S1H / OLPF roll-off), pure (0-sharpness + 0-NR,
                      Raw264 grain), or stock (install hook for live Yi Peng OS switching).
  --photo-full-raw [RES]
                      Override 4:3 Still Photo RAW to Full Sensor (default: 4080x2768 [11.29 MP,
                      99.3% active sensor]; optional: 4080x2760 [11.26 MP], 4000x2760 [11.04 MP]).
                      Zero postboot2 edits; coexists cleanly with --aspect-modes & --enable-open-gate.
  --playback-fix-only Apply ONLY the in-camera green vertical stripe playback fix (42 B in postboot2).

Execution Modes:
  --verify-offline    Default: assemble & verify every patch against stock decrypted V2.5 images.
  --ram-verify        Read-only live RAM inspection via USB Service Mode (04da:2370).
  --ram-status        Read-only dump of live camera menu/aspect/audio state via USB Service Mode.
  --ram-apply         Apply patches to VOLATILE RAM only (requires --confirm-ram-only; zero flash writes).
  --ram-restore       Restore patched addresses in VOLATILE RAM back to stock V2.5 (requires --confirm-ram-only).
  --build-upd OUT     Build roundtrip-verified GH5S_V26.bin (+ optional --rollback-out GH5S_V27.bin).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from patches.bitrates import (
    ALLI_BITRATE_CHOICES,
    LONGG_BITRATE_CHOICES,
    SD_PROFILES,
    apply_bitrate_scaling,
    resolve_bitrates,
)
from patches.common import PatchSet, load_decrypted_v25
from patches.film_sim import FILM_SIM_SLOTS, apply_film_sim
from patches.gh7_extras import apply_gh7_extras
from patches.isp_organic import ISP_ORGANIC_MODES, apply_isp_organic
from patches.lpcm24_menu import apply_lpcm24_menu
from patches.open_gate import apply_open_gate
from patches.osd_cinema import apply_osd_cinema
from patches.photo_full_raw import (
    DEFAULT_PHOTO_FULL_RAW_PROFILE,
    PHOTO_FULL_RAW_PROFILES,
    WIDE_3X2_OG_PROFILE,
    apply_photo_full_raw,
)
from patches.playback_fix import apply_playback_fix


def _default_path(env_key: str, *candidates: Path) -> Path:
    if env_key in os.environ and os.environ[env_key]:
        return Path(os.environ[env_key])
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


def build_patchset(args: argparse.Namespace) -> tuple[PatchSet, tuple[int, int] | None]:
    ps = PatchSet()
    if args.playback_fix_only:
        apply_playback_fix(ps)
        return ps, None

    bitrate_requested = (
        args.sd_profile is not None
        or args.longg_bitrate is not None
        or args.alli_bitrate is not None
        or args.scale_all_4k
    )
    resolved_br: tuple[int, int] | None = None
    if args.aspect_modes or bitrate_requested:
        resolved_br = resolve_bitrates(
            sd_profile=args.sd_profile or "v60",
            longg_bitrate=args.longg_bitrate,
            alli_bitrate=args.alli_bitrate,
        )

    if args.lpcm24_menu:
        apply_lpcm24_menu(ps)
    if args.aspect_modes:
        assert resolved_br is not None
        longg_mbps, alli_mbps = resolved_br
        apply_open_gate(
            ps,
            dual_aspect=not args.fixed_3x2,
            enable_1x1=args.enable_1x1,
            enable_full_og=args.enable_open_gate or args.wide_open_gate,
            wide_open_gate=args.wide_open_gate,
            allow_2997p=args.allow_2997p,
            longg_bitrate=longg_mbps,
            alli_bitrate=alli_mbps,
            scale_all_4k=args.scale_all_4k,
            include_playback_fix=True,
            video_menu_aspect=not args.no_video_menu_aspect,
        )
    elif bitrate_requested:
        assert resolved_br is not None
        longg_mbps, alli_mbps = resolved_br
        apply_bitrate_scaling(
            ps,
            longg_bitrate=longg_mbps,
            alli_bitrate=alli_mbps,
            scale_all_4k=args.scale_all_4k,
            include_2997p=True,
        )

    if args.gh7_extras:
        apply_gh7_extras(ps)
    if args.photo_full_raw is not None or args.photo_3x2_og:
        eff_photo_prof = args.photo_full_raw
        if eff_photo_prof is None:
            eff_photo_prof = WIDE_3X2_OG_PROFILE if (args.wide_open_gate or args.photo_3x2_og) else DEFAULT_PHOTO_FULL_RAW_PROFILE
        elif args.wide_open_gate and eff_photo_prof == DEFAULT_PHOTO_FULL_RAW_PROFILE and not getattr(args, "_explicit_photo_prof", False):
            eff_photo_prof = WIDE_3X2_OG_PROFILE
        args.photo_full_raw = eff_photo_prof
        apply_photo_full_raw(
            ps,
            profile=eff_photo_prof,
            hook_isp_crop=not args.aspect_modes,
            widen_3x2_slot=args.photo_3x2_og,
        )
    if args.film_sim:
        apply_film_sim(ps)
    if args.organic_isp is not None:
        apply_isp_organic(ps, mode=args.organic_isp)
    elif args.osd_cinema:
        apply_isp_organic(ps, mode="stock")
    if args.osd_cinema:
        apply_osd_cinema(ps, enable_key_hook=not args.osd_no_key_hook, lang=args.osd_lang)

    if not ps.patches:
        raise SystemExit(
            "No patches generated. Pass --all, or combine --aspect-modes / --lpcm24-menu / --gh7-extras / --photo-full-raw / --organic-isp / --sd-profile."
        )
    return ps, resolved_br


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="GH5S V2.5 Pro Mod — Patcher & Volatile RAM Tester")

    feat = ap.add_argument_group("Features")
    feat.add_argument("--all", action="store_true", help="Enable --aspect-modes --lpcm24-menu --gh7-extras --enable-1x1")
    feat.add_argument("--aspect-modes", action="store_true", help="Dynamic 4:3 (3328x2496) <-> 3:2 (3744x2496) + Video Menu Aspect Ratio + Dual Playback + Green Stripe Fix")
    feat.add_argument("--open-gate", dest="legacy_open_gate", action="store_true", help="Deprecated alias of --aspect-modes (the 3:2 mode is not an open gate; see --enable-open-gate)")
    feat.add_argument("--fixed-3x2", action="store_true", help="Use fixed 3:2 (3744x2496) instead of Aspect Ratio menu switching")
    feat.add_argument("--no-video-menu-aspect", action="store_true", help="Do not add Aspect Ratio directly into the Motion Picture menu tab")
    feat.add_argument("--enable-1x1", action="store_true", help="Enable 1:1 Square (2496x2496) when Aspect Ratio == 1:1")
    feat.add_argument("--enable-open-gate", "--enable-full-og", dest="enable_open_gate", action="store_true", help="Map Aspect Ratio == 16:9 to Open Gate, 99.3%% of 4096x2778 (4080x2768 -> 3680x2496, 10-bit 4:2:2); requires --aspect-modes")
    feat.add_argument("--wide-open-gate", action="store_true", help="Wide 3:2 Open Gate: 4080x2720 -> 3744x2496 3:2 10-bit 4:2:2 video (LDC-safe margin; + 4128x2752 11.36 MP 3:2 RAW when paired with --photo-full-raw)")
    feat.add_argument("--photo-3x2-og", action="store_true", help="Also override Still Photo 3:2 slot (3840x2560) to Full-Width 3:2 Open Gate RAW (4128x2752, 11.36 MP)")
    feat.add_argument("--allow-2997p", action="store_true", help="[Experimental] Enable 3744x2496 on 29.97p (exceeds H.264 L5.1)")
    feat.add_argument("--lpcm24-menu", action="store_true", help="Native 16-bit / 24-bit LPCM toggle via unlocked XLR Mic Adaptor menu")
    feat.add_argument("--gh7-extras", action="store_true", help="Unlock Video Guide Line / Aspect Marker in 3:2, Open Gate & Anamorphic")
    feat.add_argument(
        "--photo-full-raw",
        nargs="?",
        const=DEFAULT_PHOTO_FULL_RAW_PROFILE,
        default=None,
        choices=tuple(PHOTO_FULL_RAW_PROFILES.keys()),
        metavar="RES",
        help="Override 4:3 Still Photo RAW to Full Sensor (default: 4080x2768 [11.29 MP, HW-verified]; optional: 4128x2752 [3:2 OG], 4144x2768 [max bus], 4080x2760, 4000x2760, 4016x2760)",
    )
    feat.add_argument(
        "--film-sim",
        action="store_true",
        help="In-camera 9x9x9 HW 3D LUT Film Bank (Portra 400, Fuji Classic Chrome / Eterna / Classic Neg / Nostalgic Neg, Kodachrome 64, CineStill 800T, Kodak 2383 + SD .YP3 slot)",
    )
    feat.add_argument(
        "--organic-isp",
        nargs="?",
        const="organic",
        default=None,
        choices=tuple(ISP_ORGANIC_MODES.keys()),
        metavar="MODE",
        help="Venus Engine hardware digital sharpness & forced NR bypass: organic (default: 0-sharpness, S1H/OLPF look), pure (0-sharpness + 0-NR, Raw264 grain), or stock (live-switchable in Yi Peng OS)",
    )
    feat.add_argument(
        "--osd-cinema",
        action="store_true",
        help="Yi Peng OS v5.0: 5-Tab 38-Control Cinema Menu (EN/FR/ES/DE/IT) + Autonomous FHD 12-bit RAW Video (.YPR) + 1-Press High-Res Burst + Live ISP Organic Bypass + YUV Scopes + 18 Guides + SD .YP3/CFG (clean HDMI)",
    )
    feat.add_argument(
        "--osd-lang",
        choices=("en", "fr", "es", "de", "it"),
        default="en",
        help="Default boot language for --osd-cinema (switchable live anytime in Display tab; default: en)",
    )
    feat.add_argument(
        "--osd-no-key-hook",
        action="store_true",
        help="With --osd-cinema, install only the LCD/EVF HUD framebuffer hook without Task 240 button interception",
    )
    feat.add_argument("--playback-fix-only", action="store_true", help="Only apply the 42B in-camera playback green stripe fix")

    br = ap.add_argument_group("Bitrate & SD Card Profiles")
    br.add_argument(
        "--sd-profile",
        choices=tuple(SD_PROFILES.keys()),
        default=None,
        help="SD card preset: v30-eco (100M/200M), v30 (150M/200M), v60 (200M/400M, default with --aspect-modes), v90 (250M/500M)",
    )
    br.add_argument(
        "--longg-bitrate",
        type=int,
        choices=LONGG_BITRATE_CHOICES,
        default=None,
        help="Override 10-bit LongGOP bitrate in Mbps (stock=150; 200 live-verified)",
    )
    br.add_argument(
        "--alli-bitrate",
        type=int,
        choices=ALLI_BITRATE_CHOICES,
        default=None,
        help="Override 10-bit ALL-I bitrate in Mbps (stock=400; 200 fits V30 SD cards!)",
    )
    br.add_argument(
        "--scale-all-4k",
        action="store_true",
        help="Also apply LongGOP/ALL-I bitrate scaling to standard 10-bit C4K (4096x2160) and UHD 4K (3840x2160)",
    )

    mode = ap.add_argument_group("Execution Mode")
    mx = mode.add_mutually_exclusive_group()
    mx.add_argument("--verify-offline", action="store_true", help="Verify patches offline against decrypted V2.5 partitions (default)")
    mx.add_argument("--ram-verify", action="store_true", help="Read-only live RAM check via USB Service Mode (04da:2370)")
    mx.add_argument("--ram-status", action="store_true", help="Read-only live camera status via USB Service Mode")
    mx.add_argument("--ram-apply", action="store_true", help="Apply patches to VOLATILE RAM only (requires --confirm-ram-only)")
    mx.add_argument("--ram-hotswap", action="store_true", help="Atomically unhook -> delta-update caves -> re-hook in VOLATILE RAM over an older flashed mod (requires --confirm-ram-only)")
    mx.add_argument("--ram-restore", action="store_true", help="Restore patched addresses in VOLATILE RAM to stock (requires --confirm-ram-only)")
    mx.add_argument("--build-upd", type=Path, help="Output path for permanent GH5S_V26.bin UPD firmware")

    ap.add_argument("--confirm-ram-only", action="store_true", help="Explicit confirmation for volatile RAM writes")
    ap.add_argument("--fw-dir", type=Path,
                    default=_default_path("GH5S_FW_DIR", ROOT / "firmware" / "GH5S_V25_decrypted", ROOT.parent / "firmware" / "GH5S_V25_decrypted"),
                    help="Directory containing decrypted stock V2.5 partitions (env: GH5S_FW_DIR)")
    ap.add_argument("--orig-fw", type=Path,
                    default=_default_path("GH5S_ORIG_FW", ROOT / "GH5S_V25.bin", ROOT.parent / "firmware" / "GH5S_V25.bin"),
                    help="Official Panasonic GH5S_V25.bin (required for --build-upd; env: GH5S_ORIG_FW)")
    ap.add_argument("--key-file", type=Path,
                    default=_default_path("GH5S_KEY_FILE", ROOT / "gh5s_aes5_key.bin"),
                    help="External 16-byte AES-5 key file (required for --build-upd; never committed to Git; env: GH5S_KEY_FILE)")
    ap.add_argument("--aes5-lib", type=Path,
                    default=_default_path("GH5S_AES5_LIB", ROOT / "libpana_aes5.so"),
                    help="Path to libpana_aes5.so (required for --build-upd; env: GH5S_AES5_LIB)")
    ap.add_argument("--probe-dir", type=Path, default=None,
                    help="Optional directory containing external USB probe helper (built-in PyUSB transport used by default)")
    ap.add_argument("--rollback-out", type=Path, default=None,
                    help="Optional output path for stock rollback GH5S_V27.bin (recommended!)")
    ap.add_argument("--version-hex", default="0x0260", help="UPD version u16 hex (default: 0x0260 = V2.6)")

    args = ap.parse_args(argv)
    args._explicit_photo_prof = any(
        (a.startswith("--photo-full-raw=") or (a == "--photo-full-raw" and i + 1 < len(argv or sys.argv[1:]) and not (argv or sys.argv[1:])[i + 1].startswith("-")))
        for i, a in enumerate(argv if argv is not None else sys.argv[1:])
    )
    if args.legacy_open_gate:
        print(
            "WARNING: --open-gate is deprecated, renamed --aspect-modes (dynamic 3:2 / 4:3). "
            "The 3:2 mode reads 86% of the sensor and is not an open gate; "
            "for the full-sensor mode add --enable-open-gate.",
            file=sys.stderr,
        )
        args.aspect_modes = True
    if (args.enable_open_gate or args.wide_open_gate) and not (args.aspect_modes or args.all):
        ap.error("--enable-open-gate / --wide-open-gate requires --aspect-modes (or --all)")
    if args.all:
        args.aspect_modes = True
        args.lpcm24_menu = True
        args.gh7_extras = True
        args.enable_1x1 = True
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    ps, resolved_br = build_patchset(args)

    print("GH5S Pro Mod — Selected Patch Modules:")
    for mod, cnt in ps.summary_by_module().items():
        print(f"  - {mod:14s}: {cnt:4d} halfwords")
    print(f"  TOTAL           : {len(ps.patches):4d} halfwords")
    if resolved_br is not None:
        lg, ai = resolved_br
        scope = "4K/A + C4K + UHD 4K" if args.scale_all_4k else "4K/A (3:2 / Open Gate / Anamorphic)"
        prof = args.sd_profile or "v60"
        print(f"  BITRATES ({prof:7s}): LongGOP={lg}M ({lg/8:.1f} MB/s), ALL-I={ai}M ({ai/8:.1f} MB/s) [{scope}]")
    if args.photo_full_raw is not None:
        pw, ph = PHOTO_FULL_RAW_PROFILES[args.photo_full_raw]
        s32 = " + 3:2 slot -> 4128x2752 (11.36 MP)" if args.photo_3x2_og else ""
        print(f"  PHOTO FULL RAW  : 4:3 slot -> {pw}x{ph} ({pw*ph/1e6:.2f} MP, Video 4K/A 4:3 preserved){s32}")

    if args.build_upd is not None:
        from tools.upd_builder import build_and_verify_upd
        ver = int(args.version_hex, 16)
        build_and_verify_upd(
            orig_fw_path=args.orig_fw,
            key_path=args.key_file,
            lib_path=args.aes5_lib,
            ps=ps,
            out_v26_path=args.build_upd,
            out_v27_rollback_path=args.rollback_out,
            version_u16=ver,
            unlock_sd_rollback=False,
        )
        return 0

    stock_prog, stock_pb2, stock_pb5 = load_decrypted_v25(args.fw_dir)
    ps.verify_against_stock(stock_prog, stock_pb2, stock_pb5)
    print("[OFFLINE VERIFIED] 100% of stock V2.5 halfwords matched; zero address collisions.")

    if args.ram_verify or args.ram_status or args.ram_apply or args.ram_hotswap or args.ram_restore:
        from tools.ram_deployer import run_ram_action
        if (args.ram_apply or args.ram_hotswap or args.ram_restore) and not args.confirm_ram_only:
            raise SystemExit("Refusing live RAM write without --confirm-ram-only.")
        action = (
            "verify" if args.ram_verify else
            "status" if args.ram_status else
            "hotswap" if args.ram_hotswap else
            "apply" if args.ram_apply else
            "restore"
        )
        return run_ram_action(ps, stock_pb5, action=action, probe_module_dir=args.probe_dir)

    return 0


if __name__ == "__main__":
    sys.exit(main())

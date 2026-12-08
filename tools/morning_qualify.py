#!/usr/bin/env python3
"""
Morning Hardware Qualification Helper for Yi Peng v5.0 on Lumix DC-GH5S (V2.5).

Provides explicit, stepped subcommands so each hardware test (Read-Only Probe ->
Volatile RAM 3:2 Open Gate + OS v5.0 -> Max 4144x2768 RAW -> Permanent Always On ->
1-Click Factory Uninstall) runs safely with zero guesswork.

Usage (camera connected in USB Service Mode 04da:2370):
  python3 tools/morning_qualify.py plan
  python3 tools/morning_qualify.py step1-probe-ro
  python3 tools/morning_qualify.py step2-ram-wide-og [--sd-profile v60] [--lang fr]
  python3 tools/morning_qualify.py step3-ram-max-raw [--lang fr]
  python3 tools/morning_qualify.py step4-install-always-on [--wide-open-gate] [--sd-profile v60] [--lang fr]
  python3 tools/morning_qualify.py step5-uninstall-always-on
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _run(cmd: list[str]) -> int:
    print(f"\n>>> {' '.join(cmd)}\n", flush=True)
    return subprocess.call(cmd, cwd=str(ROOT))


def _print_plan() -> int:
    print(
        """=== Protocole de qualification boîtier Yi Peng v5.0 (GH5S V2.5) ===

Prérequis : batterie chargée (> 50 %), boîtier allumé en USB Service Mode (04da:2370), câble USB-C.

  1) Lecture seule (0 écriture RAM/flash) — vérifie V2.5 + état flash postboot3/postboot4 :
       python3 tools/morning_qualify.py step1-probe-ro

  2) Test RAM volatile — Full-Width 3:2 Open Gate (4128x2752 -> 3744x2496 vidéo & 11.36 MP .RW2) + Yi Peng OS v5.0 :
       python3 tools/morning_qualify.py step2-ram-wide-og
     -> Débrancher l'USB, vérifier :
        - Vidéo 4K/A 10 bits (slot 16:9 -> "3:2 OG 3744x2496") : clip 5 s, bords gauche/droite nets sans colonne sombre.
        - Photo RAW (slot 4:3 ou 3:2) : .RW2 de 4128x2752 (11.36 MP).
        - Menu Fn4 (Yi Peng OS v5.0) :
            * Onglet 1 CAPTEUR : Rafale High-Res 1-appui (6 / 8 / 12 RAW Open Gate avec pause anti-choc 100 ms & bascule auto Rafale H même sur [S]).
            * Onglet 2 COULEUR : Bypass ISP Ciné (Stock / Organic 0-Shp / Pure 0-Shp+0-NR même en V-Log L !), Balance des blancs directe + MENU/SET (aperçu 86 % nu).
            * Onglet 3 ASSIST  : False Color (V-Log L / Rec.709), Waveform Luma 60 fps, Guides Ana 2.0x/1.5x/1.33x, AF/Peaking.

  3) [Optionnel] Test RAM volatile — Enveloppe maximale 4144x2768 (11.47 MP .RW2) :
       python3 tools/morning_qualify.py step3-ram-max-raw

  4) Installation permanente "Always On" (postboot3 + postboot4 uniquement, 45/47 partitions intactes) :
       python3 tools/morning_qualify.py step4-install-always-on --wide-open-gate
     (ou sans --wide-open-gate pour garder l'Open Gate 4080x2768 déjà validé)
     -> Éteindre le boîtier, retirer la batterie 10 s, rallumer : Yi Peng OS v5.0 démarre tout seul !

  5) [Quand souhaité] Désinstallation 1-clic retour usine (postboot3/postboot4 stock V2.5) :
       python3 tools/morning_qualify.py step5-uninstall-always-on
"""
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Stepped morning hardware qualification CLI for GH5S V2.5")
    sub = ap.add_subparsers(dest="step")

    sub.add_parser("plan", help="Display the 5-step morning qualification checklist")
    sub.add_parser("step1-probe-ro", help="Read-only USB Service Mode RAM + postboot3/postboot4 flash inspection")

    p2 = sub.add_parser("step2-ram-wide-og", help="Volatile RAM test: 3:2 Full-Width Open Gate (4128x2752) + Yi Peng OS v5.0")
    p2.add_argument("--organic-isp", nargs="?", const="organic", default=None, choices=("stock", "organic", "pure"))
    p2.add_argument("--sd-profile", default="v60", choices=("v30-eco", "v30", "v60", "v90"))
    p2.add_argument("--lang", default="fr", choices=("en", "fr", "es", "de", "it"))

    p3 = sub.add_parser("step3-ram-max-raw", help="Volatile RAM test: maximum 4144x2768 (11.47 MP) 14-bit Still Photo .RW2")
    p3.add_argument("--sd-profile", default="v60", choices=("v30-eco", "v30", "v60", "v90"))
    p3.add_argument("--lang", default="fr", choices=("en", "fr", "es", "de", "it"))

    p4 = sub.add_parser("step4-install-always-on", help="Permanent Always-On install into postboot3/postboot4")
    p4.add_argument("--wide-open-gate", action="store_true", help="Include Full-Width 3:2 Open Gate (4128x2752 -> 3744x2496)")
    p4.add_argument("--photo-3x2-og", action="store_true", help="Also map Still Photo 3:2 slot to 4128x2752 RAW")
    p4.add_argument("--organic-isp", nargs="?", const="organic", default=None, choices=("stock", "organic", "pure"))
    p4.add_argument("--sd-profile", default="v60", choices=("v30-eco", "v30", "v60", "v90"))
    p4.add_argument("--lang", default="fr", choices=("en", "fr", "es", "de", "it"))

    sub.add_parser("step5-uninstall-always-on", help="Restore postboot3/postboot4 to 100%% factory stock V2.5")

    args = ap.parse_args(argv)
    py = sys.executable

    if not args.step or args.step == "plan":
        return _print_plan()

    if args.step == "step1-probe-ro":
        rc = _run([py, "gh5s_patcher.py", "--all", "--ram-status"])
        if rc != 0:
            return rc
        return _run([py, "tools/persistent_flasher.py", "--probe-ro"])

    if args.step == "step2-ram-wide-og":
        cmd = [
            py, "gh5s_patcher.py",
            "--all", "--enable-open-gate", "--wide-open-gate",
            "--photo-full-raw", "--photo-3x2-og",
            "--film-sim", "--osd-cinema", "--osd-lang", args.lang,
            "--sd-profile", args.sd_profile,
        ]
        if args.organic_isp is not None:
            cmd.extend(["--organic-isp", args.organic_isp])
        cmd.extend(["--ram-apply", "--confirm-ram-only"])
        return _run(cmd)

    if args.step == "step3-ram-max-raw":
        return _run([
            py, "gh5s_patcher.py",
            "--all", "--enable-open-gate",
            "--photo-full-raw", "4144x2768", "--photo-3x2-og",
            "--film-sim", "--osd-cinema", "--osd-lang", args.lang,
            "--sd-profile", args.sd_profile,
            "--ram-apply", "--confirm-ram-only",
        ])

    if args.step == "step4-install-always-on":
        cmd = [
            py, "tools/persistent_flasher.py",
            "--install", "--confirm-flash",
            "--all", "--enable-open-gate",
            "--photo-full-raw", "--film-sim",
            "--osd-cinema", "--osd-lang", args.lang,
            "--sd-profile", args.sd_profile,
        ]
        if args.wide_open_gate:
            cmd.append("--wide-open-gate")
        if args.photo_3x2_og:
            cmd.append("--photo-3x2-og")
        if args.organic_isp is not None:
            cmd.extend(["--organic-isp", args.organic_isp])
        return _run(cmd)

    if args.step == "step5-uninstall-always-on":
        return _run([py, "tools/persistent_flasher.py", "--uninstall", "--confirm-flash"])

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

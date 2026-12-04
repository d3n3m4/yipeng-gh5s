#!/usr/bin/env python3
"""
Build script for Phase-3 In-Camera `rootfs1` Web UI & Freestanding ARMv7 CGI (`wifi_web/yipeng.cgi`).

1. Cross-compiles `yipeng_cgi.c` via `clang --target=armv7a-linux-gnueabi` + `ld.lld` into a tiny
   (< 8 KiB) static ARMv7 Linux EABI executable (`yipeng.cgi`) with zero libc/ld-linux dependencies.
2. Optionally injects `/etc/www/yipeng.cgi` and `/etc/www/yipeng.html` into a decrypted GH5S
   `rootfs1.plaintext.bin` SquashFS 4.0 (LZO, 128 KiB block, <= 4.00 MiB) when `--inject-rootfs`
   is requested and `unsquashfs` + `mksquashfs` (`squashfs-tools`) are installed.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "yipeng_cgi.c"
OBJ = HERE / "yipeng_cgi.o"
CGI = HERE / "yipeng.cgi"
HTML = HERE / "index.html"
ROOTFS1_MAX_BYTES = 4 * 1024 * 1024  # 4.00 MiB partition limit


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        print(f"[FAIL] {' '.join(cmd)}", file=sys.stderr)
        print(p.stdout, file=sys.stderr)
        print(p.stderr, file=sys.stderr)
        sys.exit(p.returncode)
    return p.stdout


def build_cgi() -> Path:
    run([
        "clang",
        "--target=armv7a-linux-gnueabi",
        "-mcpu=cortex-a7",
        "-marm",
        "-mfloat-abi=soft",
        "-Os",
        "-ffreestanding",
        "-fno-builtin",
        "-fno-pie",
        "-fno-stack-protector",
        "-Wall", "-Wextra",
        "-c", str(SRC),
        "-o", str(OBJ),
    ])
    run([
        "ld.lld",
        "-static",
        "-nostdlib",
        "--gc-sections",
        "-e", "_start",
        "-s",
        str(OBJ),
        "-o", str(CGI),
    ])
    CGI.chmod(0o755)
    raw = CGI.read_bytes()
    assert raw[:4] == b"\x7fELF", "Invalid ELF magic"
    assert len(raw) <= 12288, f"yipeng.cgi unexpectedly large: {len(raw)} bytes"
    print(f"[OK] Built static ARMv7 Linux CGI: {CGI.name} ({len(raw)} bytes)")
    return CGI


def inject_rootfs(in_rootfs: Path, out_rootfs: Path) -> None:
    unsquash = shutil.which("unsquashfs")
    mksquash = shutil.which("mksquashfs")
    if not unsquash or not mksquash:
        raise RuntimeError("Install `squashfs-tools` (`unsquashfs` + `mksquashfs`) to repack rootfs1.")

    build_cgi()
    with tempfile.TemporaryDirectory(prefix="yipeng_rootfs1_") as tmp:
        root_dir = Path(tmp) / "sq"
        run([unsquash, "-d", str(root_dir), str(in_rootfs)])
        www = root_dir / "etc" / "www"
        www.mkdir(parents=True, exist_ok=True)
        shutil.copy2(CGI, www / "yipeng.cgi")
        (www / "yipeng.cgi").chmod(0o755)
        shutil.copy2(HTML, www / "yipeng.html")

        packed = Path(tmp) / "rootfs1.new.sqsh"
        run([
            mksquash, str(root_dir), str(packed),
            "-comp", "lzo", "-b", "131072", "-all-root", "-noappend",
        ])
        blob = packed.read_bytes()
        if len(blob) > ROOTFS1_MAX_BYTES:
            raise ValueError(f"Repacked rootfs1 ({len(blob)} B) exceeds 4.00 MiB partition!")
        padded = blob.ljust(len(in_rootfs.read_bytes()), b"\xff")
        out_rootfs.write_bytes(padded)
        print(f"[OK] Wrote {out_rootfs} ({len(blob)} / {ROOTFS1_MAX_BYTES} B SquashFS used)")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build Yi Peng Phase-3 ARMv7 Wi-Fi CGI & optional rootfs1 image")
    ap.add_argument("--inject-rootfs", type=Path, default=None, help="Input rootfs1.plaintext.bin to inject")
    ap.add_argument("-o", "--output", type=Path, default=None, help="Output repacked rootfs1 image")
    args = ap.parse_args(argv)

    build_cgi()
    if args.inject_rootfs is not None:
        if args.output is None:
            ap.error("--inject-rootfs requires -o/--output")
        inject_rootfs(args.inject_rootfs, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

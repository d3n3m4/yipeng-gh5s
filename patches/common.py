"""
GH5S V2.5 memory map, verified RWX code caves, and strict PatchSet container.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

# Partition virtual load addresses (1:1 flat RWX DRAM mapping verified in loader3 DACR=0xFFFFFFFF)
PROG_BASE = 0x05FA0000
PROG_SIZE = 0x00BC0000  # 0x05FA0000..0x06B60000
PROG_DATA_ROM = 0x06A6BE14
PROG_DATA_RAM = 0x08180000
PROG_DATA_DELTA = PROG_DATA_RAM - PROG_DATA_ROM

PB1_BASE = 0x06B60000
PB2_BASE = 0x06FE0000
PB2_SIZE = 0x00740000  # 0x06FE0000..0x07720000
PB5_BASE = 0x07760000
PB5_SIZE = 0x000C0000  # 0x07760000..0x07820000 (768 KiB, loaded at cold boot by 0x0695382C[4])

# Verified 100%-0xFF trailing flash padding caves (zero references in stock V2.5; within single b.w/bl range)
PROG_CAVE_BASE = 0x06AA1000
PROG_CAVE_END = 0x06AD8000  # 220 KiB reserved inside 767.8 KiB trailing padding
PB2_CAVE_BASE = 0x076EE000
PB2_CAVE_END = 0x076F1000   # 12 KiB reserved inside 200 KiB trailing padding

# Shared runtime state inside PROG_CAVE (readable from both `program` and `postboot2`!)
G_ACTIVE_A4K_W = 0x06AA1000   # u32: active 4K/A width (0=default, 3328, 3744, 2496, 3680)
G_CONFIG_FLAGS = 0x06AA1004   # u32: bit0=1x1, bit1=2997p, bit2=longg_mod, bit3=dual_aspect, bit4=all4k, bit5=open_gate (full sensor), [8:19]=longg_M, [20:31]=alli_M
G_PHOTO_RAW_WH = 0x06AA1008   # u32: optional Still Photo 4:3 Full RAW (H<<16)|W (0xFFFFFFFF when disabled)
G_ISP_ORGANIC_MODE = 0x06AA100C  # u32: live Venus ISP bypass (0=Stock, 1=Organic 0-Sharp, 2=Pure 0-Sharp+0-NR)
G_LPCM_CODE_BASE = 0x06AA1010
G_OG_CODE_BASE = 0x06AA1140
G_VIDEO_MENU_BASE = 0x06AA1800  # 288B: relocated 35-item Motion Picture menu (incl. Aspect Ratio 0x000c)
G_PHOTO_RAW_CODE_BASE = 0x06AA1A00  # standalone Still Photo Full RAW ISP crop guard (0x06AA1A00..0x06AA1F00)
G_ISP_ORGANIC_CODE_BASE = 0x06AA1F00  # 256B: live Venus Engine ISP Digital Sharpness & NR hardware bypass hook
# 0x06AA2000..0x06AA2FFF reserved for ram_deployer atomic hook installer
G_FILM_SIM_CODE_BASE = 0x06AA3000   # In-camera hardware 9x9x9 3D LUT Film Simulation selector hook
G_FILM_BANK_TBL_BASE = 0x06AA3080   # 16 x u32 table of hardware 3D LUT descriptor VAs (8 ROM + 1 SD Custom)
G_FILM_SIM_LUT_BASE = 0x06AA3100    # 4 x 2,284B (9,136B) primary Venus Engine hardware 9x9x9 YCbCr 3D LUTs
G_CUSTOM_LUT_BASE = 0x06AA5500      # 2,284B (0x8EC) hot-reloadable SD Custom 9x9x9 3D LUT slot (/YIPENG/CUSTOM.YP3)
G_OSD_CTRL_BASE = 0x06AA5F00        # 256B shared Yi Peng Cinema OS control & live telemetry block
G_OSD_CODE_BASE = 0x06AA6000        # 136 KiB freestanding Thumb-2 Yi Peng Cinema OS v3.2 HUD & Menu
G_FILM_SIM_EXT_BASE = 0x06AC8000    # Extended ROM 3D LUT bank (Fuji Eterna, Classic Neg, Nostalgic Neg, Kodak 2383)

# Permanent firmware rollback unlock (only written in UPD flash builds, NEVER in RAM tests)
SD_ROLLBACK_FLAG_VA = 0x0603801A

# Expected official Panasonic GH5S_V25.bin SHA-256 (verified on stock download)
STOCK_V25_PARTITIONS_SHA256 = {
    "program": None,    # populated / verified dynamically against local decrypted V25
    "postboot2": None,
}


@dataclass(frozen=True)
class HalfwordPatch:
    addr: int          # Cached VA (program, program RAM .data 0x0818xxxx, or postboot2)
    old_u16: int       # Expected stock V2.5 u16
    new_u16: int       # New u16
    desc: str
    module: str


@dataclass
class PatchSet:
    """Ordered, collision-checked collection of halfword patches."""
    patches: list[HalfwordPatch] = field(default_factory=list)
    _seen: set[int] = field(default_factory=set, repr=False)

    def add_u16(self, addr: int, old_u16: int, new_u16: int, desc: str, module: str, keep_noop: bool = False) -> None:
        assert addr % 2 == 0, f"Unaligned VA 0x{addr:08x} ({desc})"
        assert addr != SD_ROLLBACK_FLAG_VA, "SD rollback flag must be added explicitly by UPD builder only"
        if not keep_noop and old_u16 == new_u16:
            return
        assert addr not in self._seen, f"Patch collision @ 0x{addr:08x} ({desc})"
        self._seen.add(addr)
        self.patches.append(HalfwordPatch(addr, old_u16 & 0xFFFF, new_u16 & 0xFFFF, desc, module))

    def add_bytes(self, addr: int, old_b: bytes, new_b: bytes, desc: str, module: str, keep_noop: bool = False) -> None:
        assert len(old_b) == len(new_b) and len(old_b) % 2 == 0, f"Bad length for {desc}"
        for off in range(0, len(old_b), 2):
            o = struct.unpack_from("<H", old_b, off)[0]
            n = struct.unpack_from("<H", new_b, off)[0]
            self.add_u16(addr + off, o, n, desc, module, keep_noop=keep_noop)

    def add_u32(self, addr: int, old_v: int, new_v: int, desc: str, module: str) -> None:
        self.add_bytes(addr, struct.pack("<I", old_v & 0xFFFFFFFF), struct.pack("<I", new_v & 0xFFFFFFFF), desc, module)

    def add_cave_bytes(self, addr: int, payload: bytes, desc: str, module: str) -> None:
        """Write payload into verified 0xFF cave padding (emits 0xFFFF halfwords too so --ram-hotswap overwrites stale RAM)."""
        assert len(payload) % 2 == 0, f"Cave payload must be halfword-aligned ({desc})"
        in_prog = PROG_CAVE_BASE <= addr and addr + len(payload) <= PROG_CAVE_END
        in_pb2 = PB2_CAVE_BASE <= addr and addr + len(payload) <= PB2_CAVE_END
        assert in_prog or in_pb2, f"Cave write 0x{addr:08x}..0x{addr+len(payload):08x} outside reserved cave!"
        self.add_bytes(addr, b"\xFF" * len(payload), payload, desc, module, keep_noop=True)

    def verify_against_stock(
        self,
        stock_prog: bytes,
        stock_pb2: bytes,
        stock_pb5: bytes | None = None,
    ) -> None:
        """Verify EVERY patch matches the exact expected stock V2.5 bytes before touching RAM or flash."""
        for p in self.patches:
            if PROG_BASE <= p.addr < PROG_BASE + len(stock_prog):
                actual = struct.unpack_from("<H", stock_prog, p.addr - PROG_BASE)[0]
            elif PROG_DATA_RAM <= p.addr < PROG_DATA_RAM + (len(stock_prog) - (PROG_DATA_ROM - PROG_BASE)):
                rom_va = p.addr - PROG_DATA_DELTA
                actual = struct.unpack_from("<H", stock_prog, rom_va - PROG_BASE)[0]
            elif PB2_BASE <= p.addr < PB2_BASE + len(stock_pb2):
                actual = struct.unpack_from("<H", stock_pb2, p.addr - PB2_BASE)[0]
            elif PB5_BASE <= p.addr < PB5_BASE + PB5_SIZE:
                assert stock_pb5 is not None and len(stock_pb5) == PB5_SIZE, (
                    f"Patch @ 0x{p.addr:08x} ({p.desc}) targets postboot5; pass stock_pb5 to verify_against_stock()"
                )
                actual = struct.unpack_from("<H", stock_pb5, p.addr - PB5_BASE)[0]
            else:
                raise AssertionError(f"Address 0x{p.addr:08x} ({p.desc}) outside program/postboot2/postboot5")
            assert actual == p.old_u16, (
                f"Stock V2.5 mismatch @ 0x{p.addr:08x} [{p.module}: {p.desc}]: "
                f"stock=0x{actual:04x} != expected=0x{p.old_u16:04x}"
            )

    def apply_to_images(
        self,
        stock_prog: bytes,
        stock_pb2: bytes,
        unlock_sd_rollback: bool = False,
        stock_pb5: bytes | None = None,
    ) -> tuple[bytes, bytes, dict[int, int], dict[int, int]]:
        """Apply program & postboot2 patches (verifying postboot5 hooks too when stock_pb5 is supplied)."""
        self.verify_against_stock(stock_prog, stock_pb2, stock_pb5)
        prog = bytearray(stock_prog)
        pb2 = bytearray(stock_pb2)
        prog_diffs: dict[int, int] = {}
        pb2_diffs: dict[int, int] = {}

        def _put(buf: bytearray, diffs: dict[int, int], off: int, old_u16: int, new_u16: int) -> None:
            ob = struct.pack("<H", old_u16)
            nb = struct.pack("<H", new_u16)
            for i in range(2):
                if ob[i] != nb[i]:
                    assert (off + i) not in diffs, f"Duplicate byte write @ off 0x{off+i:x}"
                    buf[off + i] = nb[i]
                    diffs[off + i] = nb[i]

        for p in self.patches:
            if PROG_BASE <= p.addr < PROG_BASE + len(prog):
                _put(prog, prog_diffs, p.addr - PROG_BASE, p.old_u16, p.new_u16)
            elif PROG_DATA_RAM <= p.addr < PROG_DATA_RAM + (len(prog) - (PROG_DATA_ROM - PROG_BASE)):
                rom_va = p.addr - PROG_DATA_DELTA
                _put(prog, prog_diffs, rom_va - PROG_BASE, p.old_u16, p.new_u16)
            elif PB2_BASE <= p.addr < PB2_BASE + len(pb2):
                _put(pb2, pb2_diffs, p.addr - PB2_BASE, p.old_u16, p.new_u16)
            elif PB5_BASE <= p.addr < PB5_BASE + PB5_SIZE:
                continue
            else:
                raise AssertionError(f"Address 0x{p.addr:08x} outside program/postboot2/postboot5")

        if unlock_sd_rollback:
            off = SD_ROLLBACK_FLAG_VA - PROG_BASE
            cur = struct.unpack_from("<H", prog, off)[0]
            assert cur == 0x0000, f"Unexpected rollback flag 0x{cur:04x}"
            _put(prog, prog_diffs, off, 0x0000, 0x0001)

        return bytes(prog), bytes(pb2), prog_diffs, pb2_diffs

    def apply_to_pb5(self, stock_pb5: bytes) -> tuple[bytes, dict[int, int]]:
        """Apply any postboot5 patches (e.g. Always-On Wi-Fi RTOS tunnel hooks) to stock postboot5."""
        assert len(stock_pb5) == PB5_SIZE
        pb5 = bytearray(stock_pb5)
        diffs: dict[int, int] = {}
        for p in self.patches:
            if PB5_BASE <= p.addr < PB5_BASE + PB5_SIZE:
                off = p.addr - PB5_BASE
                actual = struct.unpack_from("<H", pb5, off)[0]
                assert actual == p.old_u16, (
                    f"Stock V2.5 postboot5 mismatch @ 0x{p.addr:08x} [{p.module}: {p.desc}]: "
                    f"stock=0x{actual:04x} != expected=0x{p.old_u16:04x}"
                )
                ob = struct.pack("<H", p.old_u16)
                nb = struct.pack("<H", p.new_u16)
                for i in range(2):
                    if ob[i] != nb[i]:
                        assert (off + i) not in diffs, f"Duplicate pb5 byte write @ off 0x{off+i:x}"
                        pb5[off + i] = nb[i]
                        diffs[off + i] = nb[i]
        return bytes(pb5), diffs

    def summary_by_module(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for p in self.patches:
            counts[p.module] = counts.get(p.module, 0) + 1
        return counts


def load_decrypted_v25(fw_dir: Path) -> tuple[bytes, bytes, bytes]:
    prog = (fw_dir / "program.plaintext.bin").read_bytes()
    pb2 = (fw_dir / "postboot2.plaintext.bin").read_bytes()
    pb5 = (fw_dir / "postboot5.plaintext.bin").read_bytes()
    assert len(prog) == PROG_SIZE and len(pb2) == PB2_SIZE
    return prog, pb2, pb5

"""
GH5S V2.5 Permanent ("Always On") postboot3/postboot4 LOAD Partition Builder
& Bounds-Checked USB Service Mode Flash Helper.

Architecture (inspired by S5 Unlocker, adapted to GH5S V2.5):
  - Leaves 45/47 partitions 100% bit-for-bit factory stock in internal flash
    (loader1/2/3, program, postboot1, postboot2, postboot5, eep_*, Linux all UNTOUCHED).
  - Uses ONLY the two 100%-empty 128 KiB "LOAD" partitions loaded at every cold boot
    by `program:0x0614882A -> 0x06148706 -> 0x0614BE30` (table @ 0x0695382C):
      * postboot3 (idx 2): flash 0x40BC0000 -> RAM 0x07720000 (128 KiB)
        -> Holds `osd_cinema.bin` (~119.4 KiB), scatter-copied by Panasonic's native
           LOAD handler straight to G_OSD_CODE_BASE (0x06AA6000) with D/I-cache flush.
      * postboot4 (idx 3): flash 0x40BE0000 -> RAM 0x07740000 (128 KiB)
        -> Holds the self-verifying Thumb-2 boot applier (`PB4_LOADER`), film_sim LUTs,
           small caves, bitrate RC patches, and coalesced hook table (~28 KiB total).
        -> Its LOAD header writes an 8-byte one-shot trampoline at `Task 240` entry
           (0x0608B8F8, 4-byte aligned, post-boot UI task, decoupled from postboot5 USB).
  - Safety guarantees:
      1. `PB4_LOADER` immediately restores the 8 stock bytes at 0x0608B8F8 before doing
         anything else, verifies DJB2-XOR digests of both postboot4 and postboot3, and
         pre-flights EVERY stock halfword in the hook table before mutating any RAM.
         On any mismatch, it aborts cleanly with 0 bytes patched (100% stock boot).
      2. The USB flash helper stub (`build_flash_op80_helper`) hardcodes a strict flash
         address bounds check `[0x40BC0000 .. 0x40C00000)` in Thumb-2 machine code,
         making writes outside postboot3/postboot4 physically impossible.
      3. Transactional commit: sector 0 of postboot4 (the "LOAD" magic) is disarmed
         first and written LAST after 100% readback verification of all data sectors.
         If `[0x07740000] != "LOAD"`, Panasonic's 0x0614BE30 returns 0 and boots stock.
"""
from __future__ import annotations

import struct

from patches.asm import ThumbBuilder
from patches.common import (
    G_OSD_CODE_BASE,
    PB2_CAVE_BASE,
    PB2_CAVE_END,
    PROG_CAVE_BASE,
    PROG_CAVE_END,
    HalfwordPatch,
    PatchSet,
    SD_ROLLBACK_FLAG_VA,
)
from tools.ram_deployer import FN_CLEAN_DCACHE_ALL, OP80_REPLY_OK, PB5_USB_STATE, STUB_ADDR

# ---------------------------------------------------------------------------
# Verified GH5S V2.5 flash & RAM constants (from program.plaintext.bin)
# ---------------------------------------------------------------------------

LOAD_MAGIC = 0x44414F4C             # "LOAD"
PB3_MAGIC = 0x59503301              # "YP3\x01"
PB4_MAGIC = 0x59503401              # "YP4\x01"

PB3_FLASH_ADDR = 0x40BC0000
PB3_RAM_BASE = 0x07720000
PB3_SIZE = 0x20000                  # 128 KiB (256 x 512 B sectors)
PB3_STOCK_BSS = 0x0B150000

PB4_FLASH_ADDR = 0x40BE0000
PB4_RAM_BASE = 0x07740000
PB4_SIZE = 0x20000                  # 128 KiB (256 x 512 B sectors)
PB4_STOCK_BSS = 0x0B152000

FLASH_WHITELIST_START = PB3_FLASH_ADDR          # 0x40BC0000
FLASH_WHITELIST_END = PB4_FLASH_ADDR + PB4_SIZE # 0x40C00000 (256 KiB total)
FLASH_SECTOR_SIZE = 512
FLASH_CHUNK_MAX = 0x4000            # 16 KiB per op80 call (well under USB timeout)

# Internal Panasonic RTOS flash & cache APIs (verified in GH5S V2.5 program)
FLASH_WRITE_VA = 0x0635B904         # int flash_write(const void *ram_src, u32 flash_addr, u32 len)
FLASH_READ_VA = 0x0635BA14          # int flash_read(u32 flash_addr, void *ram_dst, u32 len)
DCACHE_CLEAN_VA = 0x063387F8        # void dcache_clean(int mode=9)
ICACHE_INVAL_VA = 0x0632CA2A        # void icache_inval(void)

# Post-boot one-shot trigger hook: Task 240 UI message handler entry (4-byte aligned)
BOOT_HOOK_VA = 0x0608B8F8
BOOT_HOOK_STOCK_W0 = 0x2500B5F0     # push {r4, r5, r6, r7, lr}; movs r5, #0
BOOT_HOOK_STOCK_W1 = 0xB08968C7     # ldr r7, [r0, #12]; sub sp, #36

# postboot4 internal fixed offsets
PB4_OFF_RAN_FLAG = 0x001C           # u32: 0 in flash -> 1 in RAM after first boot run
PB4_OFF_TRAMPOLINE = 0x0020         # 8B copied to BOOT_HOOK_VA by Panasonic LOAD handler
PB4_OFF_META = 0x0028               # 24B metadata header (magic, flags, end_va, digest, pb3_end, pb3_digest)
PB4_OFF_TELEM = 0x0040              # 16B runtime telemetry (rc, applied_cnt, fail_addr, fail_actual)
PB4_OFF_LOADER = 0x0050             # Thumb-2 boot applier code (covered by pb4_digest!)
PB4_OFF_TABLES = 0x0300             # Hook table followed by passive run table (covered by pb4_digest!)

PB4_RAN_FLAG_VA = PB4_RAM_BASE + PB4_OFF_RAN_FLAG
PB4_META_VA = PB4_RAM_BASE + PB4_OFF_META
PB4_TELEM_VA = PB4_RAM_BASE + PB4_OFF_TELEM
PB4_LOADER_VA = PB4_RAM_BASE + PB4_OFF_LOADER
PB4_TABLES_VA = PB4_RAM_BASE + PB4_OFF_TABLES

# USB Service Mode op80 flash helper staging layout (inside dead 0xFF tail of `program`,
# strictly above PROG_CAVE_END=0x06AD8000 so live osd_cinema/film_sim in RAM are NEVER touched!)
FLASH_HELPER_CODE_VA = 0x06AA2000   # Thumb-2 dual-mode op80 handler (reuses dead RAM deployer slot)
FLASH_HELPER_STATUS_VA = 0x06AA2300 # 16B status: [wrc, rrc, magic_echo, last_flash_addr]
FLASH_STAGE_SRC_VA = 0x06B00000     # 16 KiB write staging buffer (0x06B00000..0x06B03FFF)
FLASH_STAGE_RB_VA = 0x06B04000      # 16 KiB readback buffer     (0x06B04000..0x06B07FFF)

OP80_CMD_FLASH_WRITE_VERIFY = 0xFFFFFFFF
OP80_CMD_FLASH_READ_ONLY = 0xFFFFFFFE

# PB4 metadata flags
PB4_FLAG_HAS_PB3 = 1 << 0
PB4_FLAG_ZERO_OSD = 1 << 1

# Passive table length flag: bit 31 = zero-fill dst_va with (len & 0x7FFFFFFF) bytes (0 inline bytes)
PASSIVE_LEN_ZERO_BIT = 0x80000000


def djb2_xor_words(data: bytes, seed: int = PB4_MAGIC) -> int:
    """Fast 32-bit word DJB2-XOR digest matching PB4_LOADER's 6-instruction Thumb loop."""
    assert len(data) % 4 == 0, f"Digest input must be 4-byte aligned, got {len(data)}"
    h = seed & 0xFFFFFFFF
    for off in range(0, len(data), 4):
        w = struct.unpack_from("<I", data, off)[0]
        h = ((((h << 5) & 0xFFFFFFFF) + h) & 0xFFFFFFFF) ^ w
    return h & 0xFFFFFFFF


def make_stock_pb3_sector0() -> bytes:
    """Factory stock 512-byte sector 0 of GH5S V2.5 postboot3."""
    out = bytearray(b"\xFF" * FLASH_SECTOR_SIZE)
    struct.pack_into(
        "<7I",
        out,
        0,
        LOAD_MAGIC,
        PB3_STOCK_BSS,
        PB3_STOCK_BSS,
        PB3_STOCK_BSS,
        PB3_STOCK_BSS,
        PB3_RAM_BASE + 0x1C,
        PB3_RAM_BASE + 0x1C,
    )
    return bytes(out)


def make_stock_pb4_sector0() -> bytes:
    """Factory stock 512-byte sector 0 of GH5S V2.5 postboot4."""
    out = bytearray(b"\xFF" * FLASH_SECTOR_SIZE)
    struct.pack_into(
        "<7I",
        out,
        0,
        LOAD_MAGIC,
        PB4_STOCK_BSS,
        PB4_STOCK_BSS,
        PB4_STOCK_BSS,
        PB4_STOCK_BSS,
        PB4_RAM_BASE + 0x1C,
        PB4_RAM_BASE + 0x1C,
    )
    return bytes(out)


# ---------------------------------------------------------------------------
# 1. Self-verifying Thumb-2 cold-boot loader (`PB4_LOADER` @ 0x07740050)
# ---------------------------------------------------------------------------

def build_pb4_boot_loader() -> bytes:
    """
    Build the freestanding Thumb-2 cold-boot applier placed at PB4_LOADER_VA (0x07740050).

    Strict invariants:
      - Preserves ALL registers {r0..r12, lr} and CPSR IRQ state (8-byte stack aligned).
      - Restores original 8 bytes at BOOT_HOOK_VA (0x0608B8F8) FIRST before any check.
      - Verifies PB4 magic & DJB2-XOR digest over [PB4_LOADER_VA .. payload_end_va).
      - If PB3_END_VA != 0, verifies PB3 magic & DJB2-XOR digest over [PB3_RAM_BASE+0x20 .. pb3_end_va).
      - Pre-flights EVERY coalesced hook's stock value BEFORE mutating any RAM.
      - Copies passive runs (including zero-fill runs) and writes hooks atomically with IRQs OFF.
      - Flushes D-cache via SMP-broadcast DCCIMVAC + FN_CLEAN_DCACHE_ALL + I-cache/BTB invalidate.
      - Returns seamlessly to BOOT_HOOK_VA | 1 via `ldr.w pc, [pc, #0]` (works across >16 MiB!).
    """
    tb = ThumbBuilder(PB4_LOADER_VA)

    # Save ALL 14 registers (r0..r12, lr = 56B, strict 8B AAPCS alignment)
    tb.push([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12], lr=True)

    # Save CPSR and disable IRQs (bit 7 = I)
    tb.hw(0xF3EF, 0x8B00)               # mrs r11, apsr
    tb.hw(0xF04B, 0x0C80)               # orr.w r12, r11, #128
    tb.hw(0xF38C, 0x8100)               # msr CPSR_c, r12

    # Step 1: IMMEDIATELY restore stock 8 bytes at BOOT_HOOK_VA (0x0608B8F8) + flush cache
    tb.mov32(0, BOOT_HOOK_VA)
    tb.mov32(1, BOOT_HOOK_STOCK_W0)
    tb.mov32(2, BOOT_HOOK_STOCK_W1)
    tb.str_(1, 0, 0)
    tb.str_(2, 0, 4)
    tb.hw(0xEE07, 0x0F3E)               # mcr p15, #0, r0, c7, c14, #1 (DCCIMVAC @ +0)
    tb.adds_imm3(1, 0, 4)
    tb.hw(0xEE07, 0x1F3E)               # mcr p15, #0, r1, c7, c14, #1 (DCCIMVAC @ +4)
    tb.hw(0xF3BF, 0x8F4F)               # dsb sy
    tb.movs(1, 0)
    tb.hw(0xEE07, 0x1F11)               # ICIALLUIS
    tb.hw(0xEE07, 0x1F15)               # ICIALLU
    tb.hw(0xEE07, 0x1FD1)               # BPIALLIS
    tb.hw(0xF3BF, 0x8F4F)               # dsb sy
    tb.hw(0xF3BF, 0x8F6F)               # isb sy

    # Step 2: One-shot guard (`ran_flag` @ 0x0774001C)
    tb.mov32(4, PB4_RAN_FLAG_VA)
    tb.ldr(0, 4, 0)
    tb.cbz(0, "first_run")
    tb.b_w("exit_restore")

    tb.label("first_run")
    tb.movs(0, 1)
    tb.str_(0, 4, 0)

    # r5 = PB4_META_VA (0x07740028), r6 = PB4_TELEM_VA (0x07740040)
    tb.mov32(5, PB4_META_VA)
    tb.mov32(6, PB4_TELEM_VA)

    # Step 3: Verify PB4 magic & DJB2-XOR digest over [PB4_LOADER_VA .. payload_end_va)
    tb.ldr(0, 5, 0)                     # r0 = meta.magic
    tb.mov32(1, PB4_MAGIC)
    tb.cmp_reg(0, 1)
    tb.b("pb4_magic_ok", cond="eq")
    tb.movs(0, 1)                       # rc = 1 (bad PB4 magic/digest)
    tb.b_w("abort_rc")

    tb.label("pb4_magic_ok")
    tb.mov32(2, PB4_LOADER_VA)          # cursor
    tb.ldr(3, 5, 8)                     # payload_end_va
    # r0 = seed = PB4_MAGIC
    tb.label("hash_pb4_loop")
    tb.cmp_reg(2, 3)
    tb.b("hash_pb4_done", cond="hs")
    tb.hw(0xF852, 0x7B04)               # ldr r7, [r2], #4
    tb.hw(0xEB00, 0x1040)               # add.w r0, r0, r0, lsl #5
    tb.hw(0xEA80, 0x0007)               # eor.w r0, r0, r7
    tb.b("hash_pb4_loop")

    tb.label("hash_pb4_done")
    tb.ldr(1, 5, 12)                    # expected pb4_digest
    tb.cmp_reg(0, 1)
    tb.b("pb4_digest_ok", cond="eq")
    tb.movs(0, 1)                       # rc = 1 (bad PB4 digest)
    tb.b_w("abort_rc")

    # Step 4: Verify PB3 magic & DJB2-XOR digest if meta.pb3_end_va != 0
    tb.label("pb4_digest_ok")
    tb.ldr(3, 5, 16)                    # meta.pb3_end_va
    tb.cbz(3, "pb3_ok")
    tb.mov32(2, PB3_RAM_BASE + 0x1C)
    tb.ldr(0, 2, 0)
    tb.mov32(1, PB3_MAGIC)
    tb.cmp_reg(0, 1)
    tb.b("pb3_magic_ok", cond="eq")
    tb.movs(0, 2)                       # rc = 2 (bad PB3 magic/digest)
    tb.b_w("abort_rc")

    tb.label("pb3_magic_ok")
    tb.adds_imm8(2, 4)                  # cursor = PB3_RAM_BASE + 0x20
    # r0 = seed = PB3_MAGIC
    tb.label("hash_pb3_loop")
    tb.cmp_reg(2, 3)
    tb.b("hash_pb3_done", cond="hs")
    tb.hw(0xF852, 0x7B04)               # ldr r7, [r2], #4
    tb.hw(0xEB00, 0x1040)               # add.w r0, r0, r0, lsl #5
    tb.hw(0xEA80, 0x0007)               # eor.w r0, r0, r7
    tb.b("hash_pb3_loop")

    tb.label("hash_pb3_done")
    tb.ldr(1, 5, 20)                    # expected pb3_digest
    tb.cmp_reg(0, 1)
    tb.b("pb3_ok", cond="eq")
    tb.movs(0, 2)                       # rc = 2 (bad PB3 digest)
    tb.b_w("abort_rc")

    # Step 5: Read-only pre-flight check on EVERY coalesced hook entry in PB4_TABLES_VA
    #   Entry format (12 B): (u32 addr_tagged, u32 stock_val, u32 new_val); terminated by u32 0.
    #   addr_tagged bit0==1 -> 16-bit halfword at (addr & ~1); bit0==0 -> 32-bit word at addr (2B or 4B aligned).
    tb.label("pb3_ok")
    tb.mov32(4, PB4_TABLES_VA)
    tb.label("preflight_loop")
    tb.hw(0xF854, 0x0B04)               # ldr r0, [r4], #4  (addr_tagged; 0 = end)
    tb.cbz(0, "preflight_done")
    tb.hw(0xF854, 0x1B04)               # ldr r1, [r4], #4  (stock_val)
    tb.hw(0xF854, 0x2B04)               # ldr r2, [r4], #4  (new_val)
    tb.tst_imm(0, 1)
    tb.b("pf_16", cond="ne")
    tb.tst_imm(0, 2)
    tb.b("pf_32_half", cond="ne")
    tb.ldr(3, 0, 0)                     # aligned 32-bit read
    tb.b("pf_cmp")
    tb.label("pf_32_half")
    tb.ldrh(3, 0, 0)
    tb.ldrh(7, 0, 2)
    tb.orr_reg_lsl(3, 3, 7, 16)
    tb.b("pf_cmp")
    tb.label("pf_16")
    tb.bic_imm(0, 0, 1)
    tb.ldrh(3, 0, 0)
    tb.label("pf_cmp")
    tb.cmp_reg(3, 1)
    tb.b("preflight_loop", cond="eq")
    # Anchor/stock mismatch: record failing addr + actual value and abort with 0 RAM mutated!
    tb.str_(0, 6, 8)                    # telem.fail_addr
    tb.str_(3, 6, 12)                   # telem.fail_actual
    tb.movs(0, 3)                       # rc = 3 (stock mismatch)
    tb.b_w("abort_rc")

    # Step 6: Passive runs (starts right at r4 immediately after hook table's u32 0 terminator!)
    #   Entry format: (u32 dst_va, u32 len_flags) + inline data (if bit31 == 0, padded to 4B)
    #   Terminated by u32 dst_va == 0.
    tb.label("preflight_done")
    tb.label("passive_loop")
    tb.hw(0xF854, 0x0B04)               # ldr r0, [r4], #4  (dst_va; 0 = end)
    tb.cbz(0, "passive_done")
    tb.hw(0xF854, 0x1B04)               # ldr r1, [r4], #4  (len_flags)
    tb.hw(0xF011, 0x4F00)               # tst.w r1, #0x80000000 (zero-fill bit?)
    tb.b("passive_copy", cond="eq")
    # Zero-fill run
    tb.hw(0xF021, 0x4100)               # bic.w r1, r1, #0x80000000
    tb.movs(2, 0)
    tb.label("zero_loop")
    tb.cmp_imm(1, 0)
    tb.b("passive_loop", cond="eq")
    tb.hw(0xF820, 0x2B02)               # strh r2, [r0], #2
    tb.subs_imm8(1, 2)
    tb.b("zero_loop")

    # Copy run (inline bytes from r4 -> r0, then advance r4 to 4B alignment)
    tb.label("passive_copy")
    tb.mov_reg(2, 1)                    # save raw byte_len in r2
    tb.label("copy_loop")
    tb.cbz(1, "copy_align")
    tb.hw(0xF834, 0x3B02)               # ldrh r3, [r4], #2
    tb.hw(0xF820, 0x3B02)               # strh r3, [r0], #2
    tb.subs_imm8(1, 2)
    tb.b("copy_loop")
    tb.label("copy_align")
    tb.tst_imm(2, 2)                    # if byte_len % 4 == 2, skip 2B pad
    tb.b("passive_loop", cond="eq")
    tb.adds_imm8(4, 2)
    tb.b("passive_loop")

    # Step 7: SMP-broadcast DCCIMVAC across all passive caves & bitrate RC tables BEFORE hooks!
    tb.label("passive_done")
    for idx, (r_start, r_end) in enumerate((
        (0x06AA1000, 0x06AD8000),       # PROG_CAVE (caves + menu + LUTs + osd_cinema)
        (0x076EE000, 0x076F1000),       # PB2_CAVE
        (0x064D0000, 0x064F2000),       # GAIA bitrate RC structs
    )):
        tb.mov32(0, r_start)
        tb.mov32(1, r_end)
        lbl = f"flush_p_{idx}"
        tb.label(lbl)
        tb.hw(0xEE07, 0x0F3E)           # DCCIMVAC
        tb.adds_imm8(0, 32)
        tb.cmp_reg(0, 1)
        tb.b(lbl, cond="lo")
    tb.hw(0xF3BF, 0x8F4F)               # dsb sy

    # Step 8: Apply all coalesced hooks atomically with IRQs OFF + per-hook DCCIMVAC!
    tb.mov32(4, PB4_TABLES_VA)
    tb.movs(7, 0)                       # applied count
    tb.label("apply_loop")
    tb.hw(0xF854, 0x0B04)               # ldr r0, [r4], #4  (addr_tagged)
    tb.cbz(0, "apply_done")
    tb.hw(0xF854, 0x1B04)               # ldr r1, [r4], #4  (stock_val, unused)
    tb.hw(0xF854, 0x2B04)               # ldr r2, [r4], #4  (new_val)
    tb.adds_imm8(7, 1)
    tb.tst_imm(0, 1)
    tb.b("ap_16", cond="ne")
    tb.tst_imm(0, 2)
    tb.b("ap_32_half", cond="ne")
    tb.str_(2, 0, 0)                    # single-cycle atomic 32-bit str
    tb.hw(0xEE07, 0x0F3E)               # DCCIMVAC
    tb.b("apply_loop")
    tb.label("ap_32_half")
    tb.strh(2, 0, 0)
    tb.lsrs_imm(2, 2, 16)
    tb.strh(2, 0, 2)
    tb.hw(0xEE07, 0x0F3E)               # DCCIMVAC line 0
    tb.adds_imm3(0, 0, 2)
    tb.hw(0xEE07, 0x0F3E)               # DCCIMVAC line +2
    tb.b("apply_loop")
    tb.label("ap_16")
    tb.bic_imm(0, 0, 1)
    tb.strh(2, 0, 0)
    tb.hw(0xEE07, 0x0F3E)               # DCCIMVAC
    tb.b("apply_loop")

    # Step 9: Full L1/L2 D-cache clean + SMP I-cache & BTB invalidate
    tb.label("apply_done")
    tb.hw(0xF3BF, 0x8F4F)               # dsb sy
    tb.mov32(1, FN_CLEAN_DCACHE_ALL)
    tb.hw(0x4788)                       # blx r1
    tb.movs(1, 0)
    tb.hw(0xEE07, 0x1F11)               # ICIALLUIS
    tb.hw(0xEE07, 0x1F15)               # ICIALLU
    tb.hw(0xEE07, 0x1FD1)               # BPIALLIS
    tb.hw(0xF3BF, 0x8F4F)               # dsb sy
    tb.hw(0xF3BF, 0x8F6F)               # isb sy

    tb.movs(0, 0)                       # rc = 0 (SUCCESS!)
    tb.str_(7, 6, 4)                    # telem.applied_cnt

    tb.label("abort_rc")
    tb.str_(0, 6, 0)                    # telem.rc

    # Step 10: Restore IRQs, restore all 14 registers, and jump to restored BOOT_HOOK_VA | 1!
    tb.label("exit_restore")
    tb.hw(0xF38B, 0x8100)               # msr CPSR_c, r11
    tb.pop([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12], lr=True)
    tb.align4()
    tb.hw(0xF8DF, 0xF000)               # ldr.w pc, [pc, #0]
    tb.u32(BOOT_HOOK_VA | 1)            # -> 0x0608B8F9 (Thumb)

    code = tb.finish()
    max_len = PB4_OFF_TABLES - PB4_OFF_LOADER
    assert len(code) <= max_len, f"PB4_LOADER overflow: {len(code)} > {max_len} B"
    return code


# ---------------------------------------------------------------------------
# 2. Bounds-checked USB Service Mode op80 Flash Helper (`0x06AA2000`)
# ---------------------------------------------------------------------------

def build_flash_op80_helper() -> tuple[bytes, bytes]:
    """
    Build (stub_20B @ STUB_ADDR 0x077BBBB8, helper @ FLASH_HELPER_CODE_VA 0x06AA2000)
    for safe chunked WebUSB/CLI reading & writing of ONLY postboot3/postboot4 flash sectors.

    Packet format (1,030-byte class-0x01 op 0x80 request):
      - pkt[4:8] == 0xFFFFFFFF (OP80_CMD_FLASH_WRITE_VERIFY):
          pkt[8:12]  = flash_addr  (MUST be in [0x40BC0000 .. 0x40C00000), 512B aligned)
          pkt[12:16] = byte_len    (512B aligned, 512 <= len <= 16384)
          pkt[16:20] = ram_src     (cached VA)
          pkt[20:24] = ram_rb      (cached VA)
          -> Cleans D-cache, calls flash_write(ram_src, flash_addr, len),
             if wrc==0 calls flash_read(flash_addr, ram_rb, len), cleans D-cache.
      - pkt[4:8] == 0xFFFFFFFE (OP80_CMD_FLASH_READ_ONLY):
          pkt[8:12]  = flash_addr  (same strict bounds check!)
          pkt[12:16] = byte_len    (same strict bounds check!)
          pkt[16:20] = ram_rb      (cached VA)
          -> Calls flash_read(flash_addr, ram_rb, len), cleans D-cache.
      - Otherwise (pkt[4:8] != 0):
          Fast 1,016-byte RAM staging copy (`pkt[12..]` -> `pkt[4:8]`, `pkt[8:12]` bytes).
    """
    sb = ThumbBuilder(STUB_ADDR)
    sb.push([0], lr=True)               # 8B aligned
    sb.mov32(1, FLASH_HELPER_CODE_VA | 1)
    sb.hw(0x4788)                       # blx r1
    sb.pop([0], lr=True)
    sb.b_w(OP80_REPLY_OK)
    stub = sb.finish()
    assert len(stub) == 20

    tb = ThumbBuilder(FLASH_HELPER_CODE_VA)
    tb.push([0, 1, 2, 3, 4, 5, 6], lr=True)  # 8 regs = 32B (strict 8B AAPCS alignment!)
    tb.movs(2, 0)
    tb.str_(2, 13, 4)                   # saved r1 = 0 -> status 0x00 for OP80_REPLY_OK
    # Match stock 0x077BBBB8 USB reply state
    tb.mov32(1, PB5_USB_STATE)
    tb.movs(2, 3)
    tb.strh(2, 1, 2)
    tb.movs(2, 2)
    tb.strh(2, 1, 4)

    # Dispatch on pkt[4:8]
    tb.ldr(1, 0, 4)
    tb.mov32(2, OP80_CMD_FLASH_WRITE_VERIFY)
    tb.cmp_reg(1, 2)
    tb.b("cmd_flash_wv", cond="eq")
    tb.mov32(2, OP80_CMD_FLASH_READ_ONLY)
    tb.cmp_reg(1, 2)
    tb.b("cmd_flash_ro", cond="eq")

    # Fast RAM staging block copy (dst=r1, len=pkt[8:12], src=&pkt[12])
    tb.ldr(2, 0, 8)
    tb.mov_reg(3, 0)
    tb.adds_imm8(3, 12)
    tb.label("blk_loop")
    tb.cmp_imm(2, 0)
    tb.b("blk_body", cond="ne")
    tb.b_w("done_ok")
    tb.label("blk_body")
    tb.hw(0xF833, 0x4B02)               # ldrh r4, [r3], #2
    tb.hw(0xF821, 0x4B02)               # strh r4, [r1], #2
    tb.subs_imm8(2, 2)
    tb.b("blk_loop")

    # Common flash bounds validation helper inline:
    # r4 = flash_addr, r5 = byte_len, r6 = FLASH_HELPER_STATUS_VA
    tb.label("cmd_flash_ro")
    tb.mov32(6, FLASH_HELPER_STATUS_VA)
    tb.ldr(4, 0, 8)                     # flash_addr
    tb.ldr(5, 0, 12)                    # byte_len
    tb.ldr(3, 0, 16)                    # ram_rb
    tb.push([2, 3], lr=False)           # save ram_rb at [sp, #4] (8B aligned!)
    tb.bl("check_bounds")
    tb.cbz(0, "ro_bounds_ok")
    tb.str_(0, 6, 4)                    # status.rrc = 0xDEAD0001
    tb.pop([2, 3], pc=False)
    tb.b("done_ok")

    tb.label("ro_bounds_ok")
    tb.str_(4, 6, 12)                   # status.last_flash_addr
    # Clean D-cache BEFORE DMA flash_read so no dirty line evicts over DMA target
    tb.mov32(1, FN_CLEAN_DCACHE_ALL)
    tb.hw(0x4788)
    tb.movs(0, 9)
    tb.mov32(1, DCACHE_CLEAN_VA | 1)
    tb.hw(0x4788)
    tb.mov_reg(0, 4)                    # r0 = flash_addr
    tb.ldr(1, 13, 4)                    # r1 = ram_rb
    tb.mov_reg(2, 5)                    # r2 = byte_len
    tb.mov32(3, FLASH_READ_VA | 1)
    tb.hw(0x4798)                       # blx r3
    tb.str_(0, 6, 4)                    # status.rrc
    tb.mov32(1, FN_CLEAN_DCACHE_ALL)
    tb.hw(0x4788)                       # blx r1
    tb.movs(0, 9)
    tb.mov32(1, DCACHE_CLEAN_VA | 1)
    tb.hw(0x4788)                       # blx r1
    tb.mov32(0, 0x524F4F4B)             # "ROOK"
    tb.str_(0, 6, 8)
    tb.pop([2, 3], pc=False)
    tb.b("done_ok")

    tb.label("cmd_flash_wv")
    tb.mov32(6, FLASH_HELPER_STATUS_VA)
    tb.ldr(4, 0, 8)                     # flash_addr
    tb.ldr(5, 0, 12)                    # byte_len
    tb.ldr(2, 0, 16)                    # ram_src
    tb.ldr(3, 0, 20)                    # ram_rb
    tb.push([2, 3], lr=False)           # save ram_src, ram_rb on stack (8B aligned!)
    tb.bl("check_bounds")
    tb.cbz(0, "wv_bounds_ok")
    tb.str_(0, 6, 0)                    # status.wrc = 0xDEAD0001
    tb.str_(0, 6, 4)                    # status.rrc = 0xDEAD0001
    tb.pop([2, 3], pc=False)
    tb.b("done_ok")

    tb.label("wv_bounds_ok")
    tb.str_(4, 6, 12)                   # status.last_flash_addr
    # Clean D-cache BEFORE DMA flash_write
    tb.mov32(1, FN_CLEAN_DCACHE_ALL)
    tb.hw(0x4788)
    tb.movs(0, 9)
    tb.mov32(1, DCACHE_CLEAN_VA | 1)
    tb.hw(0x4788)
    # Call flash_write(r0=ram_src, r1=flash_addr, r2=byte_len)
    tb.ldr(0, 13, 0)                    # ram_src
    tb.mov_reg(1, 4)                    # flash_addr
    tb.mov_reg(2, 5)                    # byte_len
    tb.mov32(3, FLASH_WRITE_VA | 1)
    tb.hw(0x4798)                       # blx r3
    tb.str_(0, 6, 0)                    # status.wrc
    tb.cbz(0, "wv_do_readback")
    tb.mov32(1, 0xFFFFFFFF)
    tb.str_(1, 6, 4)
    tb.pop([2, 3], pc=False)
    tb.b("done_ok")

    tb.label("wv_do_readback")
    # Call flash_read(r0=flash_addr, r1=ram_rb, r2=byte_len)
    tb.mov_reg(0, 4)                    # flash_addr
    tb.ldr(1, 13, 4)                    # ram_rb
    tb.mov_reg(2, 5)                    # byte_len
    tb.mov32(3, FLASH_READ_VA | 1)
    tb.hw(0x4798)                       # blx r3
    tb.str_(0, 6, 4)                    # status.rrc
    tb.mov32(1, FN_CLEAN_DCACHE_ALL)
    tb.hw(0x4788)
    tb.movs(0, 9)
    tb.mov32(1, DCACHE_CLEAN_VA | 1)
    tb.hw(0x4788)
    tb.mov32(0, 0x57564F4B)             # "WVOK"
    tb.str_(0, 6, 8)
    tb.pop([2, 3], pc=False)

    tb.label("done_ok")
    tb.pop([0, 1, 2, 3, 4, 5, 6], pc=True)

    # Subroutine check_bounds(r4=flash_addr, r5=byte_len) -> r0=0 if strictly inside postboot3/4
    tb.label("check_bounds")
    tb.mov32(0, 0xDEAD0001)
    tb.cmp_imm(5, 0)
    tb.b("cb_fail", cond="eq")          # byte_len == 0
    tb.mov32(1, FLASH_CHUNK_MAX)
    tb.cmp_reg(5, 1)
    tb.b("cb_fail", cond="hi")          # byte_len > 16 KiB
    # Both flash_addr and byte_len must be 512-byte aligned
    tb.movw(1, 0x01FF)
    tb.hw(0xEA14, 0x0F01)               # tst.w r4, r1
    tb.b("cb_fail", cond="ne")
    tb.hw(0xEA15, 0x0F01)               # tst.w r5, r1
    tb.b("cb_fail", cond="ne")
    # Strict whitelist: 0x40BC0000 <= flash_addr && flash_addr + byte_len <= 0x40C00000
    tb.mov32(1, FLASH_WHITELIST_START)
    tb.cmp_reg(4, 1)
    tb.b("cb_fail", cond="lo")
    tb.hw(0xEB04, 0x0205)               # add.w r2, r4, r5
    tb.cmp_reg(2, 4)                    # overflow check
    tb.b("cb_fail", cond="lo")
    tb.mov32(1, FLASH_WHITELIST_END)
    tb.cmp_reg(2, 1)
    tb.b("cb_fail", cond="hi")
    tb.movs(0, 0)
    tb.label("cb_fail")
    tb.bx_lr()

    tb.align4()
    code = tb.finish()
    assert len(code) <= FLASH_HELPER_STATUS_VA - FLASH_HELPER_CODE_VA, f"Flash helper overflow: {len(code)} B"
    return stub, code


# ---------------------------------------------------------------------------
# 3. postboot3 + postboot4 Image Builder from any PatchSet
# ---------------------------------------------------------------------------

def _is_passive(p: HalfwordPatch) -> bool:
    return (
        (PROG_CAVE_BASE <= p.addr < PROG_CAVE_END)
        or (PB2_CAVE_BASE <= p.addr < PB2_CAVE_END)
        or p.module == "bitrates"
    )


def _pack_coalesced_hooks(hooks: list[HalfwordPatch]) -> bytes:
    """Pack hooks into 12-byte (addr_tagged, stock_val, new_val) entries + u32 0 terminator."""
    ordered = sorted(hooks, key=lambda p: p.addr)
    out = bytearray()
    i = 0
    while i < len(ordered):
        p0 = ordered[i]
        assert p0.addr != SD_ROLLBACK_FLAG_VA and (p0.addr & 1) == 0
        assert not (BOOT_HOOK_VA <= p0.addr < BOOT_HOOK_VA + 8), f"Hook collides with BOOT_HOOK_VA @ 0x{p0.addr:08x}"
        if i + 1 < len(ordered) and ordered[i + 1].addr == p0.addr + 2:
            p1 = ordered[i + 1]
            stock32 = p0.old_u16 | (p1.old_u16 << 16)
            new32 = p0.new_u16 | (p1.new_u16 << 16)
            out.extend(struct.pack("<III", p0.addr, stock32, new32))
            i += 2
        else:
            out.extend(struct.pack("<III", p0.addr | 1, p0.old_u16, p0.new_u16))
            i += 1
    out.extend(struct.pack("<I", 0))
    return bytes(out)


def _pack_passive_table(passive: list[HalfwordPatch]) -> bytes:
    """Pack passive runs into (dst_va, len_flags) + padded data + u32 0 terminator."""
    ordered = sorted(passive, key=lambda p: p.addr)
    out = bytearray()
    i = 0
    n = len(ordered)
    while i < n:
        base = ordered[i].addr
        buf = bytearray(struct.pack("<H", ordered[i].new_u16))
        j = i + 1
        while j < n and ordered[j].addr == base + len(buf):
            buf.extend(struct.pack("<H", ordered[j].new_u16))
            j += 1
        # Compress all-zero runs >= 16 bytes with PASSIVE_LEN_ZERO_BIT
        if len(buf) >= 16 and all(b == 0 for b in buf):
            out.extend(struct.pack("<II", base, PASSIVE_LEN_ZERO_BIT | len(buf)))
        else:
            out.extend(struct.pack("<II", base, len(buf)))
            out.extend(buf)
            if len(buf) % 4 == 2:
                out.extend(b"\x00\x00")
        i = j
    out.extend(struct.pack("<I", 0))
    return bytes(out)


def build_persistent_images(ps: PatchSet) -> tuple[bytes | None, bytes, dict]:
    """
    Build sector-aligned (postboot3_img_or_None, postboot4_img, meta) for Always On flash.

    Splits any passive patches inside G_OSD_CODE_BASE..G_OSD_CODE_BASE+0x20000 (osd_cinema.bin)
    into `postboot3` (native LOAD scatter-copy), and packs all remaining passive runs + hooks
    into `postboot4` with full DJB2-XOR integrity digests.
    """
    osd_patches: list[HalfwordPatch] = []
    other_passive: list[HalfwordPatch] = []
    hooks: list[HalfwordPatch] = []

    for p in ps.patches:
        assert p.addr != SD_ROLLBACK_FLAG_VA, "SAFETY BLOCK: SD rollback flag forbidden in Always On image"
        if _is_passive(p):
            if p.module == "osd_cinema" and p.addr >= G_OSD_CODE_BASE and p.addr < G_OSD_CODE_BASE + 0x20000:
                osd_patches.append(p)
            else:
                other_passive.append(p)
        else:
            hooks.append(p)

    # 1. Build postboot3 image (if osd_cinema code is present)
    pb3_img: bytes | None = None
    pb3_end_va = 0
    pb3_digest = 0
    flags = 0

    if osd_patches:
        min_a = min(p.addr for p in osd_patches)
        max_a = max(p.addr for p in osd_patches) + 2
        assert min_a >= G_OSD_CODE_BASE, f"Unexpected osd_cinema base 0x{min_a:08x}"
        span = max_a - G_OSD_CODE_BASE
        padded_span = (span + 3) & ~3
        assert 0x20 + padded_span <= PB3_SIZE, f"osd_cinema exceeds postboot3 128 KiB ({padded_span} B)"

        osd_blob = bytearray(b"\xFF" * padded_span)
        for p in osd_patches:
            struct.pack_into("<H", osd_blob, p.addr - G_OSD_CODE_BASE, p.new_u16)

        pb3_total = ((0x20 + padded_span) + FLASH_SECTOR_SIZE - 1) & ~(FLASH_SECTOR_SIZE - 1)
        assert pb3_total <= PB3_SIZE
        buf3 = bytearray(b"\xFF" * pb3_total)
        struct.pack_into(
            "<7I",
            buf3,
            0,
            LOAD_MAGIC,
            PB3_STOCK_BSS,
            PB3_STOCK_BSS,
            G_OSD_CODE_BASE,
            G_OSD_CODE_BASE + padded_span,
            PB3_RAM_BASE + 0x20,
            PB3_RAM_BASE + 0x20 + padded_span,
        )
        struct.pack_into("<I", buf3, 0x1C, PB3_MAGIC)
        buf3[0x20 : 0x20 + padded_span] = osd_blob
        pb3_img = bytes(buf3)
        pb3_end_va = PB3_RAM_BASE + 0x20 + padded_span
        pb3_digest = djb2_xor_words(bytes(osd_blob), seed=PB3_MAGIC)
        flags |= PB4_FLAG_HAS_PB3

    # 2. Build postboot4 image
    loader_code = build_pb4_boot_loader()
    hook_tbl = _pack_coalesced_hooks(hooks)
    passive_tbl = _pack_passive_table(other_passive)

    tables_blob = hook_tbl + passive_tbl
    assert len(tables_blob) % 4 == 0
    payload_end_off = PB4_OFF_TABLES + len(tables_blob)
    assert payload_end_off <= PB4_SIZE, f"postboot4 overflow: {payload_end_off} > {PB4_SIZE} B"

    pb4_total = (payload_end_off + FLASH_SECTOR_SIZE - 1) & ~(FLASH_SECTOR_SIZE - 1)
    assert pb4_total <= PB4_SIZE
    buf4 = bytearray(b"\xFF" * pb4_total)

    # LOAD header (28 B): copies 8-byte trampoline from 0x07740020 -> BOOT_HOOK_VA (0x0608B8F8)
    struct.pack_into(
        "<7I",
        buf4,
        0,
        LOAD_MAGIC,
        PB4_STOCK_BSS,
        PB4_STOCK_BSS,
        BOOT_HOOK_VA,
        BOOT_HOOK_VA + 8,
        PB4_RAM_BASE + PB4_OFF_TRAMPOLINE,
        PB4_RAM_BASE + PB4_OFF_TRAMPOLINE + 8,
    )
    # ran_flag = 0
    struct.pack_into("<I", buf4, PB4_OFF_RAN_FLAG, 0)
    # 8-byte trampoline: ldr.w pc, [pc, #0]; .word PB4_LOADER_VA | 1
    struct.pack_into("<HHI", buf4, PB4_OFF_TRAMPOLINE, 0xF8DF, 0xF000, PB4_LOADER_VA | 1)
    # Telemetry block initialized to (rc=0xFFFFFFFF, cnt=0, fail_addr=0, fail_actual=0)
    struct.pack_into("<4I", buf4, PB4_OFF_TELEM, 0xFFFFFFFF, 0, 0, 0)
    # Loader code + tables
    buf4[PB4_OFF_LOADER : PB4_OFF_LOADER + len(loader_code)] = loader_code
    buf4[PB4_OFF_TABLES : PB4_OFF_TABLES + len(tables_blob)] = tables_blob

    payload_end_va = PB4_RAM_BASE + payload_end_off
    pb4_digest = djb2_xor_words(bytes(buf4[PB4_OFF_LOADER:payload_end_off]), seed=PB4_MAGIC)

    struct.pack_into(
        "<6I",
        buf4,
        PB4_OFF_META,
        PB4_MAGIC,
        flags,
        payload_end_va,
        pb4_digest,
        pb3_end_va,
        pb3_digest,
    )

    meta = {
        "pb3_bytes": len(pb3_img) if pb3_img else 0,
        "pb4_bytes": len(buf4),
        "loader_bytes": len(loader_code),
        "hook_entries": (len(hook_tbl) - 4) // 12,
        "passive_bytes": len(passive_tbl),
        "pb3_digest": pb3_digest,
        "pb4_digest": pb4_digest,
    }
    return pb3_img, bytes(buf4), meta

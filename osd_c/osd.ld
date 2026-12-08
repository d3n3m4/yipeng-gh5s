ENTRY(osd_entry_table)

MEMORY
{
    CAVE (rwx) : ORIGIN = 0x06AA6000, LENGTH = 0x22000 /* 136 KiB inside 767.8 KiB 0xFF cave */
}

SECTIONS
{
    .text 0x06AA6000 : {
        KEEP(*(.text.entry))
        *(.text*)
    } > CAVE

    .rodata : ALIGN(16) {
        *(.rodata*)
    } > CAVE

    .data : ALIGN(4) {
        *(.data*)
    } > CAVE

    .bss (NOLOAD) : ALIGN(4) {
        *(.bss*)
        *(COMMON)
    } > CAVE

    /DISCARD/ : {
        *(.ARM.exidx*)
        *(.ARM.attributes*)
        *(.comment*)
        *(.note*)
    }
}

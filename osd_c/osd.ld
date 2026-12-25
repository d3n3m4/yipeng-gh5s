ENTRY(osd_entry_table)

MEMORY
{
    CAVE    (rwx) : ORIGIN = 0x06AA6000, LENGTH = 0x1FFE0 /* 131,040 B postboot3 Always-On ceiling */
    PB4DATA (rwx) : ORIGIN = 0x06ACA800, LENGTH = 0x0D800 /* 55,296 B postboot4 cave above G_FILM_SIM_EXT */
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

    .pb4_rodata 0x06ACA800 : ALIGN(4) {
        KEEP(*(.pb4_rodata*))
    } > PB4DATA

    /DISCARD/ : {
        *(.ARM.exidx*)
        *(.ARM.attributes*)
        *(.comment*)
        *(.note*)
    }
}

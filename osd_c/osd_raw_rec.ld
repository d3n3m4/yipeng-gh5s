ENTRY(raw_rec_entry_table)

MEMORY
{
    RAWCAVE (rwx) : ORIGIN = 0x06AC6300, LENGTH = 0x1900 /* 6,400 B strictly below OsdHist 0x06AC7C00 */
}

SECTIONS
{
    .text 0x06AC6300 : {
        KEEP(*(.text.entry))
        *(.text*)
    } > RAWCAVE

    .rodata : ALIGN(4) {
        *(.rodata*)
    } > RAWCAVE

    /DISCARD/ : {
        *(.ARM.exidx*)
        *(.ARM.attributes*)
        *(.comment*)
        *(.note*)
    }
}

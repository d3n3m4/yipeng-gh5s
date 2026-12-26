ENTRY(wifi_entry_table)

MEMORY
{
    WIFICAVE (rwx) : ORIGIN = 0x06AD5000, LENGTH = 0x1000 /* 4,096 B postboot4 Wi-Fi RTOS bridge */
}

SECTIONS
{
    .text 0x06AD5000 : {
        KEEP(*(.text.entry))
        *(.text*)
    } > WIFICAVE

    .rodata : ALIGN(4) {
        *(.rodata*)
    } > WIFICAVE

    /DISCARD/ : {
        *(.ARM.exidx*)
        *(.ARM.attributes*)
        *(.comment*)
        *(.note*)
    }
}

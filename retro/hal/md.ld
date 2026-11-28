OUTPUT_ARCH(m68k)
ENTRY(_start)
SECTIONS {
  . = 0;
  .text : { KEEP(*(.vectors)) *(.text*) *(.rodata*) }
  . = 0xFF0000;
  .bss (NOLOAD) : { *(.bss*) *(COMMON) }
  .data : { *(.data*) }
  ASSERT(SIZEOF(.data) == 0, "initialised data is not supported")
  /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame) }
}

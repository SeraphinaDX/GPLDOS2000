/* SPDX-License-Identifier: GPL-3.0-only */
OUTPUT_FORMAT(binary)
OUTPUT_ARCH(i386)
SECTIONS {
  command_stack_top = 0x8000;
  command_memory_paras = command_stack_top / 16;
  . = 0x100;
  .text : { *(.text) }
  ASSERT(. <= command_stack_top - 0x1000, "COMMAND overlaps reserved stack")
  /DISCARD/ : { *(.data) *(.bss) *(.comment) *(.note*) }
}

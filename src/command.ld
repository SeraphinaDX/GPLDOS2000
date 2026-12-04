/* SPDX-License-Identifier: GPL-3.0-only */
OUTPUT_FORMAT(binary)
OUTPUT_ARCH(i386)
SECTIONS {
  . = 0x100;
  .text : { *(.text) }
  command_image_end = .;
  command_stack_bottom = ALIGN(command_image_end, 16);
  command_stack_top = command_stack_bottom + 0x1000;
  command_memory_paras = command_stack_top / 16;
  ASSERT(command_stack_bottom >= command_image_end, "COMMAND overlaps reserved stack")
  ASSERT(command_stack_top <= 0xfff0, "COMMAND image and reserved stack exceed COM segment")
  /DISCARD/ : { *(.data) *(.bss) *(.comment) *(.note*) }
}

/* SPDX-License-Identifier: GPL-3.0-only */
OUTPUT_FORMAT(binary)
OUTPUT_ARCH(i386)
SECTIONS { . = 0; .text : { *(.text) } ASSERT(DEFINED(kernel_image_end) ? kernel_image_end <= 0xe000 : 1, "kernel overlaps reserved stack region") /DISCARD/ : { *(.data) *(.bss) *(.comment) *(.note*) } }

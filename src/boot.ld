/* SPDX-License-Identifier: GPL-3.0-only */
OUTPUT_FORMAT(binary)
OUTPUT_ARCH(i386)
SECTIONS { . = 0x7c00; .text : { *(.text) } /DISCARD/ : { *(.data) *(.bss) *(.comment) *(.note*) } }

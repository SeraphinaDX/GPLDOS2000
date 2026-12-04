/* SPDX-License-Identifier: GPL-3.0-only */
OUTPUT_FORMAT(binary)
OUTPUT_ARCH(i386)
SECTIONS { . = 0x100; .text : { *(.text) } /DISCARD/ : { *(.data) *(.bss) *(.comment) *(.note*) } }

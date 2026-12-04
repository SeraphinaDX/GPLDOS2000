# SPDX-License-Identifier: GPL-3.0-only
# Original FAT12 loader for 1.44 MB floppy media, GNU assembler Intel syntax.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    jmp entry
    nop
    .ascii "GPLDOS  "
    .word 512
    .byte 1
    .word 1
    .byte 2
    .word 224, 2880
    .byte 0xf0
    .word 9, 18, 2
    .long 0, 0
    .byte 0, 0, 0x29
    .long 0x47504c33
    .ascii "GPLDOS BOOT"
    .ascii "FAT12   "
entry:
    ljmp 0, normalized
normalized:
    cli
    xor ax, ax
    mov ss, ax
    mov sp, 0x7c00
    mov ds, ax
    mov es, ax
    sti
    cld
    mov byte ptr [drive], dl
    mov ax, 1
    mov bx, 0x0500
    mov di, 9
    call read_many
    mov ax, 19
    mov bx, 0x1800
    mov di, 14
    call read_many
    mov di, 0x1800
    mov bp, 224
find:
    cmp byte ptr [di], 0
    je missing
    push di
    mov si, offset filename
    mov cx, 11
    repe cmpsb
    pop di
    je found
    add di, 32
    dec bp
    jnz find
missing:
    mov si, offset no_kernel
    jmp fatal
found:
    test byte ptr [di+11], 0x18
    jnz missing
    cmp word ptr [di+30], 0
    jne missing
    mov ax, word ptr [di+28]
    test ax, ax
    jz missing
    cmp ax, 0xe000
    ja missing
    add ax, 511
    mov cl, 9
    shr ax, cl
    mov bp, ax
    mov si, word ptr [di+26]
    mov ax, 0x1000
    mov es, ax
    xor bx, bx
load:
    cmp si, 2
    jb missing
    cmp si, 2848
    ja missing
    mov ax, si
    add ax, 31
    call read_sector
    add bx, 512
    dec bp
    jz run
    mov di, si
    shr di, 1
    add di, si
    mov ax, word ptr [di+0x0500]
    test si, 1
    jz even_cluster
    mov cl, 4
    shr ax, cl
even_cluster:
    and ax, 0x0fff
    mov si, ax
    jmp load
run:
    mov dl, byte ptr [drive]
    ljmp 0x1000, 0
read_many:
    call read_sector
    inc ax
    add bx, 512
    dec di
    jnz read_many
    ret
# AX=LBA, ES:BX=destination; preserve general registers.
read_sector:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov si, ax
    mov bp, 3
retry:
    mov ax, si
    xor dx, dx
    mov cx, 18
    div cx
    inc dl
    mov cl, dl
    xor dx, dx
    mov di, 2
    div di
    mov ch, al
    mov dh, dl
    mov dl, byte ptr [drive]
    mov ax, 0x0201
    int 0x13
    jnc read_ok
    xor ax, ax
    int 0x13
    dec bp
    jnz retry
    mov si, offset disk_error
    jmp fatal
read_ok:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
fatal:
    lodsb
    test al, al
    jz halt
    out 0xe9, al
    mov ah, 0x0e
    mov bx, 7
    int 0x10
    jmp fatal
halt:
    cli
    hlt
    jmp halt
filename: .ascii "KERNEL  SYS"
no_kernel: .asciz "BOOT: invalid/missing KERNEL.SYS\r\n"
disk_error: .asciz "BOOT: disk read failed\r\n"
drive: .byte 0
.org 510
.word 0xaa55

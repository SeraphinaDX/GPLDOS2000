# SPDX-License-Identifier: GPL-3.0-only
# Original CHS MBR loader. Linked at0600h; BIOS initially loads it at7C00h.
.intel_syntax noprefix
.code16
.global _start
_start:
    cli
    xor ax,ax
    mov ss,ax
    mov sp,0x7c00
    mov ds,ax
    mov es,ax
    cld
    sti
    push dx
    mov si,0x7c00
    mov di,0x0600
    mov cx,256
    rep movsw
    .byte 0xea
    .word relocated,0
relocated:
    pop dx
    mov byte ptr [boot_drive],dl
    mov si,offset partition_table
    xor bp,bp
    mov cx,4
scan:
    mov al,byte ptr [si]
    test al,al
    jz next
    cmp al,0x80
    jne invalid
    inc bp
    mov di,si
next:
    add si,16
    loop scan
    cmp bp,1
    jne invalid
    mov byte ptr [attempts],3
read:
    mov dh,byte ptr [di+1]
    mov cx,word ptr [di+2]
    mov dl,byte ptr [boot_drive]
    mov bx,0x7c00
    mov ax,0x0201
    push di
    int 0x13
    pop di
    jnc loaded
    xor ax,ax
    mov dl,byte ptr [boot_drive]
    push di
    int 0x13
    pop di
    dec byte ptr [attempts]
    jnz read
    mov si,offset read_error
    jmp error
loaded:
    cmp word ptr [0x7dfe],0xaa55
    jne invalid
    mov si,di
    mov dl,byte ptr [boot_drive]
    .byte 0xea
    .word 0x7c00,0
invalid:
    mov si,offset invalid_table
error:
    lodsb
    test al,al
    jz halt
    out 0xe9,al
    mov ah,0x0e
    mov bx,7
    int 0x10
    jmp error
halt:
    cli
    hlt
    jmp halt
boot_drive: .byte 0
attempts: .byte 0
invalid_table: .asciz "No unique active bootable partition.\r\n"
read_error: .asciz "Partition boot read failed.\r\n"
.org 446
partition_table: .space 64
.word 0xaa55

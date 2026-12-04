# SPDX-License-Identifier: GPL-3.0-only
# Native swap policy, stale handles/searches and recovery on a replacement disk.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    call driver_init
    mov byte ptr [stage], 66
    call build_bpb
    mov byte ptr [stage], 67
    call media_unchanged
    mov dx, offset path
    mov ax, 0x3d02
    int 0x21
    jc fail
    mov word ptr [handle], ax
    mov bx, ax
    call read_byte
    cmp byte ptr [buffer], 'O'
    jne fail
    mov dx, offset directory
    mov ah, 0x3b
    int 0x21
    jc fail
    mov dx, offset pattern
    xor cx, cx
    mov ah, 0x4e
    int 0x21
    jc fail
    mov si, offset swap
    call pause_swap
    call media_changed
    call media_changed
    call build_bpb
    call media_unchanged
    mov bx, word ptr [handle]
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jnc fail
    cmp ax, 34
    jne fail
    # All entry-based mutations must reject the stale handle, too.
    mov bx, word ptr [handle]
    mov dx, offset written
    mov cx, 1
    mov ah, 0x40
    int 0x21
    call wrong_disk
    mov ax, 0x5701
    xor cx, cx
    xor dx, dx
    int 0x21
    call wrong_disk
    mov ah, 0x68
    int 0x21
    call wrong_disk
    mov bx, word ptr [handle]
    mov ah, 0x3e
    int 0x21
    jc fail
    mov ah, 0x4f
    int 0x21
    jnc fail
    cmp ax, 18
    jne fail
    mov dl, 2
    mov si, offset buffer
    mov ah, 0x47
    int 0x21
    jc fail
    cmp byte ptr [buffer], 0
    jne fail
    # Relative B: name verifies that removed disk's CWD was cleared.
    mov dx, offset relative
    mov ax, 0x3d02
    int 0x21
    jc fail
    mov bx, ax
    mov word ptr [handle], ax
    call read_byte
    cmp byte ptr [buffer], 'N'
    jne fail
    xor cx, cx
    xor dx, dx
    mov ax, 0x4200
    int 0x21
    jc fail
    mov dx, offset written
    mov cx, 1
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, 1
    jne fail
    mov ah, 0x3e
    int 0x21
    jc fail
    mov si, offset invalid
    call pause_swap
    call media_changed
    mov byte ptr [packet+2], 2
    mov dword ptr [packet+18], 0x12345678
    call request
    cmp word ptr [packet+3], 0x8107
    jne fail
    cmp dword ptr [packet+18], 0x12345678
    jne fail
    call media_changed
    mov dx, offset path
    mov ax, 0x3d00
    int 0x21
    jnc fail
    cmp ax, 30
    jne fail
    mov si, offset recovery
    call pause_swap
    call media_changed
    call build_bpb
    call media_unchanged
    mov dx, offset path
    mov ax, 0x3d02
    int 0x21
    jc fail
    mov bx, ax
    call read_byte
    cmp byte ptr [buffer], 'W'
    jne fail
    push bx
    mov ax,0x3524
    int 0x21
    mov word ptr [critical_old24],bx
    mov word ptr [critical_old24+2],es
    mov dx,offset critical_fail
    mov ax,0x2524
    int 0x21
    pop bx
    mov dx, offset written
    mov cx, 1
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax,1
    jne fail
    cmp word ptr [critical_count],0
    jne fail
    mov ah,0x3e
    int 0x21
    jnc fail
    cmp ax,6
    jne fail
    cmp word ptr [critical_count],1
    jne fail
    cmp word ptr [critical_ax],0x3f01
    jne fail
    cmp word ptr [critical_di],0
    jne fail
    push bx
    xor bx,bx
    mov ah,0x59
    int 0x21
    cmp ax,83
    jne fail
    cmp bx,0x0d04
    jne fail
    cmp ch,1
    jne fail
    pop bx
    mov ah,0x3e
    int 0x21
    jnc fail
    cmp ax,6
    jne fail
    cmp word ptr [critical_count],1
    jne fail
    push bx
    push ds
    lds dx,dword ptr [critical_old24]
    mov ax,0x2524
    int 0x21
    pop ds
    pop bx
    mov si, offset passed
    call emit
    mov ax, 0x4c00
    int 0x21
driver_init:
    mov dl, 2
    mov ah, 0x32
    int 0x21
    test al, al
    jnz fail_ds
    les di, dword ptr [bx+18]
    push cs
    pop ds
    mov ax, es
    mov word ptr [strategy+2], ax
    mov word ptr [interrupt+2], ax
    mov ax, word ptr es:[di+6]
    mov word ptr [strategy], ax
    mov ax, word ptr es:[di+8]
    mov word ptr [interrupt], ax
    push cs
    pop es
    mov di, offset fat_buffer
    mov al, 0x55
    mov cx, 512
    rep stosb
    mov word ptr [packet+16], cs
    ret
media_changed:
    mov al, 0xff
    jmp media_check
media_unchanged:
    mov al, 1
media_check:
    push ax
    mov byte ptr [packet+2], 1
    call request
    pop ax
    cmp word ptr [packet+3], 0x0100
    jne fail
    cmp byte ptr [packet+14], al
    jne fail
    ret
build_bpb:
    mov byte ptr [packet+2], 2
    mov word ptr [packet+14], offset fat_buffer
    call request
    cmp word ptr [packet+3], 0x0100
    jne fail
    les di, dword ptr [packet+18]
    cmp word ptr es:[di], 512
    jne fail
    cmp byte ptr es:[di+2], 1
    jne fail
    cmp word ptr es:[di+8], 2880
    jne fail
    cmp byte ptr es:[di+10], 0xf0
    jne fail
    mov si, offset fat_buffer
    mov cx, 512
check_fat_buffer:
    cmp byte ptr [si], 0x55
    jne fail
    inc si
    loop check_fat_buffer
    ret
request:
    pusha
    push es
    push cs
    pop es
    mov bx, offset packet
    lcall [strategy]
    std
    lcall [interrupt]
    pushf
    pop ax
    cld
    test ax, 0x400
    jz fail
    pop es
    popa
    ret
fail_ds:
    push cs
    pop ds
    jmp fail
strategy: .long 0
interrupt: .long 0
packet: .byte 22, 1, 0
    .word 0
    .space 8
    .byte 0xf0
    .word fat_buffer, 0
    .long 0
fat_buffer: .space 512
read_byte:
    mov dx, offset buffer
    mov cx, 1
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 1
    jne fail
    ret
wrong_disk:
    jnc fail
    cmp ax, 34
    jne fail
    ret
pause_swap:
    call emit
    xor ax, ax
    int 0x16
    ret
emit:
    lodsb
    test al, al
    jz emitted
    out 0xe9, al
    jmp emit
emitted:
    ret
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
    mov si, offset failed
    call emit
    mov ax, 0x4c01
    int 0x21
path: .asciz "B:\\TEST.DAT"
relative: .asciz "B:TEST.DAT"
directory: .asciz "B:\\EMPTY"
pattern: .asciz "B:\\*.DAT"
written: .ascii "W"
swap: .asciz "MEDIA SWAP\r\n"
invalid: .asciz "MEDIA INVALID\r\n"
recovery: .asciz "MEDIA RECOVER\r\n"
passed: .asciz "MEDIA PASS\r\n"
failed: .asciz "MEDIA FAIL\r\n"
stage: .byte 65
handle: .word 0
buffer: .space 64

critical_fail:
    inc word ptr cs:[critical_count]
    mov word ptr cs:[critical_ax],ax
    mov word ptr cs:[critical_di],di
    mov al,3
    iret
critical_old24: .long 0
critical_count: .word 0
critical_ax: .word 0
critical_di: .word 0

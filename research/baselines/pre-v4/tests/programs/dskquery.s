# SPDX-License-Identifier: GPL-3.0-only
# Shared DOS 3.x/4+ DPB geometry and raw block-device read probe.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov byte ptr [stage], 'A'
    mov ah, 0x30
    int 0x21
    cmp al, 4
    jb version_ready
    mov byte ptr [driver_offset], 0x13
version_ready:
    mov dl, 1
    mov ah, 0x32
    int 0x21
    test al, al
    jnz fail_restore_ds
    # DPB returns DS:BX; copy data through ES and restore our own DS.
    mov ax, ds
    mov es, ax
    push cs
    pop ds
    mov word ptr [dpb], bx
    mov word ptr [dpb+2], es
    cmp byte ptr es:[bx], 0
    jne fail
    mov al, byte ptr es:[bx+1]
    mov byte ptr [packet+1], al
    cmp word ptr es:[bx+2], 512
    jne fail
    cmp word ptr es:[bx+4], 0
    jne fail
    cmp word ptr es:[bx+6], 1
    jne fail
    cmp byte ptr es:[bx+8], 2
    jne fail
    cmp word ptr es:[bx+9], 224
    jne fail
    cmp word ptr es:[bx+11], 33
    jne fail
    cmp word ptr es:[bx+13], 2848
    jne fail
    cmp byte ptr es:[bx+15], 9
    jne fail
    xor ax, ax
    mov al, byte ptr [driver_offset]
    add bx, ax
    les di, dword ptr es:[bx]
    test word ptr es:[di+4], 0x8000
    jnz fail
    mov ax, word ptr es:[di+6]
    mov word ptr [strategy], ax
    mov ax, word ptr es:[di+8]
    mov word ptr [interrupt], ax
    mov ax, es
    mov word ptr [strategy+2], ax
    mov word ptr [interrupt+2], ax
    mov byte ptr [stage], 'B'
    mov ah, 0x1f
    int 0x21
    test al, al
    jnz fail_restore_ds
    mov ax, ds
    push cs
    pop ds
    cmp ax, word ptr [dpb+2]
    jne fail
    cmp bx, word ptr [dpb]
    jne fail
    mov byte ptr [stage], 'C'
    mov dl, 26
    mov ah, 0x32
    int 0x21
    cmp al, 0xff
    jne fail_restore_ds
    push cs
    pop ds
    mov byte ptr [stage], 'D'
    mov ax, cs
    mov word ptr [packet+16], ax
    mov word ptr [packet+14], offset buffer
    mov byte ptr [packet+2], 4
    mov word ptr [packet+18], 2
    mov word ptr [packet+20], 0
    call request
    test word ptr [packet+3], 0x8000
    jnz fail
    test word ptr [packet+3], 0x100
    jz fail
    cmp word ptr [packet+18], 2
    jne fail
    cmp word ptr [buffer+11], 512
    jne fail
    cmp word ptr [buffer+510], 0xaa55
    jne fail
    cmp byte ptr [buffer+512], 0xf0
    jne fail
    mov byte ptr [stage], 'N'
    mov si, offset local_name
    mov di, offset remote_name
    push cs
    pop es
    xor bx, bx
    mov ax, 0x5f02
    int 0x21
    jnc fail
    cmp ax, 1
    jne fail
    cmp byte ptr [local_name], 0x55
    jne fail
    cmp byte ptr [remote_name], 0xaa
    jne fail
    cmp byte ptr [0x80], 0
    je done
    # Native-only read-only/error checks, never submitted to vendor drivers.
    mov byte ptr [stage], 'E'
    mov byte ptr [packet+2], 8
    call request
    cmp word ptr [packet+3], 0x8100
    jne fail
    cmp word ptr [packet+18], 0
    jne fail
    mov byte ptr [stage], 'F'
    mov byte ptr [packet+2], 4
    mov word ptr [packet+18], 1
    mov word ptr [packet+20], 2880
    call request
    cmp word ptr [packet+3], 0x8108
    jne fail
    cmp word ptr [packet+18], 0
    jne fail
    mov word ptr [packet+18], 2
    mov word ptr [packet+20], 2879
    call request
    cmp word ptr [packet+3], 0x8108
    jne fail
    cmp word ptr [packet+18], 1
    jne fail
    mov byte ptr [stage], 'G' 
    mov byte ptr [packet+1], 2
    call request
    cmp word ptr [packet+3], 0x8101
    jne fail
    mov byte ptr [stage], 'H'
    cmp byte ptr [0x82], 'b'
    je query_second
    cmp byte ptr [0x82], 'a'
    jne done
    mov dl, 2
    mov ah, 0x32
    int 0x21
    cmp al, 0xff
    jne fail_restore_ds
    push cs
    pop ds
    jmp done
query_second:
    mov dl, 2
    mov ah, 0x32
    int 0x21
    test al, al
    jnz fail_restore_ds
    mov ax, ds
    mov es, ax
    push cs
    pop ds
    cmp byte ptr es:[bx], 1
    jne fail
    cmp bx, word ptr [dpb]
    je fail
    mov byte ptr [packet+1], 1
    mov word ptr [packet+20], 0
    mov word ptr [packet+18], 1
    call request
    cmp word ptr [packet+3], 0x0100
    jne fail
    cmp dword ptr [buffer+3], 0x444c5047
    jne fail
    cmp dword ptr [buffer+7], 0x4220534f
    jne fail
done:
    mov si, offset passed
    xor dx, dx
    jmp emit
request:
    push cs
    pop es
    mov bx, offset packet
    mov word ptr [packet+3], 0
    lcall [strategy]
    lcall [interrupt]
    ret
fail_restore_ds:
    push cs
    pop ds
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
    mov si, offset failed
    mov dx, 0xff
emit:
    lodsb
    test al, al
    jz exit
    out 0xe9, al
    jmp emit
exit:
    mov al, dl
    mov ah, 0x4c
    int 0x21
stage: .byte 0
driver_offset: .byte 0x12
dpb: .long 0
strategy: .long 0
interrupt: .long 0
packet: .byte 22, 0, 0
    .space 19, 0
passed: .asciz "DSKQUERY PASS\r\n"
failed: .asciz "DSKQUERY FAIL\r\n"
local_name: .fill 16, 1, 0x55
remote_name: .fill 128, 1, 0xaa
buffer: .space 1024

# SPDX-License-Identifier: GPL-3.0-only
# Observe a real PC DOS protected-media INT24 entry; halt inside our handler.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov ax, cs
    mov word ptr cs:[record+24], ax
    mov ax, 0x3000
    int 0x21
    mov word ptr cs:[record+10], ax
    mov word ptr cs:[record+12], bx
    mov word ptr cs:[record+14], cx
    mov ah, 0x34
    int 0x21
    mov word ptr cs:[record+16], bx
    mov word ptr cs:[record+18], es
    mov ah, 0x52
    int 0x21
    mov word ptr cs:[record+20], bx
    mov word ptr cs:[record+22], es
    mov ax, 0x3524
    int 0x21
    mov word ptr [critical+34], bx
    mov word ptr [critical+36], es
    mov dx, offset handler
    mov ax, 0x2524
    int 0x21
    mov byte ptr [stage], 65
    mov dx, offset path
    mov ax, 0x3d02
    int 0x21
    jc failed
    mov byte ptr [stage], 66
    mov bx, ax
    mov dx, offset payload
    mov cx, 1
    mov ah, 0x40
    int 0x21
    jc failed
    mov byte ptr [stage], 67
    mov ah, 0x68
    int 0x21
    jc failed
    mov byte ptr [stage], 68
    mov ah, 0x3e
    int 0x21
failed:
    push ax
    mov al, byte ptr [stage]
    out 0xe9, al
    pop ax
    out 0xe9, al
    mov al, ah
    out 0xe9, al
    mov si, offset failure
    jmp emit
handler:
    mov word ptr cs:[critical+10], ax
    mov word ptr cs:[critical+12], bx
    mov word ptr cs:[critical+14], cx
    mov word ptr cs:[critical+16], dx
    mov word ptr cs:[critical+18], si
    mov word ptr cs:[critical+20], di
    mov word ptr cs:[critical+22], bp
    mov word ptr cs:[critical+24], ds
    mov word ptr cs:[critical+26], es
    mov word ptr cs:[critical+28], ss
    mov word ptr cs:[critical+30], sp
    pushf
    pop word ptr cs:[critical+32]
    les bx, dword ptr cs:[record+16]
    mov al, byte ptr es:[bx]
    mov byte ptr cs:[critical+38], al
    mov al, byte ptr es:[bx-1]
    mov byte ptr cs:[critical+39], al
    mov si, sp
    push ss
    pop ds
    push cs
    pop es
    mov di, offset critical+40
    mov cx, 64
    cld
    rep movsb
    push cs
    pop ds
    mov si, offset marker
emit:
    lodsb
    test al, al
    jz freeze
    out 0xe9, al
    jmp emit
freeze:
    cli
halt:
    hlt
    jmp halt
stage: .byte 0
path: .asciz "B:\\LOCK.DAT"
payload: .ascii "X"
marker: .asciz "PCDOS CRITICAL READY\r\n"
failure: .asciz "PCDOS CRITICAL FAILED\r\n"
record: .ascii "PCDOSMAPv1"
    .space 16
critical: .ascii "PCDOSCRIT1"
    .space 94

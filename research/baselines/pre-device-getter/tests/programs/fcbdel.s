# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
.macro remove label, result, step
    mov byte ptr [stage], \step
    mov dx, offset \label
    mov ah, 0x13
    int 0x21
    cmp al, \result
    jne fail
.endm
_start:
    xor al, al
    cmp byte ptr [0x80], 0
    je set_drives
    mov al, byte ptr [0x82]
    and al, 0xdf
    cmp al, 'C'
    mov al, 0
    jne set_drives
    mov al, 3
set_drives:
    mov byte ptr [selected_drive], al
    mov si, offset fcbs
    mov cx, (fcbs_end-fcbs)/2
drive_next:
    lodsw
    mov di, ax
    mov al, byte ptr [selected_drive]
    mov byte ptr [di], al
    loop drive_next
    cmp byte ptr [0x80], 4
    jb deletion
    mov al, byte ptr [0x84]
    and al, 0xdf
    cmp al, 'V'
    je verify
deletion:
    mov di, offset buffer
    mov cx, 64
    mov al, 0xcc
    rep stosb
    mov dx, offset buffer
    mov ah, 0x1a
    int 0x21
    remove wildcard, 0, 'A'
    remove wildcard, 0xff, 'B'
    remove exact, 0, 'C'
    remove readonly, 0xff, 'D'
    remove hidden, 0xff, 'E'
    remove extended, 0, 'F'
    remove mixed, 0, 'G'
    mov si, offset buffer
    mov cx, 64
check_dta:
    lodsb
    cmp al, 0xcc
    jne fail
    loop check_dta
    mov ah, 0x2f
    int 0x21
    cmp bx, offset buffer
    jne fail
    mov ax, es
    mov bx, ds
    cmp ax, bx
    jne fail
pass:
    mov si, offset passed
    xor bx, bx
    jmp emit
verify:
    mov byte ptr [stage], 'V'
    mov dx, offset exact
    mov ah, 0x0f
    int 0x21
    cmp al, 0xff
    jne fail
    mov dx, offset readonly
    mov ah, 0x0f
    int 0x21
    test al, al
    jnz fail
    mov ah, 0x10
    int 0x21
    test al, al
    jnz fail
    jmp pass
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
    mov si, offset failed
    mov bx, 1
emit:
    lodsb
    test al, al
    jz exit
    out 0xe9, al
    jmp emit
exit:
    mov al, bl
    mov ah, 0x4c
    int 0x21
stage: .byte '?'
selected_drive: .byte 0
wildcard: .byte 0
    .ascii "DEL?    DAT"
    .space 25
exact: .byte 0
    .ascii "EXACT   DAT"
    .space 25
readonly: .byte 0
    .ascii "READONLYDAT"
    .space 25
hidden: .byte 0
    .ascii "HIDDEN  DAT"
    .space 25
extended: .byte 0xff
    .space 5
    .byte 2, 0
    .ascii "HIDDEN  DAT"
    .space 25
buffer: .space 64
mixed: .byte 0
    .ascii "MIX?    DAT"
    .space 25
fcbs: .word wildcard, exact, readonly, hidden, extended+7, mixed
fcbs_end:
passed: .asciz "FCBDEL PASS\r\n"
failed: .asciz " FCBDEL FAIL\r\n"

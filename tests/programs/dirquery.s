# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov byte ptr [stage], 'A'
    mov dx, offset filename
    mov ax, 0x4300
    int 0x21
    jc fail
    cmp cx, 0x20
    jne fail
    mov dx, offset missing
    mov ax, 0x4300
    int 0x21
    jnc fail
    cmp ax, 2
    jne fail
    mov byte ptr [stage], 'B'
    mov dx, offset root
    mov ah, 0x3b
    int 0x21
    jc fail
    mov dx, offset dot
    mov ah, 0x3b
    int 0x21
    jc fail
    mov dx, offset missing
    mov ah, 0x3b
    int 0x21
    jnc fail
    cmp ax, 3
    jne fail
    mov ah, 0x19
    int 0x21
    test al, al
    jnz fail
    mov byte ptr [stage], 'C'
    mov bx, 1
    mov ax, 0x4408
    int 0x21
    jc fail
    test ax, ax
    jnz fail
    xor bx, bx
    mov ax, 0x4409
    int 0x21
    jc fail
    test dx, 0x1000
    jnz fail
    mov bx, 26
    mov ax, 0x4408
    int 0x21
    jnc fail
    cmp ax, 15
    jne fail
    mov byte ptr [stage], 'D'
    mov dx, offset my_dta
    mov ah, 0x1a
    int 0x21
    mov dx, offset filename
    xor cx, cx
    mov ah, 0x4e
    int 0x21
    jc fail
    cmp byte ptr [my_dta+21], 0x20
    jne fail
    cmp dword ptr [my_dta+26], 70037
    jne fail
    mov si, offset my_dta+30
    mov di, offset result_name
    call same_name
    jc fail
    mov ah, 0x4f
    int 0x21
    jnc fail
    cmp ax, 18
    jne fail
    mov byte ptr [stage], 'E'
    mov dx, offset empty
    xor cx, cx
    mov ah, 0x4e
    int 0x21
    jc fail
    cmp dword ptr [my_dta+26], 0
    jne fail
    mov si, offset passed
    xor bx, bx
    jmp emit
same_name:
    mov al, byte ptr [si]
    cmp al, byte ptr [di]
    jne name_bad
    inc si
    inc di
    test al, al
    jnz same_name
    clc
    ret
name_bad:
    stc
    ret
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
    mov si, offset failed
    mov bx, 0xff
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
stage: .byte 0
filename: .asciz "a:\\file.dat"
result_name: .asciz "FILE.DAT"
empty: .asciz "EMPTY.DAT"
missing: .asciz "NO_SUCH.ZZZ"
root: .asciz "A:\\"
dot: .asciz "."
passed: .asciz "DIRQUERY PASS\r\n"
failed: .asciz "DIRQUERY FAIL\r\n"
my_dta: .space 43

# SPDX-License-Identifier: GPL-3.0-only
# Attribute/wildcard/DTA search oracle over identical original directory fixtures.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov byte ptr [stage], 'A'
    mov dx, offset first_dta
    mov ah, 0x1a
    int 0x21
    xor cx, cx
    call enumerate
    cmp bx, 3
    jne fail
    mov byte ptr [stage], 'B'
    mov cx, 2
    call enumerate
    cmp bx, 7
    jne fail
    mov cx, 4
    call enumerate
    cmp bx, 11
    jne fail
    mov cx, 0x10
    call enumerate
    cmp bx, 19
    jne fail
    mov cx, 0x16
    call enumerate
    cmp bx, 31
    jne fail
    mov word ptr [active_pattern], offset star_pattern
    xor cx, cx
    call enumerate
    cmp bx, 3
    jne fail
    mov word ptr [active_pattern], offset pattern
    mov byte ptr [stage], 'C' 
    mov cx, 8
    call enumerate
    cmp bx, 96
    jne fail
    mov byte ptr [stage], 'D'
    # Save an active wildcard search, perform another, then resume the first
    # after switching the default drive. Its original A: drive must persist.
    mov dx, offset first_dta
    mov ah, 0x1a
    int 0x21
    mov dx, offset pattern
    xor cx, cx
    mov ah, 0x4e
    int 0x21
    jc fail
    mov al, byte ptr [first_dta+33]
    mov byte ptr [first_name], al
    mov dx, offset second_dta
    mov ah, 0x1a
    int 0x21
    mov dx, offset empty
    xor cx, cx
    mov ah, 0x4e
    int 0x21
    jc fail
    cmp dword ptr [second_dta+26], 0
    jne fail
    mov dx, offset normal
    mov ax, 0x4300
    int 0x21
    jc fail
    cmp cx, 0x21
    jne fail
    mov dl, 1
    mov ah, 0x0e
    int 0x21
    mov dx, offset first_dta
    mov ah, 0x1a
    int 0x21
    mov ah, 0x4f
    int 0x21
    jc fail
    mov al, byte ptr [first_dta+33]
    cmp al, byte ptr [first_name]
    je fail
    cmp al, 'A'
    je second_ok
    cmp al, 'B'
    jne fail
second_ok:
    mov ah, 0x4f
    int 0x21
    jnc fail
    cmp ax, 18
    jne fail
    mov byte ptr [stage], 'E'
    # A normal file open must reject a search wildcard.
    mov dx, offset pattern
    mov ax, 0x3d00
    int 0x21
    jnc fail
    mov si, offset passed
    xor bx, bx
    jmp finish
# Enumerate QRY?.TST and verify metadata; return a bitset independent of order.
enumerate:
    mov word ptr [seen], 0
    mov dx, word ptr [active_pattern]
    mov ah, 0x4e
    int 0x21
    jc fail
next_match:
    cmp word ptr [first_dta+22], 0x645c
    jne fail
    cmp word ptr [first_dta+24], 0x5822
    jne fail
    cmp byte ptr [first_dta+30], 'Q'
    jne fail
    cmp byte ptr [first_dta+31], 'R'
    jne fail
    cmp byte ptr [first_dta+32], 'Y'
    jne fail
    mov al, byte ptr [first_dta+33]
    mov bx, 1
    mov dx, 3
    mov cl, 0x20
    cmp al, 'A'
    je check_match
    mov bx, 2
    mov dx, 5
    mov cl, 0x21
    cmp al, 'B'
    je check_match
    mov bx, 4
    mov dx, 7
    mov cl, 0x22
    cmp al, 'H'
    je check_match
    mov bx, 8
    mov dx, 9
    mov cl, 0x24
    cmp al, 'S'
    je check_match
    xor dx, dx
    mov bx, 16
    mov cl, 0x10
    cmp al, 'D'
    je check_match
    mov bx, 32
    mov cl, 8
    cmp al, 'V'
    je check_match
    mov bx, 64
    mov cl, 0x0f
    cmp al, 'L'
    jne fail
check_match:
    cmp byte ptr [first_dta+21], cl
    jne fail
    cmp word ptr [first_dta+26], dx
    jne fail
    cmp word ptr [first_dta+28], 0
    jne fail
    test word ptr [seen], bx
    jnz fail
    or word ptr [seen], bx
    mov ah, 0x4f
    int 0x21
    jnc next_match
    cmp ax, 18
    jne fail
    cmp byte ptr [first_guard], 0xaa
    jne fail
    mov bx, word ptr [seen]
    ret
fail:
    mov al, byte ptr [stage]
    out 0xe9, al
    mov si, offset first_dta+30
    mov cx, 13
fail_name:
    lodsb
    test al, al
    jz fail_named
    out 0xe9, al
    loop fail_name
fail_named:
    mov si, offset failed
    mov bx, 0xff
finish:
    xor dx, dx
    mov ah, 0x0e
    int 0x21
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
seen: .word 0
first_name: .byte 0
active_pattern: .word pattern
star_pattern: .asciz "A:\\QRY*.T*"
pattern: .asciz "a:\\qry?.tst"
normal: .asciz "A:\\QRYB.TST"
empty: .asciz "A:\\EMPTY.DAT"
passed: .asciz "FINDTEST PASS\r\n"
failed: .asciz "FINDTEST FAIL\r\n"
first_dta: .space 43
first_guard: .byte 0xaa
second_dta: .space 43

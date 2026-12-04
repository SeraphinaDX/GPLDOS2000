# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov al, byte ptr [0x82]
    and al, 0xdf
    cmp al, 'A'
    jne drive_ready
    mov byte ptr [root], 'A'
    mov byte ptr [child], 'A'
    mov byte ptr [drive_root], 'A'
    mov byte ptr [missing], 'A'
    mov byte ptr [parent], 'A'
    mov byte ptr [pattern], 'A'
    mov byte ptr [drive_number], 1
drive_ready:
    cmp byte ptr [0x82], 'l'
    jne geometry_ready
    mov word ptr [expected_spc], 4
    mov word ptr [expected_total], 12255
geometry_ready:
    mov dl, byte ptr [drive_number]
    mov ah, 0x36
    int 0x21
    cmp ax, word ptr [expected_spc]
    jne fail
    cmp cx, 512
    jne fail
    cmp dx, word ptr [expected_total]
    jne fail
    mov word ptr [free_before], bx
    mov byte ptr [stage], 'A' 
    cmp byte ptr [0x82], 'r'
    je read_only_test
    cmp byte ptr [0x84], 'r'
    je read_only_test
    cmp byte ptr [0x82], 'v'
    je verify
    cmp byte ptr [0x84], 'v'
    je verify
    mov dx, offset root
    mov ah, 0x39
    int 0x21
    jc fail
    mov byte ptr [stage], 'B'
    mov dx, offset child
    mov ah, 0x39
    int 0x21
    jc fail
    mov dl, byte ptr [drive_number]
    mov ah, 0x36
    int 0x21
    mov dx, word ptr [free_before]
    sub dx, 2
    cmp bx, dx
    jne fail
verify:
    mov byte ptr [stage], 'C'
    mov dx, offset child
    mov ax, 0x4300
    int 0x21
    jc fail
    test cx, 0x10
    jz fail
    mov dx, offset child
    mov ah, 0x3b
    int 0x21
    jc fail
    mov si, offset buffer
    mov dl, byte ptr [drive_number]
    mov ah, 0x47
    int 0x21
    jc fail
    mov si, offset buffer
    mov di, offset expected_cwd
    call same_name
    jc fail
    mov byte ptr [stage], 'D'
    mov dx, offset child
    mov ah, 0x39
    int 0x21
    jnc fail
    cmp ax, 5
    jne fail
    xor bx, bx
    mov ah, 0x59
    int 0x21
    cmp ax, 5
    jne fail
    cmp bh, 1
    jb fail
    cmp bh, 13
    ja fail
    cmp bl, 1
    jb fail
    cmp bl, 7
    ja fail
    cmp ch, 1
    jb fail
    cmp ch, 5
    ja fail
    mov byte ptr [stage], 'E'
    mov dx, offset missing
    mov ah, 0x39
    int 0x21
    jnc fail
    cmp ax, 3
    jne fail
    xor bx, bx
    mov ah, 0x59
    int 0x21
    cmp ax, 3
    jne fail
    mov byte ptr [stage], 'F'
    mov dx, offset parent
    mov ah, 0x3b
    int 0x21
    jc fail
    mov dx, offset my_dta
    mov ah, 0x1a
    int 0x21
    mov dx, offset pattern
    mov cx, 0x10
    mov ah, 0x4e
    int 0x21
    jc fail
    test byte ptr [my_dta+21], 0x10
    jz fail
    mov si, offset my_dta+30
    mov di, offset child_name
    call same_name
    jc fail
    mov byte ptr [stage], 'G'
    mov dx, offset drive_root
    mov ah, 0x3b
    int 0x21
    jc fail
    mov ah, 0x19
    int 0x21
    test al, al
    jnz fail
    mov si, offset passed
    xor bx, bx
    jmp emit
read_only_test:
    mov dx, offset root
    mov ah, 0x39
    int 0x21
    jnc fail
    cmp ax, 19
    je read_only_ok
    cmp ax, 5
    jne fail
read_only_ok:
    xor bx, bx
    mov ah, 0x59
    int 0x21
    test ax, ax
    jz fail
    mov si, offset rejected
    xor bx, bx
    jmp emit
same_name:
    mov al, byte ptr [si]
    cmp al, byte ptr [di]
    jne different
    inc si
    inc di
    test al, al
    jnz same_name
    clc
    ret
different:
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
drive_number: .byte 3
expected_spc: .word 1
expected_total: .word 2847
free_before: .word 0
root: .asciz "C:\\WTROOT"
child: .asciz "C:\\WTROOT\\CHILD"
drive_root: .asciz "C:\\"
missing: .asciz "C:\\NO_PARENT\\CHILD"
parent: .asciz "C:.."
pattern: .asciz "C:CHILD"
child_name: .asciz "CHILD"
expected_cwd: .asciz "WTROOT\\CHILD"
passed: .asciz "MKDTEST PASS\r\n"
rejected: .asciz "MKDREJECT PASS\r\n"
failed: .asciz "MKDTEST FAIL\r\n"
buffer: .space 64
my_dta: .space 43

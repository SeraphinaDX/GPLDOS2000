# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    cmp byte ptr [0x80], 2
    jb mode_ready
    mov al, byte ptr [0x82]
    and al, 0xdf
    cmp al, 'A'
    jb select_mode
    cmp al, 'B'
    ja select_mode
    mov byte ptr [big], al
    mov byte ptr [dirs], al
    mov byte ptr [file], al
    mov byte ptr [subdir], al
    mov byte ptr [root], al
    mov byte ptr [missing], al
    mov byte ptr [limit_child], al
    mov byte ptr [limit_file], al
    sub al, 'A'-1
    mov byte ptr [drive], al
    cmp byte ptr [0x80], 4
    jb mode_ready
    mov al, byte ptr [0x84]
    and al, 0xdf
select_mode:
    mov byte ptr [mode], al
mode_ready:
    mov dl, byte ptr [drive]
    mov ah, 0x36
    int 0x21
    cmp ax, 1
    je small
    cmp ax, 4
    jne fail
    mov word ptr [expected_used], 74
    jmp geometry_ready
small:
    mov word ptr [expected_used], 80
geometry_ready:
    mov word ptr [free_before], bx
    cmp byte ptr [mode], 'M'
    je mkdir_full
    cmp byte ptr [mode], 'T'
    je tail_create
    cmp byte ptr [mode], 'F'
    je cleanup
    cmp byte ptr [mode], 'V'
    je verify
    cmp byte ptr [mode], 'C'
    je cleanup
    mov byte ptr [stage], 'A'
    mov dx, offset big
    mov ah, 0x39
    int 0x21
    jc fail
    mov dx, offset dirs
    mov ah, 0x39
    int 0x21
    jc fail
    mov byte ptr [stage], 'B'
    mov byte ptr [number], 0
populate:
    call names
    mov dx, offset file
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov bx, ax
    mov ah, 0x3e
    int 0x21
    jc fail
    mov dx, offset subdir
    mov ah, 0x39
    int 0x21
    jc fail
    inc byte ptr [number]
    cmp byte ptr [number], 70
    jb populate
    mov dl, byte ptr [drive]
    mov ah, 0x36
    int 0x21
    add bx, word ptr [expected_used]
    cmp bx, word ptr [free_before]
    jne fail
    cmp byte ptr [mode], 'P'
    jne verify
    mov si, offset populated
    jmp pass
verify:
    mov byte ptr [stage], 'C'
    mov byte ptr [number], 0
verify_next:
    call names
    mov dx, offset file
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov bx, ax
    mov ah, 0x3e
    int 0x21
    jc fail
    mov dx, offset subdir
    mov ax, 0x4300
    int 0x21
    jc fail
    test cx, 0x10
    jz fail
    inc byte ptr [number]
    cmp byte ptr [number], 70
    jb verify_next
    cmp byte ptr [mode], 'V'
    jne cleanup
    mov si, offset verified
    jmp pass
cleanup:
    mov byte ptr [stage], 'D'
    mov dx, offset big
    mov ah, 0x3a
    int 0x21
    jnc fail
    cmp ax, 5
    jne fail
    mov byte ptr [stage], 'F'
    mov dx, offset missing
    mov ah, 0x3a
    int 0x21
    jnc fail
    cmp ax, 3
    jne fail
    mov byte ptr [stage], 'I'
    mov dx, offset empty
    mov ah, 0x3a
    int 0x21
    jnc fail
    cmp ax, 3
    jne fail
    mov byte ptr [stage], 'J'
    mov dx, offset file
    mov ah, 0x3a
    int 0x21
    jnc fail
    cmp ax, 5
    jne fail
    mov byte ptr [stage], 'G'
    mov dx, offset root
    mov ah, 0x3a
    int 0x21
    jnc fail
    cmp ax, 16
    jne fail
    mov byte ptr [stage], 'H'
    mov dx, offset big
    mov ah, 0x3b
    int 0x21
    jc fail
    mov dx, offset big
    mov ah, 0x3a
    int 0x21
    jnc fail
    cmp ax, 16
    jne fail
    mov byte ptr [stage], 'L'
    mov dx, offset root
    mov ah, 0x3a
    int 0x21
    jnc fail
    cmp ax, 5
    jne fail
    mov dx, offset root
    mov ah, 0x3b
    int 0x21
    jc fail
    cmp byte ptr [mode], 'F'
    jne cleanup_files
    mov si, offset guards_passed
    jmp pass
cleanup_files:
    mov byte ptr [stage], 'E'
    mov byte ptr [number], 0
remove_next:
    call names
    mov dx, offset file
    mov ah, 0x41
    int 0x21
    jc fail
    mov dx, offset subdir
    mov ah, 0x3a
    int 0x21
    jc fail
    inc byte ptr [number]
    cmp byte ptr [number], 70
    jb remove_next
    mov dx, offset big
    mov ah, 0x3a
    int 0x21
    jc fail
    mov dx, offset dirs
    mov ah, 0x3a
    int 0x21
    jc fail
    mov dl, byte ptr [drive]
    mov ah, 0x36
    int 0x21
    cmp byte ptr [mode], 'C'
    jne free_default
    sub bx, word ptr [expected_used]
free_default:
    cmp bx, word ptr [free_before]
    jne fail
    mov si, offset cleaned
pass:
    xor bx, bx
    jmp emit
mkdir_full:
    mov byte ptr [stage], 'M'
    mov dx, offset limit_child
    mov ah, 0x39
    int 0x21
    jnc fail
    cmp ax, 5
    jne fail
    mov dl, byte ptr [drive]
    mov ah, 0x36
    int 0x21
    cmp bx, word ptr [free_before]
    jne fail
    mov si, offset full_passed
    jmp pass
tail_create:
    mov byte ptr [stage], 'T'
    mov dx, offset limit_file
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov bx, ax
    mov ah, 0x3e
    int 0x21
    jc fail
    mov dl, byte ptr [drive]
    mov ah, 0x36
    int 0x21
    test bx, bx
    jnz fail
    mov si, offset tail_passed
    jmp pass
names:
    mov al, byte ptr [number]
    xor ah, ah
    mov dl, 10
    div dl
    add ax, 0x3030
    mov byte ptr [file+8], al
    mov byte ptr [file+9], ah
    mov byte ptr [subdir+9], al
    mov byte ptr [subdir+10], ah
    ret
fail:
    mov dx, ax
    call debug_word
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
mode: .byte 0
stage: .byte '?'
drive: .byte 3
number: .byte 0
free_before: .word 0
expected_used: .word 0
big: .asciz "C:\\BIG"
dirs: .asciz "C:\\DSET"
file: .asciz "C:\\BIG\\F00.DAT"
subdir: .asciz "C:\\DSET\\D00"
root: .asciz "C:\\"
missing: .asciz "C:\\NOEXIST"
populated: .asciz "DIRPOP PASS\r\n"
verified: .asciz "DIRVER PASS\r\n"
cleaned: .asciz "DIRCLEAN PASS\r\n"
failed: .asciz "DIRGROW FAIL\r\n"

debug_word:
    mov cx, 4
debug_digit:
    rol dx, 4
    mov al, dl
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe debug_output
    add al, 7
debug_output:
    out 0xe9, al
    loop debug_digit
    ret

limit_child: .ascii "C:"
    .byte 92
    .ascii "LIMIT"
    .byte 92
    .asciz "CHILD"
limit_file: .ascii "C:"
    .byte 92
    .ascii "LIMIT"
    .byte 92
    .asciz "TAIL.DAT"
guards_passed: .asciz "DIRGUARD PASS\r\n"
full_passed: .asciz "DIRFULL PASS\r\n"
tail_passed: .asciz "DIRTAIL PASS\r\n"

empty: .byte 0

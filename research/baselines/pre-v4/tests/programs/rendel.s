# SPDX-License-Identifier: GPL-3.0-only
# Shared closed-file rename/move/delete oracle, with native-only open-file guards.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov al, byte ptr [0x82]
    and al, 0xdf
    cmp al, 'A'
    jne drive_ready
    mov byte ptr [dir1], 'A'
    mov byte ptr [dir2], 'A'
    mov byte ptr [old], 'A'
    mov byte ptr [new], 'A'
    mov byte ptr [taken], 'A'
    mov byte ptr [moved], 'A'
    mov byte ptr [temporary], 'A'
    mov byte ptr [drive], 1
drive_ready:
    mov byte ptr [stage], 'A'
    cmp byte ptr [0x82], 'v'
    je verify
    cmp byte ptr [0x82], 'o'
    je open_guard
    mov dx, offset dir1
    mov ah, 0x39
    int 0x21
    jc fail
    mov dx, offset dir2
    mov ah, 0x39
    int 0x21
    jc fail
    mov dx, offset old
    call create_payload
    mov dx, offset taken
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov bx, ax
    mov ah, 0x3e
    int 0x21
    jc fail
    call free_count
    mov word ptr [before_rename], bx
    mov byte ptr [stage], 'B'
    mov dx, offset old
    mov di, offset new
    call rename
    jc fail
    call free_count
    cmp bx, word ptr [before_rename]
    jne fail
    mov dx, offset old
    mov ax, 0x4300
    int 0x21
    jnc fail
    cmp ax, 2
    jne fail
    mov byte ptr [stage], 'C'
    mov dx, offset new
    mov di, offset taken
    call rename
    jnc fail
    cmp ax, 5
    jne fail
    mov dx, offset new
    mov cx, 1
    mov ax, 0x4301
    int 0x21
    jc fail
    mov ah, 0x41
    int 0x21
    jnc fail
    cmp ax, 5
    jne fail
    xor cx, cx
    mov ax, 0x4301
    int 0x21
    jc fail
    mov dx, offset taken
    mov ah, 0x41
    int 0x21
    jc fail
    cmp byte ptr [drive], 1
    je same_drive
    mov byte ptr [stage], 'D'
    mov dx, offset new
    mov di, offset cross_drive
    call rename
    jnc fail
    cmp ax, 17
    jne fail
same_drive:
    mov byte ptr [stage], 'E'
    mov dx, offset new
    mov di, offset moved
    call rename
    jc fail
    call free_count
    cmp bx, word ptr [before_rename]
    jne fail
    mov byte ptr [stage], 'F'
    call free_count
    mov word ptr [before_delete], bx
    mov dx, offset temporary
    call create_payload
    mov byte ptr [stage], 'H'
    call free_count
    cmp bx, word ptr [before_delete]
    jae fail
    mov byte ptr [stage], 'I'
    mov dx, offset temporary
    mov ah, 0x41
    int 0x21
    jc fail
    mov byte ptr [stage], 'J'
    call free_count
    cmp bx, word ptr [before_delete]
    jne fail
    mov byte ptr [stage], 'K'
    mov dx, offset temporary
    mov ah, 0x41
    int 0x21
    jnc fail
    cmp ax, 2
    jne fail
    mov byte ptr [stage], 'L'
    mov dx, offset dir1
    mov ah, 0x41
    int 0x21
    jnc fail
    cmp ax, 2
    jne fail
verify:
    mov byte ptr [stage], 'V'
    mov dx, offset moved
    mov ax, 0x3d00
    int 0x21
    jc fail
    mov bx, ax
    mov ax, 0x5700
    int 0x21
    jc fail
    cmp cx, 0x645c
    jne fail
    cmp dx, 0x5822
    jne fail
    mov dx, offset buffer
    mov cx, 5005
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, 5005
    jne fail
    mov si, offset buffer
    mov cx, 5005
compare:
    cmp byte ptr [si], 0x6d
    jne fail
    inc si
    loop compare
    mov ah, 0x3e
    int 0x21
    jc fail
    mov dx, offset old
    mov ax, 0x4300
    int 0x21
    jnc fail
    mov dx, offset new
    mov ax, 0x4300
    int 0x21
    jnc fail
    mov si, offset passed
    xor bx, bx
    jmp emit
create_payload:
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov bx, ax
    mov dx, offset payload
    mov cx, 5005
    mov ah, 0x40
    int 0x21
    jc fail
    cmp ax, 5005
    jne fail
    mov cx, 0x645c
    mov dx, 0x5822
    mov ax, 0x5701
    int 0x21
    jc fail
    mov ah, 0x3e
    int 0x21
    jc fail
    ret
rename:
    push cs
    pop es
    mov ah, 0x56
    int 0x21
    ret
free_count:
    mov dl, byte ptr [drive]
    mov ah, 0x36
    int 0x21
    cmp ax, 0xffff
    je fail
    ret
open_guard:
    mov dx, offset open_name
    call create_payload
    mov dx, offset open_name
    mov ax, 0x3d02
    int 0x21
    jc fail
    mov word ptr [handle], ax
    mov di, offset closed_name
    call rename
    jnc fail
    cmp ax, 5
    jne fail
    mov ah, 0x41
    int 0x21
    jnc fail
    cmp ax, 5
    jne fail
    mov bx, word ptr [handle]
    mov ah, 0x3e
    int 0x21
    jc fail
    mov si, offset passed
    xor bx, bx
    jmp emit
fail:
    mov word ptr [failed_ax], ax
    mov al, byte ptr [stage]
    out 0xe9, al
    mov dx, word ptr [failed_ax]
    call debug_word
    mov dx, bx
    call debug_word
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
drive: .byte 3
handle: .word 0
before_rename: .word 0
before_delete: .word 0
dir1: .asciz "C:\\RD1"
dir2: .asciz "C:\\RD2"
old: .asciz "C:\\RD1\\OLD.DAT"
new: .asciz "C:\\RD1\\NEW.DAT"
taken: .asciz "C:\\RD1\\TAKEN.DAT"
moved: .asciz "C:\\RD2\\MOVED.DAT"
temporary: .asciz "C:\\RD1\\DELETE.DAT"
cross_drive: .asciz "A:\\CROSS.DAT"
open_name: .asciz "C:\\OPEN.DAT"
closed_name: .asciz "C:\\CLOSED.DAT"
passed: .asciz "RENDEL PASS\r\n"
failed: .asciz "RENDEL FAIL\r\n"
payload: .fill 5005, 1, 0x6d
buffer: .space 5005

failed_ax: .word 0
debug_word:
    mov al, dh
    shr al, 4
    call digit
    mov al, dh
    call digit
    mov al, dl
    shr al, 4
    call digit
    mov al, dl
digit:
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe digit_out
    add al, 7
digit_out:
    out 0xe9, al
    ret

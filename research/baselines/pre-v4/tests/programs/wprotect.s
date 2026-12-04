# SPDX-License-Identifier: GPL-3.0-only
# Native BIOS-protected-media failures and recovery; INT24 callbacks are separate work.
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    cmp byte ptr [0x80], 2
    jb ready
    mov al, byte ptr [0x82]
    and al, 0xdf
    cmp al, 'B'
    jne ready
    mov si, offset paths
patch:
    lodsw
    test ax, ax
    jz patched
    mov bx, ax
    mov byte ptr [bx], 'B'
    jmp patch
patched:
    mov byte ptr [drive], 2
ready:
    mov byte ptr [stage], 'A'
    mov dl, byte ptr [drive]
    mov ah, 0x36
    int 0x21
    mov word ptr [free_before], bx
    mov dx, offset lock
    mov ax, 0x3d02
    int 0x21
    jc fail
    mov word ptr [handle], ax
    mov bx, ax
    mov dx, offset changed
    mov cx, 1
    mov ah, 0x40
    int 0x21
    call protected
    mov byte ptr [stage], 'B'
    mov bx, word ptr [handle]
    mov dx, offset buffer
    mov cx, expected_end-expected
    mov ah, 0x3f
    int 0x21
    jc fail
    cmp ax, expected_end-expected
    jne fail
    push cs
    pop es
    mov si, offset expected
    mov di, offset buffer
    mov cx, expected_end-expected
    repe cmpsb
    jne fail
    mov bx, word ptr [handle]
    mov cx, 0x645c
    mov dx, 0x5822
    mov ax, 0x5701
    int 0x21
    call protected
    mov bx, word ptr [handle]
    xor cx, cx
    xor dx, dx
    mov ax, 0x4200
    int 0x21
    jc fail
    xor cx, cx
    mov ah, 0x40
    int 0x21
    call protected
    # Failed truncation must not leave a zero-sized/zero-cluster public SFT.
    mov es, word ptr [0x36]
    mov si, word ptr [0x34]
    movzx ax, byte ptr es:[bx+si]
    mov word ptr [sft_index], ax
    mov ah, 0x52
    int 0x21
    les di, dword ptr es:[bx+4]
    mov ax, word ptr [sft_index]
    imul ax, ax, 53
    add di, ax
    cmp dword ptr es:[di+23], expected_end-expected
    jne fail
    cmp word ptr es:[di+17], 2
    jb fail
    mov bx, word ptr [handle]
    mov ah, 0x3e
    int 0x21
    jc fail
    mov byte ptr [stage], 'C'
    mov dx, offset fresh
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    call protected
    mov dx, offset folder
    mov ah, 0x39
    int 0x21
    call protected
    mov dx, offset lock
    mov di, offset fresh
    push cs
    pop es
    mov ax, 0x5600
    int 0x21
    call protected
    mov dx, offset emptydir
    mov ah, 0x3a
    int 0x21
    call protected
    mov dx, offset lock
    mov ah, 0x41
    int 0x21
    call protected
    mov dx, offset lock
    mov cx, 1
    mov ax, 0x4301
    int 0x21
    call protected
    mov byte ptr [stage], 'D'
    mov dx, offset lock
    mov ax, 0x4300
    int 0x21
    jc fail
    test cx, 1
    jnz fail
    mov dl, byte ptr [drive]
    mov ah, 0x36
    int 0x21
    cmp bx, word ptr [free_before]
    jne fail
    mov si, offset passed
    xor bx, bx
    jmp emit
protected:
    jnc fail
    cmp ax, 19
    jne fail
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
debug_word:
    mov cx, 4
digit:
    rol dx, 4
    mov al, dl
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe output
    add al, 7
output:
    out 0xe9, al
    loop digit
    ret
stage: .byte '?'
drive: .byte 1
handle: .word 0
free_before: .word 0
lock: .asciz "A:\\LOCK.DAT"
fresh: .asciz "A:\\NEW.DAT"
folder: .asciz "A:\\NEWDIR"
paths: .word lock, fresh, folder, emptydir, 0
changed: .byte 'X'
expected: .ascii "protected payload"
expected_end:
buffer: .space expected_end-expected
passed: .asciz "WPROTECT PASS\r\n"
failed: .asciz "WPROTECT FAIL\r\n"

emptydir: .ascii "A:"
    .byte 92
    .asciz "EMPTY"

sft_index: .word 0

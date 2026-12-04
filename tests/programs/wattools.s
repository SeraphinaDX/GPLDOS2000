# SPDX-License-Identifier: GPL-3.0-only
.intel_syntax noprefix
.code16
.section .text
.global _start
_start:
    mov byte ptr [stage], 'A'
    mov bx, 0x1000
    mov ah, 0x4a
    int 0x21
    jc fail
    mov ax, cs
    mov word ptr [params+4], ax
    mov dx, offset logfile
    xor cx, cx
    mov ah, 0x3c
    int 0x21
    jc fail
    mov bx, ax
    mov cx, 2
    mov ah, 0x46
    int 0x21
    jc fail
    mov cx, 1
    mov ah, 0x46
    int 0x21
    jc fail
    mov ah, 0x3e
    int 0x21
    jc fail
    mov dx, offset fixture
    mov si, offset fixture_tail
    call run
    jc fail
    mov byte ptr [stage], 'B'
    mov dx, offset mkexe
    mov si, offset mz_tail
    call run
    jc fail
    mov byte ptr [stage], 'C'
    mov dx, offset mkexe
    mov si, offset alias_tail
    call run
    jc fail
    mov si, offset passed
    xor bx, bx
    jmp emit
run:
    mov word ptr [params+2], si
    push cs
    pop es
    mov bx, offset params
    mov ax, 0x4b00
    int 0x21
    jc done
    mov ah, 0x4d
    int 0x21
    test ax, ax
    jz done
    stc
done:
    ret
fail:
    push ax
    mov al, byte ptr [stage]
    out 0xe9, al
    pop ax
    aam 16
    add ax, 0x3030
    out 0xe9, al
    mov al, ah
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
params: .word 0, 0, 0, 0, 0, 0, 0
stage: .byte 0
logfile: .asciz "WATTOOLS.LOG"
fixture: .asciz "FIXTURE.EXE"
mkexe: .asciz "MKEXE.EXE"
fixture_tail: .byte fixture_end-fixture_text
fixture_text: .ascii " WATFILE.DAT WATEMPTY.DAT"
fixture_end: .byte 13
mz_tail: .byte mz_end-mz_text
mz_text: .ascii " mz MZPROBE.BIN WATMZ.EXE"
mz_end: .byte 13
alias_tail: .byte alias_end-alias_text
alias_text: .ascii " alias ALIAS.COM WATALIAS.EXE"
alias_end: .byte 13
passed: .asciz "WATTOOLS PASS\r\n"
failed: .asciz "WATTOOLS FAIL\r\n"

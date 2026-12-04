# SPDX-License-Identifier: GPL-3.0-only
# Return packed FAT time/date in CX/DX, preserving other registers.
file_clock_stamp:
    pushad
    mov ah, 0x2c
    int 0x21
    movzx ax, ch
    shl ax, 11
    movzx bx, cl
    shl bx, 5
    or ax, bx
    movzx bx, dh
    shr bx, 1
    or ax, bx
    mov word ptr [file_clock_time], ax
    mov ah, 0x2a
    int 0x21
    sub cx, 1980
    shl cx, 9
    movzx ax, dh
    shl ax, 5
    or cx, ax
    movzx ax, dl
    or cx, ax
    mov word ptr [file_clock_date], cx
    popad
    mov cx, word ptr [file_clock_time]
    mov dx, word ptr [file_clock_date]
    ret

# DI=private SFT. Each close timestamps a modified file, including aliases.
file_clock_close:
    cmp byte ptr [di+13], 0
    jne file_clock_no_change
    cmp byte ptr [di+27], 0
    je file_clock_no_change
    pushad
    push es
    call file_refresh
    jc file_clock_close_error
    call file_clock_stamp
    push cx
    push dx
    push cs
    pop es
    mov ax, word ptr [di+16]
    mov bx, offset fs_sector
    mov word ptr [fs_cached_lba], 0xffff
    call fs_read
    pop dx
    pop cx
    jc file_clock_read_error
    mov si, word ptr [di+18]
    add si, offset fs_sector
    mov word ptr [si+22], cx
    mov word ptr [si+24], dx
    call fs_write
    jc file_clock_write_error
    call sft_public_time
    cmp word ptr [di], 1
    jne file_clock_keep_pending
    mov byte ptr [di+27], 0
file_clock_keep_pending:
    pop es
    popad
file_clock_no_change:
    clc
    ret
file_clock_read_error:
    mov ax, 30
    jmp file_clock_close_error
file_clock_write_error:
    call file_write_error_code
file_clock_close_error:
    mov word ptr [file_clock_error], ax
    pop es
    popad
    mov ax, word ptr [file_clock_error]
    stc
    ret
file_clock_time: .word 0
file_clock_date: .word 0
file_clock_error: .word 0

# SPDX-License-Identifier: GPL-3.0-only
# Cooked CON device reads: shared line cache, EOF state per private SFT.
file_console_read:
    call file_check_buffer
    jc error
    cmp byte ptr [di+29], 0
    jne file_read_zero
    test byte ptr [di+30], 4
    jnz file_device_read_eof
    test byte ptr [di+30], 0x20
    jnz con_read_raw
    mov word ptr [con_read_sft], di
    mov ax, word ptr [con_read_position]
    cmp ax, word ptr [con_read_length]
    jb con_read_copy
    mov byte ptr [con_read_line+1], 0
    mov byte ptr [console_con_input], 1
    mov byte ptr [console_con_echo], 1
    mov dx, offset con_read_line
    mov ah, 0x0a
    int 0x21
    mov al, 10
    call console_line_output
    mov byte ptr [console_con_input], 0
    mov byte ptr [console_con_echo], 0
    mov word ptr [con_read_position], 0
    movzx bx, byte ptr [con_read_line+1]
    mov byte ptr [con_read_data+bx+1], 10
    add bx, 2
    mov word ptr [con_read_length], bx
    cmp byte ptr [con_read_data], 0x1a
    jne con_read_copy
    mov di, word ptr [con_read_sft]
    mov byte ptr [di+29], 1
    and byte ptr [di+30], 0xbf
    mov word ptr [con_read_length], 0
    mov es, word ptr ss:[bp+16]
    mov bx, word ptr ss:[bp+10]
    mov byte ptr es:[bx], 0x1a
    jmp file_read_zero
con_read_copy:
    mov cx, word ptr [con_read_length]
    sub cx, word ptr [con_read_position]
    cmp cx, word ptr ss:[bp+12]
    jbe con_read_count_ready
    mov cx, word ptr ss:[bp+12]
con_read_count_ready:
    mov word ptr ss:[bp+14], cx
    mov si, offset con_read_data
    add si, word ptr [con_read_position]
    add word ptr [con_read_position], cx
    mov es, word ptr ss:[bp+16]
    mov di, word ptr ss:[bp+10]
    rep movsb
    jmp success
con_read_raw:
    mov cx, word ptr ss:[bp+12]
    mov es, word ptr ss:[bp+16]
    mov di, word ptr ss:[bp+10]
con_read_raw_next:
    call console_key
    stosb
    loop con_read_raw_next
    mov ax, word ptr ss:[bp+12]
    mov word ptr ss:[bp+14], ax
    jmp success
console_line_output:
    cmp byte ptr [console_con_echo], 0
    je console_output_cooked
    inc byte ptr [console_raw_direct]
    call console_output_cooked
    dec byte ptr [console_raw_direct]
    ret
console_con_input: .byte 0
console_con_echo: .byte 0
console_raw_direct: .byte 0
con_read_position: .word 0
con_read_length: .word 0
con_read_sft: .word 0
con_read_line: .byte 255, 0
con_read_data: .space 256

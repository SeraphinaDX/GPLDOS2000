# SPDX-License-Identifier: GPL-3.0-only
# Streaming CONFIG.SYS reader: initial LASTDRIVE, BREAK and FILES directives.
config_initialize:
    mov byte ptr [lastdrive_capacity], 5
    mov byte ptr [config_break_setting], 0
    mov word ptr [config_files_setting], 8
    mov word ptr [config_buffers_setting],15
    mov word ptr [config_readahead_setting],0
    mov byte ptr [config_line_length], 0
    mov byte ptr [config_line_overflow], 0
    mov byte ptr [config_after_cr], 0
    mov al, byte ptr [current_drive]
    add al, 'A'
    mov byte ptr [config_path], al
    mov dx, offset config_path
    mov ax, 0x3d00
    int 0x21
    jc config_finish
    mov word ptr [config_handle], ax
config_read_block:
    mov bx, word ptr [config_handle]
    mov dx, offset config_block
    mov cx, 256
    mov ah, 0x3f
    int 0x21
    jc config_close
    test ax, ax
    jz config_eof
    mov cx, ax
    mov si, offset config_block
config_next_byte:
    lodsb
    cmp al, 0x1a
    je config_eof
    cmp byte ptr [config_after_cr], 0
    je config_normal_byte
    cmp al, 10
    jne config_byte_done
    mov byte ptr [config_after_cr], 0
    jmp config_byte_done
config_normal_byte:
    cmp al, 13
    je config_cr_line
    cmp al, 10
    je config_end_line
    movzx bx, byte ptr [config_line_length]
    cmp bx, 127
    jae config_long_line
    mov byte ptr [config_line+bx], al
    inc byte ptr [config_line_length]
    jmp config_byte_done
config_long_line:
    mov byte ptr [config_line_overflow], 1
    jmp config_byte_done
config_cr_line:
    mov byte ptr [config_after_cr], 1
config_end_line:
    call config_parse_line
    mov byte ptr [config_line_length], 0
    mov byte ptr [config_line_overflow], 0
config_byte_done:
    loop config_next_byte
    jmp config_read_block
config_eof:
    call config_parse_line
config_close:
    mov bx, word ptr [config_handle]
    mov ah, 0x3e
    int 0x21
config_finish:
    mov ax, word ptr [config_files_setting]
    mov word ptr [sft_limit], ax
    call sft_public_export
    mov al, byte ptr [config_break_setting]
    mov byte ptr [break_flag], al
    mov al, byte ptr [fs_drive_count]
    cmp al, byte ptr [lastdrive_capacity]
    jbe config_capacity_ready
    mov byte ptr [lastdrive_capacity], al
config_capacity_ready:
    mov al, byte ptr [lastdrive_capacity]
    mov byte ptr [sysvars+0x21], al
    # Reserved CDS slots are not mounted drives and have no DPB.
    movzx bx, byte ptr [fs_drive_count]
config_unused_cds:
    cmp bx, FS_MAX_DRIVES
    jae config_done
    imul di, bx, 81
    add di, offset sysvars_cds
    mov word ptr [di+67], 0
    mov dword ptr [di+69], 0xffffffff
    inc bx
    jmp config_unused_cds
config_done:
    ret

config_parse_line:
    pushad
    cmp byte ptr [config_line_overflow], 0
    jne config_parse_done
    movzx bx, byte ptr [config_line_length]
    mov byte ptr [config_line+bx], 0
    mov si, offset config_line
    call config_skip_space
    mov di, offset config_lastdrive
    mov cx, 9
    call config_match_keyword
    mov dl, 0
    jnc config_command_value
    mov di, offset config_break
    mov cx, 5
    call config_match_keyword
    mov dl, 1
    jnc config_command_value
    mov di, offset config_files
    mov cx, 5
    call config_match_keyword
    mov dl, 2
    jnc config_command_value
    mov di,offset config_buffers
    mov cx,7
    call config_match_keyword
    mov dl,4
    jnc config_command_value
    mov di, offset config_device
    mov cx, 6
    call config_match_keyword
    jc config_parse_done
    mov dl, 3
config_command_value:
    cmp byte ptr [si], '='
    je config_equals
    cmp byte ptr [si], ' '
    je config_spaced_value
    cmp byte ptr [si], 9
    jne config_parse_done
config_spaced_value:
    call config_skip_space
    cmp byte ptr [si], '='
    jne config_value
config_equals:
    inc si
    call config_skip_space
config_value:
    cmp dl, 3
    jne config_regular_value
    call driver_load
    jmp config_parse_done
config_regular_value:
    cmp dl,4
    je config_buffers_value
    cmp dl, 1
    je config_break_value
    cmp dl, 2
    je config_files_value
    lodsb
    and al, 0xdf
    cmp al, 'A'
    jb config_invalid_lastdrive
    cmp al, 'Z'
    ja config_invalid_lastdrive
    sub al, 'A'-1
    mov bl, al
    call config_skip_space
    cmp byte ptr [si], 0
    jne config_invalid_lastdrive
    mov byte ptr [lastdrive_capacity], bl
    jmp config_parse_done
config_break_value:
    mov di, offset config_on
    mov cx, 2
    call config_match_keyword
    mov bl, 1
    jnc config_break_end
    mov di, offset config_off
    mov cx, 3
    call config_match_keyword
    jc config_invalid_break
    mov bl, 0
config_break_end:
    call config_skip_space
    cmp byte ptr [si], 0
    jne config_invalid_break
    mov byte ptr [config_break_setting], bl
    jmp config_parse_done
# Primary1..99; optional secondary0..8. Omitted secondary retains its value.
config_buffers_value:
    mov bp,word ptr [config_readahead_setting]
    call config_buffer_number
    jc config_parse_done
    test bx,bx
    jz config_parse_done
    mov di,bx
    call config_skip_space
    cmp byte ptr [si],','
    jne config_buffers_end
    inc si
    call config_skip_space
    call config_buffer_number
    jc config_parse_done
    cmp bx,8
    ja config_parse_done
    mov bp,bx
    call config_skip_space
config_buffers_end:
    cmp byte ptr [si],0
    jne config_parse_done
    mov word ptr [config_buffers_setting],di
    mov word ptr [config_readahead_setting],bp
    jmp config_parse_done
config_buffer_number:
    xor bx,bx
    xor cx,cx
config_buffer_digit:
    mov al,byte ptr [si]
    sub al,'0'
    cmp al,9
    ja config_buffer_number_end
    xor ah,ah
    imul bx,bx,10
    add bx,ax
    cmp bx,99
    ja config_buffer_number_bad
    inc cx
    inc si
    jmp config_buffer_digit
config_buffer_number_end:
    test cx,cx
    jz config_buffer_number_bad
    clc
    ret
config_buffer_number_bad:
    stc
    ret

config_files_value:
    xor bx, bx
    xor cx, cx
config_files_digit:
    mov al, byte ptr [si]
    cmp al, '0'
    jb config_files_end
    cmp al, '9'
    ja config_files_end
    sub al, '0'
    xor ah, ah
    imul bx, bx, 10
    add bx, ax
    cmp bx, SFT_COUNT
    ja config_invalid_files
    inc cx
    inc si
    jmp config_files_digit
config_files_end:
    test cx, cx
    jz config_invalid_files
    cmp bx, 8
    jb config_invalid_files
    call config_skip_space
    cmp byte ptr [si], 0
    jne config_invalid_files
    mov word ptr [config_files_setting], bx
    jmp config_parse_done
config_invalid_files:
    mov dx, offset config_invalid_files_text
    jmp config_invalid_emit
config_invalid_break:
    mov dx, offset config_invalid_break_text
    jmp config_invalid_emit
config_invalid_lastdrive:
    mov dx, offset config_invalid_text
config_invalid_emit:
    mov ah, 9
    int 0x21
config_parse_done:
    popad
    ret
# Match a case-insensitive word; leave SI unchanged on failure.
config_match_keyword:
    push si
config_match_byte:
    lodsb
    and al, 0xdf
    cmp al, byte ptr [di]
    jne config_match_bad
    inc di
    loop config_match_byte
    cmp byte ptr [si], 0
    je config_match_ok
    cmp byte ptr [si], '='
    je config_match_ok
    cmp byte ptr [si], ' '
    je config_match_ok
    cmp byte ptr [si], 9
    jne config_match_bad
config_match_ok:
    add sp, 2
    clc
    ret
config_match_bad:
    pop si
    stc
    ret
config_skip_space:
    cmp byte ptr [si], ' '
    je config_skip_next
    cmp byte ptr [si], 9
    jne config_space_done
config_skip_next:
    inc si
    jmp config_skip_space
config_space_done:
    ret
lastdrive_capacity: .byte 5
config_handle: .word 0
config_line_length: .byte 0
config_line_overflow: .byte 0
config_after_cr: .byte 0
config_break_setting: .byte 0
config_files_setting: .word 8
config_lastdrive: .ascii "LASTDRIVE"
config_break: .ascii "BREAK"
config_files: .ascii "FILES"
config_device: .ascii "DEVICE"
config_on: .ascii "ON"
config_off: .ascii "OFF"
config_path: .asciz "A:\\CONFIG.SYS"
config_invalid_text: .ascii "CONFIG.SYS: invalid LASTDRIVE\r\n$"
config_invalid_files_text: .ascii "CONFIG.SYS: invalid FILES\r\n$"
config_invalid_break_text: .ascii "CONFIG.SYS: invalid BREAK\r\n$"
# CONFIG buffers occupy reserved space above the downward-growing F000 stack.
# The first MCB starts at offsetFFF0; these buffers end atF180.
.equ config_line,0xf000
.equ config_block,0xf080

config_buffers: .ascii "BUFFERS"
config_buffers_setting: .word 15
config_readahead_setting: .word 0

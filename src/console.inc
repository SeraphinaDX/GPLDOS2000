# SPDX-License-Identifier: GPL-3.0-only
# BIOS-backed console, redirected byte/line I/O and initial Ctrl-C dispatch.
console_output_cooked:
    cmp al, 9
    jne console_output_character
    mov al, ' '
console_output_tab:
    call console_output_raw
    inc word ptr [console_column]
    test byte ptr [console_column], 7
    jnz console_output_tab
    ret
console_output_character:
    cmp al, 13
    jne console_output_not_cr
    mov word ptr [console_column], 0
    jmp console_output_raw
console_output_not_cr:
    cmp al, 8
    jne console_output_not_bs
    cmp word ptr [console_column], 0
    je console_output_raw
    dec word ptr [console_column]
    jmp console_output_raw
console_output_not_bs:
    cmp al, 32
    jb console_output_raw
    inc word ptr [console_column]
console_output_raw:
    cmp byte ptr [console_raw_direct], 0
    jne console_output_boot
    cmp byte ptr [console_handles_ready], 0
    je console_output_boot
    pushad
    push ds
    push es
    mov byte ptr [console_output_byte], al
    mov bx, 1
    mov cx, 1
    mov dx, offset console_output_byte
    mov ah, 0x40
    inc byte ptr [console_write_literal]
    int 0x21
    dec byte ptr [console_write_literal]
    pop es
    pop ds
    popad
    ret
console_output_boot:
    call putc
    ret
console_handles_ready: .byte 0
console_column: .word 0
console_output_byte: .byte 0
console_write_literal: .byte 0

console_flush:
    mov ax, 0x0040
    mov es, ax
    pushf
    cli
    mov ax, word ptr es:[0x1c]
    mov word ptr es:[0x1a], ax
    popf
    mov byte ptr [console_scan], 0
    mov al, byte ptr ss:[bp+14]
    mov byte ptr [console_break_pending], 0
    mov word ptr [con_read_position], 0
    mov word ptr [con_read_length], 0
    cmp al, 1
    je console_echo
    cmp al, 6
    je console_direct
    cmp al, 7
    je console_read
    cmp al, 8
    je console_read
    cmp al, 0x0a
    je console_line
    jmp success
console_echo:
    call console_input_read
    cmp al, 3
    jne console_echo_char
    call console_break_dispatch
    jmp console_echo
console_echo_char:
    push ax
    call console_output_cooked
    pop ax
    jmp console_return_char
console_read:
    call console_input_read
    cmp al, 3
    jne console_return_char
    cmp byte ptr ss:[bp+15], 7
    je console_return_char
    cmp byte ptr ss:[bp+15], 0x0c
    jne console_read_break
    cmp byte ptr ss:[bp+14], 7
    je console_return_char
console_read_break:
    call console_break_dispatch
    jmp console_read
console_return_char:
    mov byte ptr ss:[bp+14], al
    jmp restore
console_input_redirected:
    cmp byte ptr [console_con_input], 0
    je console_input_check_handle
    cmp byte ptr ss:[bp+15], 0x0a
    jne console_input_check_handle
    clc
    ret
console_input_check_handle:
    pushad
    push es
    xor bx, bx
    call handle_get
    jc console_input_is_redirected
    cmp byte ptr [di+13], 1
    jne console_input_is_redirected
    pop es
    popad
    clc
    ret
console_input_is_redirected:
    pop es
    popad
    stc
    ret
console_input_read:
    call console_input_redirected
    jnc console_key
    pushad
    push es
    mov byte ptr [console_input_byte], 0
    mov byte ptr [console_input_count], 0
console_input_read_again:
    xor bx, bx
    mov cx, 1
    mov dx, offset console_input_byte
    mov ah, 0x3f
    int 0x21
    jc console_input_read_done
    test ax, ax
    jnz console_input_received
    cmp byte ptr ss:[bp+15], 6
    je console_input_read_done
    # NUL's zero-byte read supplies a zero character to byte-input services;
    # physical EOF on redirected disk input still waits for further data.
    xor bx,bx
    call handle_get
    jc console_input_read_done
    cmp byte ptr [di+13],2
    je console_input_read_done
    jmp console_input_read_again
console_input_received:
    mov byte ptr [console_input_count], 1
console_input_read_done:
    pop es
    popad
    mov al, byte ptr [console_input_byte]
    ret
console_input_byte: .byte 0
console_input_count: .byte 0
console_input_available: .byte 0
console_break_dispatch:
    pushad
    push ds
    push es
    mov al, '^'
    call console_line_output
    mov al, 'C'
    call console_line_output
    mov al, 13
    call console_line_output
    mov al, 10
    call console_line_output
    # A saved stack anchor supports IRET and RETF without relying on callback
    # registers. The previous anchor is stacked for nested callbacks.
    push word ptr cs:[console_break_stack]
    mov word ptr cs:[console_break_stack], sp
    mov bx, bp
    mov es, word ptr ss:[bx+18]
    mov ds, word ptr ss:[bx+16]
    mov bp, word ptr ss:[bx+4]
    clc
    int 0x23
    mov sp, word ptr cs:[console_break_stack]
    pop word ptr cs:[console_break_stack]
    pop es
    pop ds
    popad
    jc terminate_break
    ret
console_break_stack: .word 0
console_break_pending: .byte 0
console_break_notify:
    mov byte ptr cs:[console_break_pending], 1
    iret
default_break:
    stc
    retf
console_break_entry:
    cmp byte ptr [console_handles_ready], 0
    je console_break_entry_done
    cmp byte ptr [system_indos], 1
    jne console_break_entry_done
    cmp byte ptr [break_flag], 0
    je console_break_entry_done
    cmp ah, 0x0d
    jb console_break_entry_done
    cmp ah, 0x6c
    ja console_break_entry_done
    cmp ah, 0x33
    je console_break_entry_done
    cmp ah, 0x50
    je console_break_entry_done
    cmp ah, 0x51
    je console_break_entry_done
    cmp ah, 0x59
    je console_break_entry_done
    cmp ah, 0x62
    je console_break_entry_done
    call console_break_poll
console_break_entry_done:
    ret
console_break_poll:
    pushad
    push es
    call console_input_redirected
    jc console_break_poll_done
console_break_poll_next:
    cmp byte ptr [console_break_pending], 0
    je console_break_poll_keyboard
    mov byte ptr [console_break_pending], 0
    call console_break_dispatch
    jmp console_break_poll_next
console_break_poll_keyboard:
    push bp
    mov ah, 1
    int 0x16
    pop bp
    jz console_break_poll_done
    cmp al, 3
    jne console_break_poll_done
    push bp
    xor ah, ah
    int 0x16
    pop bp
    call console_break_dispatch
    jmp console_break_poll_next
console_break_poll_done:
    pop es
    popad
    ret
console_key:
    cmp byte ptr [console_break_pending], 0
    je console_key_no_break
    mov byte ptr [console_break_pending], 0
    mov al, 3
    ret
console_key_no_break:
    mov al, byte ptr [console_scan]
    test al, al
    jz console_bios_key
    mov byte ptr [console_scan], 0
    ret
console_bios_key:
    xor ah, ah
    int 0x16
    test al, al
    jnz console_key_done
    mov byte ptr [console_scan], ah
console_key_done:
    ret
console_direct:
    cmp byte ptr ss:[bp+10], 0xff
    jne char_out
    call console_input_redirected
    jc console_direct_redirected
    cmp byte ptr [console_break_pending], 0
    jne console_direct_ready
    cmp byte ptr [console_scan], 0
    jne console_direct_ready
    mov ah, 1
    int 0x16
    jz console_direct_empty
console_direct_ready:
    call console_key
    and word ptr ss:[bp+24], 0xffbf
    jmp console_return_char
console_direct_empty:
    or word ptr ss:[bp+24], 0x40
    xor al, al
    jmp console_return_char
console_direct_redirected:
    call console_input_read
    cmp byte ptr [console_input_count], 0
    je console_direct_empty
    and word ptr ss:[bp+24], 0xffbf
    jmp console_return_char
console_status:
    call console_break_poll
    call console_input_redirected
    jc console_status_redirected
    cmp byte ptr [console_scan], 0
    jne console_status_ready
    mov ah, 1
    int 0x16
    jz console_status_empty
console_status_ready:
    mov al, 0xff
    jmp console_return_char
console_status_empty:
    xor al, al
    jmp console_return_char
console_status_redirected:
    pushad
    push es
    mov byte ptr [console_input_available], 0
    xor bx, bx
    call handle_get
    jc console_status_redirect_done
    cmp byte ptr [di+13],4
    jne console_status_disk
    mov ax,0x4406
    int 0x21
    jc console_status_redirect_done
    mov byte ptr [console_input_available],al
    jmp console_status_redirect_done
console_status_disk:
    cmp byte ptr [di+13], 0
    jne console_status_redirect_done
    call file_refresh
    jc console_status_redirect_done
    mov eax, dword ptr [di+8]
    cmp eax, dword ptr [di+4]
    jae console_status_redirect_done
    mov byte ptr [console_input_available], 0xff
console_status_redirect_done:
    pop es
    popad
    mov al, byte ptr [console_input_available]
    jmp console_return_char
console_line:
    mov es, word ptr ss:[bp+16]
    mov di, word ptr ss:[bp+10]
    xor bx, bx
    mov bl, byte ptr es:[di]
    test bx, bx
    jz console_line_zero
    dec bx
    mov byte ptr es:[di+1], 0
    push cs
    pop es
    mov di, offset console_line_buffer
    xor cx, cx
    # DOS discards one initial LF, including the LF left after a prior CR.
    call console_input_read
    cmp al,10
    jne console_line_character
console_line_next:
    call console_input_read
console_line_character:
    cmp al, 3
    je console_line_break
    cmp al, 13
    je console_line_done
    cmp al, 8
    je console_line_backspace
    cmp al, 10
    je console_line_lf
    cmp al, 9
    je console_line_store
    cmp al, 26
    je console_line_store
    cmp al, 32
    jb console_line_next
console_line_store:
    cmp cx, bx
    jae console_line_full
    stosb
    inc cx
    mov si, word ptr [console_column]
    cmp al, 26
    jne console_line_echo
    mov al, '^'
    call console_line_output
    mov al, 'Z'
console_line_echo:
    call console_line_output
    mov ax, word ptr [console_column]
    sub ax, si
    mov si, cx
    dec si
    mov byte ptr [console_line_width+si], al
    jmp console_line_next
console_line_full:
    mov al, 7
    call console_line_output
    jmp console_line_next
console_line_backspace:
    test cx, cx
    jz console_line_next
    dec cx
    dec di
    mov si, cx
    movzx si, byte ptr [console_line_width+si]
    test si, si
    jz console_line_next
console_line_erase:
    mov al, 8
    call console_line_output
    mov al, ' '
    call console_line_output
    mov al, 8
    call console_line_output
    dec si
    jnz console_line_erase
    jmp console_line_next
console_line_lf:
    mov al, 13
    call console_line_output
    mov al, 10
    call console_line_output
    jmp console_line_next
console_line_break:
    call console_break_dispatch
    mov di, offset console_line_buffer
    xor cx, cx
    jmp console_line_next
console_line_done:
    stosb
    call console_line_output
    mov es, word ptr ss:[bp+16]
    mov di, word ptr ss:[bp+10]
    mov byte ptr es:[di+1], cl
    add di, 2
    mov si, offset console_line_buffer
    push cx
    inc cx
    rep movsb
    pop cx
    mov byte ptr ss:[bp+14], 13
    jmp restore
console_line_zero:
    mov byte ptr ss:[bp+14], 0
    jmp restore
# Line bytes and widths are written before use; reserve them above the
# downward F000 stack, separately from CONFIG scratch atF000..F17F.
.equ console_line_width,0xf200
.equ console_line_buffer,0xf300
console_scan: .byte 0

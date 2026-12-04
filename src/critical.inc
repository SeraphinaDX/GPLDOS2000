# SPDX-License-Identifier: GPL-3.0-only
# First-party default INT24 UI. BIOS output avoids redirected-handle recursion.
default_critical:
    pushad
    push ds
    push es
    mov bp,sp
    push cs
    pop ds
    cld
    mov si,offset critical_prefix
    call critical_print
    # Native COMMAND selects its message bank from extended error minus19.
    mov bx,word ptr [extended_code]
    sub bx,19
    jnc critical_error_index
    mov bx,12
critical_error_index:
    cmp bx,21
    jae critical_unknown_error
    shl bx,1
    mov si,word ptr [critical_error_names+bx]
    call critical_print
    jmp critical_error_named
critical_unknown_error:
    mov si,offset critical_unknown_text
    call critical_print
    mov ax,word ptr ss:[bp+4]
    call hex_byte
critical_error_named:
    test byte ptr ss:[bp+33],1
    jnz critical_writing
    mov si,offset critical_reading
    jmp critical_operation
critical_writing:
    mov si,offset critical_writing_text
critical_operation:
    call critical_print
    test byte ptr ss:[bp+33],0x80
    jz critical_drive
    mov si,offset critical_device_text
    call critical_print
    mov es,word ptr ss:[bp+12]
    mov si,word ptr ss:[bp+8]
    add si,10
    mov cx,8
critical_name:
    mov al,byte ptr es:[si]
    inc si
    call putc
    loop critical_name
    jmp critical_question
critical_drive:
    mov si,offset critical_drive_text
    call critical_print
    mov al,byte ptr ss:[bp+32]
    cmp al,25
    jbe critical_drive_letter
    mov al,'?'-'A'
critical_drive_letter:
    add al,'A'
    call putc
critical_question:
    mov si,offset critical_abort_text
    call critical_print
    test byte ptr ss:[bp+33],0x10
    jz critical_no_retry
    mov si,offset critical_retry_text
    call critical_print
critical_no_retry:
    test byte ptr ss:[bp+33],0x20
    jz critical_no_ignore
    mov si,offset critical_ignore_text
    call critical_print
critical_no_ignore:
    test byte ptr ss:[bp+33],8
    jz critical_no_fail
    mov si,offset critical_fail_text
    call critical_print
critical_no_fail:
    mov al,'?'
    call putc
    # Discard typeahead only after the prompt is visible.
    pushf
    cli
    mov ax,0x40
    mov es,ax
    mov ax,word ptr es:[0x1c]
    mov word ptr es:[0x1a],ax
    popf
    mov byte ptr [console_scan],0
critical_choice:
    xor ah,ah
    int 0x16
    call putc
    and al,0xdf
    cmp al,'A'
    je critical_abort_choice
    cmp al,'R'
    je critical_retry_choice
    cmp al,'I'
    je critical_ignore_choice
    cmp al,'F'
    je critical_fail_choice
critical_invalid_choice:
    jmp critical_question
critical_abort_choice:
    mov al,2
    mov si,offset critical_abort_echo
    jmp critical_answer
critical_retry_choice:
    test byte ptr ss:[bp+33],0x10
    jz critical_invalid_choice
    mov al,1
    mov si,offset critical_retry_echo
    jmp critical_answer
critical_ignore_choice:
    test byte ptr ss:[bp+33],0x20
    jz critical_invalid_choice
    xor al,al
    mov si,offset critical_ignore_echo
    jmp critical_answer
critical_fail_choice:
    test byte ptr ss:[bp+33],8
    jz critical_invalid_choice
    mov al,3
    mov si,offset critical_fail_echo
critical_answer:
    mov byte ptr ss:[bp+32],al
    call critical_print
    # The prompt ends on a fresh line, including DOS's cooked-output column.
    mov word ptr [console_column],0
    pop es
    pop ds
    popad
    iret
critical_print:
    lodsb
    test al,al
    jz critical_print_done
    call putc
    jmp critical_print
critical_print_done:
    ret
critical_prefix: .asciz "\r\n"
critical_unknown_text: .asciz "Device error "
critical_reading: .asciz " reading"
critical_writing_text: .asciz " writing"
critical_device_text: .asciz " device "
critical_drive_text: .asciz " drive "
critical_abort_text: .asciz "\r\nAbort"
critical_retry_text: .asciz ", Retry"
critical_ignore_text: .asciz ", Ignore"
critical_fail_text: .asciz ", Fail"
critical_abort_echo:
critical_retry_echo:
critical_ignore_echo:
critical_fail_echo: .asciz "\r\n"

# Observed COMMAND message bank; implementation and pointer layout are original.
critical_error_names:
    .word critical_error_0,critical_error_1,critical_error_2,critical_error_3,critical_error_4,critical_error_5,critical_error_6,critical_error_7,critical_error_8,critical_error_9,critical_error_10,critical_error_11,critical_error_12,critical_error_13,critical_error_14,critical_error_15,critical_error_16,critical_error_17,critical_error_18,critical_error_19,critical_error_20
critical_error_0: .asciz "Write protect error"
critical_error_1: .asciz "Invalid unit"
critical_error_2: .asciz "Not ready"
critical_error_3: .asciz "Invalid device request"
critical_error_4: .asciz "Data error"
critical_error_5: .asciz "Invalid device request parameters"
critical_error_6: .asciz "Seek error"
critical_error_7: .asciz "Invalid media type"
critical_error_8: .asciz "Sector not found"
critical_error_9: .asciz "Printer out of paper error"
critical_error_10: .asciz "Write fault error"
critical_error_11: .asciz "Read fault error"
critical_error_12: .asciz "General failure"
critical_error_13: .asciz "Sharing violation"
critical_error_14: .asciz "Lock violation"
critical_error_15: .asciz "Invalid disk change"
critical_error_16: .asciz "FCB unavailable"
critical_error_17: .asciz "System resource exhausted"
critical_error_18: .asciz "Code page mismatch"
critical_error_19: .asciz "Out of input"
critical_error_20: .asciz "Insufficient disk space"

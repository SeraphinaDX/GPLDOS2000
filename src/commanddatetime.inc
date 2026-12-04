# SPDX-License-Identifier: GPL-3.0-only
# Original DATE/TIME frontends. Parsing prepares public DOS fields; the kernel
# validates calendar/time ranges, including failed attempts observed natively.
builtin_date:
    mov byte ptr [datetime_kind],0
    jmp datetime_begin
builtin_time:
    mov byte ptr [datetime_kind],1
datetime_begin:
    pusha
    push es
    mov si,word ptr [arguments]
datetime_help_scan:
    lodsb
    test al,al
    jz datetime_parse_argument
    cmp al,'/'
    jne datetime_help_scan
    cmp byte ptr [si],'?'
    jne datetime_help_scan
    mov dx,offset date_help
    cmp byte ptr [datetime_kind],0
    je datetime_help
    mov dx,offset time_help
datetime_help:
    call print
    jmp cd_done
datetime_parse_argument:
    mov si,word ptr [arguments]
    call skip_space
    cmp byte ptr [si],0
    jne datetime_attempt
    cmp byte ptr [datetime_kind],0
    jne datetime_time_query
    mov dx,offset date_current_text
    call print
    call prompt_date
    jmp datetime_query_done
datetime_time_query:
    mov dx,offset time_current_text
    call print
    call datetime_display_time
datetime_query_done:
    mov dx,offset newline
    call print
datetime_prompt:
    mov dx,offset date_prompt_text
    cmp byte ptr [datetime_kind],0
    je datetime_prompt_ready
    mov dx,offset time_prompt_text
datetime_prompt_ready:
    call print
    mov byte ptr [datetime_input+1],0
    mov dx,offset datetime_input
    mov ah,0x0a
    int 0x21
    mov dx,offset newline
    call print
    mov si,offset datetime_input+2
    movzx bx,byte ptr [datetime_input+1]
    mov byte ptr [si+bx],0
    call skip_space
    cmp byte ptr [si],0
    je cd_done
datetime_attempt:
    cmp byte ptr [datetime_kind],0
    jne datetime_time_attempt
    call datetime_parse_date
    jc datetime_invalid
    mov ah,0x2b
    int 0x21
    jmp datetime_attempt_done
datetime_time_attempt:
    call datetime_parse_time
    jc datetime_invalid
    mov ah,0x2d
    int 0x21
datetime_attempt_done:
    test al,al
    jz cd_done
datetime_invalid:
    mov dx,offset newline
    call print
    mov dx,offset date_invalid_text
    cmp byte ptr [datetime_kind],0
    je datetime_invalid_ready
    mov dx,offset time_invalid_text
datetime_invalid_ready:
    call print
    jmp datetime_prompt

# DS:SI unsigned decimal component -> AX; stop before its separator.
datetime_number:
    xor ax,ax
    cmp byte ptr [si],'0'
    jb datetime_parse_bad
    cmp byte ptr [si],'9'
    ja datetime_parse_bad
datetime_number_next:
    movzx bx,byte ptr [si]
    cmp bl,'0'
    jb datetime_number_done
    cmp bl,'9'
    ja datetime_number_done
    sub bl,'0'
    mov cx,10
    mul cx
    test dx,dx
    jnz datetime_parse_bad
    add ax,bx
    jc datetime_parse_bad
    inc si
    jmp datetime_number_next
datetime_number_done:
    clc
    ret
datetime_parse_bad:
    stc
    ret
datetime_date_separator:
    mov al,byte ptr [si]
    cmp al,'-'
    je datetime_separator_ok
    cmp al,'/'
    jne datetime_date_dot
    cmp byte ptr [si+1],'0'
    jb datetime_parse_bad
    cmp byte ptr [si+1],'9'
    ja datetime_parse_bad
    jmp datetime_separator_ok
datetime_date_dot:
    cmp al,'.'
    jne datetime_parse_bad
datetime_separator_ok:
    inc si
    clc
    ret
datetime_end:
    call skip_space
    cmp byte ptr [si],','
    jne datetime_end_ready
    inc si
    call skip_space
datetime_end_ready:
    cmp byte ptr [si],0
    jne datetime_parse_bad
    clc
    ret
datetime_parse_date:
    call datetime_optional_number
    jc datetime_parse_bad
    cmp ax,255
    ja datetime_parse_bad
    mov byte ptr [datetime_month_day+1],al
    call datetime_date_separator
    jc datetime_parse_bad
    call datetime_optional_number
    jc datetime_parse_bad
    cmp ax,255
    ja datetime_parse_bad
    mov byte ptr [datetime_month_day],al
    mov word ptr [datetime_year],0xffff
    mov al,byte ptr [si]
    test al,al
    jz datetime_date_end
    cmp al,' '
    je datetime_date_end
    cmp al,9
    je datetime_date_end
    cmp al,','
    je datetime_date_end
    call datetime_date_separator
    jc datetime_parse_bad
    call datetime_optional_number
    jc datetime_parse_bad
    cmp ax,100
    jae datetime_year_ready
    cmp ax,80
    jb datetime_year_2000
    add ax,1900
    jmp datetime_year_ready
datetime_year_2000:
    add ax,2000
datetime_year_ready:
    mov word ptr [datetime_year],ax
datetime_date_end:
    call datetime_end
    jc datetime_parse_bad
    mov cx,word ptr [datetime_year]
    mov dx,word ptr [datetime_month_day]
    clc
    ret
datetime_parse_time:
    mov word ptr [datetime_hour_minute],0
    mov word ptr [datetime_second_hundredth],0
    call datetime_time_number
    jc datetime_parse_bad
    cmp ax,255
    ja datetime_parse_bad
    mov byte ptr [datetime_hour_minute+1],al
    cmp byte ptr [si],':'
    je datetime_time_minute
    cmp byte ptr [si],'.'
    jne datetime_time_suffix
datetime_time_minute:
    inc si
    call datetime_time_number
    jc datetime_parse_bad
    cmp ax,255
    ja datetime_parse_bad
    mov byte ptr [datetime_hour_minute],al
    cmp byte ptr [si],':'
    je datetime_time_second
    cmp byte ptr [si],'.'
    jne datetime_time_suffix
datetime_time_second:
    inc si
    call datetime_time_number
    jc datetime_parse_bad
    cmp ax,255
    ja datetime_parse_bad
    mov byte ptr [datetime_second_hundredth+1],al
    cmp byte ptr [si],'.'
    jne datetime_time_suffix
    inc si
    call datetime_time_number
    jc datetime_parse_bad
    cmp ax,255
    ja datetime_parse_bad
    mov byte ptr [datetime_second_hundredth],al
datetime_time_suffix:
    mov al,byte ptr [si]
    call uppercase
    cmp al,'A'
    je datetime_ampm
    cmp al,'P'
    jne datetime_time_end
datetime_ampm:
    mov bl,byte ptr [datetime_hour_minute+1]
    cmp bl,12
    ja datetime_parse_bad
    jne datetime_ampm_not12
    xor bl,bl
datetime_ampm_not12:
    cmp al,'P'
    jne datetime_ampm_store
    add bl,12
datetime_ampm_store:
    mov byte ptr [datetime_hour_minute+1],bl
    inc si
    mov al,byte ptr [si]
    call uppercase
    cmp al,'M'
    jne datetime_time_end
    inc si
datetime_time_end:
    call datetime_end
    jc datetime_parse_bad
    mov cx,word ptr [datetime_hour_minute]
    mov dx,word ptr [datetime_second_hundredth]
    clc
    ret

# Empty components are zero; leave the delimiter for the caller.
datetime_optional_number:
datetime_time_number:
    xor ax,ax
    cmp byte ptr [si],'0'
    jb datetime_time_number_empty
    cmp byte ptr [si],'9'
    jbe datetime_number
datetime_time_number_empty:
    clc
    ret

# Native default US TIME display is12-hour with a/p; PROMPT $T is24-hour.
datetime_display_time:
    mov ah,0x2c
    int 0x21
    mov word ptr [datetime_hour_minute],cx
    mov word ptr [datetime_second_hundredth],dx
    mov al,ch
    mov byte ptr [datetime_ampm_text],'a'
    cmp al,12
    jb datetime_display_hour
    mov byte ptr [datetime_ampm_text],'p'
    sub al,12
datetime_display_hour:
    test al,al
    jnz datetime_display_nonzero
    mov al,12
datetime_display_nonzero:
    push ax
    cmp al,10
    jae datetime_display_number
    mov al,' '
    call prompt_emit
datetime_display_number:
    pop ax
    xor ah,ah
    call prompt_decimal_word
    mov al,':'
    call prompt_emit
    mov al,byte ptr [datetime_hour_minute]
    call prompt_two_digits
    mov al,':'
    call prompt_emit
    mov al,byte ptr [datetime_second_hundredth+1]
    call prompt_two_digits
    mov al,'.'
    call prompt_emit
    mov al,byte ptr [datetime_second_hundredth]
    call prompt_two_digits
    mov al,byte ptr [datetime_ampm_text]
    jmp prompt_emit
datetime_kind: .byte 0
datetime_ampm_text: .byte 0
datetime_year: .word 0
datetime_month_day: .word 0
datetime_hour_minute: .word 0
datetime_second_hundredth: .word 0
datetime_input: .byte 128,0
    .space 129
date_current_text: .asciz "Current date is "
time_current_text: .asciz "Current time is "
date_prompt_text: .asciz "Enter new date (mm-dd-yy): "
time_prompt_text: .asciz "Enter new time: "
date_invalid_text: .asciz "Invalid date\r\n"
time_invalid_text: .asciz "Invalid time\r\n"
date_help: .asciz "Displays or sets the date.\r\n\r\nDATE\r\n\r\nType DATE without parameters to display the current date setting and\r\na prompt for a new one.  Press ENTER to keep the same date.\r\n"
time_help: .asciz "Displays or sets the system time.\r\n\r\nTIME [time]\r\n\r\nType TIME with no parameters to display the current time setting and a prompt\r\nfor a new one.  Press ENTER to keep the same time.\r\n"

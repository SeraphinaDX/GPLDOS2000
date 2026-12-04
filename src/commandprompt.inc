# SPDX-License-Identifier: GPL-3.0-only
# Original PROMPT environment frontend and public-API prompt renderer.
builtin_prompt:
    pusha
    push es
    mov si,word ptr [arguments]
prompt_skip_delimiters:
    mov al,byte ptr [si]
    cmp al,' '
    je prompt_skip_one
    cmp al,9
    je prompt_skip_one
    cmp al,'='
    je prompt_skip_one
    cmp al,','
    je prompt_skip_one
    cmp al,';'
    jne prompt_assignment_begin
prompt_skip_one:
    inc si
    jmp prompt_skip_delimiters
prompt_assignment_begin:
    cmp word ptr [si],0x3f2f
    jne prompt_assignment_copy
    lea bx,[si+2]
prompt_help_tail:
    mov al,byte ptr [bx]
    test al,al
    jz prompt_show_help
    cmp al,' '
    je prompt_help_tail_next
    cmp al,9
    je prompt_help_tail_next
    cmp al,'='
    je prompt_help_tail_next
    cmp al,','
    je prompt_help_tail_next
    cmp al,';'
    jne prompt_assignment_copy
prompt_help_tail_next:
    inc bx
    jmp prompt_help_tail
prompt_show_help:
    mov dx,offset prompt_help
    call print
    jmp prompt_builtin_done
prompt_assignment_copy:
    mov di,offset prompt_assignment+7
prompt_assignment_next:
    lodsb
    mov byte ptr [di],al
    inc di
    test al,al
    jnz prompt_assignment_next
    mov word ptr [environment_assignment],offset prompt_assignment
    mov word ptr [environment_equals],offset prompt_assignment+6
    mov word ptr [environment_name_length],6
    mov byte ptr [environment_force_empty],0
    call environment_assign_ready
prompt_builtin_done:
    pop es
    popa
    clc
    ret

prompt_render:
    pusha
    push ds
    push es
    pushf
prompt_hook_poll:
    mov ax,0x4a10
    mov bx,0
    int 0x2f
    cmp ax,0xbabe
    jne prompt_hook_done
    cmp cx,0
    je prompt_hook_done
    mov ax,0x4a10
    mov bx,1
    int 0x2f
    jmp prompt_hook_poll
prompt_hook_done:
    popf
    call prompt_find
    jc prompt_default
    cmp byte ptr es:[si],0
    je prompt_default
prompt_render_next:
    cmp si,0x8000
    jae prompt_render_done
    mov al,byte ptr es:[si]
    inc si
    test al,al
    jz prompt_render_done
    cmp al,'$'
    je prompt_selector
    call prompt_emit
    jmp prompt_render_next
prompt_selector:
    mov al,byte ptr es:[si]
    inc si
    test al,al
    jz prompt_render_done
    call uppercase
    pusha
    push es
    call prompt_dispatch
    pop es
    popa
    jmp prompt_render_next
prompt_default:
    call prompt_path
    mov al,'>'
    call prompt_emit
prompt_render_done:
    pop es
    pop ds
    popa
    ret
prompt_find:
    mov ax,word ptr [0x2c]
    test ax,ax
    jz prompt_not_found
    mov es,ax
    xor bx,bx
prompt_find_next:
    cmp bx,0x7ff8
    jae prompt_not_found
    cmp byte ptr es:[bx],0
    je prompt_not_found
    cmp dword ptr es:[bx],0x4d4f5250
    jne prompt_find_skip
    cmp word ptr es:[bx+4],0x5450
    jne prompt_find_skip
    cmp byte ptr es:[bx+6],'='
    jne prompt_find_skip
    lea si,[bx+7]
    clc
    ret
prompt_find_skip:
    cmp bx,0x8000
    jae prompt_not_found
    cmp byte ptr es:[bx],0
    je prompt_find_advance
    inc bx
    jmp prompt_find_skip
prompt_find_advance:
    inc bx
    jmp prompt_find_next
prompt_not_found:
    stc
    ret
prompt_dispatch:
    cmp al,'B'
    jne prompt_not_b
    mov al,'|'
    jmp prompt_emit
prompt_not_b:
    cmp al,'G'
    jne prompt_not_g
    mov al,'>'
    jmp prompt_emit
prompt_not_g:
    cmp al,'L'
    jne prompt_not_l
    mov al,'<'
    jmp prompt_emit
prompt_not_l:
    cmp al,'Q'
    jne prompt_not_q
    mov al,'='
    jmp prompt_emit
prompt_not_q:
    cmp al,'E'
    jne prompt_not_e
    mov al,27
    jmp prompt_emit
prompt_not_e:
    cmp al,'$'
    je prompt_emit
    cmp al,'H'
    je prompt_backspace
    cmp al,'_'
    je prompt_newline
    cmp al,'N'
    je prompt_drive
    cmp al,'P'
    je prompt_path
    cmp al,'D'
    je prompt_date
    cmp al,'T'
    je prompt_time
    cmp al,'V'
    je prompt_version
    ret
prompt_backspace:
    mov al,8
    call prompt_emit
    mov al,' '
    call prompt_emit
    mov al,8
    jmp prompt_emit
prompt_newline:
    mov al,13
    call prompt_emit
    mov al,10
    jmp prompt_emit
prompt_drive:
    mov ah,0x19
    int 0x21
    add al,'A'
    jmp prompt_emit
prompt_path:
    xor dl,dl
    mov si,offset cwd_text+3
    mov ah,0x47
    int 0x21
    jc prompt_path_done
    call prompt_drive
    mov al,':'
    call prompt_emit
    mov al,'\\'
    call prompt_emit
    mov si,offset cwd_text+3
    jmp prompt_string
prompt_path_done:
    ret
prompt_date:
    mov ah,0x2a
    int 0x21
    mov word ptr [prompt_year],cx
    mov word ptr [prompt_month_day],dx
    movzx bx,al
    shl bx,2
    lea si,[bx+prompt_weekdays]
    call prompt_string
    mov al,' '
    call prompt_emit
    mov al,byte ptr [prompt_month_day+1]
    call prompt_two_digits
    mov al,'-'
    call prompt_emit
    mov al,byte ptr [prompt_month_day]
    call prompt_two_digits
    mov al,'-'
    call prompt_emit
    mov ax,word ptr [prompt_year]
    jmp prompt_decimal_word
prompt_time:
    mov ah,0x2c
    int 0x21
    mov word ptr [prompt_hour_minute],cx
    mov word ptr [prompt_second_hundredth],dx
    cmp ch,10
    jae prompt_time_hour
    mov al,' '
    call prompt_emit
prompt_time_hour:
    movzx ax,byte ptr [prompt_hour_minute+1]
    call prompt_decimal_word
    mov al,':'
    call prompt_emit
    mov al,byte ptr [prompt_hour_minute]
    call prompt_two_digits
    mov al,':'
    call prompt_emit
    mov al,byte ptr [prompt_second_hundredth+1]
    call prompt_two_digits
    mov al,'.'
    call prompt_emit
    mov al,byte ptr [prompt_second_hundredth]
    jmp prompt_two_digits
prompt_version:
    mov si,offset prompt_version_text
    call prompt_string
    mov ah,0x30
    int 0x21
    push ax
    xor ah,ah
    call prompt_decimal_word
    mov al,'.'
    call prompt_emit
    pop ax
    mov al,ah
    xor ah,ah
    jmp prompt_decimal_word
prompt_string:
    lodsb
    test al,al
    jz prompt_string_done
    call prompt_emit
    jmp prompt_string
prompt_string_done:
    ret
prompt_two_digits:
    xor ah,ah
    mov bl,10
    div bl
    push ax
    add al,'0'
    call prompt_emit
    pop ax
    mov al,ah
    add al,'0'
    jmp prompt_emit
prompt_decimal_word:
    pusha
    mov bx,10
    xor cx,cx
prompt_decimal_divide:
    xor dx,dx
    div bx
    push dx
    inc cx
    test ax,ax
    jnz prompt_decimal_divide
prompt_decimal_emit:
    pop ax
    add al,'0'
    call prompt_emit
    loop prompt_decimal_emit
    popa
    ret
prompt_emit:
    push ax
    push dx
    mov dl,al
    mov ah,2
    int 0x21
    pop dx
    pop ax
    ret
prompt_year: .word 0
prompt_month_day: .word 0
prompt_hour_minute: .word 0
prompt_second_hundredth: .word 0
prompt_weekdays: .asciz "Sun","Mon","Tue","Wed","Thu","Fri","Sat"
prompt_version_text: .asciz "PC DOS Version "
prompt_assignment: .ascii "PROMPT="
    .space 128
prompt_help: .asciz "Changes the PC DOS command prompt.\r\n\r\nPROMPT [text]\r\n\r\n  text    Specifies a new command prompt.\r\n\r\nPrompt can be made up of normal characters and the following special codes:\r\n\r\n  $Q   = (equal sign)\r\n  $$   $ (dollar sign)\r\n  $T   Current time\r\n  $D   Current date\r\n  $P   Current drive and path\r\n  $V   PC DOS version number\r\n  $N   Current drive\r\n  $G   > (greater-than sign)\r\n  $L   < (less-than sign)\r\n  $B   | (pipe)\r\n  $H   Backspace (erases previous character)\r\n  $E   Escape code (ASCII code 27)\r\n  $_   Carriage return and linefeed\r\n\r\nType PROMPT without parameters to reset the prompt to the default setting.\r\n"

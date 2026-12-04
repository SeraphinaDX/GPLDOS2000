# SPDX-License-Identifier: GPL-3.0-only
# Original bounded batch reader. CR separates lines; a following LF is skipped.
builtin_rem:
    clc
    ret
# Preserve the caller's input independently of recursive command parsing.
# Echo/environment changes belong to the shell and deliberately survive CALL.
builtin_call:
    cmp byte ptr [call_depth],8
    jae call_too_deep
    inc byte ptr [call_depth]
    mov si,word ptr [arguments]
    cmp byte ptr [si],0
    je call_empty
    mov di,offset line
call_copy_line:
    lodsb
    stosb
    test al,al
    jnz call_copy_line
    call shell_redirect_cleanup
    mov word ptr [shell_saved_in],0xffff
    mov word ptr [shell_saved_out],0xffff
    push word ptr [shell_saved_in]
    push word ptr [shell_saved_out]
    push bp
    push 0
    sub sp,batch_context_end-batch_context
    mov bp,sp
    mov di,bp
    mov si,offset batch_context
    mov cx,batch_context_end-batch_context
    rep movsb
    mov word ptr [call_frame],bp
    mov byte ptr [call_pending],1
    call command_execute
    cmp byte ptr [bp+batch_context_end-batch_context],0
    je call_preserve_reader
    mov si,bp
    mov di,offset batch_context
    mov cx,batch_context_end-batch_context
    rep movsb
    jmp call_restore_stack
call_preserve_reader:
    # CALL SHIFT/GOTO affect this reader. Restore only recursive CALL metadata.
    mov ax,word ptr [bp+call_frame-batch_context]
    mov word ptr [call_frame],ax
    mov al,byte ptr [bp+call_pending-batch_context]
    mov byte ptr [call_pending],al
call_restore_stack:
    add sp,batch_context_end-batch_context+2
    pop bp
    pop word ptr [shell_saved_out]
    pop word ptr [shell_saved_in]
call_done:
    dec byte ptr [call_depth]
    clc
    ret
call_empty:
    jmp call_done
call_too_deep:
    mov dx,offset call_depth_text
    call directory_print_error
    clc
    ret
# GOTO rewinds the active input; label scans reuse the normal CR/EOF reader.
# PC DOS uses an eight-character, case-insensitive name and ignores extra args.
builtin_goto:
    cmp byte ptr [batch_active],0
    je goto_done
    mov si,word ptr [arguments]
    cmp byte ptr [si],':'
    jne goto_name_start
    inc si
goto_name_start:
    call skip_space
    mov di,offset goto_name
    xor cx,cx
goto_name_copy:
    lodsb
    cmp al,' '
    jbe goto_name_ready
    cmp cx,8
    jae goto_name_ready
    cmp al,'a'
    jb goto_name_store
    cmp al,'z'
    ja goto_name_store
    sub al,32
goto_name_store:
    stosb
    inc cx
    jmp goto_name_copy
goto_name_ready:
    mov byte ptr [goto_length],cl
    mov byte ptr [goto_scanning],1
    mov bx,word ptr [batch_handle]
    xor cx,cx
    xor dx,dx
    mov ax,0x4200
    int 0x21
    jc goto_seek_error
    mov byte ptr [batch_eof],0
    mov byte ptr [batch_skip_lf],0
    mov byte ptr [batch_unterminated],0
    mov byte ptr [batch_final_newline],0
goto_done:
    clc
    ret
goto_seek_error:
    mov byte ptr [batch_eof],1
    jmp goto_done
goto_check_label:
    cmp byte ptr [si],':'
    jne goto_done
    inc si
    call skip_space
    mov di,offset goto_name
    xor cx,cx
    mov cl,byte ptr [goto_length]
    jcxz goto_done
goto_compare:
    lodsb
    cmp al,'a'
    jb goto_compare_byte
    cmp al,'z'
    ja goto_compare_byte
    sub al,32
goto_compare_byte:
    cmp al,byte ptr [di]
    jne goto_done
    inc di
    loop goto_compare
    cmp byte ptr [goto_length],8
    jae goto_found
    cmp byte ptr [si],' '
    ja goto_done
goto_found:
    mov byte ptr [goto_scanning],0
    jmp goto_done
command_batch_is_name:
    mov si,offset exec_filename
batch_name_end:
    lodsb
    test al,al
    jnz batch_name_end
    cmp si,offset exec_filename+5
    jb batch_not_name
    mov ax,word ptr [si-5]
    or ax,0x2000
    cmp ax,0x622e
    jne batch_not_name
    mov ax,word ptr [si-3]
    or ax,0x2020
    cmp ax,0x7461
    jne batch_not_name
    stc
    ret
batch_not_name:
    clc
    ret
command_batch_open:
    mov dx,offset exec_filename
    mov ax,0x3d00
    int 0x21
    jc batch_open_done
    push ax
    cmp byte ptr [call_pending],0
    je batch_open_replace
    mov bx,word ptr [call_frame]
    mov byte ptr [bx+batch_context_end-batch_context],1
    mov byte ptr [call_pending],0
    jmp batch_open_store
batch_open_replace:
    cmp byte ptr [batch_active],0
    je batch_open_store
    mov bx,word ptr [batch_handle]
    mov ah,0x3e
    int 0x21
batch_open_store:
    pop ax
    mov word ptr [batch_handle],ax
    call batch_arguments_build
    mov byte ptr [batch_active],1
    mov byte ptr [goto_scanning],0
    mov byte ptr [batch_eof],0
    mov byte ptr [batch_skip_lf],0
    mov byte ptr [batch_final_newline],0
    mov byte ptr [batch_unterminated],0
    mov byte ptr [shell_batch_started],1
    clc
batch_open_done:
    ret
command_batch_run:
    inc byte ptr [batch_runners]
    cmp byte ptr [batch_runners],8
    ja batch_read_error
batch_next_line:
    cmp byte ptr [batch_active],0
    je batch_run_done
    cmp byte ptr [batch_eof],0
    jne batch_finish
    mov di,offset line
    xor cx,cx
    mov byte ptr [batch_overflow],0
batch_read_byte:
    mov bx,word ptr [batch_handle]
    mov dx,offset batch_byte
    push cx
    mov cx,1
    mov ah,0x3f
    int 0x21
    pop cx
    jc batch_read_error
    test ax,ax
    jz batch_end_input
    mov al,byte ptr [batch_byte]
    cmp byte ptr [batch_skip_lf],0
    je batch_read_character
    mov byte ptr [batch_skip_lf],0
    cmp al,10
    je batch_read_byte
batch_read_character:
    cmp al,0x1a
    je batch_end_input
    cmp al,13
    je batch_cr
    mov byte ptr [batch_last_byte],al
    cmp cx,127
    jae batch_line_overflow
    mov byte ptr [di],al
    inc di
    inc cx
    jmp batch_read_byte
batch_line_overflow:
    mov byte ptr [batch_overflow],1
    jmp batch_read_byte
batch_cr:
    mov byte ptr [batch_skip_lf],1
    jmp batch_line_ready
batch_end_input:
    mov byte ptr [batch_eof],1
    test cx,cx
    jz batch_finish
    mov byte ptr [batch_unterminated],1
    cmp byte ptr [batch_last_byte],10
    je batch_line_ready
    mov byte ptr [batch_final_newline],1
batch_line_ready:
    mov byte ptr [di],0
    cmp byte ptr [batch_overflow],0
    jne batch_long_line
    test cx,cx
    jz batch_next_line
    mov si,offset line
    call skip_space
    cmp byte ptr [goto_scanning],0
    je batch_not_scanning
    call goto_check_label
    jmp batch_next_line
batch_not_scanning:
    call batch_expand
    jc batch_long_line
    mov si,offset line
    call skip_space
    cmp byte ptr [si],':'
    je batch_next_line
    cmp byte ptr [si],'@'
    jne batch_maybe_echo
    mov di,si
    inc si
batch_remove_at:
    lodsb
    mov byte ptr [di],al
    inc di
    test al,al
    jnz batch_remove_at
    jmp batch_execute_line
batch_maybe_echo:
    cmp byte ptr [echo_enabled],0
    je batch_execute_line
    call batch_echo_prompt
    mov dx,offset line
    call print
    mov dx,offset newline
    call print
batch_execute_line:
    call command_execute
    cmp byte ptr [quit],0
    jne batch_finish
    jmp batch_next_line
batch_long_line:
    mov dx,offset batch_long_text
    call directory_print_error
    jmp batch_next_line
batch_read_error:
    mov dx,offset batch_error_text
    call directory_print_error
    jmp batch_close
batch_finish:
    cmp byte ptr [goto_scanning],0
    je batch_finish_normal
    mov byte ptr [goto_scanning],0
    mov dx,offset goto_missing_text
    call directory_print_error
    jmp batch_close
batch_finish_normal:
    cmp byte ptr [batch_final_newline],0
    je batch_finish_echo
    mov dx,offset newline
    call print
batch_finish_echo:
    cmp byte ptr [batch_unterminated],0
    jne batch_close
    cmp byte ptr [echo_enabled],0
    je batch_close
    call batch_echo_prompt
    mov dx,offset newline
    call print
batch_close:
    cmp byte ptr [batch_active],0
    je batch_run_done
    mov bx,word ptr [batch_handle]
    mov ah,0x3e
    int 0x21
    mov byte ptr [batch_active],0
batch_run_done:
    dec byte ptr [batch_runners]
    clc
    ret
batch_echo_prompt:
    mov dx,offset newline
    call print
    mov ah,0x19
    int 0x21
    add al,'A'
    mov byte ptr [cwd_text],al
    xor dl,dl
    mov si,offset cwd_text+3
    mov ah,0x47
    int 0x21
    mov dx,offset cwd_text
    call print
    mov dx,offset batch_greater
    call print
    ret
command_autoexec:
    cmp byte ptr [permanent],0
    je batch_autoexec_done
    # PC DOS runs AUTOEXEC for secondary /P shells too. The permanent
    # option controls startup; the parent's PSP ancestry does not.
    push cs
    pop es
    mov si,offset batch_autoexec_name
    mov di,offset exec_filename
    mov cx,14
    rep movsb
    call command_batch_open
    jc batch_autoexec_done
    call command_batch_run
batch_autoexec_done:
    ret
shell_batch_started: .byte 0
batch_context:
batch_active: .byte 0
batch_handle: .word 0
batch_eof: .byte 0
batch_skip_lf: .byte 0
batch_unterminated: .byte 0
batch_final_newline: .byte 0
batch_last_byte: .byte 0
batch_overflow: .byte 0
    .byte 0
batch_argument_shift: .word 0
call_frame: .word 0
call_pending: .byte 0
    .byte 0
batch_argument_count: .word 0
batch_argument_zero: .space 64
batch_argument_text: .space 128
batch_argument_vector: .space 130
batch_context_end:
batch_runners: .byte 0
batch_byte: .byte 0
batch_greater: .asciz ">"
batch_autoexec_name: .asciz "\\AUTOEXEC.BAT"
batch_long_text: .asciz "Batch command line too long\r\n"
batch_error_text: .asciz "Cannot read batch file\r\n"
call_depth: .byte 0
call_depth_text: .asciz "Batch CALL nesting too deep\r\n"
goto_scanning: .byte 0
goto_length: .byte 0
goto_name: .space 8
goto_missing_text: .asciz "Label not found\r\n"

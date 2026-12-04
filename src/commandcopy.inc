# SPDX-License-Identifier: GPL-3.0-only
# Original COPY implementation. Public DOS handles and searches own all I/O.
builtin_copy:
    push bp
    push es
    push cs
    pop es
    mov word ptr [copy_output],0xffff
    mov word ptr [copy_input],0xffff
    mov word ptr [copy_sources],0
    mov word ptr [copy_unjoined_names],0
    mov word ptr [copy_source_cut],0
    mov word ptr [copy_index],0
    mov word ptr [copy_count],0
    mov word ptr [copy_destination],0
    mov word ptr [copy_last_mode],0
    mov byte ptr [copy_mode],0
    mov byte ptr [copy_prefix_mode],0
    mov byte ptr [copy_destination_mode],0
    mov byte ptr [copy_join],0
    mov byte ptr [copy_concat],0
    mov byte ptr [copy_verify],0
    mov byte ptr [copy_have_output],0
    mov byte ptr [copy_state_saved],0
    mov byte ptr [copy_suppress_count],0
    mov byte ptr [copy_lost_source],0
    mov byte ptr [copy_no_prompt],0
    cmp byte ptr [single_command],0
    jne copy_default_yes
    cmp byte ptr [batch_active],0
    je copy_environment
copy_default_yes:
    mov byte ptr [copy_no_prompt],1
copy_environment:
    call copy_environment_policy
    mov si,word ptr [arguments]
copy_help_scan:
    lodsb
    test al,al
    jz copy_parse_start
    cmp al,'/'
    jne copy_help_scan
    cmp byte ptr [si],'?'
    jne copy_help_scan
    mov dx,offset copy_help
    call print
    jmp copy_return
copy_parse_start:
    mov si,word ptr [arguments]
    mov di,offset copy_tokens
copy_parse:
    call skip_space
    mov al,byte ptr [si]
    test al,al
    jz copy_parsed
    cmp al,','
    je copy_separator
    cmp al,';'
    je copy_separator
    cmp al,'='
    je copy_separator
    cmp al,'+'
    je copy_plus
    mov word ptr [copy_detail],si
    cmp al,'/'
    je copy_option
    mov word ptr [copy_token_start],di
copy_token_loop:
    lodsb
    test al,al
    jz copy_token_end
    cmp al,' '
    je copy_token_end
    cmp al,9
    je copy_token_end
    cmp al,','
    je copy_token_end
    cmp al,';'
    je copy_token_end
    cmp al,'='
    je copy_token_end
    cmp al,'+'
    je copy_token_end
    cmp al,'/'
    je copy_token_end
    cmp al,':'
    jne copy_token_character
    mov bx,word ptr [copy_token_start]
    inc bx
    cmp di,bx
    jne copy_token_terminate
copy_token_character:
    cmp di,offset copy_tokens+126
    jae copy_extra
    call uppercase
    stosb
    jmp copy_token_loop
copy_token_end:
    dec si
copy_token_terminate:
    xor al,al
    stosb
copy_add_source:
    mov bx,word ptr [copy_sources]
    cmp bx,64
    jae copy_extra
    cmp byte ptr [copy_join],0
    jne copy_store_source
    inc word ptr [copy_unjoined_names]
    cmp word ptr [copy_unjoined_names],2
    ja copy_extra
    test bx,bx
    jz copy_store_source
    cmp word ptr [copy_source_cut],0
    jne copy_store_source
    mov word ptr [copy_source_cut],bx
copy_store_source:
    mov al,byte ptr [copy_mode]
    mov byte ptr [copy_source_modes+bx],al
    lea ax,[bx+copy_source_modes]
    mov word ptr [copy_last_mode],ax
    shl bx,1
    mov ax,word ptr [copy_token_start]
    mov word ptr [copy_source_names+bx],ax
    inc word ptr [copy_sources]
    mov byte ptr [copy_join],0
    jmp copy_parse
copy_separator:
    cmp word ptr [si],0x2c2c
    je copy_extra
    inc si
    jmp copy_parse
copy_plus:
    mov byte ptr [copy_join],1
    mov byte ptr [copy_concat],1
    inc si
    jmp copy_parse
copy_option:
    inc si
    lodsb
    call uppercase
    cmp al,'A'
    je copy_ascii
    cmp al,'B'
    je copy_binary
    cmp al,'V'
    je copy_option_verify
    cmp al,'Y'
    je copy_option_yes
    cmp al,'-'
    jne copy_bad_switch
    lodsb
    call uppercase
    cmp al,'Y'
    jne copy_bad_switch
    mov byte ptr [copy_no_prompt],0
    jmp copy_option_end
copy_option_yes:
    mov byte ptr [copy_no_prompt],1
    jmp copy_option_end
copy_option_verify:
    mov byte ptr [copy_verify],1
    jmp copy_option_end
copy_ascii:
    mov al,1
    jmp copy_option_mode
copy_binary:
    mov al,2
copy_option_mode:
    cmp byte ptr [copy_join],0
    jne copy_extra
    mov byte ptr [copy_mode],al
    cmp word ptr [copy_sources],0
    jne copy_operand_mode
    mov byte ptr [copy_prefix_mode],al
copy_operand_mode:
    mov bx,word ptr [copy_last_mode]
    test bx,bx
    jz copy_option_end
    mov byte ptr [bx],al
copy_option_end:
    mov al,byte ptr [si]
    test al,al
    jz copy_parse
    cmp al,' '
    je copy_parse
    cmp al,9
    je copy_parse
    cmp al,'/'
    je copy_parse
    cmp al,'+'
    je copy_parse
    # A recognized option consumes its own letters; remaining text is another
    # operand, which can produce the ordinary extra-parameter diagnostic.
    jmp copy_parse
copy_parsed:
    cmp word ptr [copy_sources],0
    je copy_missing
    cmp word ptr [copy_unjoined_names],0
    je copy_missing
    cmp word ptr [copy_unjoined_names],2
    jne copy_select_sources
    mov bx,word ptr [copy_sources]
    dec bx
    mov al,byte ptr [copy_source_modes+bx]
    mov byte ptr [copy_destination_mode],al
    shl bx,1
    mov ax,word ptr [copy_source_names+bx]
    mov word ptr [copy_destination],ax
copy_select_sources:
    mov ax,word ptr [copy_source_cut]
    test ax,ax
    jz copy_save_state
    mov word ptr [copy_sources],ax
copy_save_state:
    mov ax,0x2f00
    int 0x21
    mov word ptr [copy_old_dta],bx
    mov word ptr [copy_old_dta+2],es
    push cs
    pop es
    mov ah,0x54
    int 0x21
    mov byte ptr [copy_old_verify],al
    mov byte ptr [copy_state_saved],1
    cmp byte ptr [copy_verify],0
    je copy_destination_setup
    mov ax,0x2e01
    int 0x21
copy_destination_setup:
    cmp byte ptr [copy_concat],0
    je copy_select_destination
    cmp word ptr [copy_source_cut],0
    jne copy_select_destination
    cmp word ptr [copy_sources],1
    je copy_self_error
copy_select_destination:
    mov si,word ptr [copy_destination]
    test si,si
    jnz copy_destination_given
    cmp byte ptr [copy_concat],0
    jne copy_destination_first
    mov si,offset copy_current_directory
    jmp copy_destination_given
copy_destination_first:
    mov si,word ptr [copy_source_names]
copy_destination_given:
    mov dx,si
    mov word ptr [copy_destination_raw],si
    mov byte ptr [copy_destination_directory],0
    mov ax,0x4300
    int 0x21
    jnc copy_destination_attributes
    mov si,word ptr [copy_destination_raw]
copy_destination_tail:
    lodsb
    test al,al
    jnz copy_destination_tail
    cmp byte ptr [si-2],'\\'
    jne copy_destination_resolve
    mov dx,offset copy_invalid_directory
    call directory_print_error
    jmp copy_path_failed
copy_destination_attributes:
    test cx,16
    jz copy_destination_resolve
    mov byte ptr [copy_destination_directory],1
copy_destination_resolve:
    mov si,word ptr [copy_destination_raw]
    mov di,offset dir_argument
    call copy_string
    call dir_resolve
    jc copy_path_failed
    call copy_validate_parent
    jc copy_path_failed
    mov si,offset dir_path
    mov di,offset copy_destination_path
    call copy_string
    mov si,offset dir_mask
    mov di,offset copy_destination_mask
    call copy_string
    mov di,offset copy_destination_fcb
    mov cx,37
    xor al,al
    rep stosb
    mov si,offset copy_destination_mask
    mov di,offset copy_destination_fcb
    mov ax,0x2901
    int 0x21
    mov byte ptr [copy_destination_wild],al
    cmp byte ptr [copy_destination_directory],0
    jne copy_modes_ready
    cmp byte ptr [copy_destination_wild],1
    je copy_modes_ready
    xor bx,bx
copy_wild_concat:
    cmp bx,word ptr [copy_sources]
    jae copy_modes_ready
    push bx
    shl bx,1
    mov si,word ptr [copy_source_names+bx]
copy_wild_scan:
    lodsb
    test al,al
    jz copy_wild_next
    cmp al,'*'
    je copy_wild_found
    cmp al,'?'
    jne copy_wild_scan
copy_wild_found:
    mov byte ptr [copy_concat],1
copy_wild_next:
    pop bx
    inc bx
    jmp copy_wild_concat
copy_modes_ready:
    mov byte ptr [copy_default_mode],2
    cmp byte ptr [copy_concat],0
    je copy_source_group
    mov byte ptr [copy_default_mode],1
copy_source_group:
    mov bx,word ptr [copy_index]
    cmp bx,word ptr [copy_sources]
    jae copy_finish
    mov al,byte ptr [copy_source_modes+bx]
    test al,al
    jnz copy_source_mode_ready
    mov al,byte ptr [copy_default_mode]
copy_source_mode_ready:
    mov byte ptr [copy_read_mode],al
    shl bx,1
    mov si,word ptr [copy_source_names+bx]
    mov word ptr [copy_current_source],si
    mov dx,si
    mov byte ptr [copy_source_directory],0
    mov ax,0x4300
    int 0x21
    jc copy_source_resolve
    test cx,16
    jz copy_source_resolve
    mov byte ptr [copy_source_directory],1
copy_source_resolve:
    mov si,word ptr [copy_current_source]
    mov di,offset dir_argument
    call copy_string
    call dir_resolve
    jc copy_path_failed
    call copy_validate_parent
    jc copy_path_failed
    mov si,offset dir_path
    mov di,offset copy_source_path
    call copy_string
    mov si,offset dir_path
    mov di,offset copy_find_path
    call copy_join_path
    mov si,offset dir_mask
    call copy_string
    mov dx,offset copy_dta
    mov ah,0x1a
    int 0x21
    mov byte ptr [copy_source_found],0
    mov dx,offset copy_find_path
    xor cx,cx
    mov ah,0x4e
    int 0x21
    jc copy_group_done
copy_match:
    mov byte ptr [copy_source_found],1
    test byte ptr [copy_dta+21],0x18
    jnz copy_next_match
copy_match_file:
    mov byte ptr [copy_lost_source],0
    mov byte ptr [copy_was_prompted],0
    mov byte ptr [copy_source_listed],0
    mov ax,word ptr [copy_dta+22]
    mov word ptr [copy_time],ax
    mov ax,word ptr [copy_dta+24]
    mov word ptr [copy_date],ax
    mov si,offset copy_source_path
    mov di,offset copy_source_full
    call copy_join_path
    mov si,offset copy_dta+30
    call copy_string
    cmp byte ptr [copy_concat],0
    je copy_explicit_target
    cmp word ptr [copy_destination],0
    jne copy_explicit_target
    cmp byte ptr [copy_have_output],0
    jne copy_implicit_target_ready
    mov si,offset copy_source_full
    mov di,offset copy_implicit_target
    call copy_string
copy_implicit_target_ready:
    mov si,offset copy_implicit_target
    mov di,offset copy_target_full
    call copy_string
    jmp copy_target_ready_name
copy_explicit_target:
    call copy_target_name
copy_target_ready_name:
    mov byte ptr [copy_inplace],0
    mov si,offset copy_source_full
    mov di,offset copy_target_full
copy_same_compare:
    lodsb
    cmp al,byte ptr [di]
    jne copy_not_same
    inc di
    test al,al
    jnz copy_same_compare
    cmp byte ptr [copy_concat],0
    je copy_self_error
    cmp byte ptr [copy_have_output],0
    jne copy_later_destination
    mov byte ptr [copy_inplace],1
    jmp copy_not_same
copy_later_destination:
    mov byte ptr [copy_lost_source],1
    mov dx,offset copy_dta+30
    call print
    mov dx,offset newline
    call print
    call copy_report_lost
    jmp copy_next_match
copy_not_same:
    cmp word ptr [copy_output],0xffff
    jne copy_open_source
    cmp byte ptr [copy_inplace],0
    jne copy_open_source
    mov dx,offset copy_target_full
    mov ax,0x4300
    int 0x21
    jc copy_open_source
    test cx,7
    jnz copy_destination_denied
    cmp byte ptr [copy_no_prompt],0
    jne copy_open_source
    call copy_overwrite_question
    mov byte ptr [copy_was_prompted],1
    jc copy_next_match
copy_open_source:
    cmp byte ptr [copy_inplace],0
    je copy_open_source_handle
    mov dx,offset copy_dta+30
    call print
    mov dx,offset newline
    call print
    mov byte ptr [copy_source_listed],1
copy_open_source_handle:
    mov dx,offset copy_source_full
    mov ax,0x3d00
    int 0x21
    jc copy_runtime_error
    mov word ptr [copy_input],ax
    cmp word ptr [copy_output],0xffff
    jne copy_transfer_start
    mov dx,offset copy_target_full
    cmp byte ptr [copy_inplace],0
    je copy_create_target
    mov ax,0x3d02
    int 0x21
    jmp copy_target_opened
copy_create_target:
    xor cx,cx
    mov ah,0x3c
    int 0x21
copy_target_opened:
    jnc copy_target_ready
    jmp copy_runtime_error
copy_target_ready:
    mov word ptr [copy_output],ax
    mov dword ptr [copy_output_bytes],0
    mov byte ptr [copy_have_output],1
copy_transfer_start:
    cmp byte ptr [copy_concat],0
    jne copy_print_source
    mov si,word ptr [copy_current_source]
copy_list_scan:
    lodsb
    test al,al
    jz copy_transfer
    cmp al,'*'
    je copy_print_source
    cmp al,'?'
    jne copy_list_scan
copy_print_source:
    cmp byte ptr [copy_was_prompted],0
    jne copy_transfer
    cmp byte ptr [copy_source_listed],0
    jne copy_transfer
    mov dx,offset copy_dta+30
    call print
    mov dx,offset newline
    call print
copy_transfer:
    mov dword ptr [copy_kept],0
copy_read:
    mov bx,word ptr [copy_input]
    mov dx,offset type_buffer
    mov cx,512
    mov ah,0x3f
    int 0x21
    jc copy_runtime_error
    test ax,ax
    jz copy_read_done
    mov cx,ax
    mov byte ptr [copy_text_end],0
    cmp byte ptr [copy_read_mode],1
    jne copy_chunk
    mov si,offset type_buffer
    xor dx,dx
copy_text_scan:
    lodsb
    cmp al,0x1a
    je copy_text_eof
    inc dx
    loop copy_text_scan
    mov cx,dx
    jmp copy_chunk
copy_text_eof:
    mov cx,dx
    mov byte ptr [copy_text_end],1
copy_chunk:
    movzx eax,cx
    add dword ptr [copy_kept],eax
    cmp byte ptr [copy_inplace],0
    jne copy_chunk_done
    jcxz copy_chunk_done
    mov dx,offset type_buffer
    mov bx,word ptr [copy_output]
    mov word ptr [copy_requested],cx
    mov ah,0x40
    int 0x21
    jc copy_runtime_error
    cmp ax,word ptr [copy_requested]
    jne copy_disk_full
    movzx eax,ax
    add dword ptr [copy_output_bytes],eax
copy_chunk_done:
    cmp byte ptr [copy_text_end],0
    je copy_read
copy_read_done:
    call copy_close_input
    cmp byte ptr [copy_inplace],0
    je copy_file_read
    mov eax,dword ptr [copy_kept]
    mov dword ptr [copy_output_bytes],eax
    mov bx,word ptr [copy_output]
    mov dx,word ptr [copy_kept]
    mov cx,word ptr [copy_kept+2]
    mov ax,0x4200
    int 0x21
    jc copy_runtime_error
    xor cx,cx
    mov ah,0x40
    int 0x21
    jc copy_runtime_error
copy_file_read:
    cmp byte ptr [copy_concat],0
    jne copy_next_match
    call copy_end_output
    jc copy_runtime_error
copy_next_match:
    mov ah,0x4f
    int 0x21
    jnc copy_match
copy_group_done:
    cmp byte ptr [copy_source_found],0
    jne copy_group_next
    cmp word ptr [copy_sources],1
    ja copy_group_next
    mov dx,offset copy_not_found
    call directory_print_error
    mov dx,word ptr [copy_current_source]
    call directory_print_error
    cmp byte ptr [copy_source_directory],0
    je copy_not_found_end
    mov dx,offset copy_all_mask
    call directory_print_error
copy_not_found_end:
    mov dx,offset newline
    call directory_print_error
copy_group_next:
    inc word ptr [copy_index]
    jmp copy_source_group
copy_self_error:
    mov dx,offset copy_self_text
    call directory_print_error
    jmp copy_finish
copy_disk_full:
    mov dx,offset copy_space_text
    call directory_print_error
    jmp copy_finish
copy_runtime_error:
    push ax
    xor bx,bx
    mov ax,0x5900
    int 0x21
    cmp ax,83
    je copy_critical_error
    pop ax
    cmp ax,5
    je copy_destination_denied
    call erase_report_error
    jmp copy_finish
copy_critical_error:
    pop ax
    mov dx,offset copy_critical_text
    call directory_print_error
    mov dx,offset copy_target_full
    cmp word ptr [copy_destination],0
    je copy_critical_name
    cmp byte ptr [copy_destination_directory],0
    jne copy_critical_name
    cmp byte ptr [copy_destination_wild],0
    jne copy_critical_name
    mov dx,word ptr [copy_destination_raw]
copy_critical_name:
    call directory_print_error
    mov dx,offset newline
    call directory_print_error
    jmp copy_finish
copy_path_failed:
    mov byte ptr [copy_suppress_count],1
    jmp copy_finish
copy_destination_denied:
    mov dx,offset copy_denied_text
    call directory_print_error
    mov dx,offset copy_target_full+3
    call directory_print_error
    mov dx,offset newline
    call directory_print_error
copy_finish:
    call copy_close_input
    cmp word ptr [copy_output],0xffff
    je copy_restore_state
    call copy_end_output
copy_restore_state:
    cmp byte ptr [copy_state_saved],0
    je copy_return
    mov al,byte ptr [copy_old_verify]
    mov ah,0x2e
    int 0x21
    push ds
    lds dx,dword ptr [copy_old_dta]
    mov ah,0x1a
    int 0x21
    pop ds
    push cs
    pop es
    cmp byte ptr [copy_suppress_count],0
    jne copy_return
    mov di,offset dir_row
    movzx eax,word ptr [copy_count]
    mov cx,9
    call dir_number
    mov si,offset copy_count_text
    call dir_append_string
    mov byte ptr [di],0
    mov dx,offset dir_row
    call print
copy_return:
    pop es
    pop bp
    clc
    ret
copy_missing:
    mov dx,offset directory_missing_text
    jmp copy_parse_error
copy_extra:
    mov dx,offset copy_extra_text
    jmp copy_parse_error
copy_bad_switch:
    mov dx,offset erase_switch_text
    call directory_print_error
    mov si,word ptr [copy_detail]
    mov di,offset copy_error_token
    cmp word ptr [si],0x2f2f
    jne copy_bad_switch_copy
    mov ax,0x2f2f
    stosw
    jmp copy_bad_switch_end
copy_bad_switch_copy:
    lodsb
    test al,al
    jz copy_bad_switch_end
    cmp al,' '
    je copy_bad_switch_end
    cmp al,9
    je copy_bad_switch_end
    stosb
    jmp copy_bad_switch_copy
copy_bad_switch_end:
    mov byte ptr [di],0
    mov dx,offset copy_error_token
    call directory_print_error
    mov dx,offset newline
copy_parse_error:
    call directory_print_error
    jmp copy_return

copy_close_input:
    mov bx,word ptr [copy_input]
    cmp bx,0xffff
    je copy_close_input_done
    mov word ptr [copy_input],0xffff
    mov ah,0x3e
    int 0x21
copy_close_input_done:
    ret
copy_validate_parent:
    mov dx,offset dir_path
    mov ax,0x4300
    int 0x21
    jc copy_parent_error
    test cx,16
    jz copy_parent_invalid
    clc
    ret
copy_parent_invalid:
    mov ax,3
copy_parent_error:
    cmp ax,2
    jne copy_parent_report
    mov ax,3
copy_parent_report:
    call erase_report_error
    stc
    ret
copy_end_output:
    cmp dword ptr [copy_output_bytes],0
    jne copy_end_nonempty
    mov bx,word ptr [copy_output]
    mov ax,0x4400
    int 0x21
    jc copy_end_failed
    test dl,0x80
    jnz copy_end_empty_device
    mov bx,word ptr [copy_output]
    mov word ptr [copy_output],0xffff
    mov ah,0x3e
    int 0x21
    jc copy_end_failed
    mov dx,offset copy_target_full
    mov ah,0x41
    int 0x21
    ret
copy_end_empty_device:
    mov bx,word ptr [copy_output]
    mov word ptr [copy_output],0xffff
    mov ah,0x3e
    int 0x21
    ret
copy_end_nonempty:
    mov al,byte ptr [copy_prefix_mode]
    test al,al
    jnz copy_end_mode
    mov al,byte ptr [copy_destination_mode]
    test al,al
    jnz copy_end_mode
    mov al,byte ptr [copy_default_mode]
copy_end_mode:
    cmp byte ptr [copy_lost_source],0
    je copy_end_write_mode
    push ax
    call copy_report_lost
    pop ax
    cmp al,1
    jne copy_end_close
    call copy_report_lost
    jmp copy_end_close
copy_end_write_mode:
    cmp al,1
    jne copy_end_timestamp
    cmp byte ptr [copy_inplace],0
    je copy_append_eof
    call copy_report_lost
    jmp copy_end_timestamp
copy_append_eof:
    mov bx,word ptr [copy_output]
    mov dx,offset copy_eof_byte
    mov cx,1
    mov ah,0x40
    int 0x21
    jc copy_end_failed
    cmp ax,1
    jne copy_end_full
copy_end_timestamp:
    cmp byte ptr [copy_concat],0
    jne copy_end_close
    mov bx,word ptr [copy_output]
    mov ax,0x4400
    int 0x21
    jc copy_end_failed
    test dl,0x80
    jnz copy_end_close
    mov cx,word ptr [copy_time]
    mov dx,word ptr [copy_date]
    mov ax,0x5701
    int 0x21
    jc copy_end_failed
copy_end_close:
    mov bx,word ptr [copy_output]
    mov word ptr [copy_output],0xffff
    mov ah,0x3e
    int 0x21
    jc copy_end_failed
    inc word ptr [copy_count]
    clc
    ret
copy_end_full:
    mov ax,39
copy_end_failed:
    stc
    ret
copy_report_lost:
    mov dx,offset copy_lost_text
    call directory_print_error
    ret

# Null-terminated SI -> DI, leaving DI at the destination terminator.
copy_string:
    lodsb
    stosb
    test al,al
    jnz copy_string
    dec di
    ret
copy_join_path:
    call copy_string
    cmp byte ptr [di-1],'\\'
    je copy_join_ready
    mov al,'\\'
    stosb
copy_join_ready:
    ret
copy_target_name:
    mov si,offset copy_destination_path
    mov di,offset copy_target_full
    call copy_join_path
    mov word ptr [copy_target_basename],di
    cmp byte ptr [copy_destination_directory],0
    jne copy_target_source
    cmp byte ptr [copy_destination_wild],1
    je copy_target_template
    mov si,offset copy_destination_mask
    jmp copy_string
copy_target_source:
    mov si,offset copy_dta+30
    jmp copy_string
copy_target_template:
    mov si,offset copy_dta+30
    mov di,offset copy_source_fcb
    mov ax,0x2901
    int 0x21
    mov si,offset copy_source_fcb+1
    mov bx,offset copy_destination_fcb+1
    mov di,offset copy_raw_name
    mov cx,11
copy_template_byte:
    mov al,byte ptr [bx]
    cmp al,'?'
    jne copy_template_store
    mov al,byte ptr [si]
copy_template_store:
    stosb
    inc si
    inc bx
    loop copy_template_byte
    mov si,offset copy_raw_name
    mov di,word ptr [copy_target_basename]
    mov cx,8
copy_name_base:
    lodsb
    cmp al,' '
    je copy_name_base_next
    stosb
copy_name_base_next:
    loop copy_name_base
    mov al,'.'
    stosb
    mov cx,3
    mov bx,di
copy_name_extension:
    lodsb
    cmp al,' '
    je copy_name_extension_next
    stosb
copy_name_extension_next:
    loop copy_name_extension
    cmp bx,di
    jne copy_name_terminate
    dec di
copy_name_terminate:
    mov byte ptr [di],0
    ret
copy_overwrite_question:
    mov byte ptr [copy_prompt_old],0
copy_overwrite_again:
    mov dx,offset copy_overwrite_text
    call print
    mov dx,offset copy_target_full+3
    call print
    mov dx,offset copy_question_text
    call print
    movzx cx,byte ptr [copy_prompt_old]
    jcxz copy_prompt_input
copy_prompt_clear:
    mov dl,' '
    mov ah,2
    int 0x21
    loop copy_prompt_clear
    movzx cx,byte ptr [copy_prompt_old]
copy_prompt_back:
    mov dl,8
    mov ah,2
    int 0x21
    loop copy_prompt_back
copy_prompt_input:
    mov word ptr [copy_prompt_line],120
    mov dx,offset copy_prompt_line
    mov ax,0x0c0a
    int 0x21
    mov al,byte ptr [copy_prompt_line+1]
    mov byte ptr [copy_prompt_old],al
    test al,al
    jz copy_prompt_invalid
    mov al,byte ptr [copy_prompt_line+2]
    call uppercase
    cmp al,'Y'
    je copy_prompt_yes
    cmp al,'A'
    je copy_prompt_all
    cmp al,'N'
    je copy_prompt_no
copy_prompt_invalid:
    mov dx,offset copy_carriage
    call print
    jmp copy_overwrite_again
copy_prompt_all:
    mov byte ptr [copy_no_prompt],1
copy_prompt_yes:
    mov dx,offset newline
    call print
    clc
    ret
copy_prompt_no:
    mov dx,offset newline
    call print
    stc
    ret
copy_environment_policy:
    push ds
    mov ax,word ptr [0x2c]
    mov ds,ax
    xor si,si
copy_env_next:
    cmp si,0x7ff0
    jae copy_env_done
    cmp byte ptr [si],0
    je copy_env_done
    mov bx,si
    mov di,offset copy_env_name
    mov cx,8
copy_env_compare:
    lodsb
    call uppercase
    cmp al,byte ptr cs:[di]
    jne copy_env_skip
    inc di
    loop copy_env_compare
copy_env_value:
    lodsb
    test al,al
    jz copy_env_done
    cmp al,'/'
    jne copy_env_value
    lodsb
    call uppercase
    cmp al,'Y'
    je copy_env_yes
    cmp al,'-'
    jne copy_env_value
    lodsb
    call uppercase
    cmp al,'Y'
    jne copy_env_value
    mov byte ptr cs:[copy_no_prompt],0
    jmp copy_env_value
copy_env_yes:
    mov byte ptr cs:[copy_no_prompt],1
    jmp copy_env_value
copy_env_skip:
    mov si,bx
copy_env_skip_byte:
    lodsb
    test al,al
    jnz copy_env_skip_byte
    jmp copy_env_next
copy_env_done:
    pop ds
    push cs
    pop es
    ret

copy_sources: .word 0
copy_index: .word 0
copy_count: .word 0
copy_destination: .word 0
copy_destination_raw: .word 0
copy_current_source: .word 0
copy_last_mode: .word 0
copy_detail: .word 0
copy_token_start: .word 0
copy_target_basename: .word 0
copy_input: .word 0xffff
copy_output: .word 0xffff
copy_requested: .word 0
copy_old_dta: .long 0
copy_kept: .long 0
copy_time: .word 0
copy_date: .word 0
copy_mode: .byte 0
copy_destination_mode: .byte 0
copy_default_mode: .byte 0
copy_read_mode: .byte 0
copy_join: .byte 0
copy_concat: .byte 0
copy_verify: .byte 0
copy_old_verify: .byte 0
copy_state_saved: .byte 0
copy_no_prompt: .byte 0
copy_have_output: .byte 0
copy_destination_directory: .byte 0
copy_destination_wild: .byte 0
copy_source_directory: .byte 0
copy_source_found: .byte 0
copy_inplace: .byte 0
copy_text_end: .byte 0
copy_prompt_old: .byte 0
copy_source_listed: .byte 0
copy_implicit_target: .space 260
copy_unjoined_names: .word 0
copy_source_cut: .word 0
copy_prefix_mode: .byte 0
copy_output_bytes: .long 0
copy_lost_source: .byte 0
copy_suppress_count: .byte 0
copy_was_prompted: .byte 0
copy_eof_byte: .byte 0x1a
copy_source_names: .space 128
copy_source_modes: .space 64
copy_tokens: .space 128
copy_error_token: .space 128
copy_source_path: .space 128
copy_destination_path: .space 128
copy_destination_mask: .space 128
copy_find_path: .space 260
copy_source_full: .space 260
copy_target_full: .space 260
copy_destination_fcb: .space 37
copy_source_fcb: .space 37
copy_raw_name: .space 11
copy_dta: .space 43
copy_prompt_line: .space 122
copy_current_directory: .asciz "."
copy_env_name: .ascii "COPYCMD="
copy_carriage: .asciz "\r"
copy_overwrite_text: .asciz "Overwrite "
copy_denied_text: .asciz "Access denied - "
copy_invalid_directory: .asciz "Invalid directory\r\n"
copy_lost_text: .asciz "Content of destination lost before copy\r\n"
copy_critical_text: .asciz "Fail on INT 24 - "
copy_question_text: .asciz " (Yes/No/All)?"
copy_count_text: .asciz " file(s) copied\r\n"
copy_not_found: .asciz "File not found - "
copy_all_mask: .asciz "\\????????.???"
copy_self_text: .asciz "File cannot be copied onto itself\r\n"
copy_space_text: .asciz "Insufficient disk space\r\n"
copy_extra_text: .asciz "Too many parameters\r\n"
copy_help: .asciz "Copies one or more files to another location.\r\n\r\nCOPY [/A | /B] source [/A | /B] [+ source [/A | /B] [+ ...]] [destination\r\n  [/A | /B]] [/V] [/Y | /-Y]\r\n\r\n  source       Specifies the file or files to be copied.\r\n  /A           Indicates an ASCII text file.\r\n  /B           Indicates a binary file.\r\n  destination  Specifies the directory and/or filename for the new file(s).\r\n  /V           Verifies that new files are written correctly.\r\n  /Y           Suppresses prompting to confirm you want to overwrite an\r\n               existing destination file.\r\n  /-Y          Causes prompting to confirm you want to overwrite an\r\n               existing destination file.\r\n\r\nThe switch /Y may be preset in the COPYCMD environment variable.\r\nTo append files, specify a single file for destination, but multiple files\r\nfor source (using wildcards or file1+file2+file3 format).\r\n"

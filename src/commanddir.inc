# SPDX-License-Identifier: GPL-3.0-only
# Original DIR implementation using public DOS services and measured UI contracts.
.equ DIR_BARE,1
.equ DIR_WIDE,2
.equ DIR_LOWER,4
.equ DIR_RECURSE,8
.equ DIR_PAGE,16
builtin_dir:
    push bp
    push es
    mov ax,0x40
    mov es,ax
    xor ax,ax
    mov al,byte ptr es:[0x84]
    test al,al
    jnz dir_page_height
    mov al,25
 dir_page_height:
    inc ax
    mov word ptr [dir_page_rows],ax
    mov word ptr [dir_page_remaining],ax
    pop es
    mov word ptr [dir_flags],0
    mov byte ptr [dir_positive],0
    mov byte ptr [dir_negative],6
    mov byte ptr [dir_sort_length],0
    mov byte ptr [dir_argument],0
    mov word ptr [dir_state],0
    mov word ptr [dir_heap],0
    mov word ptr [dir_level],0
    mov byte ptr [dir_failed],0
    mov byte ptr [dir_walk_mode],0
    mov dword ptr [dir_total_count],0
    mov dword ptr [dir_total_bytes],0
    call dir_environment
    jc dir_done
    mov si,word ptr [arguments]
    call dir_parse
    jc dir_done
    call dir_resolve
    jc dir_done
    mov ah,0x2f
    int 0x21
    mov word ptr [dir_old_dta],bx
    mov word ptr [dir_old_dta+2],es
    mov bx,128
    mov ah,0x48
    int 0x21
    jc dir_no_memory
    mov word ptr [dir_state],ax
    call dir_set_dta
    test word ptr [dir_flags],DIR_BARE
    jnz dir_validate
    call dir_volume
 dir_validate:
    mov dx,offset dir_path
    mov ax,0x4300
    int 0x21
    jc dir_path_error
    test cx,16
    jz dir_path_error
    call dir_visit
    cmp byte ptr [dir_failed],0
    jne dir_cleanup
    test word ptr [dir_flags],DIR_BARE
    jnz dir_cleanup
    cmp dword ptr [dir_total_count],0
    je dir_cleanup
    test word ptr [dir_flags],DIR_RECURSE
    jz dir_free_line
    mov dx,offset dir_total_text
    call print
    call dir_page_one
    call dir_page_one
    mov eax,dword ptr [dir_total_count]
    mov edx,dword ptr [dir_total_bytes]
    call dir_counts
 dir_free_line:
    call dir_free_space
 dir_cleanup:
    push ds
    lds dx,dword ptr [dir_old_dta]
    mov ah,0x1a
    int 0x21
    pop ds
    mov ax,word ptr [dir_heap]
    test ax,ax
    jz dir_free_state
    mov es,ax
    mov ah,0x49
    int 0x21
 dir_free_state:
    mov es,word ptr [dir_state]
    mov ah,0x49
    int 0x21
    push cs
    pop es
 dir_done:
    push cs
    pop es
    pop bp
    clc
    ret
 dir_no_memory:
    mov dx,offset dir_memory_text
    call directory_print_error
    jmp dir_done
 dir_path_error:
    mov dx,offset dir_path_error_text
    call directory_print_error
    jmp dir_cleanup
# DIRCMD supplies defaults before the explicit argument stream.
 dir_environment:
    mov ax,word ptr [0x2c]
    test ax,ax
    jz dir_env_done
    mov es,ax
    xor bx,bx
 dir_env_next:
    cmp bx,0x7ff8
    jae dir_env_done
    cmp byte ptr es:[bx],0
    je dir_env_done
    cmp dword ptr es:[bx],0x43524944
    jne dir_env_skip
    cmp word ptr es:[bx+4],0x444d
    jne dir_env_skip
    cmp byte ptr es:[bx+6],'='
    jne dir_env_skip
    lea si,[bx+7]
    mov di,offset dir_env
    mov cx,127
 dir_env_copy:
    mov al,byte ptr es:[si]
    inc si
    mov byte ptr [di],al
    inc di
    test al,al
    jz dir_env_parse
    loop dir_env_copy
    mov byte ptr [di],0
 dir_env_parse:
    push cs
    pop es
    mov si,offset dir_env
    call dir_parse
    ret
 dir_env_skip:
    cmp byte ptr es:[bx],0
    je dir_env_advance
    inc bx
    cmp bx,0x8000
    jb dir_env_skip
    jmp dir_env_done
 dir_env_advance:
    inc bx
    jmp dir_env_next
 dir_env_done:
    push cs
    pop es
    clc
    ret
 dir_parse:
    call skip_space
    cmp byte ptr [si],0
    je dir_parse_done
    cmp byte ptr [si],'/'
    je dir_switch
    cmp byte ptr [dir_argument],0
    jne dir_extra
    mov di,offset dir_argument
 dir_path_copy:
    mov al,byte ptr [si]
    test al,al
    jz dir_path_copied
    cmp al,' '
    je dir_path_copied
    cmp al,9
    je dir_path_copied
    cmp al,'/'
    je dir_path_copied
    call uppercase
    stosb
    inc si
    jmp dir_path_copy
 dir_path_copied:
    mov byte ptr [di],0
    jmp dir_parse
 dir_switch:
    mov word ptr [dir_detail],si
    inc si
    mov byte ptr [dir_disable],0
    cmp byte ptr [si],'-'
    jne dir_switch_letter
    inc si
    mov byte ptr [dir_disable],1
 dir_switch_letter:
    lodsb
    call uppercase
    cmp al,'A'
    je dir_attributes
    cmp al,'O'
    je dir_order
    mov bx,DIR_BARE
    cmp al,'B'
    je dir_simple_switch
    mov bx,DIR_WIDE
    cmp al,'W'
    je dir_simple_switch
    mov bx,DIR_LOWER
    cmp al,'L'
    je dir_simple_switch
    mov bx,DIR_RECURSE
    cmp al,'S'
    je dir_simple_switch
    mov bx,DIR_PAGE
    cmp al,'P'
    jne dir_bad_switch
 dir_simple_switch:
    cmp byte ptr [dir_disable],0
    je dir_switch_enable
    not bx
    and word ptr [dir_flags],bx
    jmp dir_switch_end
 dir_switch_enable:
    or word ptr [dir_flags],bx
 dir_switch_end:
    mov al,byte ptr [si]
    test al,al
    jz dir_parse_done
    cmp al,'/'
    je dir_parse
    cmp al,' '
    je dir_parse
    cmp al,9
    je dir_parse
    jmp dir_bad_parameter
 dir_attributes:
    mov byte ptr [dir_positive],0
    mov byte ptr [dir_negative],0
    cmp byte ptr [dir_disable],0
    je dir_attribute_values
    mov byte ptr [dir_negative],6
    jmp dir_switch_end
 dir_attribute_values:
    cmp byte ptr [si],':'
    jne dir_attribute_start
    inc si
 dir_attribute_start:
    mov byte ptr [dir_key_reverse],0
 dir_attribute_next:
    mov al,byte ptr [si]
    call dir_option_end
    je dir_parse
    cmp al,'-'
    jne dir_attribute_letter
    mov byte ptr [dir_key_reverse],1
    inc si
    jmp dir_attribute_next
 dir_attribute_letter:
    mov word ptr [dir_detail],si
    inc si
    call uppercase
    mov bl,1
    cmp al,'R'
    je dir_attribute_bit
    mov bl,2
    cmp al,'H'
    je dir_attribute_bit
    mov bl,4
    cmp al,'S'
    je dir_attribute_bit
    mov bl,16
    cmp al,'D'
    je dir_attribute_bit
    mov bl,32
    cmp al,'A'
    jne dir_bad_parameter_saved
 dir_attribute_bit:
    cmp byte ptr [dir_key_reverse],0
    je dir_attribute_positive
    or byte ptr [dir_negative],bl
    jmp dir_attribute_next
 dir_attribute_positive:
    or byte ptr [dir_positive],bl
    jmp dir_attribute_next
 dir_order:
    mov byte ptr [dir_sort_length],0
    cmp byte ptr [dir_disable],0
    jne dir_switch_end
    cmp byte ptr [si],':'
    jne dir_order_start
    inc si
 dir_order_start:
    mov byte ptr [dir_key_reverse],0
 dir_order_next:
    mov al,byte ptr [si]
    call dir_option_end
    je dir_order_end
    cmp al,'-'
    jne dir_order_letter
    mov byte ptr [dir_key_reverse],0x80
    inc si
    jmp dir_order_next
 dir_order_letter:
    mov word ptr [dir_detail],si
    inc si
    call uppercase
    cmp al,'N'
    je dir_order_store
    cmp al,'E'
    je dir_order_store
    cmp al,'S'
    je dir_order_store
    cmp al,'D'
    je dir_order_store
    cmp al,'G'
    jne dir_bad_parameter_saved
 dir_order_store:
    movzx bx,byte ptr [dir_sort_length]
    cmp bx,5
    jae dir_bad_parameter_saved
    or al,byte ptr [dir_key_reverse]
    mov byte ptr [dir_sort_keys+bx],al
    inc byte ptr [dir_sort_length]
    mov byte ptr [dir_key_reverse],0
    jmp dir_order_next
 dir_order_end:
    cmp byte ptr [dir_sort_length],0
    jne dir_parse
    mov word ptr [dir_sort_keys],0x4e47
    mov byte ptr [dir_sort_length],2
    jmp dir_parse
 dir_option_end:
    test al,al
    jz dir_option_done
    cmp al,' '
    je dir_option_done
    cmp al,9
    je dir_option_done
    cmp al,'/'
 dir_option_done:
    ret
 dir_parse_done:
    clc
    ret
 dir_extra:
    mov dx,offset directory_extra_text
    jmp dir_parse_message
 dir_bad_switch:
    mov si,word ptr [dir_detail]
    mov dx,offset dir_invalid_switch_text
    jmp dir_parse_message
 dir_bad_parameter:
    mov word ptr [dir_detail],si
 dir_bad_parameter_saved:
    mov si,word ptr [dir_detail]
    mov dx,offset dir_parameter_text
 dir_parse_message:
    call directory_print_error
    mov dx,si
    call directory_print_error
    mov dx,offset newline
    call directory_print_error
    stc
    ret
# Construct an absolute DOS path without depending on private kernel state.
 dir_resolve:
    mov ah,0x19
    int 0x21
    mov byte ptr [dir_drive],al
    mov si,offset dir_argument
    cmp byte ptr [si+1],':'
    jne dir_resolve_drive
    mov al,byte ptr [si]
    sub al,'A'
    mov byte ptr [dir_drive],al
    add si,2
 dir_resolve_drive:
    mov al,byte ptr [dir_drive]
    add al,'A'
    mov byte ptr [dir_path],al
    mov word ptr [dir_path+1],0x5c3a
    mov byte ptr [dir_path+3],0
    push si
    mov di,offset dir_path+3
    cmp byte ptr [si],'\\'
    je dir_absolute
    mov dl,byte ptr [dir_drive]
    inc dl
    mov si,di
    mov ah,0x47
    int 0x21
    jc dir_resolve_bad_pop
    mov di,offset dir_path+3
 dir_cwd_end:
    cmp byte ptr [di],0
    je dir_cwd_ended
    inc di
    jmp dir_cwd_end
 dir_cwd_ended:
    cmp di,offset dir_path+3
    je dir_absolute
    mov al,'\\'
    stosb
 dir_absolute:
    pop si
 dir_component:
    cmp byte ptr [si],'\\'
    jne dir_component_begin
    inc si
    jmp dir_component
 dir_component_begin:
    mov bx,si
    xor cx,cx
 dir_component_scan:
    mov al,byte ptr [si]
    test al,al
    jz dir_component_end
    cmp al,'\\'
    je dir_component_end
    inc si
    inc cx
    jmp dir_component_scan
 dir_component_end:
    jcxz dir_components_done
    cmp byte ptr [bx],'.'
    jne dir_component_copy
    cmp cx,1
    je dir_component_next
    cmp cx,2
    jne dir_component_copy
    cmp byte ptr [bx+1],'.'
    jne dir_component_copy
    cmp di,offset dir_path+3
    jbe dir_component_next
    dec di
 dir_component_pop:
    cmp di,offset dir_path+3
    jbe dir_component_next
    cmp byte ptr [di-1],'\\'
    je dir_component_next
    dec di
    jmp dir_component_pop
 dir_component_copy:
    push si
    mov si,bx
 dir_component_bytes:
    lodsb
    cmp di,offset dir_path+125
    jae dir_resolve_bad_copy
    stosb
    loop dir_component_bytes
    mov al,'\\'
    stosb
    pop si
 dir_component_next:
    cmp byte ptr [si],0
    jne dir_component
 dir_components_done:
    cmp di,offset dir_path+3
    jbe dir_components_ended
    dec di
 dir_components_ended:
    mov byte ptr [di],0
    cmp di,offset dir_path+3
    je dir_resolved_directory
    mov dx,offset dir_path
    mov ax,0x4300
    int 0x21
    jc dir_resolved_file
    test cx,16
    jnz dir_resolved_directory
 dir_resolved_file:
    mov si,offset dir_path
    mov bx,si
 dir_split_scan:
    lodsb
    cmp al,'\\'
    jne dir_split_next
    lea bx,[si-1]
 dir_split_next:
    test al,al
    jnz dir_split_scan
    lea si,[bx+1]
    mov di,offset dir_mask
    call dir_append_string
    mov byte ptr [di],0
    cmp bx,offset dir_path+2
    jne dir_split_terminate
    inc bx
 dir_split_terminate:
    mov byte ptr [bx],0
    cmp word ptr [dir_mask],0x002a
    jne dir_resolve_done
 dir_resolved_directory:
    mov dword ptr [dir_mask],0x002a2e2a
 dir_resolve_done:
    push cs
    pop es
    clc
    ret
 dir_resolve_bad_copy:
    pop si
    jmp dir_resolve_bad
 dir_resolve_bad_pop:
    pop si
 dir_resolve_bad:
    push cs
    pop es
    mov dx,offset dir_path_error_text
    call directory_print_error
    stc
    ret
 dir_append_string:
    lodsb
    test al,al
    jz dir_append_done
    stosb
    jmp dir_append_string
 dir_append_done:
    ret
 dir_set_dta:
    push ds
    mov ax,word ptr [dir_state]
    mov dx,word ptr [dir_level]
    shl dx,6
    mov ds,ax
    mov ah,0x1a
    int 0x21
    pop ds
    ret
 dir_get_record:
    push ds
    mov ax,word ptr [dir_state]
    mov ds,ax
    mov si,word ptr cs:[dir_level]
    shl si,6
    add si,21
    push cs
    pop es
    mov di,offset dir_record
    mov cx,22
    rep movsb
    pop ds
    ret
 dir_make_query:
    push cs
    pop es
    mov di,offset dir_query
    mov si,offset dir_path
    call dir_append_string
    cmp byte ptr [di-1],'\\'
    je dir_query_mask
    mov al,'\\'
    stosb
 dir_query_mask:
    mov si,offset dir_mask
    cmp byte ptr [dir_walk_mode],0
    je dir_query_copy_mask
    mov si,offset dir_all_mask
 dir_query_copy_mask:
    call dir_append_string
    mov byte ptr [di],0
    ret
 dir_volume:
    call dir_set_dta
    mov al,byte ptr [dir_path]
    mov byte ptr [dir_label_query],al
    mov dx,offset newline
    call print
    mov dx,offset dir_volume_text
    call print
    mov al,byte ptr [dir_path]
    call output_byte
    mov dx,offset dir_label_query
    mov cx,8
    mov ah,0x4e
    int 0x21
    jc dir_no_label
    call dir_get_record
    mov di,offset dir_label
    mov cx,11
    mov al,' '
    rep stosb
    mov byte ptr [di],0
    mov di,offset dir_label
    mov si,offset dir_record+9
 dir_label_base:
    lodsb
    test al,al
    jz dir_have_label
    cmp al,'.'
    je dir_label_extension
    stosb
    jmp dir_label_base
 dir_label_extension:
    mov di,offset dir_label+8
    mov cx,3
 dir_label_extension_copy:
    lodsb
    test al,al
    jz dir_have_label
    stosb
    loop dir_label_extension_copy
 dir_have_label:
    mov dx,offset dir_label_text
    call print
    mov dx,offset dir_label
    call print
    jmp dir_serial
 dir_no_label:
    mov dx,offset dir_no_label_text
    call print
    jmp dir_query_serial
 dir_serial:
    mov dx,offset newline
    call print
 dir_query_serial:
    mov bl,byte ptr [dir_drive]
    inc bl
    mov dx,offset dir_media
    mov ax,0x6900
    int 0x21
    jc dir_volume_done
    mov dx,offset dir_serial_text
    call print
    mov di,offset dir_row
    mov edx,dword ptr [dir_media+2]
    mov cx,8
 dir_serial_digit:
    rol edx,4
    mov al,dl
    and al,15
    add al,'0'
    cmp al,'9'
    jbe dir_serial_store
    add al,7
 dir_serial_store:
    stosb
    cmp cx,5
    jne dir_serial_next
    mov al,'-'
    stosb
 dir_serial_next:
    loop dir_serial_digit
    mov byte ptr [di],0
    mov dx,offset dir_row
    call print
    mov dx,offset newline
    call print
 dir_volume_done:
    call dir_page_one
    call dir_page_one
    ret
 dir_header:
    test word ptr [dir_flags],DIR_RECURSE
    jz dir_header_regular
    mov dx,offset newline
    call print
    call dir_page_one
    mov dx,offset dir_recursive_header_label
    jmp dir_header_emit
 dir_header_regular:
    mov dx,offset dir_header_text
 dir_header_emit:
    call print
    mov dx,offset dir_path
    call print
    mov dx,offset newline
    call print
    call dir_page_one
    mov dx,offset newline
    call print
    call dir_page_one
    ret
# Streaming by default; only sorting requires a listing heap.
 dir_visit:
    mov dword ptr [dir_count],0
    mov dword ptr [dir_bytes],0
    mov byte ptr [dir_column],0
    mov word ptr [dir_used],0
    call dir_set_dta
    call dir_make_query
    test word ptr [dir_flags],DIR_BARE|DIR_RECURSE
    jnz dir_visit_search
    call dir_header
 dir_visit_search:
    mov dx,offset dir_query
    mov cx,0x37
    mov ah,0x4e
    int 0x21
    jc dir_listing_end
 dir_listing_entry:
    call dir_get_record
    mov al,byte ptr [dir_record]
    mov ah,al
    and al,byte ptr [dir_positive]
    cmp al,byte ptr [dir_positive]
    jne dir_next_entry
    test ah,byte ptr [dir_negative]
    jnz dir_next_entry
    test word ptr [dir_flags],DIR_BARE
    jz dir_match
    call dir_is_dot
    jz dir_next_entry
 dir_match:
    cmp dword ptr [dir_count],0
    jne dir_count_match
    test word ptr [dir_flags],DIR_BARE
    jnz dir_count_match
    test word ptr [dir_flags],DIR_RECURSE
    jz dir_count_match
    call dir_header
 dir_count_match:
    inc dword ptr [dir_count]
    inc dword ptr [dir_total_count]
    mov eax,dword ptr [dir_record+5]
    add dword ptr [dir_bytes],eax
    add dword ptr [dir_total_bytes],eax
    cmp byte ptr [dir_sort_length],0
    je dir_stream_entry
    call dir_collect
    jc dir_listing_end
    jmp dir_next_entry
 dir_stream_entry:
    call dir_format_entry
 dir_next_entry:
    mov ah,0x4f
    int 0x21
    jnc dir_listing_entry
 dir_listing_end:
    cmp byte ptr [dir_failed],0
    jne dir_visit_done
    cmp byte ptr [dir_sort_length],0
    je dir_listing_printed
    call dir_sort
    xor ax,ax
 dir_sorted_entry:
    cmp ax,word ptr [dir_used]
    jae dir_listing_printed
    push ax
    mov di,offset dir_record
    call dir_load_record
    call dir_format_entry
    pop ax
    inc ax
    jmp dir_sorted_entry
 dir_listing_printed:
    test word ptr [dir_flags],DIR_WIDE
    jz dir_listing_count
    cmp byte ptr [dir_column],0
    je dir_listing_count
    mov di,word ptr [dir_wide_pointer]
    mov word ptr [di],0x0a0d
    mov byte ptr [di+2],0
    mov dx,offset dir_row
    call print
    call dir_page_one
 dir_listing_count:
    test word ptr [dir_flags],DIR_BARE
    jnz dir_visit_children
    cmp dword ptr [dir_count],0
    jne dir_listing_totals
    test word ptr [dir_flags],DIR_RECURSE
    jnz dir_visit_children
    mov dx,offset dir_file_error_text
    call directory_print_error
    ret
 dir_listing_totals:
    mov eax,dword ptr [dir_count]
    mov edx,dword ptr [dir_bytes]
    call dir_counts
 dir_visit_children:
    test word ptr [dir_flags],DIR_RECURSE
    jz dir_visit_done
    call dir_walk
 dir_visit_done:
    ret
 dir_is_dot:
    cmp byte ptr [dir_record+9],'.'
    jne dir_not_dot
    cmp byte ptr [dir_record+10],0
    je dir_dot_done
    cmp byte ptr [dir_record+10],'.'
    jne dir_not_dot
    cmp byte ptr [dir_record+11],0
    ret
 dir_not_dot:
    or al,1
 dir_dot_done:
    ret
# EAX=value, CX=minimum field width, DI=destination. Commas are emitted literally.
 dir_number:
    mov word ptr [dir_number_start],di
    pushad
    mov bx,cx
    mov si,offset dir_number_buffer+15
    mov byte ptr [si],0
    xor cx,cx
    mov byte ptr [dir_number_group],0
 dir_number_digit:
    xor edx,edx
    mov edi,10
    div edi
    add dl,'0'
    dec si
    mov byte ptr [si],dl
    inc cx
    inc byte ptr [dir_number_group]
    test eax,eax
    jz dir_number_built
    cmp byte ptr [dir_number_group],3
    jne dir_number_digit
    dec si
    mov byte ptr [si],','
    inc cx
    mov byte ptr [dir_number_group],0
    jmp dir_number_digit
 dir_number_built:
    mov di,word ptr [dir_number_start]
    cmp bx,cx
    jbe dir_number_copy
    sub bx,cx
 dir_number_padding:
    mov byte ptr [di],' '
    inc di
    dec bx
    jnz dir_number_padding
 dir_number_copy:
    lodsb
    test al,al
    jz dir_number_done
    mov byte ptr [di],al
    inc di
    jmp dir_number_copy
 dir_number_done:
    mov word ptr [dir_number_end],di
    popad
    mov di,word ptr [dir_number_end]
    ret
 dir_counts:
    mov dword ptr [dir_count_bytes],edx
    mov di,offset dir_row
    mov cx,9
    call dir_number
    mov si,offset dir_files_text
    call dir_append_string
    mov eax,dword ptr [dir_count_bytes]
    mov cx,13
    call dir_number
    mov si,offset dir_bytes_text
    call dir_append_string
    mov byte ptr [di],0
    mov dx,offset dir_row
    call print
    call dir_page_one
    ret
 dir_free_space:
    mov dl,byte ptr [dir_drive]
    inc dl
    mov ah,0x36
    int 0x21
    cmp ax,0xffff
    je dir_free_space_done
    movzx eax,ax
    movzx ebx,bx
    movzx ecx,cx
    imul eax,ecx
    imul eax,ebx
    mov di,offset dir_row
    mov cx,30
    call dir_number
    mov si,offset dir_free_text
    call dir_append_string
    mov byte ptr [di],0
    mov dx,offset dir_row
    call print
    call dir_page_one
 dir_free_space_done:
    ret
 dir_lower_byte:
    test word ptr [dir_flags],DIR_LOWER
    jz dir_lower_done
    cmp al,'A'
    jb dir_lower_done
    cmp al,'Z'
    ja dir_lower_done
    add al,32
 dir_lower_done:
    ret
 dir_copy_name:
    lodsb
    test al,al
    jz dir_copy_name_done
    call dir_lower_byte
    stosb
    jmp dir_copy_name
 dir_copy_name_done:
    ret
 dir_format_entry:
    push cs
    pop es
    test word ptr [dir_flags],DIR_BARE
    jnz dir_format_bare
    test word ptr [dir_flags],DIR_WIDE
    jnz dir_format_wide
    mov di,offset dir_row
    mov cx,41
    mov al,' '
    rep stosb
    mov byte ptr [di],0
    mov di,offset dir_row
    mov si,offset dir_record+9
    cmp byte ptr [si],'.'
    je dir_format_dot
 dir_format_base:
    lodsb
    test al,al
    jz dir_format_size
    cmp al,'.'
    je dir_format_extension
    call dir_lower_byte
    stosb
    jmp dir_format_base
 dir_format_extension:
    mov di,offset dir_row+9
    call dir_copy_name
    jmp dir_format_size
 dir_format_dot:
    call dir_copy_name
 dir_format_size:
    mov di,offset dir_row+13
    test byte ptr [dir_record],16
    jz dir_format_file_size
    mov si,offset dir_directory_mark
    call dir_append_string
    mov di,offset dir_row+24
    jmp dir_format_date
 dir_format_file_size:
    mov eax,dword ptr [dir_record+5]
    mov cx,11
    call dir_number
 dir_format_date:
    mov al,' '
    stosb
    mov ax,word ptr [dir_record+3]
    shr ax,5
    and al,15
    call dir_two_digits
    mov al,'-'
    stosb
    mov al,byte ptr [dir_record+3]
    and al,31
    call dir_two_digits
    mov al,'-'
    stosb
    mov ax,word ptr [dir_record+3]
    shr ax,9
    add ax,80
    cmp ax,100
    jb dir_year_ready
    sub ax,100
 dir_year_ready:
    call dir_two_digits
    mov ax,0x2020
    stosw
    mov ax,word ptr [dir_record+1]
    shr ax,11
    mov byte ptr [dir_meridiem],'a'
    cmp al,12
    jb dir_hour_am
    mov byte ptr [dir_meridiem],'p'
    sub al,12
 dir_hour_am:
    test al,al
    jnz dir_hour_nonzero
    mov al,12
 dir_hour_nonzero:
    call dir_two_digits
    cmp byte ptr [di-2],'0'
    jne dir_hour_ready
    mov byte ptr [di-2],' '
 dir_hour_ready:
    mov al,':'
    stosb
    mov ax,word ptr [dir_record+1]
    shr ax,5
    and al,63
    call dir_two_digits
    mov al,byte ptr [dir_meridiem]
    stosb
    jmp dir_row_newline
 dir_format_bare:
    mov di,offset dir_row
    test word ptr [dir_flags],DIR_RECURSE
    jz dir_bare_name
    mov si,offset dir_path
    call dir_copy_name
    cmp byte ptr [di-1],'\\'
    je dir_bare_name
    mov al,'\\'
    stosb
 dir_bare_name:
    mov si,offset dir_record+9
    call dir_copy_name
    jmp dir_row_newline
 dir_format_wide:
    cmp byte ptr [dir_column],0
    jne dir_wide_continue
    mov di,offset dir_row
    jmp dir_wide_field
 dir_wide_continue:
    mov di,word ptr [dir_wide_pointer]
    mov al,9
    stosb
 dir_wide_field:
    mov bx,di
    test byte ptr [dir_record],16
    jz dir_wide_name
    mov al,'['
    stosb
 dir_wide_name:
    mov si,offset dir_record+9
    call dir_copy_name
    test byte ptr [dir_record],16
    jz dir_wide_padding_size
    mov al,']'
    stosb
 dir_wide_padding_size:
    add bx,12
    test byte ptr [dir_record],16
    jz dir_wide_padding
    add bx,2
 dir_wide_padding:
    cmp di,bx
    jae dir_wide_padded
    mov al,' '
    stosb
    jmp dir_wide_padding
 dir_wide_padded:
    mov word ptr [dir_wide_pointer],di
    inc byte ptr [dir_column]
    cmp byte ptr [dir_column],5
    jb dir_format_done
    mov byte ptr [dir_column],0
 dir_row_newline:
    mov ax,0x0a0d
    stosw
    mov byte ptr [di],0
    mov dx,offset dir_row
    call print
    call dir_page_one
 dir_format_done:
    ret
 dir_two_digits:
    aam
    add ax,0x3030
    xchg al,ah
    stosw
    ret
# Allocate the largest currently available block only when /O needs it.
 dir_collect:
    cmp word ptr [dir_heap],0
    jne dir_collect_room
    mov bx,0xffff
    mov ah,0x48
    int 0x21
    jnc dir_heap_allocated
    test bx,bx
    jz dir_collect_error
    mov word ptr [dir_heap_paragraphs],bx
    mov ah,0x48
    int 0x21
    jc dir_collect_error
 dir_heap_allocated:
    mov word ptr [dir_heap],ax
    movzx eax,word ptr [dir_heap_paragraphs]
    shl eax,4
    xor edx,edx
    mov ecx,22
    div ecx
    mov word ptr [dir_capacity],ax
 dir_collect_room:
    mov ax,word ptr [dir_used]
    cmp ax,word ptr [dir_capacity]
    jae dir_collect_error
    mov si,offset dir_record
    call dir_store_record
    inc word ptr [dir_used]
    clc
    ret
 dir_collect_error:
    mov byte ptr [dir_failed],1
    mov dx,offset dir_memory_text
    call directory_print_error
    stc
    ret
# AX=index -> ES:DI canonical record address, allowing heaps larger than 64 KiB.
 dir_heap_address:
    movzx edx,ax
    imul edx,edx,22
    mov di,dx
    and di,15
    shr edx,4
    add dx,word ptr [dir_heap]
    mov es,dx
    ret
 dir_store_record:
    call dir_heap_address
    mov cx,22
    rep movsb
    push cs
    pop es
    ret
 dir_load_record:
    push di
    call dir_heap_address
    mov si,di
    pop di
    push ds
    push es
    pop ds
    push cs
    pop es
    mov cx,22
    rep movsb
    pop ds
    ret
# Stable insertion preserves native disk order when all requested keys tie.
 dir_sort:
    mov word ptr [dir_sort_index],1
 dir_sort_outer:
    mov ax,word ptr [dir_sort_index]
    cmp ax,word ptr [dir_used]
    jae dir_sort_done
    mov word ptr [dir_sort_position],ax
    mov di,offset dir_record
    call dir_load_record
 dir_sort_inner:
    mov ax,word ptr [dir_sort_position]
    test ax,ax
    jz dir_sort_insert
    dec ax
    mov di,offset dir_compare_record
    call dir_load_record
    call dir_compare
    cmp ax,0
    jle dir_sort_insert
    mov ax,word ptr [dir_sort_position]
    mov si,offset dir_compare_record
    call dir_store_record
    dec word ptr [dir_sort_position]
    jmp dir_sort_inner
 dir_sort_insert:
    mov ax,word ptr [dir_sort_position]
    mov si,offset dir_record
    call dir_store_record
    inc word ptr [dir_sort_index]
    jmp dir_sort_outer
 dir_sort_done:
    ret
 dir_compare:
    mov byte ptr [dir_key_index],0
 dir_compare_key:
    movzx bx,byte ptr [dir_key_index]
    cmp bl,byte ptr [dir_sort_length]
    jae dir_compare_equal
    mov al,byte ptr [dir_sort_keys+bx]
    mov ah,al
    and ah,0x80
    mov byte ptr [dir_key_reverse],ah
    and al,0x7f
    cmp al,'G'
    je dir_compare_group
    cmp al,'S'
    je dir_compare_size
    cmp al,'D'
    je dir_compare_date
    mov si,offset dir_compare_record+9
    mov di,offset dir_record+9
    cmp al,'E'
    jne dir_compare_name
    call dir_extension_pointers
 dir_compare_name:
    call dir_compare_strings
    jmp dir_compare_result
 dir_compare_group:
    mov al,byte ptr [dir_compare_record]
    xor al,16
    and al,16
    mov dl,byte ptr [dir_record]
    xor dl,16
    and dl,16
    cmp al,dl
    jmp dir_compare_flags
 dir_compare_size:
    mov eax,dword ptr [dir_compare_record+5]
    cmp eax,dword ptr [dir_record+5]
    jmp dir_compare_flags
 dir_compare_date:
    mov eax,dword ptr [dir_compare_record+1]
    cmp eax,dword ptr [dir_record+1]
 dir_compare_flags:
    je dir_compare_equal_key
    jb dir_compare_less
    mov ax,1
    jmp dir_compare_result
 dir_compare_less:
    mov ax,-1
    jmp dir_compare_result
 dir_compare_equal_key:
    xor ax,ax
 dir_compare_result:
    test ax,ax
    jz dir_compare_next
    cmp byte ptr [dir_key_reverse],0
    je dir_compare_done
    neg ax
 dir_compare_done:
    ret
 dir_compare_next:
    inc byte ptr [dir_key_index]
    jmp dir_compare_key
 dir_compare_equal:
    xor ax,ax
    ret
 dir_compare_strings:
    mov al,byte ptr [si]
    cmp al,byte ptr [di]
    jb dir_strings_less
    ja dir_strings_more
    inc si
    inc di
    test al,al
    jnz dir_compare_strings
    xor ax,ax
    ret
 dir_strings_less:
    mov ax,-1
    ret
 dir_strings_more:
    mov ax,1
    ret
 dir_extension_pointers:
    push di
    call dir_extension_pointer
    mov bx,si
    pop si
    call dir_extension_pointer
    mov di,si
    mov si,bx
    ret
 dir_extension_pointer:
    mov dx,si
 dir_extension_scan:
    lodsb
    test al,al
    jz dir_extension_end
    cmp al,'.'
    jne dir_extension_scan
    mov dx,si
    jmp dir_extension_scan
 dir_extension_end:
    # A basename without a dot has an empty extension.
    cmp dx,offset dir_compare_record+9
    je dir_extension_empty
    cmp dx,offset dir_record+9
    je dir_extension_empty
    mov si,dx
    ret
 dir_extension_empty:
    dec si
    ret
# /S traverses children by name independently of the listing's /O keys.
# Each depth retains its next-name cursor in bytes43..55 of its 64-byte DTA frame.
 dir_walk:
    mov es,word ptr [dir_state]
    mov di,word ptr [dir_level]
    shl di,6
    add di,43
    mov byte ptr es:[di],0
 dir_walk_next:
    push ds
    mov ds,word ptr [dir_state]
    mov si,word ptr cs:[dir_level]
    shl si,6
    add si,43
    push cs
    pop es
    mov di,offset dir_last
    mov cx,13
    rep movsb
    pop ds
    mov byte ptr [dir_best],0
    call dir_set_dta
    mov byte ptr [dir_walk_mode],1
    call dir_make_query
    mov byte ptr [dir_walk_mode],0
    mov dx,offset dir_query
    mov cx,0x37
    mov ah,0x4e
    int 0x21
    jc dir_walk_chosen
 dir_walk_scan:
    call dir_get_record
    test byte ptr [dir_record],16
    jz dir_walk_more
    call dir_is_dot
    jz dir_walk_more
    mov al,byte ptr [dir_negative]
    and al,6
    test al,byte ptr [dir_record]
    jnz dir_walk_more
    mov si,offset dir_record+9
    mov di,offset dir_last
    call dir_compare_strings
    cmp ax,0
    jle dir_walk_more
    cmp byte ptr [dir_best],0
    je dir_walk_choose
    mov si,offset dir_record+9
    mov di,offset dir_best
    call dir_compare_strings
    cmp ax,0
    jge dir_walk_more
 dir_walk_choose:
    mov si,offset dir_record+9
    mov di,offset dir_best
    mov cx,13
    rep movsb
 dir_walk_more:
    mov ah,0x4f
    int 0x21
    jnc dir_walk_scan
 dir_walk_chosen:
    cmp byte ptr [dir_best],0
    je dir_walk_done
    mov es,word ptr [dir_state]
    mov di,word ptr [dir_level]
    shl di,6
    add di,43
    mov si,offset dir_best
    mov cx,13
    rep movsb
    push cs
    pop es
    mov di,offset dir_path
 dir_walk_path_end:
    cmp byte ptr [di],0
    je dir_walk_append
    inc di
    jmp dir_walk_path_end
 dir_walk_append:
    push di
    cmp byte ptr [di-1],'\\'
    je dir_walk_append_name
    mov al,'\\'
    stosb
 dir_walk_append_name:
    mov si,offset dir_best
    call dir_append_string
    mov byte ptr [di],0
    cmp word ptr [dir_level],31
    jae dir_walk_restore
    inc word ptr [dir_level]
    call dir_visit
    dec word ptr [dir_level]
 dir_walk_restore:
    pop di
    mov byte ptr [di],0
    jmp dir_walk_next
 dir_walk_done:
    ret
 dir_flags: .word 0
 dir_state: .word 0
 dir_heap: .word 0
 dir_heap_paragraphs: .word 0
 dir_capacity: .word 0
 dir_used: .word 0
 dir_level: .word 0
 dir_old_dta: .long 0
 dir_count: .long 0
 dir_bytes: .long 0
 dir_total_count: .long 0
 dir_total_bytes: .long 0
 dir_count_bytes: .long 0
 dir_sort_index: .word 0
 dir_sort_position: .word 0
 dir_detail: .word 0
 dir_wide_pointer: .word 0
 dir_number_start: .word 0
 dir_number_end: .word 0
 dir_drive: .byte 0
 dir_positive: .byte 0
 dir_negative: .byte 6
 dir_sort_length: .byte 0
 dir_sort_keys: .space 5
 dir_disable: .byte 0
 dir_key_reverse: .byte 0
 dir_key_index: .byte 0
 dir_column: .byte 0
 dir_meridiem: .byte 0
 dir_number_group: .byte 0
 dir_walk_mode: .byte 0
 dir_failed: .byte 0
 dir_argument: .space 128
 dir_env: .space 128
 dir_path: .space 128
 dir_query: .space 260
 dir_mask: .space 128
 dir_label: .space 12
 dir_media: .space 25
 dir_record: .space 22
 dir_compare_record: .space 22
 dir_last: .space 13
 dir_best: .space 13
 dir_row: .space 160
 dir_number_buffer: .space 16
 dir_label_query: .asciz "A:\\*.*"
 dir_all_mask: .asciz "*.*"
 dir_volume_text: .asciz " Volume in drive "
 dir_label_text: .asciz " is "
 dir_no_label_text: .asciz " has no label\r\n"
 dir_serial_text: .asciz " Volume Serial Number is "
 dir_header_text: .asciz " Directory of "
 dir_recursive_header_text: .asciz "\r\nDirectory of "
 dir_two_lines: .asciz "\r\n\r\n"
 dir_directory_mark: .asciz "<DIR>"
 dir_files_text: .asciz " file(s)"
 dir_bytes_text: .asciz " bytes\r\n"
 dir_free_text: .asciz " bytes free\r\n"
 dir_total_text: .asciz "\r\nTotal files listed:\r\n"
 dir_memory_text: .asciz "Insufficient memory\r\n"
 dir_file_error_text: .asciz "File not found\r\n"
 dir_path_error_text: .asciz "Path not found\r\n"
 dir_invalid_switch_text: .asciz "Invalid switch - "
 dir_parameter_text: .asciz "Parameter format not correct - "

# The native pager counts output lines, reserves two rows, then resumes at rows-1.
 dir_page_one:
    test word ptr [dir_flags],DIR_PAGE
    jz dir_page_done
    dec word ptr [dir_page_remaining]
    cmp word ptr [dir_page_remaining],2
    ja dir_page_done
    pusha
    mov dx,offset dir_page_prompt
    call print
    mov ax,0x0c08
    int 0x21
    mov ax,0x0c00
    int 0x21
    mov dx,offset dir_page_continue
    call print
    mov dx,offset dir_path
    call print
    mov dx,offset dir_page_close
    call print
    mov ax,word ptr [dir_page_rows]
    dec ax
    mov word ptr [dir_page_remaining],ax
    popa
 dir_page_done:
    ret
 dir_page_rows: .word 25
 dir_page_remaining: .word 25
 dir_page_prompt: .asciz "Press any key to continue . . ."
 dir_page_continue: .asciz "\r\n\r\n(continuing "
 dir_page_close: .asciz ")\r\n"
 dir_recursive_header_label: .asciz "Directory of "

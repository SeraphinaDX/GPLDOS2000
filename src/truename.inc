# SPDX-License-Identifier: GPL-3.0-only
# Original lexical AH60 implementation. Read source through ES and build the
# ordinary lexical result privately; failure does not publish partial output.
system_truename:
    mov es,word ptr ss:[bp+16]
    mov si,word ptr ss:[bp+2]
    mov di,offset tn_output
    mov word ptr [tn_floor],offset tn_output+3
    call tn_peek
    cmp al,'\\'
    jne tn_local
    inc si
    call tn_peek
    dec si
    cmp al,'\\'
    je tn_unc_start
tn_local:
    mov al,byte ptr [current_drive]
    cmp byte ptr es:[si+1],':'
    jne tn_drive
    call tn_peek
    sub al,'A'
    add si,2
tn_drive:
    cmp byte ptr es:[si],0
    je tn_file_error
    cmp al,byte ptr [fs_drive_count]
    jae tn_path_error
    mov byte ptr [tn_drive_number],al
    add al,'A'
    mov byte ptr [di],al
    mov word ptr [di+1],0x5c3a
    add di,3
    # Bare character devices bypass the cwd; rooted/path-qualified names do not.
    call tn_device
    jc tn_regular
    jmp tn_publish_device
tn_regular:
    call tn_peek
    cmp al,'\\'
    je tn_components
    movzx bx,byte ptr [tn_drive_number]
    shl bx,6
    add bx,offset cwd_paths
tn_cwd:
    mov al,byte ptr [bx]
    inc bx
    test al,al
    jz tn_components
    call tn_append
    jc tn_file_error
    jmp tn_cwd
tn_components:
    call tn_peek
    test al,al
    je tn_terminate
    cmp al,'\\'
    jne tn_component
    inc si
    cmp di,word ptr [tn_floor]
    je tn_components
    cmp byte ptr [di-1],'\\'
    je tn_components
    mov al,'\\'
    call tn_append
    jc tn_file_error
    jmp tn_components
tn_component:
    # A component follows the cwd or a previous component after a separator.
    cmp di,word ptr [tn_floor]
    je tn_component_start
    cmp byte ptr [di-1],'\\'
    je tn_component_start
    mov al,'\\'
    call tn_append
    jc tn_file_error
tn_component_start:
    mov word ptr [tn_begin],di
    mov bx,si
tn_find_end:
    call tn_peek
    test al,al
    jz tn_found_end
    cmp al,'\\'
    je tn_found_end
    inc si
    jmp tn_find_end
tn_found_end:
    mov word ptr [tn_next],si
    mov cx,si
    sub cx,bx
    cmp byte ptr es:[bx],'.'
    jne tn_name
    cmp cx,1
    je tn_dot
    cmp cx,2
    jne tn_component_error
    cmp byte ptr es:[bx+1],'.'
    jne tn_component_error
    # Remove the separator before this component and its parent component.
    cmp di,word ptr [tn_floor]
    je tn_path_error
    dec di
tn_parent_scan:
    cmp di,word ptr [tn_floor]
    je tn_component_finished
    cmp byte ptr [di-1],'\\'
    je tn_parent_found
    dec di
    jmp tn_parent_scan
tn_parent_found:
    dec di
    jmp tn_component_finished
tn_dot:
    cmp di,word ptr [tn_floor]
    je tn_component_finished
    dec di
    jmp tn_component_finished
tn_name:
    mov si,bx
    mov byte ptr [tn_extension],0
    mov byte ptr [tn_star],0
    xor dx,dx
tn_name_char:
    cmp si,word ptr [tn_next]
    je tn_name_end
    call tn_read
    cmp al,'.'
    je tn_extension_start
    call tn_validate_char
    jc tn_component_error
    cmp al,' '
    jne tn_name_nonspace
    test dx,dx
    jnz tn_name_nonspace
    cmp byte ptr [tn_extension],0
    je tn_component_error
tn_name_nonspace:
    cmp byte ptr [tn_star],0
    jne tn_name_char
    mov cx,8
    cmp byte ptr [tn_extension],0
    je tn_name_limit
    mov cx,3
tn_name_limit:
    cmp dx,cx
    jae tn_name_char
    cmp al,'*'
    je tn_expand_star
    call tn_append
    jc tn_file_error
    inc dx
    jmp tn_name_char
tn_expand_star:
    mov byte ptr [tn_star],1
tn_star_fill:
    mov al,'?'
    call tn_append
    jc tn_file_error
    inc dx
    cmp dx,cx
    jb tn_star_fill
    jmp tn_name_char
tn_extension_start:
    cmp byte ptr [tn_extension],0
    jne tn_component_error
    test dx,dx
    jz tn_component_error
    call tn_trim_spaces
    mov byte ptr [tn_extension],1
    mov byte ptr [tn_star],0
    xor dx,dx
    mov al,'.'
    call tn_append
    jc tn_file_error
    jmp tn_name_char
tn_name_end:
    call tn_trim_spaces
    cmp byte ptr [tn_extension],0
    je tn_component_finished
    cmp byte ptr [di-1],'.'
    jne tn_component_finished
    dec di
tn_component_finished:
    mov si,word ptr [tn_next]
    jmp tn_components
tn_terminate:
    mov byte ptr [di],0
    jmp tn_publish
tn_unc_start:
    mov word ptr [di],0x5c5c
    add di,2
    add si,2
    mov word ptr [tn_floor],di
    jmp tn_components
tn_publish_device:
    # Native unqualified device output preserves the complete validated suffix;
    # unlike ordinary paths it is not constrained to the lexical work buffer.
    mov ax,word ptr ss:[bp+16]
    mov ds,ax
    mov es,word ptr ss:[bp+18]
    mov di,word ptr ss:[bp]
    add di,3
    mov cx,word ptr cs:[tn_device_end]
    sub cx,si
    # Choose memmove direction from the physical source/destination addresses.
    # Publish the drive prefix after the suffix, so in-place input survives.
    push ebx
    push edx
    push eax
    mov bx,ds
    movzx ebx,bx
    shl ebx,4
    movzx edx,si
    add ebx,edx
    mov dx,es
    movzx edx,dx
    shl edx,4
    movzx eax,di
    add edx,eax
    cmp edx,ebx
    pop eax
    pop edx
    pop ebx
    jbe tn_device_publish_byte
    add si,cx
    dec si
    add di,cx
    dec di
tn_device_publish_back:
    mov al,byte ptr [si]
    dec si
    call tn_normalize
    mov byte ptr es:[di],al
    dec di
    loop tn_device_publish_back
    jmp tn_device_prefix
tn_device_publish_byte:
    lodsb
    call tn_normalize
    stosb
    loop tn_device_publish_byte
tn_device_prefix:
    mov di,word ptr ss:[bp]
    mov al,byte ptr cs:[tn_output]
    stosb
    mov ax,0x2f3a
    stosw
    push cs
    pop ds
    jmp success
tn_publish:
    mov es,word ptr ss:[bp+18]
    mov di,word ptr ss:[bp]
    mov si,offset tn_output
tn_publish_byte:
    lodsb
    stosb
    test al,al
    jnz tn_publish_byte
    jmp success
tn_file_error:
    mov ax,2
    jmp error
tn_path_error:
    mov ax,3
    jmp error
tn_component_error:
    mov si,word ptr [tn_next]
    cmp byte ptr es:[si],0
    jne tn_path_error
    jmp tn_file_error
tn_append:
    cmp di,offset tn_output+133
    jae tn_append_full
    mov byte ptr [di],al
    inc di
    clc
    ret
tn_append_full:
    stc
    ret
tn_trim_spaces:
    cmp di,word ptr [tn_begin]
    jbe tn_trim_done
    cmp byte ptr [di-1],' '
    jne tn_trim_done
    dec di
    jmp tn_trim_spaces
tn_trim_done:
    ret
tn_peek:
    mov al,byte ptr es:[si]
tn_normalize:
    cmp al,'a'
    jb tn_normalize_slash
    cmp al,'z'
    ja tn_normalize_slash
    sub al,32
tn_normalize_slash:
    cmp al,'/'
    jne tn_normalized
    mov al,'\\'
tn_normalized:
    ret
tn_read:
    call tn_peek
    inc si
    ret
tn_validate_char:
    cmp al,0x20
    jb tn_invalid_char
    push bx
    mov bx,offset tn_forbidden
tn_validate_next:
    cmp byte ptr [bx],0
    je tn_valid_char
    cmp al,byte ptr [bx]
    je tn_invalid_char_pop
    inc bx
    jmp tn_validate_next
tn_invalid_char_pop:
    pop bx
tn_invalid_char:
    stc
    ret
tn_valid_char:
    pop bx
    clc
    ret
tn_device:
    # Match the whole unqualified basename, allowing a normal extension.
    push si
    push di
    push bx
    push cx
    mov bx,offset tn_device_base
    xor cx,cx
tn_device_base_copy:
    call tn_read
    test al,al
    jz tn_device_lookup
    cmp al,'.'
    je tn_device_extension
    cmp cx,8
    jae tn_device_no
    mov byte ptr [bx],al
    inc bx
    inc cx
    jmp tn_device_base_copy
tn_device_extension:
    # The extension still must not contain a directory separator or colon.
    call tn_read
    test al,al
    jz tn_device_lookup
    cmp al,'\\'
    je tn_device_no
    cmp al,'.'
    je tn_device_no
    call tn_validate_char
    jc tn_device_no
    jmp tn_device_extension
tn_device_lookup:
    mov word ptr [tn_device_end],si
    mov byte ptr [bx],0
    mov bx,offset tn_device_names
tn_device_next:
    cmp byte ptr [bx],0
    je tn_device_no
    mov si,offset tn_device_base
    mov di,bx
tn_device_compare:
    mov al,byte ptr [di]
    cmp al,byte ptr [si]
    jne tn_device_skip
    inc si
    inc di
    test al,al
    jnz tn_device_compare
    pop cx
    pop bx
    pop di
    pop si
    clc
    ret
tn_device_skip:
    cmp byte ptr [bx],0
    je tn_device_skip_done
    inc bx
    jmp tn_device_skip
tn_device_skip_done:
    inc bx
    jmp tn_device_next
tn_device_no:
    pop cx
    pop bx
    pop di
    pop si
    stc
    ret
tn_device_names: .asciz "CON","NUL","AUX","PRN","CLOCK$","COM1","COM2","COM3","COM4","LPT1","LPT2","LPT3",""
tn_device_base: .space 9
tn_forbidden: .asciz "\"<>|+=,;[]:"
tn_output: .space 134
tn_floor: .word 0
tn_begin: .word 0
tn_next: .word 0
tn_device_end: .word 0
tn_drive_number: .byte 0
tn_extension: .byte 0
tn_star: .byte 0

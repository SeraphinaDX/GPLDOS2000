# SPDX-License-Identifier: GPL-3.0-only
# Original lexical AH60 implementation. Work in private buffers so errors do
# not publish a partial destination. No disk lookup or cwd mutation is needed.
system_truename:
    mov es,word ptr ss:[bp+16]
    mov si,word ptr ss:[bp+2]
    mov di,offset tn_input
    xor cx,cx
tn_capture:
    mov al,byte ptr es:[si]
    inc si
    cmp al,'a'
    jb tn_capture_slash
    cmp al,'z'
    ja tn_capture_slash
    sub al,32
tn_capture_slash:
    cmp al,'/'
    jne tn_capture_store
    mov al,'\\'
tn_capture_store:
    mov byte ptr [di],al
    inc di
    test al,al
    jz tn_captured
    inc cx
    cmp cx,127
    jb tn_capture
    jmp tn_path_error
tn_captured:
    mov si,offset tn_input
    mov di,offset tn_output
    cmp word ptr [si],0x5c5c
    je tn_unc
    mov al,byte ptr [current_drive]
    cmp byte ptr [si+1],':'
    jne tn_drive
    mov al,byte ptr [si]
    sub al,'A'
    add si,2
tn_drive:
    cmp byte ptr [si],0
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
    mov byte ptr [tn_output+2],'/'
tn_device_copy:
    lodsb
    mov byte ptr [di],al
    inc di
    test al,al
    jnz tn_device_copy
    jmp tn_publish
tn_regular:
    cmp byte ptr [si],'\\'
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
    jc tn_path_error
    jmp tn_cwd
tn_components:
    cmp byte ptr [si],0
    je tn_terminate
    cmp byte ptr [si],'\\'
    jne tn_component
    inc si
    cmp di,offset tn_output+3
    je tn_components
    cmp byte ptr [di-1],'\\'
    je tn_components
    mov al,'\\'
    call tn_append
    jc tn_path_error
    jmp tn_components
tn_component:
    # A component follows the cwd or a previous component after a separator.
    cmp di,offset tn_output+3
    je tn_component_start
    cmp byte ptr [di-1],'\\'
    je tn_component_start
    mov al,'\\'
    call tn_append
    jc tn_path_error
tn_component_start:
    mov bx,si
tn_find_end:
    mov al,byte ptr [si]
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
    cmp byte ptr [bx],'.'
    jne tn_name
    cmp cx,1
    je tn_dot
    cmp cx,2
    jne tn_file_error
    cmp byte ptr [bx+1],'.'
    jne tn_file_error
    # Remove the separator before this component and its parent component.
    cmp di,offset tn_output+3
    je tn_path_error
    dec di
tn_parent_scan:
    cmp di,offset tn_output+3
    je tn_component_finished
    cmp byte ptr [di-1],'\\'
    je tn_parent_found
    dec di
    jmp tn_parent_scan
tn_parent_found:
    dec di
    jmp tn_component_finished
tn_dot:
    cmp di,offset tn_output+3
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
    lodsb
    cmp al,'.'
    je tn_extension_start
    cmp al,':'
    je tn_file_error
    cmp al,0x20
    jb tn_file_error
    cmp al,' '
    jne tn_name_nonspace
    test dx,dx
    jz tn_file_error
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
    jc tn_path_error
    inc dx
    jmp tn_name_char
tn_expand_star:
    mov byte ptr [tn_star],1
tn_star_fill:
    mov al,'?'
    call tn_append
    jc tn_path_error
    inc dx
    cmp dx,cx
    jb tn_star_fill
    jmp tn_name_char
tn_extension_start:
    cmp byte ptr [tn_extension],0
    jne tn_file_error
    test dx,dx
    jz tn_file_error
    mov byte ptr [tn_extension],1
    mov byte ptr [tn_star],0
    xor dx,dx
    mov al,'.'
    call tn_append
    jc tn_path_error
    jmp tn_name_char
tn_name_end:
    cmp byte ptr [tn_extension],0
    je tn_component_finished
    test dx,dx
    jnz tn_component_finished
    dec di
tn_component_finished:
    mov si,word ptr [tn_next]
    jmp tn_components
tn_terminate:
    mov byte ptr [di],0
    jmp tn_publish
tn_unc:
    # UNC spelling is lexical; a redirector is not required for this copy.
    lodsb
    mov byte ptr [di],al
    inc di
    test al,al
    jnz tn_unc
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
tn_append:
    cmp di,offset tn_output+127
    jae tn_append_full
    mov byte ptr [di],al
    inc di
    clc
    ret
tn_append_full:
    stc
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
    lodsb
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
    lodsb
    test al,al
    jz tn_device_lookup
    cmp al,'\\'
    je tn_device_no
    cmp al,':'
    je tn_device_no
    jmp tn_device_extension
tn_device_lookup:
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
tn_input: .space 128
tn_output: .space 128
tn_next: .word 0
tn_drive_number: .byte 0
tn_extension: .byte 0
tn_star: .byte 0

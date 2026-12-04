# SPDX-License-Identifier: GPL-3.0-only
# Original PATH environment command; executable search uses the same finder.
builtin_path:
    mov si,word ptr [arguments]
    cmp byte ptr [si],'='
    je path_equals
    cmp byte ptr [si],0
    je path_query
    jmp path_set
path_equals:
    inc si
    call skip_space
    cmp byte ptr [si],0
    je path_query
path_set:
    mov di,offset path_assignment
    mov dword ptr [di],0x48544150
    mov byte ptr [di+4],'='
    add di,5
path_copy:
    lodsb
    test al,al
    jz path_copied
    cmp al,' '
    je path_tail
    cmp al,9
    je path_tail
    call uppercase
    cmp di,offset path_assignment+83
    jae path_invalid
    mov byte ptr [di],al
    inc di
    jmp path_copy
path_tail:
    call skip_space
    cmp byte ptr [si],0
    jne path_extra
    xor al,al
path_copied:
    mov byte ptr [di],0
    cmp word ptr [path_assignment+5],0x003b
    jne path_commit
    mov byte ptr [path_assignment+5],0
path_commit:
    mov word ptr [arguments],offset path_assignment
    mov byte ptr [environment_force_empty],1
    jmp environment_set
path_extra:
    jmp directory_extra
path_invalid:
    jmp environment_syntax
path_query:
    call path_environment_find
    jc path_no_path
    cmp byte ptr es:[si],0
    je path_no_path
    lea dx,[si-5]
    push ds
    push es
    pop ds
    call print
    pop ds
    mov dx,offset newline
    call print
    jmp path_done
path_no_path:
    mov dx,offset path_empty_text
    call print
path_done:
    push cs
    pop es
    clc
    ret
path_environment_find:
    mov ax,word ptr [0x2c]
    test ax,ax
    jz path_not_found
    mov es,ax
    xor bx,bx
path_find_next:
    cmp bx,0x7ffa
    jae path_not_found
    cmp byte ptr es:[bx],0
    je path_not_found
    cmp dword ptr es:[bx],0x48544150
    jne path_find_skip
    cmp byte ptr es:[bx+4],'='
    jne path_find_skip
    lea si,[bx+5]
    clc
    ret
path_find_skip:
    cmp bx,0x8000
    jae path_not_found
    cmp byte ptr es:[bx],0
    je path_find_advance
    inc bx
    jmp path_find_skip
path_find_advance:
    inc bx
    jmp path_find_next
path_not_found:
    stc
    ret
path_empty_text: .asciz "No Path\r\n\r\n"
path_assignment: .space 84

# Enter only after current-directory lookup failed. Preserve explicit path use.
command_path_lookup:
    mov word ptr [path_search_error],ax
    cmp ax,2
    je path_search_begin
    cmp ax,3
    jne path_search_failed
path_search_begin:
    cmp byte ptr [shell_implicit_extension],0
    je path_save_begin
    mov di,word ptr [shell_suffix]
    mov word ptr [di],0x422e
    mov word ptr [di+2],0x5441
    call path_exec_check
    jnc path_search_found
    cmp ax,2
    je path_save_begin
    cmp ax,3
    jne path_search_failed
path_save_begin:
    push cs
    pop es
    mov si,offset exec_filename
    mov di,offset path_program
path_save_program:
    lodsb
    cmp al,':'
    je path_search_failed
    cmp al,'\\'
    je path_search_failed
    cmp al,'/'
    je path_search_failed
    stosb
    test al,al
    jnz path_save_program
    cmp byte ptr [shell_implicit_extension],0
    je path_search_environment
    mov byte ptr [di-5],0
path_search_environment:
    call path_environment_find
    jc path_search_failed
    mov ax,es
    mov word ptr [path_environment_segment],ax
    mov word ptr [path_cursor],si
path_search_component:
    mov es,word ptr [path_environment_segment]
    mov si,word ptr [path_cursor]
    mov di,offset exec_filename
    mov byte ptr [path_component_skipped],0
path_component_copy:
    cmp si,0x8000
    jae path_search_failed
    mov al,byte ptr es:[si]
    inc si
    test al,al
    jz path_component_last
    cmp al,';'
    je path_component_more
    cmp di,offset exec_filename+63
    jae path_component_too_long
    mov byte ptr [di],al
    inc di
    jmp path_component_copy
path_component_too_long:
    mov byte ptr [path_component_skipped],1
    jmp path_component_copy
path_component_last:
    mov byte ptr [path_last_component],1
    jmp path_component_ready
path_component_more:
    mov byte ptr [path_last_component],0
path_component_ready:
    mov word ptr [path_cursor],si
    cmp byte ptr [path_component_skipped],0
    jne path_search_next
    cmp di,offset exec_filename
    je path_append_program
    cmp byte ptr [di-1],'\\'
    je path_append_program
    cmp byte ptr [di-1],':'
    je path_append_program
    cmp di,offset exec_filename+63
    jae path_search_next
    mov byte ptr [di],'\\'
    inc di
path_append_program:
    mov si,offset path_program
path_program_copy:
    lodsb
    test al,al
    jz path_program_ready
    cmp di,offset exec_filename+63
    jae path_search_next
    mov byte ptr [di],al
    inc di
    jmp path_program_copy
path_program_ready:
    mov byte ptr [di],0
    cmp byte ptr [shell_implicit_extension],0
    je path_check_candidate
    cmp di,offset exec_filename+59
    ja path_search_next
    mov word ptr [path_suffix],di
    mov word ptr [di],0x432e
    mov word ptr [di+2],0x4d4f
    mov byte ptr [di+4],0
    call path_exec_check
    jnc path_search_found
    cmp ax,2
    je path_check_exe
    cmp ax,3
    jne path_search_failed
path_check_exe:
    mov di,word ptr [path_suffix]
    mov word ptr [di],0x452e
    mov word ptr [di+2],0x4558
path_check_candidate:
    call path_exec_check
    jnc path_search_found
    cmp byte ptr [shell_implicit_extension],0
    je path_candidate_missed
    cmp ax,2
    je path_check_bat
    cmp ax,3
    jne path_search_failed
path_check_bat:
    mov di,word ptr [path_suffix]
    mov word ptr [di],0x422e
    mov word ptr [di+2],0x5441
    call path_exec_check
    jnc path_search_found
path_candidate_missed:
    cmp ax,2
    je path_search_next
    cmp ax,3
    jne path_search_failed
path_search_next:
    cmp byte ptr [path_last_component],0
    je path_search_component
path_search_failed:
    mov ax,word ptr [path_search_error]
    push cs
    pop es
    stc
    ret
path_search_found:
    push cs
    pop es
    clc
    ret
path_environment_segment: .word 0
path_cursor: .word 0
path_suffix: .word 0
path_last_component: .byte 0
path_component_skipped: .byte 0
path_program: .space 68

# Preserve DOS failures across string/path parsing, which uses AL and AX.
path_exec_check:
    call shell_exec_check
    jnc path_exec_checked
    mov word ptr [path_search_error],ax
path_exec_checked:
    ret
path_search_error: .word 0

# SPDX-License-Identifier: GPL-3.0-only
# Original LOADHIGH/LH frontend. No-UMB fallback uses the shared external EXEC
# path. Actual upper-memory arenas and region placement remain unimplemented.
builtin_loadhigh:
    pusha
    push es
    mov si,word ptr [arguments]
loadhigh_help_scan:
    lodsb
    test al,al
    jz loadhigh_parse_begin
    cmp al,'/'
    jne loadhigh_help_scan
    cmp byte ptr [si],'?'
    jne loadhigh_help_scan
    mov dx,offset loadhigh_help
    call print
    jmp loadhigh_done
loadhigh_parse_begin:
    mov si,word ptr [arguments]
loadhigh_parse:
    call skip_space
    cmp byte ptr [si],0
    je loadhigh_missing
    cmp byte ptr [si],'/'
    jne loadhigh_launch
    mov al,byte ptr [si+1]
    call uppercase
    cmp al,'S'
    je loadhigh_shrink
    cmp al,'L'
    jne loadhigh_switch
    add si,2
    cmp byte ptr [si],':'
    jne loadhigh_argument
loadhigh_region_next:
    inc si
    call loadhigh_number
    jc loadhigh_region_error
    cmp al,15
    ja loadhigh_region_error
    cmp byte ptr [si],','
    jne loadhigh_region_end
    inc si
    call loadhigh_number
    jc loadhigh_argument
loadhigh_region_end:
    cmp byte ptr [si],';'
    je loadhigh_region_next
    cmp byte ptr [si],0
    je loadhigh_parse
    cmp byte ptr [si],' '
    je loadhigh_parse
    cmp byte ptr [si],9
    je loadhigh_parse
    cmp byte ptr [si],'/'
    je loadhigh_parse
    jmp loadhigh_argument
loadhigh_shrink:
    add si,2
    jmp loadhigh_parse
loadhigh_launch:
    # Reprocess the raw suffix so target parameters/redirection survive.
    mov bx,si
    sub bx,offset shell_line
    shl bx,1
    mov si,word ptr [shell_sources+bx]
    call shell_redirect_cleanup
    mov word ptr [shell_saved_in],0xffff
    mov word ptr [shell_saved_out],0xffff
    push cs
    pop es
    mov di,offset line
loadhigh_copy_target:
    lodsb
    stosb
    test al,al
    jnz loadhigh_copy_target
    call shell_redirect_parse
    jc loadhigh_argument
    # LOADHIGH's child tail excludes parser-inserted redirection gaps.
    mov si,offset shell_line
    mov di,si
loadhigh_compact_tail:
    cmp word ptr [command_gap_count],0
    je loadhigh_compact_copy
    cmp si,word ptr [command_gaps]
    je loadhigh_compact_skip
    cmp word ptr [command_gap_count],2
    jb loadhigh_compact_copy
    cmp si,word ptr [command_gaps+2]
    je loadhigh_compact_skip
loadhigh_compact_copy:
    lodsb
    stosb
    test al,al
    jnz loadhigh_compact_tail
    jmp loadhigh_target_ready
loadhigh_compact_skip:
    inc si
    jmp loadhigh_compact_tail
loadhigh_target_ready:
    mov byte ptr [loadhigh_active],1
    call shell_exec_command
    mov byte ptr [loadhigh_active],0
    jc loadhigh_exec_error
    mov ah,0x4d
    int 0x21
    mov byte ptr [command_status],al
    jmp loadhigh_done
loadhigh_exec_error:
    cmp ax,0xffff
    je loadhigh_batch
    mov dx,offset dir_file_error_text
    jmp loadhigh_error
loadhigh_missing:
    mov dx,offset loadhigh_missing_text
    jmp loadhigh_error
loadhigh_switch:
    mov dx,offset loadhigh_switch_text
    jmp loadhigh_error
loadhigh_argument:
    mov dx,offset loadhigh_argument_text
    jmp loadhigh_error
loadhigh_region_error:
    mov dx,offset loadhigh_region_text
    jmp loadhigh_error
loadhigh_batch:
    mov dx,offset loadhigh_batch_text
loadhigh_error:
    call directory_print_error
loadhigh_done:
    pop es
    popa
    clc
    ret

# Unsigned32-bit decimal/0x hexadecimal, stopping before the delimiter.
# EAX=result, SI=end. Reject missing digits and arithmetic overflow.
loadhigh_number:
    xor eax,eax
    mov ebx,10
    cmp byte ptr [si],'0'
    jne loadhigh_number_begin
    mov dl,byte ptr [si+1]
    or dl,0x20
    cmp dl,'x'
    jne loadhigh_number_begin
    add si,2
    mov ebx,16
loadhigh_number_begin:
    xor cx,cx
loadhigh_digit:
    movzx edi,byte ptr [si]
    cmp edi,'0'
    jb loadhigh_number_end
    cmp edi,'9'
    jbe loadhigh_decimal_digit
    cmp bx,16
    jne loadhigh_number_end
    or edi,0x20
    sub edi,'a'
    cmp edi,5
    ja loadhigh_number_end
    add edi,10
    jmp loadhigh_accumulate
loadhigh_decimal_digit:
    sub edi,'0'
loadhigh_accumulate:
    mul ebx
    test edx,edx
    jnz loadhigh_number_bad
    add eax,edi
    jc loadhigh_number_bad
    inc si
    inc cx
    jmp loadhigh_digit
loadhigh_number_end:
    jcxz loadhigh_number_bad
    clc
    ret
loadhigh_number_bad:
    stc
    ret
loadhigh_active: .byte 0
loadhigh_missing_text: .asciz "Required parameter missing\r\n"
loadhigh_switch_text: .asciz "Unrecognized switch\r\n"
loadhigh_argument_text: .asciz "LoadHigh: Invalid argument\r\n"
loadhigh_region_text: .asciz "A bad UMB number has been specified\r\n"
loadhigh_batch_text: .asciz "Cannot Loadhigh batch file\r\n"
loadhigh_help: .asciz "Loads a program into the upper memory area.\r\n\r\nLOADHIGH [drive:][path]filename [parameters]\r\nLOADHIGH [/L:region1[,minsize1][;region2[,minsize2]...]]\r\n         [drive:][path]filename [parameters]\r\n\r\n/L:region1[,minsize1][;region2[,minsize2]]...\r\n            Specifies the region(s) of memory into which to load\r\n            the program.  Region1 specifies the number of the first\r\n            memory region; minsize1 specifies the minimum size, if\r\n            any, for region1.  Region2 and minsize2 specify the\r\n            number and minimum size of the second region, if any.\r\n            You can specify as many regions as you want.\r\n[drive:][path]filename\r\n            Specifies the location and name of the program.\r\n\r\nparameters  Specifies any command-line information required by\r\n            the program.\r\n"

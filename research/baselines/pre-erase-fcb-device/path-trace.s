# Bounded filenames for loader-stage failures; diagnostics only, port E9.
trace_path_request:
    cmp ah, 0x4b
    je trace_path_exec
    cmp ah, 0x43
    je trace_path_check
    cmp ah, 0x3d
    jne trace_path_return
trace_path_check:
    cmp byte ptr [trace_path_left], 0
    je trace_path_return
    jmp trace_path_begin
trace_path_exec:
    mov byte ptr [trace_path_left], 64
    mov byte ptr [trace_error_left], 64
trace_path_begin:
    dec byte ptr [trace_path_left]
    pusha
    push es
    mov dx, ax
    mov si, offset trace_path_prefix
    call trace_text
    call trace_word
    mov al, ' '
    out 0xe9, al
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    mov cx, 128
trace_path_char:
    mov al, byte ptr es:[si]
    test al, al
    jz trace_path_end
    out 0xe9, al
    inc si
    loop trace_path_char
trace_path_end:
    call trace_end
    pop es
    popa
trace_path_return:
    ret
trace_path_left: .byte 0
trace_path_prefix: .asciz "[INT21 path AX="

trace_caller_prefix: .asciz "[INT21 caller "


    mov si, offset trace_caller_prefix
    call trace_text
    mov dx, word ptr ss:[bp+22]
    call trace_word
    mov al, ':'
    out 0xe9, al
    mov dx, word ptr ss:[bp+20]
    call trace_word
    call trace_end
trace_caller_prefix: .asciz "[INT21 caller "

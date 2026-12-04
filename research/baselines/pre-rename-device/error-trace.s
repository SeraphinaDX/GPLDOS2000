# Original development diagnostic, preserved before freeing kernel near-code.
trace_error:
    cmp byte ptr [trace_error_left], 0
    je trace_error_done
    dec byte ptr [trace_error_left]
    pusha
    mov bx, ax
    mov dx, word ptr ss:[bp+14]
    mov si, offset trace_error_prefix
    call trace_text
    call trace_word
    mov si, offset trace_error_middle
    call trace_text
    mov dx, bx
    call trace_word
    call trace_end
    popa
trace_error_done:
    ret
trace_error_prefix: .asciz "[INT21 error FN="
trace_error_middle: .asciz " AX="
trace_error_left: .byte 64

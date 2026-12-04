# SPDX-License-Identifier: GPL-3.0-only
# Original flat character driver; private observations follow the standard header.
.intel_syntax noprefix
.code16
.global _start
_start:
    .long 0xffffffff
    .word 0x8000
    .word strategy, interrupt
    .ascii "GLTEST  "
    .word info
strategy:
    mov word ptr cs:[request],bx
    mov word ptr cs:[request+2],es
    retf
interrupt:
    pushf
    pushad
    push ds
    push es
    les bx,dword ptr cs:[request]
    mov al,byte ptr es:[bx+2]
    test al,al
    jz initialize
    cmp al,4
    je read
    cmp al,8
    je write
    cmp al,9
    je write
    cmp al,5
    je peek
    cmp al,7
    je flush
    cmp al,13
    je opened
    cmp al,14
    je closed
    cmp al,6
    je okay
    cmp al,10
    je okay
    cmp al,11
    je okay
    mov word ptr es:[bx+3],0x8103
    jmp done
read:
    inc word ptr cs:[info+132]
    mov cx,word ptr es:[bx+18]
    mov word ptr cs:[info+140],cx
    push es
    push bx
    les di,dword ptr es:[bx+14]
    jcxz read_done
read_byte:
    movzx si,byte ptr cs:[cursor]
    mov al,byte ptr cs:[pattern+si]
    stosb
    inc si
    cmp si,6
    jb cursor_ready
    xor si,si
cursor_ready:
    mov ax,si
    mov byte ptr cs:[cursor],al
    loop read_byte
read_done:
    pop bx
    pop es
    jmp okay
write:
    inc word ptr cs:[info+134]
    mov cx,word ptr es:[bx+18]
    push ds
    lds si,dword ptr es:[bx+14]
    jcxz write_done
write_byte:
    lodsb
    mov di,word ptr cs:[info+142]
    cmp di,32
    jae write_next
    mov byte ptr cs:[info+144+di],al
    inc word ptr cs:[info+142]
write_next:
    loop write_byte
write_done:
    pop ds
    jmp okay
peek:
    movzx si,byte ptr cs:[cursor]
    mov al,byte ptr cs:[pattern+si]
    mov byte ptr es:[bx+13],al
    jmp okay
flush:
    mov byte ptr cs:[cursor],0
    jmp okay
opened:
    inc word ptr cs:[info+136]
    jmp okay
closed:
    inc word ptr cs:[info+138]
okay:
    mov word ptr es:[bx+3],0x0100
done:
    pop es
    pop ds
    popad
    popf
    retf
request: .long 0
cursor: .byte 0
pattern: .byte 65,13,66,26,67,13
info:
    .ascii "DRIV"
    .space 24
    .word 0,0,0,0
    .space 96
    .word 0,0,0,0,0,0
    .space 32
resident_end:
initialize:
    mov ax,ds
    mov word ptr cs:[info+28],ax
    mov ax,es
    mov word ptr cs:[info+30],ax
    mov word ptr cs:[info+32],bx
    xor si,si
    mov cx,24
snapshot:
    mov al,byte ptr es:[bx+si]
    mov byte ptr cs:[info+4+si],al
    inc si
    loop snapshot
    push ds
    push si
    lds si,dword ptr es:[bx+18]
    xor di,di
    mov cx,96
tail_copy:
    lodsb
    test al,al
    jz tail_done
    cmp al,13
    je tail_done
    mov byte ptr cs:[info+36+di],al
    inc di
    loop tail_copy
tail_done:
    mov word ptr cs:[info+34],di
    pop si
    pop ds
    mov word ptr es:[bx+14],offset resident_end
    mov ax,cs
    mov word ptr es:[bx+16],ax
    jmp okay

# SPDX-License-Identifier: GPL-3.0-only
# Random block operations reuse single-record I/O and restore the public DTA.
fcb_blocks:
    mov word ptr [fcb_block_done], 0
    mov byte ptr [fcb_block_limit], 0
    mov eax, dword ptr [dta]
    mov dword ptr [fcb_block_saved_dta], eax
    call fcb_get
    jc fcb_block_failed
    movzx ecx, word ptr es:[di+14]
    test ecx, ecx
    jz fcb_block_failed
    mov word ptr [fcb_block_size], cx
    mov ax, word ptr ss:[bp+12]
    mov word ptr [fcb_block_left], ax
    test ax, ax
    jz fcb_block_zero
    movzx eax, ax
    mul ecx
    movzx edx, word ptr [dta]
    add eax, edx
    cmp eax, 0x10000
    jb fcb_block_next
    mov byte ptr [fcb_block_limit], 2
    # PC DOS also reports AL=2 when the transfer ends exactly at 10000h.
    # PC DOS transfers the records that fit, then reports AL=2 with CX
    # equal to that count. Do not wrap the buffer for a further record.
    movzx edx, word ptr [dta]
    mov eax, 0x10000
    sub eax, edx
    xor edx, edx
    div ecx
    movzx edx, word ptr [fcb_block_left]
    cmp edx, eax
    jbe fcb_block_next
    mov word ptr [fcb_block_left], ax
    mov byte ptr [fcb_block_limit], 2
    test ax, ax
    jz fcb_block_wrap
fcb_block_next:
    mov ah, 0x21
    cmp byte ptr ss:[bp+15], 0x27
    je fcb_block_call
    mov ah, 0x22
fcb_block_call:
    mov dx, word ptr ss:[bp+10]
    call sft_public_export
    push ds
    mov ds, word ptr ss:[bp+16]
    int 0x21
    pop ds
    cmp al, 1
    je fcb_block_finish
    cmp al, 2
    je fcb_block_finish
    mov byte ptr [fcb_block_result], al
    inc word ptr [fcb_block_done]
    les di, dword ptr [fcb_user]
    call fcb_load_random
    inc eax
    push eax
    call fcb_store_random
    pop eax
    call fcb_store_sequential
    mov ax, word ptr [fcb_block_size]
    add word ptr [dta], ax
    mov al, byte ptr [fcb_block_result]
    cmp al, 3
    je fcb_block_finish
    dec word ptr [fcb_block_left]
    jnz fcb_block_next
    mov al, byte ptr [fcb_block_limit]
    jmp fcb_block_finish
fcb_block_zero:
    call fcb_load_random
    push eax
    call fcb_store_sequential
    pop eax
    cmp byte ptr ss:[bp+15], 0x27
    je fcb_block_ok
    mul ecx
    test edx, edx
    jnz fcb_block_failed
    mov dword ptr [si+8], eax
    mov dword ptr [fcb_block_end], eax
    mov word ptr [fcb_block_index], bx
    xor bx, bx
    xor cx, cx
    mov ah, 0x40
    mov dx, word ptr [dta]
    push ds
    mov ds, word ptr [dta+2]
    call fcb_bridge
    pop ds
    jc fcb_block_failed
    les di, dword ptr [fcb_user]
    mov ax, word ptr [fcb_block_index]
    call fcb_copy_metadata
    mov eax, dword ptr es:[di+16]
    cmp eax, dword ptr [fcb_block_end]
    jne fcb_block_failed
fcb_block_ok:
    xor al, al
    jmp fcb_block_finish
fcb_block_wrap:
    mov al, 2
    jmp fcb_block_finish
fcb_block_failed:
    mov al, 1
fcb_block_finish:
    mov edx, dword ptr [fcb_block_saved_dta]
    mov dword ptr [dta], edx
    mov dx, word ptr [fcb_block_done]
    mov word ptr ss:[bp+12], dx
    jmp fcb_return

# ES:DI=standard FCB, EAX=random record, with the DOS record-size width rule.
fcb_load_random:
    mov eax, dword ptr es:[di+33]
    cmp word ptr es:[di+14], 64
    jb fcb_load_random_done
    and eax, 0xffffff
fcb_load_random_done:
    ret

fcb_block_saved_dta: .long 0
fcb_block_done: .word 0
fcb_block_left: .word 0
fcb_block_size: .word 0
fcb_block_result: .byte 0
fcb_block_index: .word 0
fcb_block_end: .long 0

fcb_block_limit: .byte 0

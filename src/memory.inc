# SPDX-License-Identifier: GPL-3.0-only
# Conventional-memory arena from 1FFFh to BIOS-reported conventional-memory top.
# The kernel stack ends below the first MCB; child environments are arena blocks.
mem_init:
    push es
    int 0x12
    cmp ax, 128
    jbe mem_no_ram
    cmp ax, 640
    jbe mem_limit_ok
    mov ax, 640
mem_limit_ok:
    shl ax, 6
    mov word ptr [arena_limit], ax
    sub ax, 0x2000
    mov dx, ax
    mov ax, 0x1fff
    mov es, ax
    mov byte ptr es:[0], 'Z'
    mov word ptr es:[1], 0
    mov word ptr es:[3], dx
    pop es
    clc
    ret
mem_no_ram:
    pop es
    mov ax, 8
    stc
    ret

# Coalesce adjacent free blocks. Only internally produced headers are traversed.
mem_merge:
    push ax
    push bx
    push dx
    push es
    mov ax, 0x1fff
mem_merge_scan:
    mov es, ax
    cmp byte ptr es:[0], 'Z'
    je mem_merge_done
    mov bx, word ptr es:[3]
    inc bx
    add bx, ax
    cmp word ptr es:[1], 0
    jne mem_merge_advance
    mov es, bx
    cmp word ptr es:[1], 0
    jne mem_merge_advance
    mov dx, word ptr es:[3]
    inc dx
    mov bl, byte ptr es:[0]
    mov es, ax
    add word ptr es:[3], dx
    mov byte ptr es:[0], bl
    jmp mem_merge_scan
mem_merge_advance:
    mov ax, bx
    jmp mem_merge_scan
mem_merge_done:
    pop es
    pop dx
    pop bx
    pop ax
    ret

# BX=requested paragraphs, DX=owner. AX=allocated segment or 8, BX=max on error.
# ES is scratch. Caller must preserve any process-frame BP.
mem_alloc:
    mov al,byte ptr [allocation_strategy]
    and al,3
    mov byte ptr [allocation_fit],al
    call mem_merge
    mov si, bx
    xor di, di
    mov word ptr [alloc_candidate], 0
    mov word ptr [alloc_best_size], 0xffff
    mov ax, 0x1fff
mem_alloc_scan:
    mov es, ax
    cmp word ptr es:[1], 0
    jne mem_alloc_next
    mov cx, word ptr es:[3]
    cmp cx, di
    jbe mem_alloc_size
    mov di, cx
mem_alloc_size:
    test si, si
    jz mem_alloc_next
    cmp cx, si
    jb mem_alloc_next
    cmp byte ptr [allocation_fit], 0
    je mem_alloc_found
    cmp byte ptr [allocation_fit], 2
    je mem_alloc_remember
    cmp cx, word ptr [alloc_best_size]
    jae mem_alloc_next
mem_alloc_remember:
    mov word ptr [alloc_candidate], ax
    mov word ptr [alloc_best_size], cx
mem_alloc_next:
    cmp byte ptr es:[0], 'Z'
    je mem_alloc_choose
    add ax, word ptr es:[3]
    inc ax
    jmp mem_alloc_scan
mem_alloc_choose:
    mov ax, word ptr [alloc_candidate]
    test ax, ax
    jz mem_alloc_fail
    mov es, ax
    mov cx, word ptr es:[3]
mem_alloc_found:
    cmp byte ptr [allocation_fit], 2
    je mem_alloc_tail
    mov word ptr es:[1], dx
    cmp cx, si
    je mem_alloc_whole
    sub cx, si
    dec cx
    mov bl, byte ptr es:[0]
    mov byte ptr es:[0], 'M'
    mov word ptr es:[3], si
    push ax
    add ax, si
    inc ax
    mov es, ax
    mov byte ptr es:[0], bl
    mov word ptr es:[1], 0
    mov word ptr es:[3], cx
    pop ax
mem_alloc_whole:
    inc ax
    clc
    ret
# Last fit takes the high end of the highest fitting free block.
mem_alloc_tail:
    cmp cx, si
    je mem_alloc_tail_whole
    sub cx, si
    mov bl, byte ptr es:[0]
    mov byte ptr es:[0], 'M'
    dec cx
    mov word ptr es:[3], cx
    inc cx
    add ax, cx
    mov es, ax
    mov byte ptr es:[0], bl
    mov word ptr es:[3], si
mem_alloc_tail_whole:
    mov word ptr es:[1], dx
    inc ax
    clc
    ret
mem_alloc_fail:
    mov bx, di
    mov ax, 8
    stc
    ret

# AX=data segment. Find exact arena member; return ES=header, or AX=9/carry.
mem_find:
    mov dx, ax
    mov ax, 0x1fff
mem_find_scan:
    mov es, ax
    mov cx, ax
    inc cx
    cmp cx, dx
    je mem_find_ok
    cmp byte ptr es:[0], 'Z'
    je mem_find_bad
    cmp byte ptr es:[0], 'M'
    jne mem_find_bad
    add ax, word ptr es:[3]
    jc mem_find_bad
    inc ax
    cmp ax, word ptr [arena_limit]
    jb mem_find_scan
mem_find_bad:
    mov ax, 9
    stc
    ret
mem_find_ok:
    cmp byte ptr es:[0], 'M'
    je mem_find_owner
    cmp byte ptr es:[0], 'Z'
    jne mem_find_bad
mem_find_owner:
    cmp word ptr es:[1], 0
    je mem_find_bad
    clc
    ret

# ES=MCB, BX=new size. AX=8/BX=largest possible on growth failure.
mem_resize:
    call mem_merge
    mov ax, es
    mov cx, word ptr es:[3]
    cmp bx, cx
    jbe mem_resize_shrink
    cmp byte ptr es:[0], 'Z'
    je mem_resize_fail
    mov dx, ax
    add dx, cx
    inc dx
    mov es, dx
    cmp word ptr es:[1], 0
    jne mem_resize_no_next
    add cx, word ptr es:[3]
    inc cx
    cmp bx, cx
    ja mem_resize_no_next
    mov dl, byte ptr es:[0]
    mov es, ax
    mov byte ptr es:[0], dl
    mov word ptr es:[3], cx
    jmp mem_resize_shrink
mem_resize_no_next:
    mov es, ax
    jmp mem_resize_fail
mem_resize_shrink:
    cmp bx, cx
    je mem_resize_ok
    sub cx, bx
    dec cx
    mov dl, byte ptr es:[0]
    mov word ptr es:[3], bx
    mov byte ptr es:[0], 'M'
    push es
    add ax, bx
    inc ax
    mov es, ax
    mov byte ptr es:[0], dl
    mov word ptr es:[1], 0
    mov word ptr es:[3], cx
    pop es
    call mem_merge
mem_resize_ok:
    clc
    ret
mem_resize_fail:
    mov bx, cx
    mov ax, 8
    stc
    ret

memory_allocate:
    mov bx, word ptr ss:[bp+8]
    mov dx, word ptr [current_psp]
    call mem_alloc
    jc memory_error
    mov word ptr ss:[bp+14], ax
    jmp success
memory_free:
    mov ax, word ptr ss:[bp+18]
    call mem_find
    jc error
    mov word ptr es:[1], 0
    call mem_merge
    jmp success
memory_resize:
    mov ax, word ptr ss:[bp+18]
    call mem_find
    jc error
    mov bx, word ptr ss:[bp+8]
    call mem_resize
    jc memory_error
    # Keep the PSP allocation-limit field consistent when resizing the process.
    mov ax, word ptr ss:[bp+18]
    cmp ax, word ptr [current_psp]
    jne success
    mov es, ax
    add ax, bx
    mov word ptr es:[2], ax
    jmp success
memory_error:
    mov word ptr ss:[bp+8], bx
    jmp error

# Free all blocks owned by the terminating PSP. DS=CS, AX=owner.
mem_release_owner:
    push ax
    mov dx, ax
    mov ax, 0x1fff
mem_release_scan:
    mov es, ax
    cmp word ptr es:[1], dx
    jne mem_release_next
    mov word ptr es:[1], 0
mem_release_next:
    cmp byte ptr es:[0], 'Z'
    je mem_release_done
    add ax, word ptr es:[3]
    inc ax
    jmp mem_release_scan
mem_release_done:
    call mem_merge
    pop ax
    ret

arena_limit: .word 0

# Full policy byte is retained. With no UMB provider, the measured policies
# use conventional first/best/last fit, including upper-memory request bits.
memory_strategy:
    mov al, byte ptr ss:[bp+14]
    cmp al, 0
    je memory_strategy_get
    cmp al, 1
    je memory_strategy_set
    cmp al, 2
    je memory_umb_get
    cmp al, 3
    je memory_umb_set
memory_strategy_invalid:
    mov ax, 1
    jmp error
memory_strategy_get:
    movzx ax, byte ptr [allocation_strategy]
    mov word ptr ss:[bp+14], ax
    jmp success
memory_strategy_set:
    mov bx, word ptr ss:[bp+8]
    mov ax,bx
    and ax,0xff3f
    cmp ax, 2
    ja memory_strategy_invalid
    mov byte ptr [allocation_strategy], bl
    jmp success
memory_umb_get:
    mov byte ptr ss:[bp+14], 0
    jmp success
memory_umb_set:
    jmp memory_strategy_invalid
allocation_strategy: .byte 0
allocation_fit: .byte 0
alloc_candidate: .word 0
alloc_best_size: .word 0

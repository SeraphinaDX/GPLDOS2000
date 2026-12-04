# SPDX-License-Identifier: GPL-3.0-only
# Inspect and load COM or DOS MZ files. fs_lookup has supplied size/cluster.
exe_prepare:
    mov byte ptr [exe_mz], 0
    mov byte ptr [exe_high], 0
    mov eax, dword ptr [fs_size]
    test eax, eax
    jz exe_invalid
    push cs
    pop es
    xor di, di
    mov di, offset exe_header
    mov cx, 28
    mov edx, eax
    xor eax, eax
    mov si, word ptr [fs_cluster]
    call fs_read_range
    jc exe_return
    cmp ax, 2
    jb exe_com
    cmp word ptr [exe_header], 0x5a4d
    jne exe_com
    cmp ax, 28
    jne exe_invalid
    mov byte ptr [exe_mz], 1
    cmp word ptr [exe_header+26], 0
    jne exe_invalid
    movzx eax, word ptr [exe_header+4]
    test eax, eax
    jz exe_invalid
    shl eax, 9
    movzx edx, word ptr [exe_header+2]
    cmp edx, 511
    ja exe_invalid
    test edx, edx
    jz exe_declared_size
    sub eax, 512
    add eax, edx
exe_declared_size:
    cmp eax, dword ptr [fs_size]
    ja exe_invalid
    movzx edx, word ptr [exe_header+8]
    shl edx, 4
    cmp edx, 28
    jb exe_invalid
    cmp edx, eax
    jae exe_invalid
    mov dword ptr [exe_header_size], edx
    sub eax, edx
    mov dword ptr [exe_module_size], eax
    add eax, 15
    shr eax, 4
    add eax, 16
    mov ebx, eax
    movzx edx, word ptr [exe_header+10]
    add eax, edx
    cmp eax, 0xffff
    ja exe_no_memory
    mov word ptr [exe_min], ax
    movzx edx, word ptr [exe_header+12]
    add ebx, edx
    cmp ebx, 0xffff
    jbe exe_max_ok
    mov ebx, 0xffff
exe_max_ok:
    mov dx, word ptr [exe_header+10]
    or dx, word ptr [exe_header+12]
    jnz exe_regular_max
    # LINK /HIGH: allocate the available block and load at its upper end.
    mov byte ptr [exe_high], 1
    # DOS places /HIGH modules using the whole declared page span, including
    # the final page's unused bytes, less the paragraph-sized header.
    movzx eax, word ptr [exe_header+4]
    shl eax, 5
    movzx edx, word ptr [exe_header+8]
    sub eax, edx
    add eax, 16
    cmp eax, 0xffff
    ja exe_no_memory
    mov word ptr [exe_min], ax
    mov bx, 0xffff
exe_regular_max:
    cmp bx, word ptr [exe_min]
    jb exe_invalid
    mov word ptr [exe_max], bx
    movzx eax, word ptr [exe_header+6]
    test eax, eax
    jz exe_prepared
    shl eax, 2
    movzx edx, word ptr [exe_header+24]
    add eax, edx
    cmp eax, dword ptr [exe_header_size]
    ja exe_invalid
exe_prepared:
    clc
exe_return:
    ret
exe_com:
    mov eax, dword ptr [fs_size]
    cmp eax, 0xfe00
    ja exe_invalid
    add eax, 0x100+2+15
    shr eax, 4
    mov word ptr [exe_min], ax
    mov word ptr [exe_max], 0xffff
    clc
    ret
exe_invalid:
    mov ax, 11
    stc
    ret
exe_no_memory:
    mov ax, 8
    stc
    ret

# Choose the largest permitted allocation that is available, as DOS EXEC does.
exe_allocate:
    mov bx, 0xffff
    mov dx, word ptr [current_psp]
    call mem_alloc
    # The arena is smaller than FFFFh paragraphs, so this queries its maximum.
    cmp bx, word ptr [exe_min]
    jb exe_no_memory
    cmp bx, word ptr [exe_max]
    jbe exe_alloc_size
    mov bx, word ptr [exe_max]
exe_alloc_size:
    mov word ptr [exe_allocation], bx
    mov dx, word ptr [current_psp]
    call mem_alloc
    ret

# exec_segment identifies the allocated PSP. Return prepared CS:IP / SS:SP.
exe_load:
    mov ax, word ptr [exec_segment]
    mov word ptr [exe_entry+2], ax
    mov word ptr [exe_stack+2], ax
    mov word ptr [exe_entry], 0x100
    mov word ptr [exe_stack], 0xfffe
    cmp byte ptr [exe_mz], 0
    jne exe_load_mz
    mov dx, word ptr [exe_allocation]
    cmp dx, 0x1000
    jae exe_com_stack
    shl dx, 4
    sub dx, 2
    mov word ptr [exe_stack], dx
exe_com_stack:
    mov es, ax
    mov di, 0x100
    mov cx, word ptr [fs_size]
    mov edx, dword ptr [fs_size]
    xor eax, eax
    mov si, word ptr [fs_cluster]
    call fs_read_range
    jc exe_return
    mov di, word ptr [exe_stack]
    mov word ptr es:[di], 0
    clc
    ret
exe_load_mz:
    cmp byte ptr [exe_high], 0
    je exe_load_low
    mov dx, word ptr [exe_min]
    sub dx, 16
    add ax, word ptr [exe_allocation]
    sub ax, dx
    jmp exe_load_base_ready
exe_load_low:
    add ax, 16
exe_load_base_ready:
    mov word ptr [exe_load_segment], ax
    mov word ptr [exe_destination], ax
    mov eax, dword ptr [exe_header_size]
    mov dword ptr [exe_file_position], eax
    mov eax, dword ptr [exe_module_size]
    mov dword ptr [exe_remaining], eax
exe_load_chunk:
    mov eax, dword ptr [exe_remaining]
    mov cx, 0x8000
    cmp eax, 0x8000
    jae exe_chunk_size
    mov cx, ax
exe_chunk_size:
    mov word ptr [exe_chunk], cx
    mov es, word ptr [exe_destination]
    xor di, di
    mov eax, dword ptr [exe_file_position]
    mov edx, dword ptr [fs_size]
    mov si, word ptr [fs_cluster]
    call fs_read_range
    jc exe_return
    cmp ax, word ptr [exe_chunk]
    jne exe_invalid
    movzx eax, ax
    add dword ptr [exe_file_position], eax
    sub dword ptr [exe_remaining], eax
    jz exe_relocations
    add word ptr [exe_destination], 0x800
    jmp exe_load_chunk
exe_relocations:
    mov ax, word ptr [exe_header+6]
    mov word ptr [exe_reloc_left], ax
    movzx eax, word ptr [exe_header+24]
    mov dword ptr [exe_file_position], eax
exe_reloc_next:
    cmp word ptr [exe_reloc_left], 0
    je exe_registers
    push cs
    pop es
    mov di, offset exe_reloc
    mov cx, 4
    mov eax, dword ptr [exe_file_position]
    mov edx, dword ptr [fs_size]
    mov si, word ptr [fs_cluster]
    call fs_read_range
    jc exe_return
    cmp ax, 4
    jne exe_invalid
    movzx eax, word ptr [exe_reloc+2]
    shl eax, 4
    movzx edx, word ptr [exe_reloc]
    add eax, edx
    mov edx, eax
    add edx, 2
    cmp edx, dword ptr [exe_module_size]
    ja exe_invalid
    mov bx, ax
    and bx, 15
    shr eax, 4
    add ax, word ptr [exe_load_segment]
    mov es, ax
    mov ax, word ptr [exe_load_segment]
    add word ptr es:[bx], ax
    add dword ptr [exe_file_position], 4
    dec word ptr [exe_reloc_left]
    jmp exe_reloc_next
exe_registers:
    # Add relative CS modulo 16 bits: some real DOS tools use CS=FFF0h/IP=0100h.
    mov ax, word ptr [exe_header+22]
    add ax, word ptr [exe_load_segment]
    mov word ptr [exe_entry+2], ax
    movzx eax, ax
    shl eax, 4
    movzx edx, word ptr [exe_header+20]
    mov word ptr [exe_entry], dx
    add eax, edx
    movzx edx, word ptr [exe_load_segment]
    shl edx, 4
    sub eax, edx
    jc exe_invalid
    cmp eax, dword ptr [exe_module_size]
    jae exe_invalid
    mov ax, word ptr [exe_header+14]
    add ax, word ptr [exe_load_segment]
    mov word ptr [exe_stack+2], ax
    movzx eax, ax
    shl eax, 4
    movzx edx, word ptr [exe_header+16]
    mov word ptr [exe_stack], dx
    test edx, edx
    jnz exe_stack_top
    mov edx, 0x10000
exe_stack_top:
    add eax, edx
    movzx edx, word ptr [exec_segment]
    shl edx, 4
    sub eax, edx
    jc exe_invalid
    movzx edx, word ptr [exe_allocation]
    shl edx, 4
    cmp eax, edx
    ja exe_invalid
    clc
    ret

exe_high: .byte 0
exe_mz: .byte 0
exe_min: .word 0
exe_max: .word 0
exe_allocation: .word 0
exe_load_segment: .word 0
exe_destination: .word 0
exe_chunk: .word 0
exe_reloc_left: .word 0
exe_entry: .word 0, 0
exe_stack: .word 0, 0
exe_header_size: .long 0
exe_module_size: .long 0
exe_file_position: .long 0
exe_remaining: .long 0
exe_header: .space 28
exe_reloc: .space 4

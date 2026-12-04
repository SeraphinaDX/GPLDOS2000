# SPDX-License-Identifier: GPL-3.0-only
# Original extended-open orchestration. The saved PUSHA SP slot is private
# scratch (POPA skips it), keeping action state local across nested DOS calls.
file_extended_open:
    mov dx,word ptr ss:[bp+10]
    test dx,0xfe00
    jnz extended_bad_action
    test dl,dl
    jz extended_bad_action
    mov al,dl
    and al,15
    cmp al,2
    ja extended_bad_action
    mov al,dl
    and al,0xf0
    cmp al,0x10
    ja extended_bad_action
    mov ax,word ptr ss:[bp+8]
    mov ah,al
    and ah,7
    cmp ah,2
    ja file_bad_mode
    test al,8
    jnz file_bad_mode
    and al,0x70
    cmp al,0x40
    ja file_bad_mode
    cmp dl,0x10
    je extended_create_exclusive
    test dl,1
    jnz extended_try_open
    # Replacement needs an existence check so its result distinguishes an
    # existing file from a newly created file; ordinary attribute errors keep
    # their extended state and never become an unconditional create.
    mov word ptr ss:[bp+6],3
    mov es,word ptr ss:[bp+16]
    mov si,word ptr ss:[bp+2]
    call fs_name_from_path
    jc error
    cmp dword ptr [fs_name],0x204c554e
    je extended_create
    cmp dword ptr [fs_name],0x204e4f43
    je extended_create
    call driver_find
    jnc extended_create
    mov ax,0x4300
    call extended_handle_call
    jnc extended_create
    cmp ax,2
    jne extended_forward_error
    test byte ptr ss:[bp+10],0x10
    jz extended_forward_error
    mov word ptr ss:[bp+6],2
    jmp extended_create
extended_try_open:
    mov word ptr ss:[bp+6],1
    mov al,byte ptr ss:[bp+8]
    mov ah,0x3d
    call extended_handle_call
    jnc extended_opened
    cmp ax,2
    jne extended_forward_error
    test byte ptr ss:[bp+10],0x10
    jz extended_forward_error
    mov word ptr ss:[bp+6],2
extended_create:
    mov ax,0x3c00
    call extended_handle_call
    jc extended_forward_error
    jmp extended_created
extended_create_exclusive:
    mov word ptr ss:[bp+6],2
    mov ax,0x5b00
    call extended_handle_call
    jc extended_forward_error
extended_created:
    mov word ptr ss:[bp+14],ax
    mov bx,ax
    call handle_get
    jc error
    mov al,byte ptr ss:[bp+8]
    mov byte ptr [di+12],al
    jmp extended_return_action
extended_opened:
    mov word ptr ss:[bp+14],ax
extended_return_action:
    mov ax,word ptr ss:[bp+6]
    mov word ptr ss:[bp+12],ax
    jmp success
extended_forward_error:
    # The delegated API has already recorded extended error information.
    mov word ptr ss:[bp+14],ax
    or word ptr ss:[bp+24],1
    jmp restore
extended_bad_action:
    mov ax,1
    jmp error

# AX selects the existing handle service. Supply the original filename DS:SI
# as its DS:DX input. Enter the private dispatcher without traversing a user
# INT21 hook. The inner request replaces the outer InDOS count while active.
extended_handle_call:
    mov bx,word ptr ss:[bp+8]
    mov cx,word ptr ss:[bp+12]
    mov dx,word ptr ss:[bp+2]
    mov es,word ptr ss:[bp+18]
    mov ds,word ptr ss:[bp+16]
    dec byte ptr cs:[system_indos]
    pushf
    push cs
    call int21
    push cs
    pop ds
    inc byte ptr [system_indos]
    ret

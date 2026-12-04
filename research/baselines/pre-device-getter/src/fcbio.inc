# SPDX-License-Identifier: GPL-3.0-only
# Original FCB record layer over the shared handle/SFT filesystem services.
# FCBs own SFT references independently of the application's JFT. The bridge
# supplies a one-entry private JFT only for a nested handle API invocation.
fcb_handle_table:
    push cs
    pop es
    mov si, offset fcb_bridge_jft
    mov cx, 1
    ret
fcb_bridge:
    push ds
    call sft_public_export
    mov byte ptr cs:[fcb_bridge_active], 1
    int 0x21
    mov byte ptr cs:[fcb_bridge_active], 0
    pop ds
    ret

# Normalize a standard/extended FCB. ES:DI = standard part on success.
fcb_pointer:
    mov es, word ptr ss:[bp+16]
    mov di, word ptr ss:[bp+10]
    mov byte ptr [fcb_attribute], 0
    cmp byte ptr es:[di], 0xff
    jne fcb_pointer_standard
    cmp di, 0xffd4
    ja fcb_pointer_bad
    mov al, byte ptr es:[di+6]
    mov byte ptr [fcb_attribute], al
    add di, 7
fcb_pointer_standard:
    cmp di, 0xffdb
    ja fcb_pointer_bad
    mov word ptr [fcb_user], di
    mov word ptr [fcb_user+2], es
    clc
    ret
fcb_pointer_bad:
    stc
    ret

# Produce an explicit-drive, current-directory path. Reject path/wildcard bytes.
fcb_pathname:
    mov byte ptr [fcb_allow_wildcards], 0
    jmp fcb_pathname_start
fcb_patternname:
    mov byte ptr [fcb_allow_wildcards], 1
fcb_pathname_start:
    call fcb_pointer
    jc fcb_name_return
    mov al, byte ptr es:[di]
    test al, al
    jnz fcb_name_drive
    mov al, byte ptr [current_drive]
    inc al
fcb_name_drive:
    cmp al, byte ptr [fs_drive_count]
    ja fcb_pointer_bad
    mov byte ptr [fcb_actual_drive], al
    add al, 'A'-1
    mov byte ptr [fcb_path], al
    mov byte ptr [fcb_path+1], ':'
    mov si, di
    inc si
    mov bx, offset fcb_path+2
    mov cx, 8
    call fcb_path_component
    jc fcb_name_return
    cmp bx, offset fcb_path+2
    je fcb_pointer_bad
    mov byte ptr [bx], '.'
    inc bx
    mov cx, 3
    call fcb_path_component
    jc fcb_name_return
    cmp byte ptr [bx-1], '.'
    jne fcb_name_end
    dec bx
fcb_name_end:
    mov byte ptr [bx], 0
    clc
fcb_name_return:
    ret
fcb_path_component:
    xor dx, dx
fcb_path_character:
    mov al, byte ptr es:[si]
    inc si
    cmp al, ' '
    je fcb_path_padding
    test dl, dl
    jnz fcb_pointer_bad
    cmp al, '!'
    jb fcb_pointer_bad
    cmp al, '*'
    je fcb_pointer_bad
    cmp al, '?'
    jne fcb_path_not_wild
    cmp byte ptr [fcb_allow_wildcards], 0
    je fcb_pointer_bad
fcb_path_not_wild:
    cmp al, ':'
    je fcb_pointer_bad
    cmp al, '/'
    je fcb_pointer_bad
    cmp al, '\\'
    je fcb_pointer_bad
    cmp al, '.'
    je fcb_pointer_bad
    mov byte ptr [bx], al
    inc bx
    jmp fcb_path_next
fcb_path_padding:
    mov dl, 1
fcb_path_next:
    loop fcb_path_character
    clc
    ret

fcb_open:
    call fcb_pathname
    jc fcb_failed
    mov byte ptr [fcb_bridge_jft], 0xff
    cmp byte ptr ss:[bp+15], 0x16
    je fcb_create_call
    push cs
    pop es
    mov si, offset fcb_path
    call fs_name_from_path
    jc fcb_dos_error
    call fs_lookup_attributes
    jc fcb_dos_error
    mov al, byte ptr [fs_attributes]
    and al, 0x16
    mov ah, byte ptr [fcb_attribute]
    not ah
    test al, ah
    jnz fcb_failed
    test al, 0x10
    jnz fcb_failed
    mov ax, 0x3d02
    test byte ptr [fs_attributes], 1
    jz fcb_open_call
    mov al, 0
    jmp fcb_open_call
fcb_create_call:
    mov ax, 0x3c00
    movzx cx, byte ptr [fcb_attribute]
fcb_open_call:
    mov dx, offset fcb_path
    call fcb_bridge
    jc fcb_dos_error
    movzx bx, byte ptr [fcb_bridge_jft]
    mov si, bx
    shl si, 5
    mov byte ptr [sft+si+28], 1
    mov ax, bx
    shl bx, 1
    mov dx, word ptr [current_psp]
    mov word ptr [fcb_owners+bx], dx
    inc word ptr [fcb_generations+bx]
    les di, dword ptr [fcb_user]
    mov word ptr es:[di+24], 0x4647
    mov word ptr es:[di+26], ax
    mov dx, word ptr [fcb_generations+bx]
    mov word ptr es:[di+28], dx
    mov word ptr es:[di+30], 0
    mov dl, byte ptr [fcb_actual_drive]
    mov byte ptr es:[di], dl
    mov word ptr es:[di+12], 0
    mov word ptr es:[di+14], 128
    call fcb_copy_metadata
    jmp fcb_ok

# AX=SFT index. ES:DI=FCB; metadata comes from the shared private/public SFT.
fcb_copy_metadata:
    push bx
    push si
    mov si, ax
    shl si, 5
    mov edx, dword ptr [sft+si+4]
    mov dword ptr es:[di+16], edx
    imul bx, ax, 53
    push es
    push PUBLIC_SFT_SEGMENT
    pop es
    mov edx, dword ptr es:[public_sft+6+bx+13]
    pop es
    mov word ptr es:[di+22], dx
    shr edx, 16
    mov word ptr es:[di+20], dx
    pop si
    pop bx
    ret

# ES:DI=FCB, BX=SFT index, SI=private SFT address.
fcb_get:
    call fcb_pointer
    jc fcb_get_return
    cmp word ptr es:[di+24], 0x4647
    jne fcb_pointer_bad
    mov bx, word ptr es:[di+26]
    cmp bx, OFFSET SFT_COUNT
    jae fcb_pointer_bad
    shl bx, 1
    mov ax, word ptr [current_psp]
    cmp word ptr [fcb_owners+bx], ax
    jne fcb_pointer_bad
    mov ax, word ptr [fcb_generations+bx]
    cmp ax, word ptr es:[di+28]
    jne fcb_pointer_bad
    shr bx, 1
    mov si, bx
    shl si, 5
    add si, offset sft
    cmp word ptr [si], 0
    je fcb_pointer_bad
    mov byte ptr [fcb_bridge_jft], bl
    clc
fcb_get_return:
    ret
fcb_close:
    call fcb_get
    jc fcb_failed
    mov word ptr [fcb_index], bx
    mov di, si
    cmp byte ptr [di+27], 0
    je fcb_close_release
fcb_close_publish:
    call file_refresh
    jc fcb_failed
    les si, dword ptr [fcb_user]
    mov eax, dword ptr es:[si+16]
    mov dword ptr [di+4], eax
    mov byte ptr [di+28], 0
    call file_publish
    jc fcb_close_pending
    les di, dword ptr [fcb_user]
    mov cx, word ptr es:[di+22]
    mov dx, word ptr es:[di+20]
    xor bx, bx
    mov ax, 0x5701
    call fcb_bridge
    jc fcb_close_pending
fcb_close_release:
    xor bx, bx
    mov ah, 0x3e
    call fcb_bridge
    jc fcb_failed
    mov bx, word ptr [fcb_index]
    shl bx, 1
    mov word ptr [fcb_owners+bx], 0
    jmp fcb_ok
fcb_close_pending:
    mov bx, word ptr [fcb_index]
    shl bx, 5
    mov byte ptr [sft+bx+28], 1
    jmp fcb_failed

# EAX=sequential record number, no changes to the FCB.
fcb_sequential_position:
    movzx eax, word ptr es:[di+12]
    shl eax, 7
    movzx edx, byte ptr es:[di+32]
    add eax, edx
    ret
fcb_set_random:
    call fcb_pointer
    jc fcb_failed
    call fcb_sequential_position
    call fcb_store_random
    jmp fcb_ok
# DOS uses only 24 random-record bits when record size >=64 bytes.
fcb_store_random:
    mov word ptr es:[di+33], ax
    shr eax, 16
    mov byte ptr es:[di+35], al
    cmp word ptr es:[di+14], 64
    jae fcb_random_stored
    mov byte ptr es:[di+36], ah
fcb_random_stored:
    ret
fcb_store_sequential:
    mov edx, eax
    and dl, 127
    mov byte ptr es:[di+32], dl
    shr eax, 7
    mov word ptr es:[di+12], ax
    ret

fcb_record:
    call fcb_get
    jc fcb_io_failed
    mov word ptr [fcb_index], bx
    movzx ecx, word ptr es:[di+14]
    test cx, cx
    jz fcb_io_failed
    mov word ptr [fcb_record_size], cx
    movzx edx, word ptr [dta]
    add edx, ecx
    cmp edx, 0x10000
    ja fcb_io_wrap
    cmp byte ptr ss:[bp+15], 0x21
    jb fcb_record_sequential
    mov eax, dword ptr es:[di+33]
    cmp cx, 64
    jb fcb_record_random
    and eax, 0xffffff
fcb_record_random:
    mov dword ptr [fcb_record_number], eax
    call fcb_store_sequential
    mov eax, dword ptr [fcb_record_number]
    jmp fcb_record_position
fcb_record_sequential:
    call fcb_sequential_position
    mov dword ptr [fcb_record_number], eax
fcb_record_position:
    mul ecx
    test edx, edx
    jnz fcb_io_failed
    mov dword ptr [si+8], eax
    mov cx, word ptr [fcb_record_size]
    xor bx, bx
    mov ah, 0x3f
    cmp byte ptr ss:[bp+15], 0x15
    je fcb_record_write
    cmp byte ptr ss:[bp+15], 0x22
    jne fcb_record_call
fcb_record_write:
    mov ah, 0x40
fcb_record_call:
    mov dx, word ptr [dta]
    push ds
    mov ds, word ptr [dta+2]
    call fcb_bridge
    pop ds
    jc fcb_io_failed
    mov byte ptr [fcb_result], 0
    cmp ax, word ptr [fcb_record_size]
    je fcb_record_advance
    cmp byte ptr ss:[bp+15], 0x15
    je fcb_io_failed
    cmp byte ptr ss:[bp+15], 0x22
    je fcb_io_failed
    test ax, ax
    jz fcb_io_failed
    mov byte ptr [fcb_result], 3
    mov cx, word ptr [fcb_record_size]
    sub cx, ax
    les di, dword ptr [dta]
    add di, ax
    xor al, al
    rep stosb
fcb_record_advance:
    les di, dword ptr [fcb_user]
    cmp byte ptr ss:[bp+15], 0x21
    jae fcb_record_metadata
    mov eax, dword ptr [fcb_record_number]
    inc eax
    call fcb_store_sequential
fcb_record_metadata:
    mov ax, word ptr [fcb_index]
    call fcb_copy_metadata
    mov al, byte ptr [fcb_result]
    jmp fcb_return
fcb_io_wrap:
    mov al, 2
    jmp fcb_return
fcb_io_failed:
    mov al, 1
    jmp fcb_return

fcb_size:
    call fcb_pathname
    jc fcb_failed
    push cs
    pop es
    mov si, offset fcb_path
    call fs_name_from_path
    jc fcb_dos_error
    call fs_lookup
    jc fcb_dos_error
    les di, dword ptr [fcb_user]
    movzx ecx, word ptr es:[di+14]
    test ecx, ecx
    jz fcb_failed
    mov eax, dword ptr [fs_size]
    xor edx, edx
    div ecx
    test edx, edx
    jz fcb_size_round_done
    inc eax
fcb_size_round_done:
    call fcb_store_random
    jmp fcb_ok

fcb_dos_error:
    call system_record_error
fcb_failed:
    mov al, 0xff
    jmp fcb_return
fcb_ok:
    xor al, al
fcb_return:
    mov byte ptr ss:[bp+14], al
    jmp success

# FCB references are not in the process JFT; reclaim them on normal termination.
fcb_release_owner:
    xor bx, bx
    mov di, offset sft
    mov cx, OFFSET SFT_COUNT
    mov ax, word ptr [current_psp]
fcb_owner_next:
    cmp word ptr [fcb_owners+bx], ax
    jne fcb_owner_skip
    mov word ptr [fcb_owners+bx], 0
    cmp word ptr [di], 0
    je fcb_owner_skip
    dec word ptr [di]
fcb_owner_skip:
    add bx, 2
    add di, 32
    loop fcb_owner_next
    ret

fcb_bridge_active: .byte 0
fcb_bridge_jft: .byte 0xff
fcb_attribute: .byte 0
fcb_actual_drive: .byte 0
fcb_user: .long 0
fcb_path: .space 16
fcb_allow_wildcards: .byte 0
fcb_index: .word 0
fcb_record_size: .word 0
fcb_record_number: .long 0
fcb_result: .byte 0
fcb_owners: .space SFT_COUNT*2
fcb_generations: .space SFT_COUNT*2

# SPDX-License-Identifier: GPL-3.0-only
# Keep the shared search cursor in the caller's FCB reserved area, so copied
# FCBs and interleaved searches do not depend on a single global cursor.
fcb_find_first:
    call fcb_patternname
    jc fcb_failed
    mov byte ptr [fcb_search_call], 0x4e
    jmp fcb_search_start
fcb_find_next:
    call fcb_pointer
    jc fcb_failed
    mov si, di
    add si, 12
    mov di, offset fcb_search_buffer
    mov cx, 21
fcb_search_load:
    mov al, byte ptr es:[si]
    inc si
    mov byte ptr [di], al
    inc di
    loop fcb_search_load
    mov byte ptr [fcb_search_call], 0x4f
fcb_search_start:
    mov eax, dword ptr [dta]
    mov dword ptr [fcb_search_dta], eax
    # Validate the whole public result before starting a search.
    mov bx, word ptr [dta]
    mov ax, 33
    mov si, word ptr ss:[bp+10]
    mov es, word ptr ss:[bp+16]
    cmp byte ptr es:[si], 0xff
    jne fcb_search_check
    add ax, 7
fcb_search_check:
    add ax, bx
    jc fcb_failed
    mov word ptr [dta], offset fcb_search_buffer
    mov word ptr [dta+2], ds
    mov dx, offset fcb_path
    movzx cx, byte ptr [fcb_attribute]
    mov ah, byte ptr [fcb_search_call]
    int 0x21
    pushf
    mov eax, dword ptr [fcb_search_dta]
    mov dword ptr [dta], eax
    # Store continuation even at exhaustion.
    les di, dword ptr [fcb_user]
    add di, 12
    mov si, offset fcb_search_buffer
    mov cx, 21
    rep movsb
    popf
    jc fcb_failed
    les di, dword ptr [dta]
    mov si, word ptr ss:[bp+10]
    mov bx, word ptr ss:[bp+16]
    push es
    mov es, bx
    cmp byte ptr es:[si], 0xff
    pop es
    jne fcb_search_result
    mov al, 0xff
    stosb
    xor ax, ax
    stosw
    stosw
    stosb
    mov al, byte ptr [fcb_attribute]
    stosb
fcb_search_result:
    test byte ptr [fcb_search_buffer+21],0x40
    jnz fcb_search_device_result
    mov al, byte ptr [fcb_search_buffer+2]
    inc al
    stosb
    mov si, word ptr [search_entry]
    add si, offset fs_sector
    mov cx, 32
    rep movsb
    jmp fcb_ok
fcb_search_device_result:
    # Device searches have no disk directory entry in fs_sector. Build the
    # standard FCB result from the device identity and stamped search result.
    mov al,byte ptr [fcb_actual_drive]
    stosb
    xor ax,ax
    mov cx,16
    rep stosw
    sub di,32
    mov si,offset fs_name
    mov cx,8
    rep movsb
    mov al,' '
    mov cx,3
    rep stosb
    mov al,0x40
    stosb
    add di,10
    mov ax,word ptr [fcb_search_buffer+22]
    stosw
    mov ax,word ptr [fcb_search_buffer+24]
    stosw
    mov ax,word ptr [driver_open_offset]
    stosw
    mov ax,word ptr [driver_open_segment]
    stosw
    xor ax,ax
    stosw
    jmp fcb_ok
fcb_search_call: .byte 0
fcb_search_dta: .long 0
fcb_search_buffer: .space 43

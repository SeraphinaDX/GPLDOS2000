# SPDX-License-Identifier: GPL-3.0-only
# FCB wildcard deletion reuses the shared directory search and unlink APIs.
fcb_delete:
    call fcb_patternname
    jc fcb_failed
    mov eax, dword ptr [dta]
    mov dword ptr [fcb_delete_dta], eax
    mov word ptr [dta], offset fcb_delete_search
    mov word ptr [dta+2], ds
    mov byte ptr [fcb_delete_count], 0
    mov dx, offset fcb_path
    movzx cx, byte ptr [fcb_attribute]
    mov ah, 0x4e
    int 0x21
    jc fcb_delete_finish
fcb_delete_match:
    test byte ptr [fcb_delete_search+21],0x18
    jnz fcb_delete_next
    # Identify devices from this search, never from a prior global fs_name.
    test byte ptr [fcb_delete_search+21], 0x41
    jz fcb_delete_writable
    or byte ptr [fcb_delete_count],0x80
    jmp fcb_delete_next
fcb_delete_writable:
    mov si, offset fcb_delete_search+30
    mov di, offset fcb_path+2
fcb_delete_name:
    lodsb
    mov byte ptr [di], al
    inc di
    test al, al
    jnz fcb_delete_name
    mov dx, offset fcb_path
    mov ah, 0x41
    int 0x21
    jc fcb_delete_next
    mov byte ptr [fcb_delete_count], 1
fcb_delete_next:
    mov ah, 0x4f
    int 0x21
    jnc fcb_delete_match
fcb_delete_finish:
    mov eax, dword ptr [fcb_delete_dta]
    mov dword ptr [dta], eax
    cmp byte ptr [fcb_delete_count],0x80
    je fcb_delete_device
    cmp byte ptr [fcb_delete_count], 0
    je fcb_failed
    jmp fcb_ok
fcb_delete_device:
    mov ax,5
    jmp fcb_dos_error
fcb_delete_dta: .long 0
fcb_delete_count: .byte 0
fcb_delete_search: .space 43

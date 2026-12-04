# SPDX-License-Identifier: GPL-3.0-only
# Original public media identifier query, based on native DOS observations.
media_identifier:
    cmp byte ptr ss:[bp+14],0
    jne file_invalid_function
    call file_ioctl_drive
    jc error
media_identifier_read:
    movzx ax,bl
    dec ax
    call device_read_boot
    jc media_identifier_error
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    cmp byte ptr es:[38],0x29
    jne media_identifier_error
    mov es,word ptr ss:[bp+16]
    mov di,word ptr ss:[bp+10]
    cmp di,0xffe7
    ja media_identifier_error
    push ds
    mov ax,offset FS_VERIFY_SEGMENT
    mov ds,ax
    add di,2
    mov si,39
    mov cx,23
    rep movsb
    pop ds
    jmp device_state_return
media_identifier_error:
    mov ax,5
    jmp error

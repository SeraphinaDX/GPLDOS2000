# SPDX-License-Identifier: GPL-3.0-only
# Default PC DOS2000 application-facing version; implementation remains unfinished.
# Reporting a version is not a claim that all services of that DOS are complete.
system_version:
    mov byte ptr [extended_locus],1
    mov word ptr ss:[bp+14], 0x0007
    mov word ptr ss:[bp+8], 0
    mov word ptr ss:[bp+12], 0
    jmp restore

system_get_drive:
    mov byte ptr [extended_locus],1
    mov al, byte ptr [current_drive]
    mov byte ptr ss:[bp+14], al
    jmp restore

# AH66 query and NLSFUNC delegation. The three observed context words retain
# their DOS-relative positions for installed handlers using DS:SI.
system_codepage:
    cmp byte ptr ss:[bp+14],1
    je system_codepage_get
    cmp byte ptr ss:[bp+14],2
    jne system_codepage_invalid
    mov si,offset codepage_context
    mov bx,word ptr ss:[bp+8]
    mov cx,word ptr ss:[bp+12]
    mov dx,word ptr [codepage_country]
    mov ax,0x1400
    int 0x2f
    cmp al,0xff
    jne system_codepage_invalid
    mov ax,0x1401
    int 0x2f
    test al,al
    jz system_codepage_set_done
    cmp al,65
    je system_codepage_error65
    xor ah,ah
    jmp error
system_codepage_set_done:
    mov word ptr ss:[bp+14],ax
    jmp success
system_codepage_get:
    mov ax,word ptr [codepage_active]
    mov word ptr ss:[bp+8],ax
    mov ax,word ptr [codepage_system]
    mov word ptr ss:[bp+10],ax
    jmp success
system_codepage_invalid:
    mov ax,1
    jmp error
system_codepage_error65:
    mov ax,65
    call system_record_error
    mov word ptr [extended_class_action],0x0506
    mov byte ptr [extended_locus],4
    jmp error_trace
codepage_context: .space 0x48
codepage_system: .word 437
    .space 0x68-0x4a
codepage_country: .word 1
codepage_active: .word 437
system_set_drive:
    mov byte ptr [extended_locus],1
    mov dl, byte ptr ss:[bp+10]
    cmp dl, byte ptr [fs_drive_count]
    jae system_drive_unchanged
    mov byte ptr [current_drive], dl
system_drive_unchanged:
    mov al, byte ptr [lastdrive_capacity]
    mov byte ptr ss:[bp+14], al
    jmp restore
system_get_cwd:
    mov bl, byte ptr ss:[bp+10]
    test bl, bl
    jnz system_cwd_explicit
    mov bl, byte ptr [current_drive]
    inc bl
system_cwd_explicit:
    dec bl
    cmp bl, byte ptr [fs_drive_count]
    jae system_invalid_drive
    xor bh, bh
    call path_drive_addresses
    mov es, word ptr ss:[bp+16]
    mov di, word ptr ss:[bp+2]
system_cwd_copy:
    lodsb
    stosb
    test al, al
    jnz system_cwd_copy
    jmp success
system_invalid_drive:
    mov ax, 15
    jmp error

system_break:
    mov al, byte ptr ss:[bp+14]
    cmp al,6
    je system_true_version
    cmp al, 0
    je system_break_get
    cmp al, 1
    je system_break_set
    cmp al, 2
    jne system_bad_subfunction
    mov al, byte ptr [break_flag]
    mov dl, byte ptr ss:[bp+10]
    and dl, 1
    mov byte ptr [break_flag], dl
    mov byte ptr ss:[bp+10], al
    jmp restore
system_break_get:
    mov al, byte ptr [break_flag]
    mov byte ptr ss:[bp+10], al
    jmp restore
system_break_set:
    mov al, byte ptr ss:[bp+10]
    and al, 1
    mov byte ptr [break_flag], al
    mov byte ptr ss:[bp+10], al
    jmp restore
system_true_version:
    mov word ptr ss:[bp+8],7
    mov word ptr ss:[bp+10],1
    jmp restore
system_bad_subfunction:
    mov byte ptr ss:[bp+14], 0xff
    jmp restore

system_set_dta:
    mov byte ptr [extended_locus],1
    mov ax, word ptr ss:[bp+10]
    mov word ptr [dta], ax
    mov ax, word ptr ss:[bp+16]
    mov word ptr [dta+2], ax
    jmp restore
system_get_dta:
    mov byte ptr [extended_locus],1
    mov ax, word ptr [dta]
    mov word ptr ss:[bp+8], ax
    mov ax, word ptr [dta+2]
    mov word ptr ss:[bp+18], ax
    jmp restore
# Time set/get use the measured PC DOS conversion between ticks and hundredths.
system_time_set:
    cmp byte ptr ss:[bp+13], 24
    jae system_time_invalid
    cmp byte ptr ss:[bp+12], 60
    jae system_time_invalid
    cmp byte ptr ss:[bp+11], 60
    jae system_time_invalid
    cmp byte ptr ss:[bp+10], 100
    jae system_time_invalid
    call calendar_read_ticks
    movzx eax, byte ptr ss:[bp+13]
    imul eax, eax, 60
    movzx ebx, byte ptr ss:[bp+12]
    add eax, ebx
    imul eax, eax, 60
    movzx ebx, byte ptr ss:[bp+11]
    add eax, ebx
    imul eax, eax, 100
    movzx ebx, byte ptr ss:[bp+10]
    add eax, ebx
    mov ebx, 1193180
    mul ebx
    mov ebx, 6553600
    div ebx
    mov edx, eax
    shr eax, 16
    mov cx, ax
    mov ah, 1
    int 0x1a
    mov al, byte ptr ss:[bp+13]
    call system_time_bcd
    mov ch, al
    mov al, byte ptr ss:[bp+12]
    call system_time_bcd
    mov cl, al
    mov al, byte ptr ss:[bp+11]
    call system_time_bcd
    mov dh, al
    xor dl, dl
    mov ah, 3
    int 0x1a
    call calendar_write_rtc
    mov byte ptr ss:[bp+14], 0
    jmp restore
system_time_invalid:
    mov byte ptr ss:[bp+14], 0xff
    jmp restore
system_time_bcd:
    xor ah, ah
    mov bl, 10
    div bl
    shl al, 4
    or al, ah
    ret

system_time_get:
    mov byte ptr [extended_locus],1
    call calendar_get_time
    mov word ptr ss:[bp+10],dx
    mov word ptr ss:[bp+12],cx
    mov byte ptr ss:[bp+14],0
    jmp restore

system_verify_set:
    mov al, byte ptr ss:[bp+14]
    and al, 1
    mov byte ptr [verify_flag], al
    mov byte ptr ss:[bp+14], al
    jmp restore
system_verify_get:
    mov byte ptr [extended_locus],1
    mov al, byte ptr [verify_flag]
    mov byte ptr ss:[bp+14], al
    jmp restore
verify_flag: .byte 0
break_flag: .byte 0
dta: .word 0x80, 0x0800

# Partial DOS 3.3 list of lists. Pointers to unsupported tables are FFFF:FFFF.
# The first-MCB field exposes the same arena used by AH=48h/49h/4Ah.
system_get_lists:
    mov byte ptr [extended_locus],1
    mov ax, cs
    mov word ptr ss:[bp+18], ax
    mov word ptr ss:[bp+8], offset sysvars
    jmp restore

    .space 22, 0
    .word 0x1fff
sysvars:
    .word disk_dpb_a, 0              # 00h: DPB chain
    .word public_sft, PUBLIC_SFT_SEGMENT # 04h: live DOS 3.3 system file table
    .long 0xffffffff                 # 08h: CLOCK$ (unavailable)
    .word con_header, 0              # 0Ch: CON device header
    .word 512                       # 10h: maximum sector size
    .long 0xffffffff                 # 12h: DOS buffer chain (unavailable)
    .word sysvars_cds, 0             # 16h: root-only drive directories
    .long 0xffffffff                 # 1Ah: FCB table (unavailable)
    .word 0                         # 1Eh: protected FCBs
    .byte 2, 2                      # 20h: two BIOS floppy drives, A:/B:
    .word con_header, 0              # 22h: next device header
    .word 0x8004                    # 26h: character device, NUL
    .word nul_strategy, nul_interrupt
    .ascii "NUL     "
    .byte 0                         # 34h: JOIN count

# DOS 3.x CDS records: path(67), flags(2), remaining metadata(12).
# Flags and path describe the existing root-only A:/B: namespace.
sysvars_cds:
    .set cds_drive, 0
    .rept FS_MAX_DRIVES
    .byte 'A'+cds_drive, ':', 0x5c, 0
    .space 63, 0
    .word 0x4000
    .word disk_dpb_a+cds_drive*32, 0
    .word 0, 0xffff, 0xffff, 2
    .set cds_drive, cds_drive+1
    .endr

# Standard two-entry DOS character-device request interface for NUL.
nul_strategy:
    mov word ptr cs:[nul_request], bx
    mov word ptr cs:[nul_request+2], es
    retf
nul_interrupt:
    push ax
    push bx
    push es
    les bx, dword ptr cs:[nul_request]
    mov ax, 0x0100                   # request complete
    cmp byte ptr es:[bx+2], 4
    je nul_request_done
    cmp byte ptr es:[bx+2], 8
    je nul_request_done
    cmp byte ptr es:[bx+2], 9
    je nul_request_done
    cmp byte ptr es:[bx+2], 6
    je nul_request_done
    cmp byte ptr es:[bx+2], 7
    je nul_request_done
    cmp byte ptr es:[bx+2], 10
    je nul_request_done
    cmp byte ptr es:[bx+2], 11
    je nul_request_done
    mov ax, 0x8103                   # done + unknown command
    jmp nul_request_done
nul_request_done:
    mov word ptr es:[bx+3], ax
    pop es
    pop bx
    pop ax
    retf
nul_request: .long 0

# Root-only directory changes. Explicit drive prefixes do not select a drive.
system_chdir:
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    call path_validate_chdir
    jc error
    call path_directory
    jc error
    movzx bx, byte ptr [fs_path_drive]
    mov si, bx
    shl si, 1
    mov word ptr [cwd_clusters+si], ax
    call path_drive_addresses
    mov word ptr [di+0x49], ax
    push cs
    pop es
    add di, 3
    push si
    mov si, offset path_canonical
    mov cx, 64
    rep movsb
    pop di
    mov si, offset path_canonical
    mov cx, 64
    rep movsb
    jmp success

# No network redirector is installed. Return the documented unavailable result
# without treating a normal network-presence query as an unknown DOS service.
system_redirector:
    cmp byte ptr ss:[bp+14], 2
    jne file_invalid_function
    mov ax, 1
    jmp error

# Initial extended-error state; common CF-error paths update it.
system_record_error:
    mov word ptr [extended_code], ax
    mov word ptr [extended_class_action], 0x0704  # application/internal, abort
    mov byte ptr [extended_locus], 1
    cmp ax,80
    je system_error_exists
    cmp ax,83
    je system_error_critical_fail
    cmp ax, 2
    je system_error_not_found
    cmp ax, 3
    je system_error_not_found
    cmp ax, 15
    je system_error_not_found
    cmp ax, 5
    je system_error_access
    cmp ax, 19
    je system_error_media
    cmp ax, 29
    je system_error_media
    cmp ax, 30
    je system_error_media
    cmp ax,9
    je system_error_bad_memory
    cmp ax, 8
    jne system_error_recorded
    mov word ptr [extended_class_action], 0x0104
    mov byte ptr [extended_locus], 5
    ret
system_error_bad_memory:
    mov byte ptr [extended_locus],5
    ret
system_error_critical_fail:
    mov word ptr [extended_class_action],0x0d04
    mov byte ptr [extended_locus],1
    ret
system_error_exists:
    mov word ptr [extended_class_action],0x0c03
    mov byte ptr [extended_locus],2
    ret
system_error_not_found:
    mov word ptr [extended_class_action], 0x0803
    mov byte ptr [extended_locus], 2
    ret
system_error_access:
    mov word ptr [extended_class_action], 0x0303
    mov byte ptr [extended_locus], 2
    ret
system_error_media:
    mov word ptr [extended_class_action], 0x0b04
    mov byte ptr [extended_locus], 2
system_error_recorded:
    ret
# Record measured character-driver metadata before entering INT24.
# AL=reported driver error. Preserve AX (including operation flags) and BX.
system_record_device_error:
    push ax
    push bx
    movzx bx,al
    cmp bx,15
    jbe system_device_index
    cmp bx,19
    jb system_device_extended
    cmp bx,31
    jbe system_device_raw_hardware
    cmp bx,34
    jne system_device_extended
    mov bx,15
    jmp system_device_index
system_device_raw_hardware:
    sub bx,19
system_device_index:
    imul bx,bx,5
    mov ax,word ptr [device_error_metadata+bx]
    mov word ptr [extended_code],ax
    mov ax,word ptr [device_error_metadata+bx+2]
    mov word ptr [extended_class_action],ax
    mov al,byte ptr [device_error_metadata+bx+4]
    mov byte ptr [extended_locus],al
    jmp system_device_recorded
system_device_extended:
    mov word ptr [extended_code],bx
    mov word ptr [extended_class_action],0x0d05
    mov byte ptr [extended_locus],4
system_device_recorded:
    pop bx
    pop ax
    ret
device_error_metadata:
    .word 19,0x0b07
    .byte 2
    .word 20,0x0405
    .byte 1
    .word 21,0x0507
    .byte 4
    .word 22,0x0405
    .byte 1
    .word 23,0x0b04
    .byte 2
    .word 24,0x0405
    .byte 1
    .word 25,0x0501
    .byte 2
    .word 26,0x0b07
    .byte 2
    .word 27,0x0b04
    .byte 2
    .word 28,0x0207
    .byte 4
    .word 29,0x0504
    .byte 4
    .word 30,0x0504
    .byte 4
    .word 31,0x0d04
    .byte 4
    .word 31,0x0d04
    .byte 4
    .word 31,0x0d04
    .byte 4
    .word 34,0x0b07
    .byte 2

system_extended_error:
    cmp word ptr ss:[bp+8], 0
    jne file_invalid_function
    mov ax, word ptr [extended_code]
    mov word ptr ss:[bp+14], ax
    mov ax, word ptr [extended_class_action]
    mov word ptr ss:[bp+8], ax
    mov al, byte ptr [extended_locus]
    mov byte ptr ss:[bp+13], al
    jmp success
extended_code: .word 0
extended_class_action: .word 0
extended_locus: .byte 0

# Stable DOS 3.x InDOS pointer, with the preceding critical-error byte.
# Custom INT24 callbacks publish critical/idle state and restore it on return.
system_get_indos:
    mov byte ptr [extended_locus],1
    mov ax, cs
    mov word ptr ss:[bp+18], ax
    mov word ptr ss:[bp+8], offset system_indos
    jmp restore
system_critical_error: .byte 0
system_indos: .byte 0

# NetWare connection query: no redirector or connection is installed.
system_no_netware:
    mov byte ptr ss:[bp+14], 0
    jmp success

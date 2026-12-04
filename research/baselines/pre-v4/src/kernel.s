# SPDX-License-Identifier: GPL-3.0-only
# Original initial real-mode kernel. Not yet a DOS-compatible environment.
.intel_syntax noprefix
.code16
.section .text
.global _start
.global kernel_image_end
.equ FS_MAX_DRIVES, 26
.equ SFT_COUNT, 255
.equ PUBLIC_SFT_SEGMENT, 0x0200
.equ public_sft, 0
_start:
    cli
    mov ax, cs
    mov ds, ax
    mov es, ax
    mov ss, ax
    mov sp, 0xf000
    xor ax, ax
    mov es, ax
    mov word ptr es:[0x84], offset int21
    mov ax, cs
    mov word ptr es:[0x86], ax
    mov word ptr es:[0x80], offset int20
    mov word ptr es:[0x82], ax
    mov word ptr es:[0x8c], offset default_break
    mov word ptr es:[0x8e], ax
    mov word ptr es:[0x90], offset default_critical
    mov word ptr es:[0x92], ax
    mov word ptr es:[0x6c], offset console_break_notify
    mov word ptr es:[0x6e], ax
    sti
    cld
    call fs_init
    jnc disk_ready
    mov dx, offset disk_failure
    mov ah, 9
    int 0x21
    cli
    hlt
disk_ready:
    call mem_init
    jnc memory_ready
    mov dx, offset memory_failure
    mov ah, 9
    int 0x21
memory_halt:
    cli
    hlt
    jmp memory_halt
memory_ready:
    call process_init
    mov byte ptr [console_handles_ready], 1
    call disk_init_links
    call config_initialize
    call calendar_initialize
    call shell_process_initialize
    # RTC supplies the boot date; discard any pre-boot midnight indication.
    xor ah, ah
    int 0x1a
    mov dx, offset banner
    mov ah, 9
    int 0x21
    mov dx, offset ready
    mov ah, 9
    int 0x21
shell:
    mov al, byte ptr [current_drive]
    add al, 'A'
    mov byte ptr [prompt], al
    mov dx, offset prompt
    mov ah, 9
    int 0x21
    mov di, offset line
    xor cx, cx
read_key:
    xor ah, ah
    int 0x16
    cmp al, 13
    je command
    cmp al, 8
    je backspace
    cmp al, 32
    jb read_key
    cmp al, 126
    ja read_key
    cmp cx, 79
    jae read_key
    mov byte ptr [di], al
    inc di
    inc cx
    call putc
    jmp read_key
backspace:
    test cx, cx
    jz read_key
    dec cx
    dec di
    call putc
    mov al, 32
    call putc
    mov al, 8
    call putc
    jmp read_key
command:
    mov byte ptr [di], 0
    mov dx, offset newline
    mov ah, 9
    int 0x21
    test cx, cx
    jz shell
    mov si, offset line
    mov di, offset ver_cmd
    call equal
    je version
    mov si, offset line
    mov di, offset help_cmd
    call equal
    je help
    mov si, offset line
    mov di, offset status_cmd
    call equal
    je status
    cmp byte ptr [line+1], ':'
    jne shell_program
    cmp byte ptr [line+2], 0
    jne shell_program
    mov dl, byte ptr [line]
    and dl, 0xdf
    sub dl, 'A'
    cmp dl, 1
    ja shell_program
    mov ah, 0x0e
    int 0x21
    jmp shell
shell_program:
    call shell_exec
    jnc shell
    mov dx, offset unknown
    jmp reply
status:
    mov ah, 0x4d
    int 0x21
    push ax
    mov dx, offset status_text
    mov ah, 9
    int 0x21
    pop ax
    call hex_byte
    mov dx, offset newline
    jmp reply
version:
    mov dx, offset banner
    jmp reply
help:
    mov dx, offset help_text
reply:
    mov ah, 9
    int 0x21
    jmp shell
# Compare NUL-terminated ASCII commands case-insensitively.
equal:
    lodsb
    cmp al, 'a'
    jb compare
    cmp al, 'z'
    ja compare
    sub al, 32
compare:
    cmp al, byte ptr [di]
    jne compared
    inc di
    test al, al
    jnz equal
compared:
    ret
# Saved INT 21h frame, relative to BP: DI 0, SI 2, BP 4, SP 6,
# BX 8, DX 10, CX 12, AX 14, DS 16, ES 18, IP 20, CS 22, FLAGS 24.
int21:
    push es
    push ds
    pusha
    mov bp, sp
    push cs
    pop ds
    cld
    call sft_public_import
    inc byte ptr [system_indos]
    call console_break_entry
    call trace_path_request
    cmp ah, 0
    je terminate_zero
    cmp ah, 1
    je console_echo
    cmp ah, 2
    je char_out
    cmp ah, 6
    je console_direct
    cmp ah, 7
    je console_read
    cmp ah, 8
    je console_read
    cmp ah, 9
    je string_out
    cmp ah, 0x0a
    je console_line
    cmp ah, 0x0b
    je console_status
    cmp ah, 0x0c
    je console_flush
    cmp ah, 0x0d
    je fs_reset
    cmp ah, 0x0e
    je system_set_drive
    cmp ah, 0x0f
    je fcb_open
    cmp ah, 0x10
    je fcb_close
    cmp ah, 0x11
    je fcb_find_first
    cmp ah, 0x12
    je fcb_find_next
    cmp ah, 0x13
    je fcb_delete
    cmp ah, 0x14
    je fcb_record
    cmp ah, 0x15
    je fcb_record
    cmp ah, 0x16
    je fcb_open
    cmp ah, 0x17
    je fcb_rename
    cmp ah, 0x21
    je fcb_record
    cmp ah, 0x22
    je fcb_record
    cmp ah, 0x23
    je fcb_size
    cmp ah, 0x24
    je fcb_set_random
    cmp ah, 0x19
    je system_get_drive
    cmp ah, 0x1a
    je system_set_dta
    cmp ah, 0x1b
    je disk_allocation_current
    cmp ah, 0x1c
    je disk_allocation_drive
    cmp ah, 0x2e
    je system_verify_set
    cmp ah, 0x2a
    je system_date_get
    cmp ah, 0x2b
    je system_date_set
    cmp ah, 0x2c
    je system_time_get
    cmp ah, 0x2d
    je system_time_set
    cmp ah, 0x54
    je system_verify_get
    cmp ah, 0x2f
    je system_get_dta
    cmp ah, 0x1f
    je disk_get_default_dpb
    cmp ah, 0x25
    je vector_set
    cmp ah, 0x27
    je fcb_blocks
    cmp ah, 0x28
    je fcb_blocks
    cmp ah, 0x29
    je fcb_parse
    cmp ah, 0x50
    je set_psp
    cmp ah, 0x30
    je system_version
    cmp ah, 0x31
    je stay_resident
    cmp ah, 0x32
    je disk_get_dpb
    cmp ah, 0x33
    je system_break
    cmp ah, 0x34
    je system_get_indos
    cmp ah, 0x35
    je vector_get
    cmp ah, 0x36
    je disk_free_space
    cmp ah, 0x39
    je directory_create
    cmp ah, 0x3a
    je directory_remove
    cmp ah, 0x3b
    je system_chdir
    cmp ah, 0x3c
    je file_create
    cmp ah, 0x5a
    je file_temporary
    cmp ah, 0x5b
    je file_create
    cmp ah, 0x3d
    je file_open
    cmp ah, 0x3e
    je file_close
    cmp ah, 0x3f
    je file_read
    cmp ah, 0x40
    je file_write
    cmp ah, 0x41
    je file_delete
    cmp ah, 0x42
    je file_seek
    cmp ah, 0x43
    je file_attributes
    cmp ah, 0x44
    je file_ioctl
    cmp ah, 0x45
    je file_dup
    cmp ah, 0x46
    je file_force_dup
    cmp ah, 0x47
    je system_get_cwd
    cmp ah, 0x48
    je memory_allocate
    cmp ah, 0x49
    je memory_free
    cmp ah, 0x4a
    je memory_resize
    cmp ah, 0x4b
    je exec_program
    cmp ah, 0x4c
    je terminate
    cmp ah, 0x4d
    je exit_status
    cmp ah, 0x4e
    je file_find_first
    cmp ah, 0x4f
    je file_find_next
    cmp ah, 0x51
    je get_psp
    cmp ah, 0x52
    je system_get_lists
    cmp ah, 0x58
    je memory_strategy
    cmp ah, 0x59
    je system_extended_error
    cmp ah, 0x5f
    je system_redirector
    cmp ah, 0x62
    je get_psp
    cmp ah, 0x56
    je file_rename
    cmp ah, 0x57
    je file_datetime
    cmp ah, 0xdc
    je system_no_netware
    cmp ah, 0x68
    je file_commit
    cmp ah, 0x67
    je file_set_count
    call trace_unsupported
    mov ax, 1
error:
    call system_record_error
    cmp ax,83
    jne error_trace
    cmp byte ptr ss:[bp+15],0x3f
    je error_critical_api
    cmp byte ptr ss:[bp+15],0x40
    jne error_trace
error_critical_api:
    mov ax,5
error_trace:
    call trace_error
    mov word ptr ss:[bp+14], ax
    or word ptr ss:[bp+24], 1
    jmp restore
char_out:
    mov al, byte ptr ss:[bp+10]
    cmp byte ptr ss:[bp+15], 6
    je char_out_direct
    call console_output_cooked
    jmp char_out_return
char_out_direct:
    call console_output_raw
char_out_return:
    mov byte ptr ss:[bp+14], al
    jmp restore
string_out:
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
next_char:
    mov al, byte ptr es:[si]
    inc si
    cmp al, '$'
    je string_done
    call console_output_cooked
    jmp next_char
string_done:
    mov byte ptr ss:[bp+14], '$'
    jmp restore
success:
    and word ptr ss:[bp+24], 0xfffe
restore:
    call sft_public_export
    dec byte ptr cs:[system_indos]
    popa
    pop ds
    pop es
    iret
vector_set:
    xor bx, bx
    mov bl, al
    shl bx, 1
    shl bx, 1
    xor ax, ax
    mov es, ax
    mov ax, word ptr ss:[bp+10]
    pushf
    cli
    mov word ptr es:[bx], ax
    mov ax, word ptr ss:[bp+16]
    mov word ptr es:[bx+2], ax
    popf
    jmp success
vector_get:
    xor bx, bx
    mov bl, al
    shl bx, 1
    shl bx, 1
    xor ax, ax
    mov es, ax
    mov ax, word ptr es:[bx]
    mov word ptr ss:[bp+8], ax
    mov ax, word ptr es:[bx+2]
    mov word ptr ss:[bp+18], ax
    jmp success
get_psp:
    mov ax, word ptr [current_psp]
    mov word ptr ss:[bp+8], ax
    jmp restore
exit_status:
    mov ax, word ptr [last_status]
    mov word ptr ss:[bp+14], ax
    mov word ptr [last_status], 0
    jmp success
int20:
    mov ax, 0x4c00
    jmp int21
default_interrupt:
    iret
.include "src/critical.inc"
hex_byte:
    push ax
    mov cl, 4
    shr al, cl
    call hex_digit
    pop ax
    and al, 15
hex_digit:
    add al, '0'
    cmp al, '9'
    jbe hex_emit
    add al, 7
hex_emit:
    jmp putc
putc:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    out 0xe9, al
    mov ah, 0x0e
    mov bx, 7
    int 0x10
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
# Bounded debug-port diagnostics for observed unsupported DOS calls.
trace_unsupported:
    cmp byte ptr [trace_left], 0
    je trace_done
    dec byte ptr [trace_left]
    pusha
    mov dx, ax
    mov si, offset trace_prefix
trace_prefix_next:
    lodsb
    test al, al
    jz trace_number
    out 0xe9, al
    jmp trace_prefix_next
trace_number:
    mov al, dh
    shr al, 4
    call trace_digit
    mov al, dh
    call trace_digit
    mov al, dl
    shr al, 4
    call trace_digit
    mov al, dl
    call trace_digit
    mov al, ']'
    out 0xe9, al
    mov al, 13
    out 0xe9, al
    mov al, 10
    out 0xe9, al
    mov si, offset trace_caller_prefix
    call trace_text
    mov dx, word ptr ss:[bp+22]
    call trace_word
    mov al, ':'
    out 0xe9, al
    mov dx, word ptr ss:[bp+20]
    call trace_word
    mov al, ']'
    out 0xe9, al
    mov al, 13
    out 0xe9, al
    mov al, 10
    out 0xe9, al
    popa
trace_done:
    ret
trace_digit:
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe trace_emit
    add al, 7
trace_emit:
    out 0xe9, al
    ret
trace_error:
    cmp byte ptr [trace_error_left], 0
    je trace_error_done
    dec byte ptr [trace_error_left]
    pusha
    mov bx, ax
    mov dx, word ptr ss:[bp+14]
    mov si, offset trace_error_prefix
    call trace_text
    call trace_word
    mov si, offset trace_error_middle
    call trace_text
    mov dx, bx
    call trace_word
    mov al, ']'
    out 0xe9, al
    mov al, 13
    out 0xe9, al
    mov al, 10
    out 0xe9, al
    popa
trace_error_done:
    ret
trace_text:
    lodsb
    test al, al
    jz trace_text_done
    out 0xe9, al
    jmp trace_text
trace_text_done:
    ret
trace_word:
    mov al, dh
    shr al, 4
    call trace_digit
    mov al, dh
    call trace_digit
    mov al, dl
    shr al, 4
    call trace_digit
    mov al, dl
    jmp trace_digit
trace_error_prefix: .asciz "[INT21 error FN="
trace_error_middle: .asciz " AX="
trace_left: .byte 64
trace_error_left: .byte 64
trace_prefix: .asciz "[INT21 unsupported AX="
banner: .ascii "GPLDOS development kernel 0.1\r\n$"
ready: .ascii "BOOT OK; INT21 console ready\r\n$"
prompt: .ascii "A> $"
newline: .ascii "\r\n$"
unknown: .ascii "Unknown command or cannot load program; type HELP.\r\n$"
disk_failure: .ascii "Kernel cannot read boot disk.\r\n$"
memory_failure: .ascii "Not enough conventional memory.\r\n$"
status_text: .ascii "Exit code: $"
status_cmd: .asciz "STATUS"
help_text: .ascii "VER  HELP  STATUS  <program.COM>\r\nDOS and Windows compatibility are under development.\r\n$"
ver_cmd: .asciz "VER"
help_cmd: .asciz "HELP"
line: .space 80

.include "src/memory.inc"
.include "src/process.inc"
.include "src/shellio.inc"
.include "src/exe.inc"
.include "src/fs.inc"
.include "src/mount.inc"
.include "src/config.inc"
.include "src/driver.inc"
.include "src/ebr.inc"
.include "src/handles.inc"
.include "src/system.inc"
.include "src/calendar.inc"
.include "src/fileclock.inc"
.include "src/console.inc"
.include "src/conread.inc"
.include "src/iostatus.inc"

.include "src/search.inc"

.include "src/disk.inc"

.include "src/path.inc"
.include "src/write.inc"

.include "src/fwrite.inc"
.include "src/tempfile.inc"

.include "src/rename.inc"

.include "src/fcb.inc"

# Bounded filenames for loader-stage failures; diagnostics only, port E9.
trace_path_request:
    cmp ah, 0x4b
    je trace_path_exec
    cmp ah, 0x43
    je trace_path_check
    cmp ah, 0x3d
    jne trace_path_return
trace_path_check:
    cmp byte ptr [trace_path_left], 0
    je trace_path_return
    jmp trace_path_begin
trace_path_exec:
    mov byte ptr [trace_path_left], 64
    mov byte ptr [trace_error_left], 64
trace_path_begin:
    dec byte ptr [trace_path_left]
    pusha
    push es
    mov dx, ax
    mov si, offset trace_path_prefix
    call trace_text
    call trace_word
    mov al, ' '
    out 0xe9, al
    mov es, word ptr ss:[bp+16]
    mov si, word ptr ss:[bp+10]
    mov cx, 128
trace_path_char:
    mov al, byte ptr es:[si]
    test al, al
    jz trace_path_end
    out 0xe9, al
    inc si
    loop trace_path_char
trace_path_end:
    mov al, ']'
    out 0xe9, al
    mov al, 13
    out 0xe9, al
    mov al, 10
    out 0xe9, al
    pop es
    popa
trace_path_return:
    ret
trace_path_left: .byte 0
trace_path_prefix: .asciz "[INT21 path AX="

trace_caller_prefix: .asciz "[INT21 caller "

.include "src/sft.inc"

.include "src/rmdir.inc"

.include "src/fcbio.inc"
.include "src/fcbdelete.inc"
.include "src/fcbsearch.inc"
.include "src/fcbrename.inc"

.include "src/fcbblock.inc"

kernel_image_end:

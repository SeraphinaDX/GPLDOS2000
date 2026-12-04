# SPDX-License-Identifier: GPL-3.0-only
# Original standalone command processor. All kernel access uses public DOS APIs.
.intel_syntax noprefix
.code16
.section .text
.global _start
.equ COMMAND_BUILD,1
_start:
    cli
    mov ax,cs
    mov ds,ax
    mov es,ax
    mov ss,ax
    mov sp,offset command_stack_top
    sti
    cld
    # The interpreter starts with standard handles only. Release inherited
    # nonstandard entries in the embedded twenty-slot JFT before opening files.
    mov bx,5
command_close_inherited:
    cmp byte ptr [bx+0x18],0xff
    je command_close_inherited_next
    mov ah,0x3e
    int 0x21
command_close_inherited_next:
    inc bx
    cmp bx,20
    jb command_close_inherited
    mov bx,offset command_memory_paras
    mov ah,0x4a
    int 0x21
    jc command_memory_error
    mov ax,cs
    mov word ptr [exec_params+4],ax
    mov word ptr [exec_params+8],ax
    mov word ptr [exec_params+12],ax
    mov si,0x81
    movzx cx,byte ptr [0x80]
    add cx,si
    mov di,cx
    mov byte ptr [di],0
    call skip_space
    cmp byte ptr [si],0
    je command_interactive
    cmp byte ptr [si],'/'
    jne command_switch_error
    mov al,byte ptr [si+1]
    and al,0xdf
    cmp al,'P'
    je command_permanent
    cmp al,'C'
    jne command_switch_error
    add si,2
    mov byte ptr [single_command],1
    call skip_space
    mov di,offset line
    xor cx,cx
command_copy_tail:
    lodsb
    test al,al
    jz command_tail_ready
    cmp cx,127
    jae command_switch_error
    stosb
    inc cx
    jmp command_copy_tail
command_tail_ready:
    stosb
    call command_execute
    jmp command_exit
command_permanent:
    add si,2
    call skip_space
    cmp byte ptr [si],0
    jne command_switch_error
    mov byte ptr [permanent],1
command_interactive:
    mov dx,offset greeting
    call print
    call command_autoexec
command_prompt:
    call prompt_render
    mov byte ptr [input+1],0
    mov dx,offset input
    mov ah,0x0a
    int 0x21
    mov dx,offset newline
    call print
    push cs
    pop es
    mov si,offset input+2
    mov di,offset line
    movzx cx,byte ptr [input+1]
    rep movsb
    xor al,al
    stosb
    call command_execute
    cmp byte ptr [quit],0
    je command_prompt
command_exit:
    mov al,byte ptr [command_status]
    mov ah,0x4c
    int 0x21
command_memory_error:
    mov dx,offset memory_error
    jmp command_fatal
command_switch_error:
    mov dx,offset switch_error
command_fatal:
    call print
    mov byte ptr [command_status],1
    jmp command_exit

command_execute:
    mov word ptr [shell_saved_in],0xffff
    mov word ptr [shell_saved_out],0xffff
    call shell_redirect_parse
    jc command_bad
    mov si,offset shell_line
    call skip_space
    cmp byte ptr [si],0
    je command_empty
    mov di,offset token
    xor cx,cx
    mov byte ptr [long_token],0
command_token:
    lodsb
    test al,al
    jz command_token_end
    cmp al,' '
    je command_token_end
    cmp al,9
    je command_token_end
    cmp cx,2
    jne command_token_chdir_name
    cmp word ptr [token],0x4443
    je command_token_cd_separator
command_token_chdir_name:
    cmp cx,5
    jne command_token_cd_done
    cmp dword ptr [token],0x49444843
    jne command_token_cd_done
    cmp byte ptr [token+4],'R'
    jne command_token_cd_done
command_token_cd_separator:
    cmp al,'/'
    je command_token_end
    cmp al,'\\'
    je command_token_end
    cmp al,'.'
    je command_token_end
    cmp al,','
    je command_token_end
    cmp al,';'
    je command_token_end
    cmp al,'='
    je command_token_end
command_token_cd_done:
    cmp cx,5
    jne command_token_pause_done
    cmp dword ptr [token],0x53554150
    jne command_token_pause_done
    cmp byte ptr [token+4],'E'
    jne command_token_pause_done
    cmp al,'/'
    je command_token_end
    cmp al,','
    je command_token_end
    cmp al,';'
    je command_token_end
    cmp al,'='
    je command_token_end
command_token_pause_done:
    cmp cx,3
    jne command_token_cls_done
    cmp word ptr [token],0x4c43
    jne command_token_cls_done
    cmp byte ptr [token+2],'S'
    jne command_token_cls_done
    cmp al,'/'
    je command_token_end
    cmp al,','
    je command_token_end
    cmp al,';'
    je command_token_end
    cmp al,'='
    je command_token_end
command_token_cls_done:
    cmp cx,4
    jne command_token_chcp_separator
    cmp dword ptr [token],0x45544144
    je command_token_datetime_separator
    cmp dword ptr [token],0x454d4954
    jne command_token_chcp_separator
command_token_datetime_separator:
    cmp al,'/'
    je command_token_end
command_token_chcp_separator:
    cmp cx,4
    jne command_token_ctty_done
    cmp dword ptr [token],0x59545443
    jne command_token_ctty_done
    cmp al,'/'
    je command_token_end
command_token_ctty_done:
    cmp cx,4
    jne command_token_vol_separator
    cmp dword ptr [token],0x50434843
    jne command_token_vol_separator
    cmp al,'='
    je command_token_end
    cmp al,','
    je command_token_end
    cmp al,'/'
    je command_token_end
command_token_vol_separator:
    cmp cx,3
    jne command_token_dir_slash
    cmp word ptr [token],0x4f56
    jne command_token_dir_slash
    cmp byte ptr [token+2],'L'
    jne command_token_dir_slash
    cmp al,','
    je command_token_end
    cmp al,'='
    je command_token_end
command_token_dir_slash:
    cmp al,'/'
    jne command_token_if_delimiter
    cmp cx,3
    jne command_token_if_delimiter
    cmp word ptr [token],0x4944
    jne command_token_vol_delimiter
    cmp byte ptr [token+2],'R'
    je command_token_end
command_token_vol_delimiter:
    cmp word ptr [token],0x4f56
    jne command_token_if_delimiter
    cmp byte ptr [token+2],'L'
    je command_token_end
command_token_if_delimiter:
    cmp cx,2
    jne command_token_prompt_delimiter
    cmp word ptr [token],0x4649
    jne command_token_prompt_delimiter
    call if_delimiter
    je command_token_end
command_token_prompt_delimiter:
    cmp cx,6
    jne command_token_path_equals
    cmp dword ptr [token],0x4d4f5250
    jne command_token_path_equals
    cmp word ptr [token+4],0x5450
    jne command_token_path_equals
    cmp al,'/'
    je command_token_end
    cmp al,'='
    je command_token_end
    cmp al,','
    je command_token_end
    cmp al,';'
    je command_token_end
command_token_path_equals:
    cmp al,'='
    jne command_token_onoff_delimiter
    cmp cx,4
    jne command_token_onoff_delimiter
    cmp word ptr [token],0x4150
    jne command_token_onoff_delimiter
    cmp word ptr [token+2],0x4854
    je command_token_end
command_token_onoff_delimiter:
    cmp cx,5
    jne command_token_verify_delimiter
    cmp word ptr [token],0x5242
    jne command_token_not_equals
    cmp word ptr [token+2],0x4145
    jne command_token_not_equals
    cmp byte ptr [token+4],'K'
    je command_token_onoff_separator
    jmp command_token_not_equals
command_token_verify_delimiter:
    cmp cx,6
    jne command_token_not_equals
    cmp word ptr [token],0x4556
    jne command_token_not_equals
    cmp word ptr [token+2],0x4952
    jne command_token_not_equals
    cmp word ptr [token+4],0x5946
    jne command_token_not_equals
command_token_onoff_separator:
    cmp al,'='
    je command_token_end
    cmp al,'/'
    je command_token_end
    cmp al,','
    je command_token_end
    cmp al,';'
    je command_token_end
    cmp al,':'
    je command_token_end
command_token_not_equals:
    cmp cx,15
    jae command_token_long
    call uppercase
    stosb
    inc cx
    jmp command_token
command_token_long:
    mov byte ptr [long_token],1
    jmp command_token
command_token_end:
    dec si
    mov byte ptr [di],0
    call skip_space
    mov word ptr [arguments],si
    cmp byte ptr [long_token],0
    jne command_external
    mov bx,offset builtins
command_builtin_next:
    mov di,word ptr [bx]
    test di,di
    jz command_drive
    mov si,offset token
    call equal
    je command_builtin_found
    add bx,4
    jmp command_builtin_next
command_builtin_found:
    mov ax,word ptr [bx+2]
    mov word ptr [builtin_handler],ax
    call shell_redirect_attach
    jc command_redirect_error
    call word ptr [builtin_handler]
    jc command_bad
    jmp shell_redirect_cleanup
command_drive:
    cmp byte ptr [token+1],':'
    jne command_external
    cmp byte ptr [token+2],0
    jne command_external
    mov dl,byte ptr [token]
    sub dl,'A'
    cmp dl,25
    ja command_external
    mov ah,0x0e
    int 0x21
    jmp command_empty
command_external:
    mov byte ptr [shell_batch_started],0
    call shell_exec_command
    jc command_external_bad
    cmp byte ptr [shell_batch_started],0
    je command_external_status
    # A batch switch creates redirection targets, then restores the preceding
    # standard handles before interpreting the script, as observed on PC DOS.
    call shell_redirect_cleanup
    mov word ptr [shell_saved_in],0xffff
    mov word ptr [shell_saved_out],0xffff
    cmp byte ptr [shell_batch_started],2
    je command_batch_continue
    push word ptr [shell_saved_in]
    push word ptr [shell_saved_out]
    call for_suspend
    jc command_batch_for_memory
    push ax
    call command_batch_run
    pop ax
    call for_resume
    jmp command_batch_restore_handles
command_batch_for_memory:
    # CALL will restore its saved reader; release the unopened child runner.
    mov bx,word ptr [batch_handle]
    mov ah,0x3e
    int 0x21
    mov byte ptr [batch_reader_open],0
    mov dx,offset memory_error
    call directory_print_error
command_batch_restore_handles:
    pop word ptr [shell_saved_out]
    pop word ptr [shell_saved_in]
    clc
    jmp shell_redirect_cleanup
command_batch_continue:
    # Direct chaining replaces the current reader. Its existing loop resumes
    # the new path, so chain length does not consume CALL/reader stack frames.
    cmp byte ptr [for_active],0
    je command_batch_continue_done
    mov byte ptr [for_abort],1
command_batch_continue_done:
    clc
    ret
command_external_status:
    mov ah,0x4d
    int 0x21
    mov byte ptr [command_status],al
    clc
    jmp shell_redirect_cleanup
command_external_bad:
    cmp byte ptr [shell_redirect_stage],0
    jne command_redirect_error
    cmp ax,2
    je command_not_found
    cmp ax,3
    jne command_bad
command_not_found:
    mov dx,offset command_not_found_text
    call directory_print_error
    clc
    jmp shell_redirect_cleanup
command_bad:
    mov byte ptr [command_status],1
    mov dx,offset bad_command
    call print
    stc
    jmp shell_redirect_cleanup
command_redirect_error:
    # Setup failures have distinct diagnostics and preserve ERRORLEVEL.
    # Restoration still owns any standard handle saved before the failed open.
    mov dx,offset redirect_create_error
    cmp byte ptr [shell_redirect_stage],2
    je command_redirect_message
    mov dx,offset erase_not_found_text
    cmp ax,2
    je command_redirect_message
    mov dx,offset erase_path_text
    cmp ax,3
    je command_redirect_message
    mov dx,offset erase_denied_text
command_redirect_message:
    call directory_print_error
    clc
    jmp shell_redirect_cleanup
command_empty:
    clc
    jmp shell_redirect_cleanup

builtin_ver:
    mov dx,offset version
    call print
    # The recovered VER handler queries AX=3306h. Fall back for older kernels
    # (including the current GPLDOS kernel) that report this subfunction absent.
    xor bx,bx
    mov ax,0x3306
    int 0x21
    cmp al,0xff
    jne ver_number
    mov ah,0x30
    int 0x21
    mov bx,ax
ver_number:
    mov dx,offset dos_version_text
    call print
    mov al,bl
    call decimal_byte
    mov al,'.'
    call output_byte
    mov al,bh
    cmp al,10
    jae ver_minor
    push ax
    mov al,'0'
    call output_byte
    pop ax
ver_minor:
    call decimal_byte
    mov dx,offset newline
    call print
    clc
    ret
builtin_help:
    mov dx,offset help
    call print
    clc
    ret
builtin_exit:
    cmp byte ptr [permanent],0
    jne builtin_exit_done
    mov byte ptr [quit],1
builtin_exit_done:
    clc
    ret
builtin_status:
    mov dx,offset status_text
    call print
    mov al,byte ptr [command_status]
    mov ah,al
    shr al,4
    call hex_digit
    mov al,ah
    and al,15
    call hex_digit
    mov dx,offset newline
    call print
    clc
    ret
builtin_echo:
    mov si,word ptr [arguments]
    mov di,offset echo_buffer
echo_filter:
    cmp word ptr [command_gap_count],0
    je echo_copy
    cmp si,word ptr [command_gaps]
    je echo_skip
    cmp word ptr [command_gap_count],2
    jne echo_copy
    cmp si,word ptr [command_gaps+2]
    je echo_skip
echo_copy:
    lodsb
    stosb
    test al,al
    jnz echo_filter
    mov si,offset echo_buffer
    cmp byte ptr [si],0
    je echo_query
    mov di,offset on_word
    call equal
    je echo_on
    mov si,offset echo_buffer
    mov di,offset off_word
    call equal
    je echo_off
    mov dx,offset echo_buffer
    call print
    mov dx,offset newline
    call print
    clc
    ret
echo_skip:
    inc si
    jmp echo_filter
echo_on:
    mov byte ptr [echo_enabled],1
    clc
    ret
echo_off:
    mov byte ptr [echo_enabled],0
    clc
    ret
echo_query:
    mov dx,offset echo_on_text
    cmp byte ptr [echo_enabled],0
    jne echo_query_print
    mov dx,offset echo_off_text
echo_query_print:
    call print
    clc
    ret
builtin_type:
    mov dx,word ptr [arguments]
    mov ax,0x3d00
    int 0x21
    jc type_done
    mov word ptr [type_handle],ax
type_read:
    mov bx,word ptr [type_handle]
    mov dx,offset type_buffer
    mov cx,512
    mov ah,0x3f
    int 0x21
    jc type_close_error
    test ax,ax
    jz type_close
    mov cx,ax
    mov dx,offset type_buffer
    call write
    jc type_close_error
    jmp type_read
type_close_error:
    mov bx,word ptr [type_handle]
    mov ah,0x3e
    int 0x21
    stc
    ret
type_close:
    mov bx,word ptr [type_handle]
    mov ah,0x3e
    int 0x21
type_done:
    ret

skip_space:
    cmp byte ptr [si],' '
    je skip_one
    cmp byte ptr [si],9
    jne skip_done
skip_one:
    inc si
    jmp skip_space
skip_done:
    ret
uppercase:
    cmp al,'a'
    jb uppercase_done
    cmp al,'z'
    ja uppercase_done
    sub al,32
uppercase_done:
    ret
equal:
    lodsb
    call uppercase
    cmp al,byte ptr [di]
    jne equal_done
    inc di
    test al,al
    jnz equal
equal_done:
    ret
# NUL strings use counted writes, preserving dollar bytes and redirection.
print:
    pusha
    mov si,dx
    xor cx,cx
print_length:
    cmp byte ptr [si],0
    je print_ready
    inc si
    inc cx
    jmp print_length
print_ready:
    call write
    popa
    ret
write:
    push ax
    push bx
    mov bx,1
    mov ah,0x40
    int 0x21
    pop bx
    pop ax
    ret
hex_digit:
    push ax
    add al,'0'
    cmp al,'9'
    jbe hex_emit
    add al,7
hex_emit:
    mov byte ptr [digit],al
    mov dx,offset digit
    mov cx,1
    call write
    pop ax
    ret
output_byte:
    mov byte ptr [digit],al
    mov dx,offset digit
    mov cx,1
    jmp write
decimal_byte:
    pusha
    xor ah,ah
    mov bx,10
    xor cx,cx
decimal_divide:
    xor dx,dx
    div bx
    push dx
    inc cx
    test ax,ax
    jnz decimal_divide
decimal_emit:
    pop ax
    add al,'0'
    push cx
    call output_byte
    pop cx
    loop decimal_emit
    popa
    ret

.include "src/commandbatch.inc"
.include "src/commandargs.inc"
.include "src/commandif.inc"
.include "src/commandpath.inc"
.include "src/commandenv.inc"
.include "src/commanddirs.inc"
.include "src/commanddir.inc"
.include "src/commandonoff.inc"
.include "src/commanderase.inc"
.include "src/commandrename.inc"
.include "src/commandcopy.inc"
.include "src/commandcls.inc"
.include "src/commandpause.inc"
.include "src/commandchdir.inc"
.include "src/commandtruename.inc"
.include "src/commandprompt.inc"
.include "src/commandvol.inc"
.include "src/commandchcp.inc"
.include "src/commanddatetime.inc"
.include "src/commandfor.inc"
.include "src/commandctty.inc"
.include "src/commandloadhigh.inc"
.include "src/shellexec.inc"
.include "src/shellio.inc"
builtins:
    .word loadhigh_word,builtin_loadhigh,lh_word,builtin_loadhigh
    .word ctty_word,builtin_ctty
    .word for_word,builtin_for
    .word date_word,builtin_date,time_word,builtin_time
    .word chcp_word,builtin_chcp
    .word vol_word,builtin_vol
    .word prompt_word,builtin_prompt
    .word truename_word,builtin_truename
    .word chdir_word,builtin_cd
    .word pause_word,builtin_pause
    .word cls_word,builtin_cls
    .word copy_word,builtin_copy
    .word ren_word,builtin_rename,rename_word,builtin_rename
    .word del_word,builtin_erase,erase_word,builtin_erase
    .word break_word,builtin_break,verify_word,builtin_verify
    .word dir_word,builtin_dir
    .word if_word,builtin_if
    .word call_word,builtin_call,shift_word,builtin_shift
    .word ver_word,builtin_ver,help_word,builtin_help
    .word exit_word,builtin_exit,status_word,builtin_status
    .word echo_word,builtin_echo,cd_word,builtin_cd,type_word,builtin_type
    .word goto_word,builtin_goto,rem_word,builtin_rem,path_word,builtin_path,set_word,builtin_set
    .word md_word,builtin_md,mkdir_word,builtin_md
    .word rd_word,builtin_rd,rmdir_word,builtin_rd
    .word 0,0
ctty_word: .asciz "CTTY"
loadhigh_word: .asciz "LOADHIGH"
lh_word: .asciz "LH"
for_word: .asciz "FOR"
copy_word: .asciz "COPY"
truename_word: .asciz "TRUENAME"
prompt_word: .asciz "PROMPT"
vol_word: .asciz "VOL"
chcp_word: .asciz "CHCP"
date_word: .asciz "DATE"
time_word: .asciz "TIME"
cls_word: .asciz "CLS"
pause_word: .asciz "PAUSE"
dir_word: .asciz "DIR"
ren_word: .asciz "REN"
rename_word: .asciz "RENAME"
del_word: .asciz "DEL"
erase_word: .asciz "ERASE"
break_word: .asciz "BREAK"
verify_word: .asciz "VERIFY"
if_word: .asciz "IF"
ver_word: .asciz "VER"
call_word: .asciz "CALL"
shift_word: .asciz "SHIFT"
command_not_found_text: .asciz "Bad command or file name\r\n"
help_word: .asciz "HELP"
exit_word: .asciz "EXIT"
status_word: .asciz "STATUS"
echo_word: .asciz "ECHO"
cd_word: .asciz "CD"
chdir_word: .asciz "CHDIR"
type_word: .asciz "TYPE"
goto_word: .asciz "GOTO"
rem_word: .asciz "REM"
path_word: .asciz "PATH"
set_word: .asciz "SET"
md_word: .asciz "MD"
mkdir_word: .asciz "MKDIR"
rd_word: .asciz "RD"
rmdir_word: .asciz "RMDIR"
on_word: .asciz "ON"
off_word: .asciz "OFF"
greeting: .asciz "GPL-DOS 2000 command interpreter\r\n"
version: .asciz "GPL-DOS 2000 development COMMAND\r\n"
dos_version_text: .asciz "Reported DOS version "
help: .asciz "VER HELP STATUS ECHO CD CHDIR TRUENAME VOL TYPE COPY MD MKDIR RD RMDIR SET PATH PROMPT REM GOTO CALL SHIFT IF FOR CTTY LH LOADHIGH DIR BREAK VERIFY CHCP DATE TIME CLS PAUSE DEL ERASE REN RENAME EXIT; COM/EXE execution and file redirection\r\n"
newline: .asciz "\r\n"
bad_command: .asciz "Unknown command or cannot load program.\r\n"
redirect_create_error: .asciz "File creation error\r\n"
memory_error: .asciz "COMMAND cannot resize its memory block.\r\n"
switch_error: .asciz "COMMAND supports /C command or /P.\r\n"
status_text: .asciz "Exit code: "
echo_on_text: .asciz "ECHO is on\r\n"
echo_off_text: .asciz "ECHO is off\r\n"
single_command: .byte 0
quit: .byte 0
permanent: .byte 0
command_status: .byte 0
echo_enabled: .byte 1
long_token: .byte 0
digit: .byte 0
arguments: .word 0
builtin_handler: .word 0
command_gap_count: .word 0
command_gaps: .space 4
token: .space 16
line: .space 128
input: .byte 128,0
    .space 129
echo_buffer: .space 128
cwd_text: .ascii "A:\\"
    .space 65
type_handle: .word 0
type_buffer: .space 512
shell_implicit_extension: .byte 0
shell_suffix: .word 0
exec_filename: .space 68
exec_tail: .space 128
exec_params: .word 0,exec_tail,0,exec_fcb_first,0,exec_fcb_second,0
exec_fcb_first: .space 16
exec_fcb_second: .space 16

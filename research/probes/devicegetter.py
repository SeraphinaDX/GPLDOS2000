# SPDX-License-Identifier: GPL-3.0-only
"""Build an original experimental AX440D/0860 getter, separate from main."""
import hashlib
import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
CODE = '''# SPDX-License-Identifier: GPL-3.0-only
# Original experimental generic IOCTL getter. No recovered vendor code.
device_generic:
    call file_ioctl_drive
    jc error
    cmp word ptr ss:[bp+12],0x0860
    jne file_invalid_function
    dec bl
    movzx si,bl
    mov es,word ptr ss:[bp+16]
    mov di,word ptr ss:[bp+10]
    cmp si,2
    jae device_fixed
    # Currently supported physical floppy class is1.44MiB.
    mov byte ptr es:[di+1],7
    mov word ptr es:[di+2],0
    mov word ptr es:[di+4],80
    mov byte ptr es:[di+6],0
    test byte ptr es:[di],1
    jnz device_floppy_current
    mov si,offset device_default_bpb
    jmp device_copy_bpb
device_floppy_current:
    mov ax,si
    call device_read_boot
    jc device_get_error
    jmp device_current_copy
device_fixed:
    mov ax,si
    call device_read_boot
    jc device_get_error
    # Candidate geometry derives from the volume BPB, not physical disk size.
    mov ax,word ptr [fs_verify_buffer+24]
    mul word ptr [fs_verify_buffer+26]
    test dx,dx
    jnz device_get_error
    test ax,ax
    jz device_get_error
    movzx ecx,ax
    movzx eax,word ptr [fs_verify_buffer+19]
    test eax,eax
    jnz device_total_ready
    mov eax,dword ptr [fs_verify_buffer+32]
device_total_ready:
    add eax,ecx
    dec eax
    xor edx,edx
    div ecx
    mov byte ptr es:[di+1],5
    mov word ptr es:[di+2],1
    mov word ptr es:[di+4],ax
    mov byte ptr es:[di+6],0
device_current_copy:
    mov si,offset fs_verify_buffer+11
device_copy_bpb:
    add di,7
    mov cx,25
    cld
    rep movsb
    jmp success
device_get_error:
    mov ax,5
    jmp error

# AX=logical drive index. Dedicated scratch avoids filesystem/cache mutation.
# Experimental read retry policy; BIOS traces/error variants remain gates.
device_read_boot:
    pushad
    push es
    push cs
    pop es
    mov dx,ax
    mov bp,5
    cmp dl,2
    jb device_read_floppy
    movzx bx,dl
    shl bx,2
    mov eax,dword ptr [fs_volume_bases+bx]
    mov dword ptr [fs_dap+8],eax
    mov dword ptr [fs_dap+12],0
    mov word ptr [fs_dap+4],offset fs_verify_buffer
    mov word ptr [fs_dap+6],cs
device_read_fixed:
    mov word ptr [fs_dap+2],1
    mov si,offset fs_dap
    mov dl,0x80
    mov ah,0x42
    int 0x13
    jnc device_read_done
    dec bp
    jnz device_read_fixed
    stc
    jmp device_read_done
device_read_floppy:
    mov bx,offset fs_verify_buffer
    mov ax,0x0201
    mov cx,1
    xor dh,dh
    int 0x13
    jnc device_read_done
    xor ax,ax
    int 0x13
    dec bp
    jnz device_read_floppy
    stc
device_read_done:
    pop es
    popad
    ret
device_default_bpb:
    .word 512
    .byte 1
    .word 1
    .byte 2
    .word 224,2880
    .byte 0xf0
    .word 9,18,2
    .long 0,0
'''


def main():
    source = ROOT / 'build/candidates/integrated-v4-replay'
    target = ROOT / 'build/candidates/device-getter'
    assert not target.exists(), 'Preserve prior candidate'
    target.mkdir()
    for name in ['src', 'tools', 'tests']:
        shutil.copytree(source / name, target / name)
    shutil.copy2(source / 'Makefile', target / 'Makefile')
    path = target / 'src/process.inc'
    text = path.read_text()
    start = text.index('# Distinct system and internal-command PSPs')
    end = text.index('exec_program:', start)
    assert 'call shell_process_initialize' not in (target / 'src/kernel.s').read_text()
    path.write_text(text[:start] + text[end:])
    path = target / 'src/handles.inc'
    text = path.read_text()
    assert text.count('file_ioctl:\n') == 1
    path.write_text(text.replace('file_ioctl:\n', 'file_ioctl:\n    cmp byte ptr ss:[bp+14],13\n    je device_generic\n', 1))
    (target / 'src/deviceparams.inc').write_text(CODE)
    path = target / 'src/kernel.s'
    text = path.read_text()
    path.write_text(text.replace('kernel_image_end:', '.include "src/deviceparams.inc"\n\nkernel_image_end:', 1))
    (target / 'build').mkdir()
    (target / 'images').symlink_to(ROOT / 'images', target_is_directory=True)
    with (target / 'build/device-getter-build.log').open('w') as log:
        subprocess.run(['make', 'all'], cwd=target, stdout=log, stderr=subprocess.STDOUT, check=True)
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    report = {'kernel_sha256': sha(target / 'build/kernel.bin'),
              'kernel_bytes': (target / 'build/kernel.bin').stat().st_size,
              'source_kernel_sha256': sha(source / 'build/kernel.bin'),
              'builder_sha256': sha(pathlib.Path(__file__)),
              'scope': 'Experimental original getter;1.44MiB physical floppy defaults/current BPB and fixed-volume success path. Not promoted.',
              'limits': ['Other physical floppy classes and fixed-drive error partial publication remain unverified',
                         'Fixed-drive cylinder formula is a hypothesis beyond the measured layout',
                         'Full retry/status/cache/media-lifetime behavior and success AX equivalence remain gates']}
    (target / 'build/device-getter-manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()

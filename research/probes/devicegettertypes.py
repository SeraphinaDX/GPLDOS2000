# SPDX-License-Identifier: GPL-3.0-only
"""Extend original getter defaults to measured BIOS physical floppy classes."""
import hashlib
import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    source = ROOT / 'build/candidates/device-getter-return'
    target = ROOT / 'build/candidates/device-getter-types-compact'
    assert not target.exists(), 'Preserve earlier candidate evidence'
    target.mkdir()
    for name in ['src', 'tools', 'tests']:
        shutil.copytree(source / name, target / name)
    shutil.copy2(source / 'Makefile', target / 'Makefile')
    path = target / 'src/deviceparams.inc'
    text = path.read_text()
    before = '    # Currently supported physical floppy class is1.44MiB.\n    mov byte ptr es:[di+1],7\n'
    assert text.count(before) == 1
    text = text.replace(before, '''    # Query physical drive class independently of the inserted BPB.
    push es
    push di
    push si
    mov dx,si
    mov ah,8
    int 0x13
    pop si
    pop di
    pop es
    mov al,7
    cmp bl,4
    je device_type_ready
    mov al,1
    cmp bl,2
    je device_type_ready
    mov al,9
    cmp bl,5
    jne file_invalid_function
device_type_ready:
    mov byte ptr es:[di+1],al
''', 1)
    before = '    rep movsb\n    # PC DOS'
    assert text.count(before) == 1
    text = text.replace(before, '''    rep movsb
    # Change the template only for default queries, never current-media BPBs.
    cmp si,offset device_default_bpb+25
    jne device_default_done
    cmp byte ptr es:[di-31],1
    jne device_default_2880
    mov word ptr es:[di-17],2400
    mov byte ptr es:[di-15],0xf9
    mov word ptr es:[di-14],7
    mov word ptr es:[di-12],15
    jmp device_default_done
device_default_2880:
    cmp byte ptr es:[di-31],9
    jne device_default_done
    mov byte ptr es:[di-23],2
    mov word ptr es:[di-19],240
    mov word ptr es:[di-17],5760
    mov word ptr es:[di-12],36
device_default_done:
    # PC DOS''', 1)
    # Use the same byte/word access boundaries while reducing instruction size.
    # Wide merged stores would introduce new segment-boundary faults.
    text = text.replace('''    mov word ptr es:[di+2],0
    mov word ptr es:[di+4],80
    mov byte ptr es:[di+6],0
''', '''    push di
    add di,2
    cld
    xor ax,ax
    stosw
    mov al,80
    stosw
    xor al,al
    stosb
    pop di
''', 1)
    text = text.replace('''    mov byte ptr es:[di+1],5
    mov word ptr es:[di+2],1
    mov word ptr es:[di+4],ax
    mov byte ptr es:[di+6],0
''', '''    push di
    inc di
    push ax
    cld
    mov al,5
    stosb
    mov ax,1
    stosw
    pop ax
    stosw
    xor al,al
    stosb
    pop di
''', 1)
    text = text.replace('''    mov ax,word ptr ss:[bp+10]
    shl ax,8
''', '''    mov ah,byte ptr ss:[bp+10]
    xor al,al
''', 1)
    text = text.replace('    mov dword ptr [fs_dap+12],0\n',
                        '    xor eax,eax\n    mov dword ptr [fs_dap+12],eax\n', 1)
    path.write_text(text)
    (target / 'build').mkdir()
    (target / 'images').symlink_to(ROOT / 'images', target_is_directory=True)
    with (target / 'build/build.log').open('w') as log:
        subprocess.run(['make', 'all'], cwd=target, stdout=log, stderr=subprocess.STDOUT, check=True)
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    size = (target / 'build/kernel.bin').stat().st_size
    report = {'kernel_sha256': sha(target / 'build/kernel.bin'), 'kernel_bytes': size,
              'headroom_bytes': 57344 - size, 'source_kernel_sha256': sha(source / 'build/kernel.bin'),
              'builder_sha256': sha(pathlib.Path(__file__)),
              'scope': 'BIOS types2/4/5 map measured DOS types1/7/9 and default BPBs; current-media BPB remains independent. Unknown physical classes remain unsupported. Not promoted.'}
    (target / 'build/manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()

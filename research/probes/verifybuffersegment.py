# SPDX-License-Identifier: GPL-3.0-only
"""Move private verification scratch below the root environment, experimentally."""
import hashlib
import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main():
    source = ROOT / 'build/candidates/device-getter-types-compact'
    target = ROOT / 'build/candidates/verify-buffer-segment-fixed'
    assert not target.exists(), 'Preserve earlier evidence'
    target.mkdir()
    for name in ['src', 'tools', 'tests']:
        shutil.copytree(source / name, target / name)
    shutil.copy2(source / 'Makefile', target / 'Makefile')
    path = target / 'src/fs.inc'
    text = path.read_text()
    before = '''    push es
    push ds
    pop es
    mov bx, offset fs_verify_buffer
'''
    assert text.count(before) == 1
    text = text.replace(before, '''    push es
    push ax
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
    pop ax
    mov bx,offset fs_verify_buffer
''', 1)
    before = '''    mov si, offset fs_verify_buffer
    mov cx, 512
    repe cmpsb
    je fs_verify_ok
'''
    assert text.count(before) == 1
    text = text.replace(before, '''    push ds
    mov ax,offset FS_VERIFY_SEGMENT
    mov ds,ax
    mov si,offset fs_verify_buffer
    mov cx,512
    repe cmpsb
    pop ds
    je fs_verify_ok
''', 1)
    assert text.count('fs_verify_buffer: .space 512') == 1
    text = text.replace('fs_verify_buffer: .space 512', '''# Private512-byte scratch at physical6000..61FF, above public SFT54D1
# and below root environment7000. Every consumer fills it before reading.
.equ FS_VERIFY_SEGMENT,0x0600
.equ fs_verify_buffer,0''', 1)
    path.write_text(text)

    path = target / 'src/deviceparams.inc'
    text = path.read_text()
    before = '    cmp word ptr ss:[bp+12],0x0860\n    jne file_invalid_function\n'
    assert text.count(before) == 1
    text = text.replace(before, before + '    push ds\n', 1)
    text = text.replace('    cmp bl,5\n    jne file_invalid_function\n',
                        '    cmp bl,5\n    jne device_unsupported\n', 1)
    before = '    call device_read_boot\n    jc device_get_error\n'
    assert text.count(before) == 2
    text = text.replace(before, before + '    mov ax,FS_VERIFY_SEGMENT\n    mov ds,ax\n')
    text = text.replace('device_default_done:\n', 'device_default_done:\n    pop ds\n', 1)
    text = text.replace('device_get_error:\n', '''device_unsupported:
    pop ds
    jmp file_invalid_function
device_get_error:
    pop ds
''', 1)
    before = '''    push es
    push cs
    pop es
    mov dx,ax
'''
    assert text.count(before) == 1
    text = text.replace(before, '''    push es
    mov dx,ax
    mov ax,offset FS_VERIFY_SEGMENT
    mov es,ax
''', 1)
    text = text.replace('    mov word ptr [fs_dap+6],cs\n',
                        '    mov word ptr [fs_dap+6],FS_VERIFY_SEGMENT\n', 1)
    path.write_text(text)
    (target / 'build').mkdir()
    (target / 'images').symlink_to(ROOT / 'images', target_is_directory=True)
    with (target / 'build/build.log').open('w') as log:
        subprocess.run(['make', 'all'], cwd=target, stdout=log, stderr=subprocess.STDOUT, check=True)
    symbols = subprocess.check_output(['nm', str(target / 'build/kernel.o')], text=True)
    values = {parts[2]: int(parts[0], 16) for line in symbols.splitlines()
              if len(parts := line.split()) == 3}
    assembly = subprocess.check_output(['objdump', '-dr', '-mi8086', '-Mintel',
        '--start-address=' + str(values['fs_write']),
        '--stop-address=' + str(values['fs_verify_return'] + 1),
        str(target / 'build/kernel.o')], text=True)
    (target / 'build/verify-readback.asm').write_text(assembly)
    body = (target / 'build/kernel.bin').read_bytes()[values['fs_write']:values['fs_verify_return']]
    assert body.count(b'\xb8\x00\x06') == 2, 'Expected immediate segment loads'
    assert b'\xa1\x00\x06' not in body, 'Forward constant accidentally read as memory'
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    size = (target / 'build/kernel.bin').stat().st_size
    report = {'kernel_sha256': sha(target / 'build/kernel.bin'), 'kernel_bytes': size,
              'headroom_bytes': 57344 - size, 'source_kernel_sha256': sha(source / 'build/kernel.bin'),
              'buffer_physical_range': [0x6000, 0x6200], 'public_sft_end': 0x2000 + 6 + 255 * 53,
              'root_environment_start': 0x7000,
              'scope': 'Experimental private scratch relocation; DS restored before kernel errors/returns. No public pointer change or main promotion.'}
    assert report['public_sft_end'] <= 0x6000 < 0x6200 <= 0x7000
    (target / 'build/manifest.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()

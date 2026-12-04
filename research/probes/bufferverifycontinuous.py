# SPDX-License-Identifier: GPL-3.0-only
"""Record persistent verification faults at buffered close and subsequent recovery.

Native readback-policy evidence, not equivalence with PC DOS BIOS verification.
"""
import hashlib
import json
import pathlib
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from boot import boot
from reference import Fat12
from voldata import Volume
from verifycritical import ASM


def assembly(mode):
    text = ASM.replace('mov ax,0x2e01', '''mov bx,word ptr [handle]
mov dx,offset payload
mov cx,1
mov ah,0x40
int 0x21
jc failed
cmp ax,1
jne failed
mov ax,0x2e01''', 1)
    text = text.replace('mov bx,word ptr [handle]\nmov dx,offset payload\nmov cx,512\nmov ah,0x40\nint 0x21',
                        'mov bx,word ptr [handle]\nmov ah,0x3e\nint 0x21', 1)
    text = text.replace('# Restore BIOS vector before any later disk access.', '''mov bx,word ptr [handle]
mov ah,0x3e
int 0x21
jnc failed
cmp ax,6
jne failed
# Restore BIOS vector before any later disk access.''', 1)
    text = text.replace('mov bx,word ptr [handle]\nxor cx,cx\nxor dx,dx', '''mov dx,offset target
mov ax,0x3d02
int 0x21
jc failed
mov word ptr [handle],ax
mov bx,ax
xor cx,cx
xor dx,dx''', 1)
    text = text.replace('cmp word ptr cs:[injections],3\njae chain\n', '')
    if mode == 'disabled':
        text = text.replace('mov ax,0x2e01', 'mov ax,0x2e00')
        text = text.replace('cmp al,1', 'cmp al,0')
    elif mode == 'mismatch':
        text = text.replace('# INJECT', '''pushf
call far ptr cs:[old13]
jc bios_error
xor byte ptr es:[bx],1
push bp
mov bp,sp
and word ptr ss:[bp+6],0xfffe
pop bp
iret
bios_error:''')
    return text


def main():
    candidate = pathlib.Path(sys.argv[1]).resolve()
    source = candidate / 'build/gpldos.img'
    original = source.read_bytes()
    rows = []
    with tempfile.TemporaryDirectory(prefix='gpldos-verify-continuous-') as temporary:
        directory = pathlib.Path(temporary)
        for mode in ['read-error', 'mismatch', 'disabled']:
            (directory / 'probe.s').write_text(assembly(mode))
            subprocess.run(['as', '--32', '-o', str(directory / 'probe.o'), str(directory / 'probe.s')], check=True)
            subprocess.run(['ld', '-T', str(ROOT / 'tests/programs/com.ld'), '-o', str(directory / 'probe.com'), str(directory / 'probe.o')], check=True)
            disk = Fat12(original)
            probe = (directory / 'probe.com').read_bytes()
            disk.replace('VFAULT.COM', probe)
            disk.replace('TARGET.DAT', bytes(512))
            image = directory / 'test.img'
            image.write_bytes(disk.data)
            console = boot(image, b'A> ', [('vfault', b'VFAULT PASS')], floppy_writable=True, command_timeout=60)
            volume = Volume(image.read_bytes())
            words = struct.unpack('<9H', volume.read_file('RESULT.BIN'))
            assert volume.read_file('TARGET.DAT') == bytes([9]) * 512
            assert volume.mirrors_equal()
            rows.append({'mode': mode, 'words': list(words), 'carry': words[1] & 1,
                         'probe_sha256': hashlib.sha256(probe).hexdigest(),
                         'console': console.decode('ascii', errors='replace')})
            assert source.read_bytes() == original
    report = {'kernel_sha256': hashlib.sha256((candidate / 'build/kernel.bin').read_bytes()).hexdigest(),
              'image_sha256': hashlib.sha256(original).hexdigest(), 'rows': rows,
              'scope': 'Native policy: persistent readback faults after cached one-byte write, VERIFY transition, close, handle release, full rewrite/recovery. No PC DOS equivalence assertion.'}
    (candidate / 'build/bufferverify-continuous-results.json').write_text(json.dumps(report, indent=2) + '\n')
    for row in rows:
        print(row['mode'], row['words'], 'CF', row['carry'])
        words = row['words']
        if row['mode'] == 'disabled':
            assert not row['carry'] and words[2:8] == [0] * 6
        else:
            assert words[0] == 6 and row['carry']
            assert words[2] == (5 if row['mode'] == 'read-error' else 1)
            assert tuple(words[3:8]) == (1, 0x3f00, 4, 83, 0x0d04)
            assert words[8] >> 8 == 1
    report['status'] = 'passed native verification/close/error/recovery policy assertions'
    (candidate / 'build/bufferverify-continuous-results.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PASS persistent buffered verification faults, close release and recovery')


if __name__ == '__main__':
    main()

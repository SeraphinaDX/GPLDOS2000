# SPDX-License-Identifier: GPL-3.0-only
"""FCB rename oracle and independent persistence checks."""
import hashlib
import json
import pathlib
import subprocess
import tempfile
from boot import ROOT, boot
from reference import Fat12
from voldata import Volume
from fcbdeletes import partitioned
import sys
sys.path.insert(0, str(ROOT/'tools'))
from mkvol import blank


def probe(fat16=False):
    cases = [('EXACT   DAT', 'RENAMED DAT'),
             ('WILD?   DAT', 'NEW??   TXT'),
             ('CLASH   DAT', 'TAKEN   DAT'),
             ('MISSING DAT', 'ABSENT  DAT'),
             ('MIX?    DAT', 'OUT?    DAT'),
             ('PART?   DAT', 'DONE?   DAT'),
             ('READONLYDAT', 'READNEW DAT'),
             ('HIDDEN  DAT', 'HIDNEW  DAT'),
             ('HIDDEN  DAT', 'HIDNEW  DAT')]
    source = '''.intel_syntax noprefix
.code16
.global _start
_start:
cmp byte ptr [0x80],0
jne verify
mov dx,offset buffer
mov ah,0x1a
int 0x21
'''
    for i, (old, new) in enumerate(cases):
        source += f'''mov dx,offset fcb{i}
mov ah,0x17
int 0x21
mov byte ptr [results+{i}],al
'''
    source += '''mov si,offset buffer
mov cx,128
check_dta:
lodsb
cmp al,0xcc
jne failed
loop check_dta
mov dx,offset output
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset results
mov cx,9
mov ah,0x40
int 0x21
mov ah,0x3e
int 0x21
mov si,offset message
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
failed:
mov al,'!'
out 0xe9,al
mov ax,0x4c01
int 0x21
output: .asciz "RESULT.BIN"
message: .asciz "FCBREN PASS"
results: .space 9
buffer: .fill 128,1,0xcc
'''
    # A second invocation checks the directory through DOS after reboot.
    checks = [('RENAMED.DAT', True), ('NEWDA.TXT', True), ('NEWDB.TXT', True),
              ('DONEA.DAT', True), ('READNEW.DAT', True), ('HIDNEW.DAT', True),
              ('PARTB.DAT', True), ('DONEB.DAT', True), ('MIXA.DAT', True),
              ('MIXB.DAT', True), ('EXACT.DAT', False), ('WILDA.DAT', False),
              ('PARTA.DAT', False), ('READONLY.DAT', False), ('HIDDEN.DAT', False)]
    source += 'verify:\n'
    for i, (name, exists) in enumerate(checks):
        source += f'mov dx,offset verify_name{i}\nmov ax,0x4300\nint 0x21\n'
        source += 'jc failed\n' if exists else 'jnc failed\n'
    source += 'mov si,offset message\njmp emit\n'
    for i, (name, exists) in enumerate(checks):
        source += f'verify_name{i}: .asciz "{"C" if fat16 else "A"}:{name}"\n'
    for i, (old, new) in enumerate(cases):
        prefix = '.byte 255,0,0,0,0,0,2\n' if i == 8 else ''
        source += f'fcb{i}: {prefix}.byte {3 if fat16 else 0}\n.ascii "{old}"\n.space 5\n.ascii "{new}"\n.space 9\n'
    return source


def run(native, temporary, fat16=False, source_image=None):
    (temporary/'p.s').write_text(probe(fat16))
    subprocess.run(['as','--32','-o',str(temporary/'p.o'),str(temporary/'p.s')],check=True)
    subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(temporary/'p.com'),str(temporary/'p.o')],check=True)
    source = pathlib.Path(source_image) if source_image is not None else ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
    original = source.read_bytes()
    disk = Fat12(original)
    disk.replace('FCBREN.COM', (temporary/'p.com').read_bytes())
    names = ('EXACT.DAT', 'WILDA.DAT', 'WILDB.DAT', 'CLASH.DAT', 'TAKEN.DAT', 'MIXA.DAT', 'MIXB.DAT', 'OUTA.DAT', 'PARTA.DAT', 'PARTB.DAT', 'DONEB.DAT', 'READONLY.DAT', 'HIDDEN.DAT')
    volume = Volume(blank((ROOT/'build/boot.bin').read_bytes(), size_mib=24)) if fat16 else None
    for i, name in enumerate(names):
        if fat16:
            volume.add_file(name, bytes((i,))*1027, first_cluster=4096+i*16)
        else:
            disk.replace(name, bytes((i,))*1027)
    if not fat16:
        volume = Volume(disk.data)
    for name, attribute in (('READONLY.DAT', 1), ('HIDDEN.DAT', 2)):
        volume.data[volume.lookup(name)['offset']+11] = attribute
    if fat16:
        destination = temporary/'c.img'
        destination.write_bytes(volume.data if native else partitioned(volume.data))
    else:
        disk.data = volume.data
    before = Volume(volume.data)
    snapshots = {name: before.read_file(name) for name in names}
    # GPL-DOS invokes the probe interactively below. A packaged COMMAND also
    # executes AUTOEXEC, unlike the older monitor, so do not run it twice.
    disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\n' if native else b'@ECHO OFF\r\nFCBREN\r\n')
    image = temporary/'disk.img'
    image.write_bytes(disk.data)
    boot(image, b'A> ' if native else b'FCBREN PASS',
         [('fcbren', b'FCBREN PASS')] if native else (), floppy_writable=True,
         hard_disk=destination if fat16 else None, hard_disk_readonly=False)
    def target_bytes():
        data = destination.read_bytes() if fat16 else image.read_bytes()
        return data[63*512:63*512+24*1024*1024] if fat16 and not native else data
    result = Volume(target_bytes())
    status = Volume(image.read_bytes()).read_file('RESULT.BIN')
    print('GPLDOS' if native else 'PC DOS', status.hex())
    assert status == b'\x00\x00\xff\xff\xff\xff\x00\xff\x00', status.hex()
    for old, new in (('EXACT.DAT','RENAMED.DAT'), ('WILDA.DAT','NEWDA.TXT'), ('WILDB.DAT','NEWDB.TXT'), ('PARTA.DAT','DONEA.DAT'),
                     ('READONLY.DAT','READNEW.DAT'), ('HIDDEN.DAT','HIDNEW.DAT')):
        assert result.read_file(new) == snapshots[old]
        assert result.lookup(new) == before.lookup(old)
        try:
            result.lookup(old)
        except FileNotFoundError:
            pass
        else:
            raise AssertionError(f'{old} remains after rename')
    for name in ('CLASH.DAT', 'TAKEN.DAT', 'MIXA.DAT', 'MIXB.DAT', 'OUTA.DAT', 'PARTB.DAT', 'DONEB.DAT'):
        assert result.lookup(name) == before.lookup(name)
        assert result.read_file(name) == snapshots[name]
    assert result.mirrors_equal()
    if fat16:
        # Renames allocate no clusters and must preserve all FAT copies.
        start = before.reserved*512
        assert before.data[start:before.root_start*512] == result.data[start:result.root_start*512]
    if not native:
        reboot = Fat12(image.read_bytes())
        reboot.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nFCBREN V\r\n')
        image.write_bytes(reboot.data)
    reboot_before = image.read_bytes()
    target_before = target_bytes()
    boot(image, b'A> ' if native else b'FCBREN PASS',
         [('fcbren v', b'FCBREN PASS')] if native else (),
         hard_disk=destination if fat16 else None, hard_disk_readonly=False)
    assert image.read_bytes() == reboot_before
    assert target_bytes() == target_before
    assert source.read_bytes() == original
    return {'runtime':'GPLDOS' if native else 'PC DOS', 'status_hex':status.hex(),
            'fat_bits':16 if fat16 else 12, 'reboot_verified':True,
            'probe_sha256':hashlib.sha256((temporary/'p.com').read_bytes()).hexdigest(),
            'source_sha256':hashlib.sha256(original).hexdigest()}


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-fcb-rename-') as name:
        temporary = pathlib.Path(name)
        records = [run(native, temporary, fat16) for native in (False, True)
                   for fat16 in (False, True)]
    (ROOT/'build/fcbrename-results.json').write_text(json.dumps(records,indent=2)+'\n')
    print('PASS: FCB rename on FAT12/16, conflicts/partial success, attributes, unchanged DTA/FAT16 allocation and reboot; PC DOS oracle')

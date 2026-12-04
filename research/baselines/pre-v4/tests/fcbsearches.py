# SPDX-License-Identifier: GPL-3.0-only
"""FCB search result layout oracle, including end-of-search preservation."""
import sys,pathlib,tempfile,subprocess
import hashlib
import json
import struct
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from boot import boot,ROOT
from reference import Fat12
from voldata import Volume
from fcbdeletes import partitioned
sys.path.insert(0, str(ROOT/'tools'))
from mkvol import blank
records = []
asm='''.intel_syntax noprefix
.code16
.global _start
_start:
mov dx,offset buffer
mov ah,0x1a
int 0x21
mov dx,offset fcb
mov ah,0x11
int 0x21
mov byte ptr [result],al
mov si,offset buffer
mov di,offset saved
mov cx,128
rep movsb
mov dx,offset fcb
mov ah,0x12
int 0x21
mov byte ptr [nextresult],al
mov dx,offset name
xor cx,cx
mov ah,0x3c
int 0x21
mov bx,ax
mov dx,offset result
mov cx,258
mov ah,0x40
int 0x21
mov ah,0x3e
int 0x21
mov si,offset msg
loopmsg:
lodsb
test al,al
jz done
out 0xe9,al
jmp loopmsg
done:
mov ax,0x4c00
int 0x21
name: .asciz "RESULT.BIN"
msg: .asciz "OBS PASS"
fcb: .byte 0
.ascii "ZTEST   DAT"
.space 25
result: .byte 0
buffer: .fill 128,1,0xcc
nextresult: .byte 0
saved: .fill 128,1,0xcc
'''
def run(native, wildcard=False, extended=None, file_attribute=32, copied=False,
        fat16=False, subdirectory=False, change_directory=False):
    with tempfile.TemporaryDirectory() as t:
        p=pathlib.Path(t)
        source = asm.replace('ZTEST   DAT', 'ZTES?   DAT') if wildcard else asm
        if extended is not None:
            source = source.replace('fcb: .byte 0', f'fcb: .byte 255,17,34,51,68,85,{extended},0')
        if copied:
            source = source.replace('mov dx,offset fcb\nmov ah,0x12', '''mov si,offset fcb
mov di,offset fcbcopy
mov cx,44
rep movsb
mov dx,offset fcbcopy
mov ah,0x12''').replace('result: .byte 0', 'fcbcopy: .space 44\nresult: .byte 0', 1)
        drive = 'C' if fat16 else 'A'
        if fat16:
            source = source.replace('fcb: .byte 0', 'fcb: .byte 3')
            if extended is not None:
                source = source.replace(f'85,{extended},0', f'85,{extended},3')
        if subdirectory:
            source = source.replace('_start:', '''_start:
mov dx,offset directory
mov ah,0x3b
int 0x21
''')
            source += f'\ndirectory: .ascii "{drive}:"\n.byte 92\n.asciz "SUB"\n'
        if change_directory:
            source = source.replace('mov ah,0x12\nint 0x21', '''push dx
mov dx,offset directoryroot
mov ah,0x3b
int 0x21
pop dx
mov ah,0x12
int 0x21''')
            source += f'\ndirectoryroot: .ascii "{drive}:"\n.byte 92,0\n'
        (p/'p.s').write_text(source)
        subprocess.run(['as','--32','-o',str(p/'p.o'),str(p/'p.s')],check=True)
        subprocess.run(['ld','-T','tests/programs/com.ld','-o',str(p/'p.com'),str(p/'p.o')],check=True)
        image_source = ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')
        original = image_source.read_bytes()
        d=Fat12(original)
        d.replace('OBS.COM',(p/'p.com').read_bytes())
        if fat16:
            volume = Volume(blank((ROOT/'build/boot.bin').read_bytes(), size_mib=24))
            volume.add_file('ZTEST.DAT', b'hello')
            if wildcard:
                volume.add_file('ZTESU.DAT', b'second!', first_cluster=4100)
        else:
            d.replace('ZTEST.DAT', b'hello')
            if wildcard:
                d.replace('ZTESU.DAT', b'second!')
            volume = Volume(d.data)
        volume.data[volume.lookup('ZTEST.DAT')['offset'] + 11] = file_attribute
        if subdirectory:
            # Move fixture entries into an independently constructed directory.
            entries = []
            for name in (('ZTEST.DAT', 'ZTESU.DAT') if wildcard else ('ZTEST.DAT',)):
                offset = volume.lookup(name)['offset']
                entries.append(bytes(volume.data[offset:offset+32]))
                volume.data[offset] = 0xe5
            cluster = next(c for c in range(2, volume.clusters+2) if volume.get(c) == 0)
            volume.put(cluster, volume.eof)
            offset = volume.cluster_offset(cluster)
            for index, (name, parent) in enumerate(((b'.          ', cluster), (b'..         ', 0))):
                pos = offset + index*32
                volume.data[pos:pos+32] = bytes(32)
                volume.data[pos:pos+11] = name
                volume.data[pos+11] = 16
                struct.pack_into('<H', volume.data, pos+26, parent)
            for index, entry in enumerate(entries):
                pos = offset + (index+2)*32
                volume.data[pos:pos+32] = entry
            volume.add_file('SUB', b'')
            pos = volume.lookup('SUB')['offset']
            volume.data[pos+11] = 16
            struct.pack_into('<H', volume.data, pos+26, cluster)
            volume.mirror()
        if fat16:
            destination = p/'c.img'
            disk_bytes = bytes(volume.data if native else partitioned(volume.data))
            destination.write_bytes(disk_bytes)
        else:
            d.data = volume.data
        d.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nOBS\r\n')
        (p/'d.img').write_bytes(d.data)
        output=boot(p/'d.img',b'A> ' if native else b'OBS PASS', [('obs',b'OBS PASS')] if native else (),floppy_writable=True,
                    hard_disk=destination if fat16 else None, hard_disk_readonly=False)
        assert b'FAIL' not in output
        d=Fat12((p/'d.img').read_bytes())
        result = Volume(d.data).read_file('SUB/RESULT.BIN' if subdirectory and not fat16 and not change_directory else 'RESULT.BIN')
        if fat16:
            assert destination.read_bytes() == disk_bytes
        assert Volume(d.data).mirrors_equal()
        assert image_source.read_bytes() == original
        records.append({'runtime': 'GPLDOS' if native else 'PC DOS',
                        'wildcard': wildcard, 'extended_attribute': extended,
                        'file_attribute': file_attribute, 'copied_cursor': copied,
                        'fat_bits': 16 if fat16 else 12, 'subdirectory': subdirectory,
                        'change_directory': change_directory,
                        'source_sha256': hashlib.sha256(original).hexdigest(),
                        'probe_sha256': hashlib.sha256((p/'p.com').read_bytes()).hexdigest(),
                        'result_hex': result.hex()})
        return result

if __name__ == '__main__':
    reference=run(False)
    native=run(True)
    assert reference[0] == native[0] == 0
    assert reference[129] == native[129] == 255
    # Time, cluster and other raw directory fields come from each image.
    for result in (reference,native):
        assert result[1:14] == b'\x01ZTEST   DAT '
        assert int.from_bytes(result[30:34], 'little') == 5
        assert result[34:129] == b'\xcc'*95
        assert result[1:129] == result[130:258], 'failed find-next modified DTA'
    for native in (False, True):
        result=run(native, True)
        assert result[0] == result[129] == 0
        assert result[1:14] == b'\x01ZTESU   DAT '
        assert result[130:143] == b'\x01ZTEST   DAT '
        assert int.from_bytes(result[30:34], 'little') == 7
    for native in (False, True):
        result=run(native, True, copied=True)
        assert result[0] == result[129] == 0
        assert result[1:14] == b'\x01ZTESU   DAT '
    for extended, attribute, found in (
            (None, 2, False), (0, 2, False), (2, 2, True),
            (0, 4, False), (4, 4, True), (0, 1, True),
            (2, 32, True), (2, 4, False)):
        for native in (False, True):
            result=run(native, extended=extended, file_attribute=attribute)
            assert result[0] == (0 if found else 255), (native, extended, attribute)
            assert result[129] == 255
            assert result[1:129] == result[130:258]
            if not found:
                assert result[1:129] == b'\xcc'*128
                continue
            shift=7 if extended is not None else 0
            if shift:
                assert result[1:8] == bytes((255,0,0,0,0,0,extended))
            assert result[1+shift:13+shift] == b'\x01ZTEST   DAT'
            assert result[13+shift] == attribute
            assert result[34+shift:129] == b'\xcc'*(95-shift)
    for fat16, subdirectory, change_directory in (
            (True, False, False), (False, True, False),
            (True, True, False), (False, True, True), (True, True, True)):
        for native in (False, True):
            result = run(native, True, fat16=fat16, subdirectory=subdirectory,
                         change_directory=change_directory)
            drive = bytes((3 if fat16 else 1,))
            assert result[0] == result[129] == 0
            assert result[1:14] == drive + b'ZTESU   DAT '
            assert result[130:143] == drive + b'ZTEST   DAT '
    (ROOT/'build/fcbsearch-results.json').write_text(json.dumps(records, indent=2)+'\n')
    print('PASS: FCB standard/extended search, attributes, copied cursors, continuation and exhausted-search DTA; PC DOS oracle')

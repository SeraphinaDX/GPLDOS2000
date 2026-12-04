# SPDX-License-Identifier: GPL-3.0-only
"""Format, query, write and reboot disposable fixed volumes under both runtimes."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests')]
from boot import boot
from reference import Fat12
from voldata import Volume
from writes import check


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--utility', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--prime-allocated', action='store_true',
                        help='Prime FAT/root caches with a three-cluster file before quick formatting')
    parser.add_argument('--fat12', action='store_true', help='Use small primary/logical FAT12 fixtures')
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    utility = args.utility.read_bytes()
    template = (ROOT / 'build/format-fixed-v3-full-gpldos/launcher.s').read_text()
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-format-session-') as temporary:
        work = Path(temporary)
        layouts = [
                ('primary-quick', 'C', 'build/format-primary-existing-input.img', 63, 49152, 48, 4),
                ('logical-full', 'D', 'build/fdisk-logical-reopen/one.img', 49455, 50337, 50, 4)]
        if args.fat12:
            layouts = [
                ('primary-quick', 'C', 'build/fixed-fat12-v5-validation/3m-spc2-input.img', 63, 5985, 9, 2),
                ('logical-full', 'D', 'build/logical-fat12-unformatted-input.img', 49455, 5985, 3, 8)]
        for case, drive, fixture, start, total, fats, spc in layouts:
            original_fixture = (ROOT / fixture).read_bytes()
            before = original_fixture
            primed = args.prime_allocated and case.endswith('quick')
            if primed:
                volume = Volume(before[start*512:(start+total)*512])
                volume.add_file('OLD.DAT', b'old cached allocation' * 205, first_cluster=2)
                old_clusters = len(list(volume.chain(2)))
                changed = bytearray(before)
                changed[start*512:(start+total)*512] = volume.data
                before = bytes(changed)
            tail = ' ' + drive + ': /U /AUTOTEST' + (' /Q' if case.endswith('quick') else '')
            source = template
            old = source[source.index('tail: .byte'):source.index('record: .space')]
            source = source.replace(old, 'tail: .byte %d\n.byte %s,13\n' %
                                    (len(tail), ','.join(str(c) for c in tail.encode())))
            query = '''mov dl,%d
mov ah,0x36
int 0x21
mov word ptr [free_space+%d],ax
mov word ptr [free_space+%d],bx
mov word ptr [free_space+%d],cx
mov word ptr [free_space+%d],dx
'''
            if case.endswith('quick'):
                source = source.replace('mov dx,offset utility\n', query %
                    (ord(drive)-64, 0, 2, 4, 6) + 'mov dx,offset utility\n', 1)
            if primed:
                find = '''mov dx,offset old_name
xor cx,cx
mov ah,0x4e
int 0x21
mov word ptr [cache_record+%d],ax
pushf
pop word ptr [cache_record+%d]
'''
                source = source.replace('mov dx,offset utility\n',
                    find % (0, 2) + 'mov dx,offset utility\n', 1)
            post = query % (ord(drive)-64, 8, 10, 12, 14)
            if primed:
                post += find % (4, 6)
            post += '''mov word ptr [params+2],offset empty_tail
mov dx,offset writer
mov bx,offset params
mov ax,0x4b00
int 0x21
mov word ptr [post_record],ax
pushf
pop word ptr [post_record+2]
mov ah,0x4d
int 0x21
mov word ptr [post_record+4],ax
'''
            for filename, buffer, size in [('post_name', 'post_record', 6), ('free_name', 'free_space', 16),
                                           ('cache_name', 'cache_record', 8)]:
                post += '''mov dx,offset %s
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov dx,offset %s
mov cx,%d
mov ah,0x40
int 0x21
jc fail
cmp ax,%d
jne fail
mov ah,0x3e
int 0x21
jc fail
''' % (filename, buffer, size, size)
            source = source.replace('mov si,offset marker\n', post + 'mov si,offset marker\n', 1)
            source = source.replace('NATIVE FORMAT DONE', 'SAME SESSION DONE')
            source += '''
writer: .asciz "WRTD.COM"
empty_tail: .byte 0,13
post_name: .asciz "PRES.BIN"
free_name: .asciz "FSPACE.BIN"
post_record: .space 6
free_space: .space 16
cache_name: .asciz "CACHE.BIN"
cache_record: .space 8
old_name: .asciz "C:\\OLD.DAT"
'''
            (args.output / (case+'.s')).write_text(source)
            (work/'run.s').write_text(source)
            subprocess.run(['as', '--32', '-o', str(work/'run.o'), str(work/'run.s')], check=True)
            subprocess.run(['ld', '-T', str(ROOT/'tests/programs/com.ld'), '-o', str(work/'run.com'), str(work/'run.o')], check=True)
            writer = (ROOT/'build/wrttest.com').read_bytes()
            assert writer.count(b'C:\\') == 2
            writer = writer.replace(b'C:\\', (drive+':\\').encode())
            for runtime, path in [('pcdos', ROOT/'images/pcdos2000/disk01.img'), ('gpldos', args.image)]:
                stem = case+'-'+runtime
                base = path.read_bytes()
                disk = Fat12(base)
                for name, data in [('FORMAT.EXE', utility), ('RUNFMT.COM', (work/'run.com').read_bytes()),
                                   ('WRTD.COM', writer), ('CONFIG.SYS', b'FILES=40\r\n'),
                                   ('AUTOEXEC.BAT', b'@ECHO OFF\r\nRUNFMT.COM\r\n')]:
                    disk.replace(name, data)
                image = work/'a.img'; image.write_bytes(disk.data)
                hard = work/'c.img'; hard.write_bytes(before)
                try:
                    console = boot(image, b'SAME SESSION DONE' if runtime=='pcdos' else b'A> ',
                        [] if runtime=='pcdos' else [('runfmt', b'SAME SESSION DONE')],
                        floppy_writable=True, hard_disk=hard, hard_disk_readonly=False,
                        hard_disk_geometry=(100,16,63), startup_timeout=180, command_timeout=180)
                    v = Volume(image.read_bytes())
                    fmt = struct.unpack('<3H', v.read_file('FRES.BIN'))
                    post_status = struct.unpack('<3H', v.read_file('PRES.BIN'))
                    free = struct.unpack('<8H', v.read_file('FSPACE.BIN'))
                    cache = struct.unpack('<4H', v.read_file('CACHE.BIN'))
                    assert not (fmt[1]&1) and fmt[2]==0, (stem, fmt)
                    assert not (post_status[1]&1) and post_status[2]==0, (stem, post_status)
                    clusters = (total - (1+2*fats+32))//spc
                    assert free[4:] == (spc, clusters, 512, clusters), (stem, free)
                    if case.endswith('quick'):
                        assert free[0]==spc and free[2]==512, (stem, free)
                    if primed:
                        assert free[1] == clusters-old_clusters, (stem, free)
                        assert not (cache[1]&1) and (cache[3]&1) and cache[2]==18, (stem, cache)
                    after = hard.read_bytes()
                    begin, end = start*512, (start+total)*512
                    assert before[:begin]==after[:begin] and before[end:]==after[end:]
                    check(after[begin:end], native=runtime=='gpldos')
                    content = Volume(after[begin:end]).read_file('WRITE.DAT')
                    (args.output/(stem+'-WRITE.DAT')).write_bytes(content)
                    disk.replace('AUTOEXEC.BAT', b'@ECHO OFF\r\nWRTD.COM v\r\n')
                    image.write_bytes(disk.data)
                    reboot = boot(image, b'WRTTEST PASS' if runtime=='pcdos' else b'A> ',
                        [] if runtime=='pcdos' else [('wrtd v', b'WRTTEST PASS')],
                        hard_disk=hard, hard_disk_readonly=False, hard_disk_geometry=(100,16,63))
                    assert hard.read_bytes()==after and path.read_bytes()==base
                    assert (ROOT/fixture).read_bytes()==original_fixture
                    (args.output/(stem+'-console.bin')).write_bytes(console+reboot)
                    records.append(dict(case=case, runtime=runtime, format_status=fmt,
                        writer_status=post_status, free_space=free, cache_query=cache,
                        primed_allocated_file=primed, outside_volume_unchanged=True,
                        fresh_reboot_disk_unchanged=True, source_sha256=sha(base),
                        fixture_sha256=sha(before), output_sha256=sha(after),
                        defined_content_sha256=sha(content[:3001]+content[5000:])))
                    print('PASS:', stem, flush=True)
                except Exception as error:
                    (args.output/(stem+'-failure-disk.img')).write_bytes(hard.read_bytes())
                    (args.output/'failure.json').write_text(json.dumps(dict(case=stem,
                        error=repr(error), records=records), indent=2)+'\n')
                    raise
        for case in ['primary-quick', 'logical-full']:
            rows = [r for r in records if r['case']==case]
            assert len(rows)==2 and rows[0]['defined_content_sha256']==rows[1]['defined_content_sha256']
    assert args.utility.read_bytes()==utility
    (args.output/'validation.json').write_text(json.dumps(dict(status='passed', records=records,
        utility_sha256=sha(utility), scope=('Two FAT12 layouts' if args.fat12 else 'Two FAT16 layouts')+': query, format, immediate writes and fresh reboot; faults and open handles across FORMAT separate'), indent=2)+'\n')


if __name__=='__main__':
    main()

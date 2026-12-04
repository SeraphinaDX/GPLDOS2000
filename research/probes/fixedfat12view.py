# SPDX-License-Identifier: GPL-3.0-only
"""Capture small fixed FAT12 geometry, file writes and reboot behavior."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'tests'), str(ROOT/'research/probes')]
from boot import boot
from reference import Fat12
from voldata import Volume
from writes import check, pattern
from formatarguments import launcher


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--boundary', action='store_true')
    parser.add_argument('--formatted-boundary', type=Path,
                        help='Use a captured native4085-cluster FORMAT output')
    parser.add_argument('--partition-type', type=lambda value: int(value,0), choices=[1,4,6])
    parser.add_argument('--logical', action='store_true')
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    base_fixture = (ROOT/'build/format-primary-existing-input.img').read_bytes()
    writer = (ROOT/'build/wrttest.com').read_bytes()
    if args.logical:
        assert writer.count(b'C:\\') == 2
        writer = writer.replace(b'C:\\',b'D:\\')
    records = []
    layouts = [('3m-spc2',5985,2,9), ('2m-spc1',3969,1,12),
               ('8m-spc4',16065,4,12), ('2880-spc2',2880,2,5)]
    if args.boundary:
        layouts = [('4084-fat12',4141,1,12), ('4085-fat16',4150,1,16), ('4086-fat16',4151,1,16)]
    if args.formatted_boundary:
        assert args.boundary
        layouts = [('4085-fat16',4150,1,16)]
    with tempfile.TemporaryDirectory(prefix='gpldos-fixed-fat12-') as temp:
        work = Path(temp)
        for name, total, spc, fats in layouts:
            before = bytearray(base_fixture)
            start = 49455 if args.logical else 63
            volume = bytearray(total*512)
            volume[:512] = base_fixture[start*512:(start+1)*512]
            volume[3:11] = b'GPLDO5.0'
            volume[13] = spc
            struct.pack_into('<HH',volume,17,512,total)
            struct.pack_into('<H',volume,22,fats)
            volume[43:54] = b'NO NAME    ';volume[54:62] = b'FAT12   '
            for sector in [1,1+fats]:
                volume[sector*512:sector*512+3] = b'\xf8\xff\xff'
                if name.endswith('fat16'):
                    volume[sector*512+3] = 0xff
            host = Volume(volume)
            if not args.boundary:
                assert host.bits==12
            clusters = host.clusters
            assert (clusters+2)*3 <= fats*1024
            before[start*512:(start+total)*512] = volume
            entry_offset = 49392*512+446 if args.logical else 446
            entry = bytearray(before[entry_offset:entry_offset+16]);entry[4] = 1
            if name.endswith('fat16'):
                entry[4] = 4
            if args.partition_type is not None:
                entry[4] = args.partition_type
            last = start+total-1
            cylinder, rem = divmod(last,16*63);head, sec = divmod(rem,63)
            entry[5:8] = bytes([head,(sec+1)|((cylinder>>2)&0xc0),cylinder&255])
            struct.pack_into('<I',entry,12,total);before[entry_offset:entry_offset+16] = entry
            before = bytes(before)
            if args.formatted_boundary:
                before = args.formatted_boundary.read_bytes()
                v = Volume(before[start*512:(start+total)*512])
                assert (v.sectors,v.spc,v.fat_sectors)==(total,spc,fats)
            fixture = args.output/(name+'-input.img');fixture.write_bytes(before)
            source = launcher(' ', 'FRES.BIN').replace('FORMAT.COM','WRITER.COM')
            source = source.replace('mov dx,offset utility\n', '''mov dl,DRIVE_NUMBER
mov ah,0x36
int 0x21
mov word ptr [geometry],ax
mov word ptr [geometry+2],bx
mov word ptr [geometry+4],cx
mov word ptr [geometry+6],dx
mov dx,offset utility
'''.replace('DRIVE_NUMBER','4' if args.logical else '3'),1)
            source = source.replace('mov cx,6\n','mov cx,14\n').replace('cmp ax,6\n','cmp ax,14\n')
            source = source.replace('record: .space 6','record: .space 6\ngeometry: .space 8')
            source = source.replace('mov ax,0x4c00\nint 0x21\nfail:', '''mov si,offset marker
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
fail:''')
            source+='\nmarker: .asciz "FAT12 VIEW DONE"\n'
            (args.output/(name+'.s')).write_text(source)
            (work/'run.s').write_text(source)
            subprocess.run(['as','--32','-o',str(work/'run.o'),str(work/'run.s')],check=True)
            subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'run.com'),str(work/'run.o')],check=True)
            for runtime,path in [('pcdos',ROOT/'images/pcdos2000/disk01.img'),('gpldos',args.image)]:
                original = path.read_bytes();disk=Fat12(original)
                for filename,data in [('WRITER.COM',writer),('FVIEW.COM',(work/'run.com').read_bytes()),
                                      ('CONFIG.SYS',b'FILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nFVIEW.COM\r\n')]:
                    disk.replace(filename,data)
                image=work/'a.img';image.write_bytes(disk.data)
                hard=work/'c.img';hard.write_bytes(before)
                console=boot(image,b'FAT12 VIEW DONE' if runtime=='pcdos' else b'A> ',
                    [] if runtime=='pcdos' else [('fview',b'FAT12 VIEW DONE')],floppy_writable=True,
                    hard_disk=hard,hard_disk_readonly=False,hard_disk_geometry=(100,16,63),startup_timeout=30)
                result=Volume(image.read_bytes()).read_file('FRES.BIN')
                words=struct.unpack('<7H',result)
                after=hard.read_bytes()
                if args.boundary:
                    (args.output/(name+'-'+runtime+'-written-volume.img')).write_bytes(
                        after[start*512:(start+total)*512])
                assert before[:start*512]==after[:start*512] and before[(start+total)*512:]==after[(start+total)*512:]
                success = words[2]==0 and not(words[1]&1) and words[3:]==(spc,clusters,512,clusters)
                rebooted=False;content=None;observed_bits=None
                if success:
                    data=after[start*512:(start+total)*512]
                    if args.boundary:
                        (args.output/(name+'-'+runtime+'-written-volume.img')).write_bytes(data)
                        matches=[]
                        for bits in [12,16]:
                            try:
                                view=Volume(data);view.bits=bits
                                payload=view.read_file('WRITE.DAT')
                                expected=bytearray(pattern(3001));expected[510:515]=b'hello'
                                assert len(payload)==5005 and payload[:3001]==expected and payload[5000:]==b'hello'
                                matches.append((bits,payload))
                            except (AssertionError,FileNotFoundError,struct.error):
                                pass
                        assert len(matches)==1,(name,runtime,[r[0] for r in matches])
                        observed_bits,content=matches[0]
                    else:
                        check(data,native=runtime=='gpldos')
                        content=Volume(data).read_file('WRITE.DAT')
                        observed_bits=12
                    (args.output/(name+'-'+runtime+'-WRITE.DAT')).write_bytes(content)
                    disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nWRITER.COM v\r\n');image.write_bytes(disk.data)
                    reboot=boot(image,b'WRTTEST PASS' if runtime=='pcdos' else b'A> ',
                        [] if runtime=='pcdos' else [('writer v',b'WRTTEST PASS')],hard_disk=hard,
                        hard_disk_readonly=False,hard_disk_geometry=(100,16,63))
                    assert hard.read_bytes()==after;rebooted=True;console+=reboot
                assert path.read_bytes()==original and fixture.read_bytes()==before
                stem=name+'-'+runtime
                (args.output/(stem+'-result.bin')).write_bytes(result)
                (args.output/(stem+'-console.bin')).write_bytes(console)
                records.append(dict(case=name,runtime=runtime,total=total,spc=spc,fats=fats,
                    clusters=clusters,words=words,success=success,reboot_verified=rebooted,
                    physical_start=start,partition_type=before[entry_offset+4],
                    observed_fat_bits=observed_bits,
                    outside_volume_unchanged=True,disk_unchanged=after==before,
                    input_sha256=sha(before),source_sha256=sha(original),output_sha256=sha(after),
                    defined_content_sha256=sha(content[:3001]+content[5000:]) if content else None))
                print(stem,words,'success',success,flush=True)
    status='passed' if all(r['success'] for r in records) else 'mismatch'
    (args.output/'validation.json').write_text(json.dumps(dict(status=status,records=records,
        scope=('Cluster-boundary type01/type04 primary layouts' if args.boundary else 'Four type01 primary FAT12 layouts')+'; native/candidate space queries, independent writes and reboot; wider/fault cases separate'),indent=2)+'\n')


if __name__=='__main__': main()

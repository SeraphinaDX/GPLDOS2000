# SPDX-License-Identifier: GPL-3.0-only
"""Observe fixed-drive track coordinates on primary and logical DOS drives."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'research/probes')]
from boot import boot
from reference import Fat12
from voldata import Volume
from deviceparameters import assembly, STRIDE


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--candidate-image', type=pathlib.Path, required=True)
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--endpoints', action='store_true', help='Also check primary requests at the last physical cylinder and beyond')
    parser.add_argument('--write', action='store_true', help='Write controlled patterns only in disposable images')
    parser.add_argument('--source', type=pathlib.Path, default=ROOT/'build/logical-bpb-oem-gpldo.img')
    args = parser.parse_args()
    output = args.output.resolve(); output.mkdir(exist_ok=False)
    original = args.source.read_bytes()
    before = bytearray(original)
    tags = [1008, 50400, 98784, 99792]
    for lba in tags:
        before[lba*512:lba*512+32] = ('TRACK SECTOR %08d' % lba).encode().ljust(32,b' ')
    (output/'fixture.json').write_text(json.dumps(dict(source_sha256=hashlib.sha256(original).hexdigest(),
        tagged_sectors=tags, input_sha256=hashlib.sha256(before).hexdigest()),indent=2)+'\n')
    cases = [(3,0,0,0), (3,1,0,0), (4,0,0,0), (4,1,0,0),
             (4,2,0,34), (4,0,1,0), (4,0,49,0), (4,0,50,0), (4,0,51,0)]
    if args.write:
        cases = [(3,0,1,0), (4,0,1,0), (4,0,49,0), (4,0,50,0), (4,0,51,0)]
    if args.endpoints:
        cases += [(3,0,99,0), (3,0,100,0)]
    source = assembly(cases=[(drive,i,False) for i,(drive,_,_,_) in enumerate(cases)])
    source = source.replace('mov cx,0x0860','mov cx,0x0841' if args.write else 'mov cx,0x0861').replace('mov dx,offset buffer','mov dx,offset packet')
    for drive, head, cylinder, sector in cases:
        needle=f'mov bx,{0x5a00+drive}\n'
        setup=f'''mov word ptr [packet+1],{head}
mov word ptr [packet+3],{cylinder}
mov word ptr [packet+5],{sector}
mov word ptr [packet+11],ds
mov bx,0x{0x5a00+drive:04x}
'''
        assert needle in source
        source = source.replace(needle,setup,1)
    source += '\npacket: .byte 0\n.word 0,0,0,1,buffer,0\n'
    (output/'probe.s').write_text(source)
    records = []
    with tempfile.TemporaryDirectory(prefix='gpldos-fixed-track-') as temp:
        work=pathlib.Path(temp)
        subprocess.run(['as','--32','-o',str(work/'p.o'),str(output/'probe.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'p.com'),str(work/'p.o')],check=True)
        probe=(work/'p.com').read_bytes();(output/'probe.com').write_bytes(probe)
        for runtime,path in [('pcdos',ROOT/'images/pcdos2000/disk01.img'),('gpldos',args.candidate_image)]:
            base=path.read_bytes();disk=Fat12(base)
            for name,data in [('PGET.COM',probe),('CONFIG.SYS',b'FILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nPGET\r\n')]:
                disk.replace(name,data)
            image=work/'a.img';image.write_bytes(disk.data)
            hard=work/'c.img';hard.write_bytes(before)
            boot(image,b'PARAMETERS DONE' if runtime=='pcdos' else b'A> ',
                 [] if runtime=='pcdos' else [('pget',b'PARAMETERS DONE')],
                 floppy_writable=True,hard_disk=hard,hard_disk_readonly=False,
                 hard_disk_geometry=(100,16,63),startup_timeout=30)
            data=Volume(image.read_bytes()).read_file('PGET.BIN');(output/(runtime+'.bin')).write_bytes(data)
            assert len(data)==STRIDE*len(cases)
            rows=[]; expected_disk=bytearray(before)
            for i,(drive,head,cylinder,sector) in enumerate(cases):
                r=data[i*STRIDE:(i+1)*STRIDE];assert r[20:36]==r[-16:]==b'\xcc'*16
                digest=hashlib.sha256(r[36:548]).hexdigest()
                mapped=(49392 if drive==4 else 0)+(cylinder*16+head)*63+sector
                expected=hashlib.sha256(before[mapped*512:(mapped+1)*512]).hexdigest() if mapped<len(before)//512 else None
                carry=int.from_bytes(r[16:18],'little')&1
                if args.write and not carry and expected is not None:
                    expected_disk[mapped*512:(mapped+1)*512]=r[36:548]
                rows.append(dict(drive=drive,head=head,cylinder=cylinder,sector=sector,
                                 ax=int.from_bytes(r[:2],'little'),carry=carry,
                                 critical=int.from_bytes(r[18:20],'little'),payload_sha256=digest,
                                 expected_physical_lba=mapped,expected_payload_sha256=expected,
                                 proposed_mapping_match=None if args.write else digest==expected))
            after=hard.read_bytes();assert path.read_bytes()==base and args.source.read_bytes()==original
            changed=[i for i in range(len(before)//512) if before[i*512:(i+1)*512]!=after[i*512:(i+1)*512]]
            for sector in changed:
                (output/(runtime+'-sector-%08d.bin'%sector)).write_bytes(after[sector*512:(sector+1)*512])
            if not args.write:assert after==before
            records.append(dict(runtime=runtime,rows=rows,source_sha256=hashlib.sha256(base).hexdigest(),
                                changed_sectors=changed,expected_mutation_match=after==expected_disk,
                                output_sha256=hashlib.sha256(after).hexdigest()))
    (output/'manifest.json').write_text(json.dumps(dict(status='observed',records=records,
        write=args.write,probe_sha256=hashlib.sha256(probe).hexdigest(),scope='Fixed track requests on disposable copies; expected complete-image mutation checked, counts/faults separate'),indent=2)+'\n')
    print('Captured',len(cases),'primary/logical track reads on both runtimes')


if __name__=='__main__':
    main()

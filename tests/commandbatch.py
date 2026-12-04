# SPDX-License-Identifier: GPL-3.0-only
"""Compare batch output bytes, then verify root AUTOEXEC persistence."""
import hashlib,json,subprocess,tempfile,struct
from pathlib import Path
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume
from shelllookup import program,entry

def prepare_path_batch(disk,body):
    disk.replace('BATCHES',bytes(512));pos=entry(disk,'BATCHES');cluster=struct.unpack_from('<H',disk.data,pos+26)[0];disk.data[pos+11]=0x10;struct.pack_into('<I',disk.data,pos+28,0);offset=(cluster+31)*512
    disk.data[offset:offset+11]=b'.          ';disk.data[offset+11]=0x10;struct.pack_into('<H',disk.data,offset+26,cluster);disk.data[offset+32:offset+43]=b'..         ';disk.data[offset+43]=0x10
    disk.replace('MOVE.BIN',body);source=entry(disk,'MOVE.BIN');disk.data[offset+64:offset+96]=disk.data[source:source+32];disk.data[offset+64:offset+75]=b'PATHJOB BAT';disk.data[source]=0xe5

def main():
    ref=json.loads((ROOT/'build/command-batch-reference.json').read_text());clone=(ROOT/'build/command.com').read_bytes();records=[]
    assert ref['source_sha256']==hashlib.sha256((ROOT/'COMMAND.COM').read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix='gpldos-batch-') as temp:
        temp=Path(temp)
        for runtime,source in [('PC DOS',ROOT/'images/pcdos2000/disk01.img'),('GPL-DOS',ROOT/'build/bootfloppy/gpldos-boot.img')]:
            before=source.read_bytes();disk=Fat12(before);disk.replace('GPLCMD.COM',clone)
            for case in ref['cases']:disk.replace(case['name'],bytes.fromhex(case['script_hex']))
            prepare_path_batch(disk,bytes.fromhex(ref['cases'][0]['script_hex']))
            if runtime=='PC DOS':
                lines=['@ECHO OFF','PATH A:\\BATCHES']+[f'GPLCMD.COM /C {case.get("invocation",case["name"])}>O{i}.TXT' for i,case in enumerate(ref['cases'])]+['DONE.COM'];disk.replace('DONE.COM',program('BATCH CLONE DONE'));disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',('\r\n'.join(lines)+'\r\n').encode())
            image=temp/'a.img';image.write_bytes(disk.data)
            commands=[('path A:\\BATCHES',b'A> ')]+[(f'command /c {case.get("invocation",case["name"])}>O{i}.TXT',b'A> ') for i,case in enumerate(ref['cases'])]
            if runtime=='GPL-DOS':commands += [('FIRST.BAT>DIRECT.TXT',b'A> '),('CHAIN.BAT>CHAINOUT.TXT',b'A> '),('PATHJOB>DIRECTP.TXT',b'A> '),('echo restored stdout',b'restored stdout\r\nA> ')]
            log=boot(image,b'BATCH CLONE DONE' if runtime=='PC DOS' else b'GPL-DOS 2000 command interpreter\r\nA> ',[] if runtime=='PC DOS' else commands,floppy_writable=True,startup_timeout=30)
            v=Volume(image.read_bytes());outputs=[]
            for i,expected in enumerate(ref['cases']):
                actual=v.read_file(f'O{i}.TXT');assert actual.hex()==expected['output_hex'],(runtime,expected['name'],actual,bytes.fromhex(expected['output_hex']));outputs.append(dict(name=expected['name'],output_hex=actual.hex()))
            if runtime=='GPL-DOS':
                assert v.read_file('DIRECT.TXT')==bytes.fromhex(ref['cases'][0]['output_hex'])
                assert v.read_file('CHAINOUT.TXT')==bytes.fromhex(ref['cases'][4]['output_hex'])
                assert v.read_file('DIRECTP.TXT')==bytes.fromhex(ref['cases'][0]['output_hex'])
            assert source.read_bytes()==before;records.append(dict(runtime=runtime,cases=outputs,console=log.decode(errors='replace')));print('PASS batch',runtime,flush=True)
        source=ROOT/'build/bootfloppy/gpldos-boot.img';before=source.read_bytes();disk=Fat12(before);disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nREM startup\r\nSET STARTUP=ready\r\nECHO boot batch>BOOT.TXT\r\n');image=temp/'startup.img';image.write_bytes(disk.data)
        log=boot(image,b'A> ',[('type BOOT.TXT',b'boot batch\r\nA> '),('set>ENV.TXT',b'A> '),('command /c echo child',b'child\r\nA> ')],floppy_writable=True)
        assert Volume(image.read_bytes()).read_file('BOOT.TXT')==b'boot batch\r\n' and b'STARTUP=ready\r\n' in Volume(image.read_bytes()).read_file('ENV.TXT')
        assert source.read_bytes()==before
    report=dict(status='passed',command_sha256=hashlib.sha256(clone).hexdigest(),records=records,autoexec_root_startup=True,autoexec_environment_persisted=True,limitations=['FOR, pipes and full batch compatibility remain unfinished','127-byte batch lines and eight simultaneous batch reader frames','Startup selection uses root-parent PSP state; wider startup variants remain open'])
    (ROOT/'build/command-batch-validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS root AUTOEXEC environment and file persistence')
if __name__=='__main__':main()

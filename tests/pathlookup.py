# SPDX-License-Identifier: GPL-3.0-only
"""Native PATH search ordering and clone execution from FAT12 subdirectories."""
import argparse,hashlib,json,struct,tempfile
from pathlib import Path
from boot import ROOT,boot
from reference import Fat12
from shelllookup import entry,program

CASES=[('path A:\\BIN1;A:\\BIN2',None),('pick','D1COM'),('pick.exe','D1EXE'),('prefer','ROOTEXE'),('order','D1ORDER'),('path A:\\BIN2;A:\\BIN1',None),('pick','D2COM'),('path A:\\MISSING;A:\\BIN1',None),('pick','D1COM'),('path A:\\BIN2;;A:\\BIN1;',None),('order','D2ORDER'),('A:\\BIN1\\pick','D1COM'),('MISSING\\pick',None),('set PATH=a:\\bin2',None),('pick','D2COM'),('tail alpha Beta','TAIL'),('path BIN2\\',None),('pick','D2COM'),('path A:BIN1',None),('pick','D1COM'),('path ;',None),('pick',None)]

def prepare(data):
    disk=Fat12(data);dirs={}
    for name in ['BIN1','BIN2']:
        disk.replace(name,bytes(512));pos=entry(disk,name);cluster=struct.unpack_from('<H',disk.data,pos+26)[0];disk.data[pos+11]=0x10;struct.pack_into('<I',disk.data,pos+28,0);offset=(cluster+31)*512;disk.data[offset:offset+11]=b'.          ';disk.data[offset+11]=0x10;struct.pack_into('<H',disk.data,offset+26,cluster);disk.data[offset+32:offset+43]=b'..         ';disk.data[offset+43]=0x10;dirs[name]=[offset,64]
    payloads=[('BIN1','PICK.COM','D1COM',False,None),('BIN1','PICK.EXE','D1EXE',True,None),('BIN1','PREFER.COM','D1PREFER',False,None),('BIN1','ORDER.EXE','D1ORDER',True,None),('BIN2','PICK.COM','D2COM',False,None),('BIN2','ORDER.COM','D2ORDER',False,None),('BIN2','TAIL.EXE','TAIL',True,' alpha Beta')]
    for i,(directory,name,marker,mz,tail) in enumerate(payloads):
        carrier=f'T{i}.BIN';disk.replace(carrier,program('PATHLOOK '+marker,mz,tail));pos=entry(disk,carrier);offset,index=dirs[directory];dest=offset+index;disk.data[dest:dest+32]=disk.data[pos:pos+32];base,_,ext=name.partition('.');disk.data[dest:dest+11]=f'{base:8}{ext:3}'.encode();disk.data[pos]=0xe5;dirs[directory][1]+=32
    disk.replace('PREFER.EXE',program('PATHLOOK ROOTEXE',True));disk.replace('DONE.COM',program('PATHLOOK DONE'));return disk

def main():
    p=argparse.ArgumentParser();p.add_argument('--reference',action='store_true');a=p.parse_args();source=ROOT/('images/pcdos2000/disk01.img' if a.reference else 'build/bootfloppy/gpldos-boot.img');before=source.read_bytes();disk=prepare(before)
    if a.reference:disk.replace('COMMAND.COM',(ROOT/'COMMAND.COM').read_bytes());disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',('@ECHO OFF\r\n'+'\r\n'.join(c for c,_ in CASES)+'\r\nDONE.COM\r\n').encode())
    with tempfile.TemporaryDirectory(prefix='gpldos-path-lookup-') as temp:
        image=Path(temp)/'a.img';image.write_bytes(disk.data);commands=[(c,(('PATHLOOK '+expected+'\r\nA> ').encode() if expected else b'A> ')) for c,expected in CASES]+[('done',b'PATHLOOK DONE\r\nA> ')]
        log=boot(image,b'PATHLOOK DONE' if a.reference else b'GPL-DOS 2000 command interpreter\r\nA> ',[] if a.reference else commands,floppy_writable=True,startup_timeout=30)
        markers=[s.strip().decode() for s in log.splitlines() if s.startswith(b'PATHLOOK ')];expected=['PATHLOOK '+m for _,m in CASES if m]+['PATHLOOK DONE'];assert markers==expected,(markers,expected,log)
    assert source.read_bytes()==before
    report=dict(status='passed',runtime='PC DOS' if a.reference else 'GPL-DOS',source_sha256=hashlib.sha256(before).hexdigest(),cases=[dict(command=c,marker=m) for c,m in CASES],markers=markers,console=log.decode(errors='replace'),limitations=['COM/EXE and selected PATH forms only; batch search and further parser/error cases open'])
    (ROOT/('build/path-lookup-reference.json' if a.reference else 'build/path-lookup-clone.json')).write_text(json.dumps(report,indent=2)+'\n');print('PASS PATH search',report['runtime'])
if __name__=='__main__':main()

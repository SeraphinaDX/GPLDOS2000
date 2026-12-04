# SPDX-License-Identifier: GPL-3.0-only
"""FORMAT rejection/cancellation and protected-target tests on disposable images."""
import pathlib,sys,tempfile,subprocess,struct,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research/probes'));sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'tools'))
from formatarguments import launcher
from reference import Fat12
from voldata import Volume
from boot import boot
CASES=[('protected-quick',' B: /AUTOTEST /Q',True,None,4),('protected-full',' B: /AUTOTEST',True,None,4),('absent-drive',' Z: /AUTOTEST',False,None,4),('invalid-switch',' B: /BAD',False,None,4),('cancel',' B: /Q',False,'N',0),('confirm',' B: /Q',False,'Y',0)]
def main():
 candidate=ROOT/'build/candidates/filesystem-geometry';utility=ROOT/'build/format-prototype-v2/FORMAT.EXE';output=ROOT/'build/format-utility-edges';assert not output.exists();output.mkdir();records=[]
 with tempfile.TemporaryDirectory(prefix='gpldos-format-edge-') as temp:
  work=pathlib.Path(temp)
  for name,tail,protected,key,status in CASES:
   source=launcher(tail,'FRES.BIN').replace('FORMAT.COM','FORMAT.EXE')
   if key:
    source=source.replace('_start:\n',f'_start:\nmov ax,0x0500\nmov cx,{0x3100+ord(key)}\nint 0x16\n',1)
   source=source.replace('mov ax,0x4c00\nint 0x21\nfail:', '''mov si,offset marker
emit:
lodsb
test al,al
jz finish
out 0xe9,al
jmp emit
finish:
mov ax,0x4c00
int 0x21
fail:''')+'\nmarker: .asciz "FORMAT EDGE DONE"\n';(work/'run.s').write_text(source);subprocess.run(['as','--32','-o',str(work/'run.o'),str(work/'run.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'run.com'),str(work/'run.o')],check=True)
   for runtime,path in [('PC DOS',ROOT/'images/pcdos2000/disk01.img'),('GPLDOS',candidate/'build/gpldos.img')]:
    before_source=path.read_bytes();disk=Fat12(before_source);disk.replace('FORMAT.EXE',utility.read_bytes());disk.replace('FTEST.COM',(work/'run.com').read_bytes());disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nFTEST.COM\r\n');image=work/'a.img';image.write_bytes(disk.data);target=work/'b.img';before=bytearray(b'\xa5'*1474560);before[:512]=(candidate/'build/boot.bin').read_bytes();target.write_bytes(before)
    boot(image,b'FORMAT EDGE DONE' if runtime=='PC DOS' else b'A> ',[] if runtime=='PC DOS' else [('ftest',b'FORMAT EDGE DONE')],extra_image=target,floppy_writable=True,extra_floppy_writable=not protected,command_timeout=120)
    result=Volume(image.read_bytes()).read_file('FRES.BIN');words=struct.unpack('<3H',result);assert words[2]==status,(runtime,name,words);after=target.read_bytes()
    if name!='confirm':assert after==before,(runtime,name,'unexpected mutation')
    else:assert after[3:11]==b'GPLDOS  ' and after[512:515]==b'\xf0\xff\xff'
    assert path.read_bytes()==before_source;record=dict(case=name,runtime=runtime,exit_status=words[2],target_unchanged=after==before,target_sha256=hashlib.sha256(after).hexdigest());records.append(record);print(record,flush=True)
 (output/'validation.json').write_text(json.dumps(dict(status='passed',records=records,scope='Original prototype only, not suppliedFORMAT behavior oracle. Protected writes, invalid input, cancellation and confirmation on disposable media; source disks unchanged.'),indent=2)+'\n')
if __name__=='__main__':main()

# SPDX-License-Identifier: GPL-3.0-only
"""Exercise the original development FORMAT on disposable native/reference DOS."""
import pathlib,sys,tempfile,subprocess,struct,json,hashlib,argparse
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research/probes'));sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'tools'))
from formatarguments import launcher
from reference import Fat12
from boot import boot
from voldata import Volume

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--fileio',action='store_true');parser.add_argument('--candidate',type=pathlib.Path,default=ROOT/'build/candidates/filesystem-geometry');parser.add_argument('--utility',type=pathlib.Path,default=ROOT/'build/format-prototype-v2/FORMAT.EXE');parser.add_argument('--output',type=pathlib.Path);args=parser.parse_args()
 candidate=args.candidate.resolve();utility=args.utility.resolve();output=args.output or ROOT/('build/format-utility-fileio' if args.fileio else 'build/format-utility-smoke');assert not output.exists();output.mkdir();records=[]
 with tempfile.TemporaryDirectory(prefix='gpldos-format-smoke-') as temp:
  work=pathlib.Path(temp)
  for quick in [True,False]:
   tail=' B: /AUTOTEST /V:GPLTEST'+(' /Q' if quick else '')
   asm=launcher(tail,'FRES.BIN').replace('FORMAT.COM','FORMAT.EXE');asm=asm.replace('mov ax,0x4c00\nint 0x21\nfail:', '''mov si,offset marker
emit:
lodsb
test al,al
jz finish
out 0xe9,al
jmp emit
finish:
mov ax,0x4c00
int 0x21
fail:''');asm+='\nmarker: .asciz "FORMAT UTILITY DONE"\n'
   if args.fileio:
    body='''mov dx,offset check_name
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov dx,offset check_payload
mov cx,16
mov ah,0x40
int 0x21
jc fail
cmp ax,16
jne fail
mov ah,0x3e
int 0x21
jc fail
mov dx,offset check_name
mov ax,0x3d00
int 0x21
jc fail
mov bx,ax
mov dx,offset check_buffer
mov cx,16
mov ah,0x3f
int 0x21
jc fail
cmp ax,16
jne fail
mov ah,0x3e
int 0x21
jc fail
push cs
pop es
mov si,offset check_payload
mov di,offset check_buffer
mov cx,16
cld
repe cmpsb
jne fail
'''
    needle='mov word ptr [record+4],ax\n';assert asm.count(needle)==1;asm=asm.replace(needle,needle+body);asm+='\ncheck_name: .asciz "B:\\CHECK.TXT"\ncheck_payload: .ascii "GPL-DOS FORMAT\\r\\n"\ncheck_buffer: .space 16\n'
   (work/'run.s').write_text(asm);subprocess.run(['as','--32','-o',str(work/'run.o'),str(work/'run.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'run.com'),str(work/'run.o')],check=True)
   for runtime,path in [('PC DOS',ROOT/'images/pcdos2000/disk01.img'),('GPLDOS',candidate/'build/gpldos.img')]:
    source=path.read_bytes();disk=Fat12(source);disk.replace('FORMAT.EXE',utility.read_bytes());disk.replace('FTEST.COM',(work/'run.com').read_bytes());disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nFTEST.COM\r\n');image=work/'a.img';image.write_bytes(disk.data);target=work/'b.img';before=bytearray(b'\xa5'*1474560);before[:512]=(candidate/'build/boot.bin').read_bytes();target.write_bytes(before)
    console=boot(image,b'FORMAT UTILITY DONE' if runtime=='PC DOS' else b'A> ',[] if runtime=='PC DOS' else [('ftest',b'FORMAT UTILITY DONE')],floppy_writable=True,extra_image=target,extra_floppy_writable=True,command_timeout=120)
    result=Volume(image.read_bytes()).read_file('FRES.BIN');words=struct.unpack('<3H',result);data=target.read_bytes();(output/(runtime.replace(' ','').lower()+('-quick' if quick else '-full')+'.bin')).write_bytes(result);(output/(runtime.replace(' ','').lower()+('-quick' if quick else '-full')+'.img')).write_bytes(data);assert words[2]==0,(runtime,quick,words,console)
    assert data[510:512]==b'\x55\xaa' and struct.unpack_from('<H',data,11)[0]==512 and data[13]==1 and struct.unpack_from('<HH',data,17)==(224,2880)
    expected=b'\xf0\xff\xff'+bytes(4605)
    if not args.fileio:assert data[512:5120]==expected and data[5120:9728]==expected
    else:
     assert data[512:5120]==data[5120:9728]
     assert Volume(data).read_file('CHECK.TXT')==b'GPL-DOS FORMAT\r\n'
    assert data[9728:9739]==b'GPLTEST    ' and data[9739]==8 
    if not args.fileio:assert data[9760:16896]==bytes(7136)
    if not args.fileio:assert data[16896:]==before[16896:]
    assert path.read_bytes()==source
    record=dict(runtime=runtime,quick=quick,fileio=args.fileio,exit_words=words,image_sha256=hashlib.sha256(data).hexdigest());records.append(record);print(record,flush=True)
 (output/'validation.json').write_text(json.dumps(dict(status='passed',records=records,scope='Original utility quick/full on disposable1.44MB floppy in PC DOS/native; BPB, both emptyFATs, root label and untouched data region validated. No full vendor compatibility/diagnostic packaging claim.'),indent=2)+'\n')
if __name__=='__main__':main()

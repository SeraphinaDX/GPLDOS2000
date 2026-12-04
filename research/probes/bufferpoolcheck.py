# SPDX-License-Identifier: GPL-3.0-only
"""Compare parsed buffer settings with reference and inspect reserved pool MCB."""
import pathlib,sys,tempfile,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from consoleout import program as template
from boot import boot
from reference import Fat12
from voldata import Volume

def main():
 candidate=pathlib.Path(sys.argv[1]).resolve();symbols={p[2]:int(p[0],16) for line in subprocess.check_output(['nm',str(candidate/'build/kernel.o')],text=True).splitlines() if len(p:=line.split())==3};s=template();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a);code='mov ax,0x1000\nmov es,ax\n'
 for i,name in enumerate(['config_buffers_setting','config_readahead_setting','buffer_pool_segment','buffer_pool_count','buffer_pool_paragraphs']):code+=f'mov ax,word ptr es:[{symbols[name]}]\nmov word ptr [results+{i*2}],ax\n'
 code+='''mov ax,word ptr [results+4]
dec ax
mov es,ax
mov ax,word ptr es:[1]
mov word ptr [results+10],ax
mov ax,word ptr es:[3]
mov word ptr [results+12],ax
mov al,byte ptr es:[0]
mov byte ptr [results+14],al
mov ah,0x62
int 0x21
mov word ptr [results+16],bx
mov ax,word ptr [results+4]
mov es,ax
mov eax,dword ptr es:[0]
mov dword ptr [results+20],eax
mov eax,dword ptr es:[4]
mov dword ptr [results+24],eax
mov ax,word ptr es:[12]
mov word ptr [results+28],ax
mov bx,word ptr [results+6]
dec bx
imul bx,bx,528
mov ax,word ptr es:[bx+12]
mov word ptr [results+30],ax
'''
 s=s[:a]+code+s[b:];s=s.replace('mov cx,24\nmov ah,0x40','mov cx,32\nmov ah,0x40',1).replace('results: .space 24','results: .space 32',1);records=[]
 refs=[]
 for name in ['configbuffers-reference.json','configbuffers-reference-extended.json']:refs+=json.loads((ROOT/'build'/name).read_text())['records']
 with tempfile.TemporaryDirectory(prefix='gpldos-bufferpool-check-') as t:
  tmp=pathlib.Path(t);(tmp/'p.s').write_text(s);subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True);probe=(tmp/'p.com').read_bytes();src=ROOT/'build/gpldos.img';original=src.read_bytes()
  for ref in refs:
   config=ref['config'].encode('ascii');raw=bytes.fromhex(ref['sysvars']);expected=[int.from_bytes(raw[i:i+2],'little') for i in [0x3f,0x41]];disk=Fat12(original)
   for name,data in [('POOL.COM',probe),('KERNEL.SYS',(candidate/'build/kernel.bin').read_bytes()),('CONFIG.SYS',config),('AUTOEXEC.BAT',b'@ECHO OFF\r\n')]:disk.replace(name,data)
   image=tmp/'a.img';image.write_bytes(disk.data);boot(image,b'A> ',[('pool',b'COUT PASS')],floppy_writable=True);v=Volume(image.read_bytes());data=v.read_file('STATUS.BIN');word=lambda off:int.from_bytes(data[off:off+2],'little');assert len(data)==32 and v.mirrors_equal() and src.read_bytes()==original
   assert [word(0),word(2)]==expected,(config,expected,data.hex());count=sum(expected);assert word(6)==count and word(8)==word(12)==count*33 and word(10)==8;assert data[14]==ord('M');assert word(4)>=0x2000 and word(4)+word(8)<=word(16);assert data[20:28]==bytes.fromhex('ff000000ffffffff');assert word(28)==(528 if count>1 else 65535) and word(30)==65535
   row={'config':ref['config'],'settings':expected,'pool_segment':word(4),'pool_paragraphs':word(8),'owner':word(10),'child_psp':word(16),'raw':data.hex()};records.append(row);print(json.dumps(row),flush=True)
 (ROOT/'build/bufferpool-check.json').write_text(json.dumps({'status':'parsed settings match21 reference configurations; system-owned pool bounds/links and child nonoverlap pass','records':records,'kernel_sha256':hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),'probe_sha256':hashlib.sha256(probe).hexdigest(),'scope':'Internal storage foundation only; no cache-policy or public DOS3 buffer-chain equivalence'},indent=2)+'\n')
if __name__=='__main__':main()

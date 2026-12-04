# SPDX-License-Identifier: GPL-3.0-only
"""Probe recovered MIRROR FAT decoder and absolute-read wrapper with controlled INT25."""
import argparse,ast,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from boot import boot

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--poison',type=lambda v:int(v,0),default=0xee);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 src=ROOT/'research/probes/formatsystemstreamruntime.py';template=next(n.value for n in ast.walk(ast.parse(src.read_text())) if isinstance(n,ast.Constant) and isinstance(n.value,str) and n.value.startswith('.intel_syntax'))
 code=(ROOT/'build/pcdos-format-whole-v8/code-memory.bin').read_bytes();piece=code[0x6d74:0x6e26];(out/'decoder.bin').write_bytes(piece);(out/'wrapper.bin').write_bytes(code[0x7332:0x73d9])
 assert 0<=a.poison<=255
 report=dict(status='running',cache_surrounding_byte=a.poison,code_sha256=hashlib.sha256(code).hexdigest(),piece_sha256=hashlib.sha256(piece).hexdigest(),cases=[],limitations=['Original7332..73D8 wrapper executes; controlled INT25 copies two sectors, no native DOS or disk I/O','Harness RET at6E26 ends before candidate search/control-file logic','Poisoned bytes outside supplied cache identify dependencies; not native RAM contents'])
 (out/'analysis-script.py').write_bytes(Path(__file__).read_bytes())
 try:
  for bits,cluster in [(12,340),(12,341),(12,1364),(12,1365),(16,255),(16,256),(16,511)]:
   case=out/f'fat{bits}-{cluster}';case.mkdir();offset=cluster*2 if bits==16 else cluster+cluster//2;value=0xabc;packed=value if bits==16 or cluster%2==0 else value<<4
   s=template;start=s.index('mov word ptr es:[0],');end=s.index('mov si,offset success',start)
   setup=f'''mov word ptr es:[0],0x71e8
mov word ptr es:[2],0xcb6d
mov si,offset decoder_bytes
mov di,0x6d74
mov cx,{len(piece)}
rep movsb
mov byte ptr es:[0x6e26],0xc3
mov si,offset wrapper_bytes
mov di,0x7332
mov cx,167
rep movsb
mov word ptr es:[0x6004],128
mov byte ptr es:[0x6039],0x43
mov byte ptr es:[0x604f],0
mov word ptr es:[0x5dcf],0x11f3
push es
xor ax,ax
mov es,ax
mov word ptr es:[0x94],offset provider_bytes
mov word ptr es:[0x96],0
pop es
mov word ptr es:[0x60ad],{cluster}
mov byte ptr es:[0x60b3],{128 if bits==16 else 0}
mov word ptr es:[0x605b],512
mov word ptr es:[0x6068],1
mov word ptr es:[0x6087],0xffff
mov word ptr es:[0x6111],512
mov word ptr es:[0x5de1],0x2000
mov byte ptr es:[0x5de0],0
mov ax,0x2000
mov es,ax
xor di,di
mov cx,2048
mov al,{a.poison}
rep stosb
mov ax,0x4000
mov es,ax
xor di,di
mov cx,4096
xor ax,ax
rep stosb
mov word ptr es:[{offset}],{packed}
mov ax,0xf98
mov ds,ax
lcall 0x11f3,0
push ax
mov al,0x56
out 0xe9,al
pop ax
out 0xe9,al
xchg al,ah
out 0xe9,al
'''
   s=s[:start]+setup+s[end:];start=s.index('run_case:');end=s.index('fail:\nmov si',start);s=s[:start]+s[end:]
   provider='''provider_bytes:
push ax
push cx
push si
push di
push ds
push es
mov ax,dx
push ax
mov al,0x52
out 0xe9,al
pop ax
out 0xe9,al
xchg al,ah
out 0xe9,al
mov ax,ds
mov es,ax
mov di,bx
mov ax,dx
dec ax
mov cl,9
shl ax,cl
mov si,ax
mov ax,0x4000
mov ds,ax
mov cx,1024
rep movsb
pop es
pop ds
pop di
pop si
pop cx
pop ax
clc
retf
provider_end:
'''
   s=s.replace('PIECE_DATA',f'{provider}\nwrapper_bytes:\n.incbin "{out/"wrapper.bin"}"\ndecoder_bytes:\n.incbin "{out/"decoder.bin"}"')
   (case/'harness.s').write_text(s)
   for cmd in [['as','--32',str(case/'harness.s'),'-o',str(case/'harness.o')],['ld','-m','elf_i386','-Ttext','0x7c00',str(case/'harness.o'),'-o',str(case/'harness.elf')],['objcopy','-O','binary','-j','.text',str(case/'harness.elf'),str(case/'harness.bin')]]:subprocess.run(cmd,check=True)
   b=(case/'harness.bin').read_bytes();assert len(b)<=2560;image=case/'disposable.img';image.write_bytes(b+bytes(1474560-len(b)))
   log=boot(image,b'FORMAT-STREAM PASS: full short zero error\r\n');(case/'console.log').write_bytes(log);trace=log.split(b'FORMAT-STREAM PASS:',1)[0];assert len(trace)==6 and trace[0:1]==b'R' and trace[3:4]==b'V',trace
   sector=struct.unpack_from('<H',trace,1)[0];actual=struct.unpack_from('<H',trace,4)[0]
   report['cases'].append(dict(bits=bits,cluster=cluster,entry_byte_offset=offset,requested_relative_sector=sector,provided_sectors=2,expected_value=value,observed_value=actual,matches=actual==value));print(bits,cluster,'expected',hex(value),'observed',hex(actual),'read',sector,flush=True)
  report['status']='observations captured'
 except Exception as e:report.update(status='failed',error=repr(e)[:1000]);raise
 finally:(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()

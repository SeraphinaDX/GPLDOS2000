# SPDX-License-Identifier: GPL-3.0-only
"""Execute recovered MIRROR BPB consistency checker on controlled sector bytes."""
import argparse,ast,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from boot import boot

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 source=ROOT/'research/probes/formatsystemstreamruntime.py';template=next(n.value for n in ast.walk(ast.parse(source.read_text())) if isinstance(n,ast.Constant) and isinstance(n.value,str) and n.value.startswith('.intel_syntax'))
 code=(ROOT/'build/pcdos-format-whole-v8/code-memory.bin').read_bytes();chain=(ROOT/'build/pcdos-format-inner-independent-v2/decoded-relocated.bin').read_bytes();assert chain[0x2630:]==code
 piece=code[0x689d:0x690a];(out/'checker.bin').write_bytes(piece);fixture=ROOT/'build/format-fat99-fixture-v2/input.img';bpb=fixture.read_bytes()[63*512:64*512]
 cases=[('baseline',None,None,0),('sector-size',11,1024,1),('cluster-size',13,8,1),('reserved',14,2,1),('fat-count',16,1,1),('fat-size',22,98,1),('root-count',17,1024,0),('total-sectors',32,90000,0),('geometry',24,32,0),('heads',26,8,0),('hidden-high',28,0x1003f,0)]
 report=dict(status='running',code_sha256=hashlib.sha256(code).hexdigest(),piece_sha256=hashlib.sha256(piece).hexdigest(),input_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),cases=[],limitations=['Isolated checker only; acceptance does not mean complete FORMAT accepts the modified disk','Controlled state initialized from original BPB; no native DOS DPB or disk I/O','Only selected mutations; flags and registers beyond checked outputs remain unverified'])
 (out/'analysis-script.py').write_bytes(Path(__file__).read_bytes())
 try:
  for name,offset,value,cf in cases:
   case=out/name;case.mkdir();sector=bytearray(bpb)
   if offset is not None:struct.pack_into('<B' if offset in (13,16) else '<I' if offset in (28,32) else '<H',sector,offset,value)
   (case/'sector.bin').write_bytes(sector);w=lambda o:struct.unpack_from('<H',bpb,o)[0]
   s=template;start=s.index('mov word ptr es:[0],');end=s.index('mov si,offset success',start)
   setup=f'''mov word ptr es:[0],0x9ae8
mov word ptr es:[2],0xcb68
mov si,offset checker_bytes
mov di,0x689d
mov cx,{len(piece)}
rep movsb
mov word ptr es:[0x6010],0
mov word ptr es:[0x6012],0x2000
mov word ptr es:[0x5de5],0
mov word ptr es:[0x5de7],0x3000
mov word ptr es:[0x605b],{w(11)}
mov byte ptr es:[0x606a],{bpb[13]}
mov word ptr es:[0x6068],{w(14)}
mov byte ptr es:[0x6067],{bpb[16]}
mov word ptr es:[0x605f],{w(14)+w(22)}
mov word ptr es:[0x606b],0xaaaa
mov word ptr es:[0x606d],0xaaaa
mov word ptr es:[0x6065],0xaaaa
mov ax,0x2000
mov es,ax
xor di,di
mov si,offset sector_bytes
mov cx,512
rep movsb
mov ax,0x3000
mov es,ax
mov word ptr es:[2],0xaaaa
mov ax,0xf98
mov ds,ax
mov ax,0xbeef
mov bx,0x1234
mov si,0x5678
mov cx,0x2468
mov word ptr cs:[saved_sp],sp
lcall 0x11f3,0
pushf
pop dx
and dx,1
cmp dx,{cf}
jne fail
cmp ax,0xbeef
jne fail
cmp bx,0x1234
jne fail
cmp si,0x5678
jne fail
cmp cx,0x2468
jne fail
cmp sp,word ptr cs:[saved_sp]
jne fail
mov ax,ds
cmp ax,0xf98
jne fail
mov ax,0x11f3
mov es,ax
'''
   for field,source_offset in [(0x606b,24),(0x606d,28),(0x6065,26)]:
    expected=0xaaaa if cf else struct.unpack_from('<H',sector,source_offset)[0]
    setup+=f'cmp word ptr es:[0x{field:04x}],{expected}\njne fail\n'
   expected=0xaaaa if cf else struct.unpack_from('<H',sector,26)[0]
   setup+=f'mov ax,0x3000\nmov es,ax\ncmp word ptr es:[2],{expected}\njne fail\n'
   s=s[:start]+setup+s[end:];start=s.index('run_case:');end=s.index('fail:\nmov si',start);s=s[:start]+s[end:]
   s=s.replace('PIECE_DATA',f'checker_bytes:\n.incbin "{out/"checker.bin"}"\nsector_bytes:\n.incbin "{case/"sector.bin"}"')
   (case/'harness.s').write_text(s)
   for cmd in [['as','--32',str(case/'harness.s'),'-o',str(case/'harness.o')],['ld','-m','elf_i386','-Ttext','0x7c00',str(case/'harness.o'),'-o',str(case/'harness.elf')],['objcopy','-O','binary','-j','.text',str(case/'harness.elf'),str(case/'harness.bin')]]:subprocess.run(cmd,check=True)
   b=(case/'harness.bin').read_bytes();assert len(b)<=2560;image=case/'disposable.img';image.write_bytes(b+bytes(1474560-len(b)))
   log=boot(image,b'FORMAT-STREAM PASS: full short zero error\r\n');(case/'console.log').write_bytes(log)
   report['cases'].append(dict(name=name,mutated_offset=offset,mutated_value=value,checker_cf=cf,geometry_updated=not bool(cf),preserved=['AX','BX','CX','SI','DS','SP']));print(name,'PASS',flush=True)
  report['status']='passed'
 except Exception as e:report.update(status='failed',error=repr(e)[:1000]);raise
 finally:(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()

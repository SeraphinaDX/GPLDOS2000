# SPDX-License-Identifier: GPL-3.0-only
"""Verify recovered FORMAT drive-query CF truth table against controlled DOS."""
import argparse,ast,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from boot import boot

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 source=ROOT/'research/probes/formatsystemstreamruntime.py';tree=ast.parse(source.read_text());template=next(n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str) and n.value.startswith('.intel_syntax'))
 code=(ROOT/'build/pcdos-format-whole-v8/code-memory.bin').read_bytes();chain=(ROOT/'build/pcdos-format-inner-independent-v2/decoded-relocated.bin').read_bytes();assert chain[0x2630:]==code
 piece=code[0x2cd2:0x2cf4];(out/'query.bin').write_bytes(piece)
 cases=[(0,0,0,0,0),(0,1,0,0,1),(0,2,0,0,0),(0,3,0,0,1),(1,5,0,0,0),(1,5,0,0x1000,1),(1,5,0,0xffff,1),(1,5,1,0,1)]
 report=dict(status='running',code_sha256=hashlib.sha256(code).hexdigest(),piece_sha256=hashlib.sha256(piece).hexdigest(),cases=[],limitations=['Synthetic DOS4408/4409 responses, not native PC DOS provider','Only recovered2CD2..2CF3; default-drive/media helper integration remains open'])
 (out/'analysis-script.py').write_bytes(Path(__file__).read_bytes())
 try:
  for i,(cf1,ax1,cf2,dx2,expected) in enumerate(cases):
   case=out/str(i);case.mkdir();s=template
   start=s.index('mov word ptr es:[0],');end=s.index('mov si,offset success',start)
   s=s[:start]+f'''mov word ptr es:[0],0xcfe8
mov word ptr es:[2],0xcb2c
mov si,offset query_bytes
mov di,0x2cd2
mov cx,{len(piece)}
rep movsb
xor ax,ax
mov es,ax
mov word ptr es:[0x84],offset int21
mov word ptr es:[0x86],0
mov ax,0xf98
mov ds,ax
mov bx,1
mov ax,0xbeef
mov word ptr cs:[saved_sp],sp
lcall 0x11f3,0
mov word ptr cs:[ax_result],ax
pushf
pop ax
and ax,1
cmp ax,{expected}
jne fail
cmp word ptr cs:[ax_result],0xbeef
jne fail
cmp bx,1
jne fail
cmp sp,word ptr cs:[saved_sp]
jne fail
mov ax,ds
cmp ax,0xf98
jne fail
'''+s[end:]
   start=s.index('run_case:');end=s.index('fail:\nmov si',start)
   handler=f'''int21:
push bp
mov bp,sp
push ax
mov al,0x54
out 0xe9,al
pop ax
call emit_word
push ax
mov ax,bx
call emit_word
pop ax
cmp ax,0x4408
je first_query
cmp ax,0x4409
jne bad_query
and word ptr ss:[bp+6],0xfffe
or word ptr ss:[bp+6],{cf2}
mov ax,5
mov dx,{dx2}
jmp query_done
first_query:
and word ptr ss:[bp+6],0xfffe
or word ptr ss:[bp+6],{cf1}
mov ax,{ax1}
jmp query_done
bad_query:
mov si,offset failure
jmp print
query_done:
pop bp
iret
emit_word:
out 0xe9,al
xchg al,ah
out 0xe9,al
xchg al,ah
ret
'''
   s=s[:start]+handler+s[end:];s=s.replace('PIECE_DATA',f'query_bytes:\n.incbin "{out/"query.bin"}"')
   (case/'harness.s').write_text(s)
   for cmd in [['as','--32',str(case/'harness.s'),'-o',str(case/'harness.o')],['ld','-m','elf_i386','-Ttext','0x7c00',str(case/'harness.o'),'-o',str(case/'harness.elf')],['objcopy','-O','binary','-j','.text',str(case/'harness.elf'),str(case/'harness.bin')]]:subprocess.run(cmd,check=True)
   b=(case/'harness.bin').read_bytes();assert len(b)<=2560;image=case/'disposable.img';image.write_bytes(b+bytes(1474560-len(b)))
   log=boot(image,b'FORMAT-STREAM PASS: full short zero error\r\n');(case/'console.log').write_bytes(log)
   trace=log.split(b'FORMAT-STREAM PASS:',1)[0];calls=[]
   while trace:
    assert trace[:1]==b'T' and len(trace)>=5;ax,bx=struct.unpack('<2H',trace[1:5]);trace=trace[5:];assert bx==1;calls.append(ax)
   assert calls==([0x4408,0x4409] if cf1 else [0x4408])
   # Independent replay of the refined C provider-result predicate.
   replay=bool(cf2 or dx2&0x1000) if cf1 else bool(ax1&1)
   assert replay==bool(expected)
   report['cases'].append(dict(first_cf=cf1,first_ax=ax1,second_cf=cf2,second_dx=dx2,result_cf=expected,calls=calls,refined_predicate_matches=True,ax_restored=True,bx_preserved=True,ds_preserved=True,stack_balanced=True));print(i,'PASS',flush=True)
  report['status']='passed'
 except Exception as e:report.update(status='failed',error=repr(e)[:1000]);raise
 finally:(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()

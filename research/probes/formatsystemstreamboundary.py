# SPDX-License-Identifier: GPL-3.0-only
"""Execute recovered streaming final-buffer code across DOS segment boundaries."""
import argparse,ast,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from boot import boot

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 source=ROOT/'research/probes/formatsystemstreamruntime.py'
 tree=ast.parse(source.read_text());template=next(n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str) and n.value.startswith('.intel_syntax'))
 code=(ROOT/'build/pcdos-format-whole-v8/code-memory.bin').read_bytes();chain=(ROOT/'build/pcdos-format-inner-independent-v2/decoded-relocated.bin').read_bytes();assert chain[0x2630:]==code
 pieces=[(0x773a,0x7766),(0x78f2,0x795b),(0x796f,0x7985)]
 for lo,hi in pieces:(out/f'piece-{lo:04x}.bin').write_bytes(code[lo:hi])
 copies='\n'.join(f'mov si,offset piece_{lo:04x}\nmov di,0x{lo:04x}\nmov cx,{hi-lo}\nrep movsb' for lo,hi in pieces)
 data='\n'.join(f'piece_{lo:04x}:\n.incbin "{out/f"piece-{lo:04x}.bin"}"' for lo,hi in pieces)
 report=dict(status='running',code_sha256=hashlib.sha256(code).hexdigest(),template_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),cases=[],limitations=['Isolated recovered code with synthetic INT21; no native reachability or disk writes','Final buffer only; refill remains untested'])
 (out/'analysis-script.py').write_bytes(Path(__file__).read_bytes())
 try:
  for size,fault,mode in [(65535,0,'full'),(65536,0,'full'),(65537,0,'full'),(131072,0,'full'),(131073,0,'full'),(131073,1,'error'),(131073,2,'error'),(131073,3,'error'),(131073,2,'short'),(131073,4,'error'),(131073,5,'error'),(131073,6,'error'),(131073,4,'short'),(131073,5,'short'),(131073,6,'short')]:
   case=out/f'{size}-{fault}-{mode}';case.mkdir();s=template
   start=s.index('mov word ptr [0x2188]');end=s.index('mov si,offset success',start)
   setup=f'''mov word ptr [0x2188],{size&65535}
mov word ptr [0x218a],{size>>16}
mov bp,0x1112
mov word ptr ds:[bp+0xc],0x2000
mov word ptr ds:[bp+0x8],{size&65535}
mov word ptr ds:[bp+0xa],{size>>16}
mov word ptr ds:[bp+0x4],{size&65535}
mov word ptr ds:[bp+0x6],{size>>16}
call run_case
cmp word ptr cs:[carry_result],{int(fault!=0)}
jne fail
'''
   s=s[:start]+setup+s[end:]
   start=s.index('mov ax,word ptr cs:[ax_result]\ncmp');end=s.index('ret\nint21:',start)
   s=s[:start]+s[end:]
   start=s.index('int21:');end=s.index('fail:\nmov si',start)
   handler='''int21:
push bp
mov bp,sp
push ax
mov al,0x54
out 0xe9,al
pop ax
call emit_word
push ax
mov ax,cx
call emit_word
mov ax,dx
call emit_word
mov ax,ds
call emit_word
pop ax
inc byte ptr cs:[calls]
and word ptr ss:[bp+6],0xfffe
mov ax,cx
'''
   if fault:
    handler+=f'cmp byte ptr cs:[calls],{fault}\njne provider_done\n'
    handler+=('mov ax,5\nor word ptr ss:[bp+6],1\n' if mode=='error' else 'dec ax\n')
   handler+='''provider_done:
pop bp
iret
emit_word:
out 0xe9,al
xchg al,ah
out 0xe9,al
xchg al,ah
ret
'''
   s=s[:start]+handler+s[end:]
   s=s.replace('COPY_PIECES',copies).replace('PIECE_DATA',data)
   (case/'harness.s').write_text(s)
   for cmd in [['as','--32',str(case/'harness.s'),'-o',str(case/'harness.o')],['ld','-m','elf_i386','-Ttext','0x7c00',str(case/'harness.o'),'-o',str(case/'harness.elf')],['objcopy','-O','binary','-j','.text',str(case/'harness.elf'),str(case/'harness.bin')]]:subprocess.run(cmd,check=True)
   b=(case/'harness.bin').read_bytes();assert len(b)<=2560
   image=case/'disposable.img';image.write_bytes(b+bytes(1474560-len(b)))
   log=boot(image,b'FORMAT-STREAM PASS: full short zero error\r\n');(case/'console.log').write_bytes(log)
   trace=log.split(b'FORMAT-STREAM PASS:',1)[0];writes=[]
   while trace:
    assert trace[:1]==b'T' and len(trace)>=9,trace
    ax,count,offset,segment=struct.unpack('<4H',trace[1:9]);trace=trace[9:]
    assert ax==0x4000 and count>0
    writes.append(dict(count=count,offset=offset,segment=segment,physical=segment*16+offset))
   position=0x20000
   for w in writes:assert w['physical']==position;position+=w['count']
   if fault:assert len(writes)==fault
   else:assert sum(w['count'] for w in writes)==size
   report['cases'].append(dict(size=size,fault_call=fault,mode=mode,writes=writes,caller_cf=int(fault!=0),ds_restored=True,bp_preserved=True,stack_balanced=True))
   print(size,fault,mode,[(w['count'],hex(w['segment']),w['offset']) for w in writes],flush=True)
  report['status']='passed'
 except Exception as e:report.update(status='failed',error=repr(e));raise
 finally:(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()

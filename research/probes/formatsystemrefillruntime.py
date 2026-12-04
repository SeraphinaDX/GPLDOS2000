# SPDX-License-Identifier: GPL-3.0-only
"""Exercise recovered streaming refill with a controlled DOS file-position provider."""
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
 pieces=[(0x772a,0x77ef),(0x78e5,0x7985)]
 for lo,hi in pieces:(out/f'piece-{lo:04x}.bin').write_bytes(code[lo:hi])
 copies='\n'.join(f'mov si,offset piece_{lo:04x}\nmov di,0x{lo:04x}\nmov cx,{hi-lo}\nrep movsb' for lo,hi in pieces)
 data='\n'.join(f'piece_{lo:04x}:\n.incbin "{out/f"piece-{lo:04x}.bin"}"' for lo,hi in pieces)
 report=dict(status='running',code_sha256=hashlib.sha256(code).hexdigest(),template_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),cases=[],limitations=['Isolated recovered code with synthetic INT21; no native reachability or disk writes','Controlled16-byte reads and seek-error injection; no actual payload reads or DOS runtime'])
 (out/'analysis-script.py').write_bytes(Path(__file__).read_bytes())
 try:
  for size,fault,mode in [(32,0,'refill'),(48,0,'refill'),(32,1,'seek-error'),(48,1,'seek-error')]:
   case=out/f'{size}-{fault}-{mode}';case.mkdir();s=template
   start=s.index('mov word ptr [0x2188]');end=s.index('mov si,offset success',start)
   setup=f'''mov byte ptr [0x131e],0x43
mov byte ptr [0x131d],0x41
mov word ptr [0x117b],0x2000
mov word ptr [0x117d],1
mov word ptr cs:[source_position],16
mov word ptr [0x2188],16
mov word ptr [0x218a],{size>>16}
mov bp,0x1112
mov word ptr ds:[bp+0xc],0x2000
mov word ptr ds:[bp],6
mov word ptr ds:[bp+0x8],16
mov word ptr ds:[bp+0xa],0
mov word ptr ds:[bp+0x4],{size&65535}
mov word ptr ds:[bp+0x6],{size>>16}
call run_case
cmp word ptr cs:[carry_result],0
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
mov ax,bx
call emit_word
mov ax,cx
call emit_word
mov ax,dx
call emit_word
mov ax,ds
call emit_word
pop ax
and word ptr ss:[bp+6],0xfffe
cmp ah,0x0d
je provider_done
cmp ax,0x4000
je transfer
cmp ax,0x3f00
je read_transfer
cmp ax,0x4200
je seek_start
cmp ax,0x4201
je query_position
jmp provider_error
transfer:
mov ax,cx
jmp provider_done
read_transfer:
add word ptr cs:[source_position],cx
jmp transfer
seek_start:
mov word ptr cs:[source_position],dx
query_position:
mov ax,word ptr cs:[source_position]
xor dx,dx
jmp provider_done
provider_error:
or word ptr ss:[bp+6],1
mov ax,1
provider_done:
pop bp
iret
emit_word:
out 0xe9,al
xchg al,ah
out 0xe9,al
xchg al,ah
ret
source_position:.word 0
'''
   if fault:
    handler=handler.replace('seek_start:\nmov word ptr cs:[source_position],dx','seek_start:\nor word ptr ss:[bp+6],1\nmov ax,5\njmp provider_done')
   handler=handler.replace('provider_done:\npop bp', 'provider_done:\npush ax\nmov al,0x52\nout 0xe9,al\npop ax\ncall emit_word\npush ax\nmov ax,word ptr ss:[bp+6]\ncall emit_word\npop ax\npop bp')
   s=s[:start]+handler+s[end:]
   s=s.replace('COPY_PIECES',copies).replace('PIECE_DATA',data)
   (case/'harness.s').write_text(s)
   for cmd in [['as','--32',str(case/'harness.s'),'-o',str(case/'harness.o')],['ld','-m','elf_i386','-Ttext','0x7c00',str(case/'harness.o'),'-o',str(case/'harness.elf')],['objcopy','-O','binary','-j','.text',str(case/'harness.elf'),str(case/'harness.bin')]]:subprocess.run(cmd,check=True)
   b=(case/'harness.bin').read_bytes();assert len(b)<=2560
   image=case/'disposable.img';image.write_bytes(b+bytes(1474560-len(b)))
   log=boot(image,b'FORMAT-STREAM PASS: full short zero error\r\n');(case/'console.log').write_bytes(log)
   trace=log.split(b'FORMAT-STREAM PASS:',1)[0];events=[]
   while trace:
    assert trace[:1]==b'T' and len(trace)>=11,trace
    ax,bx,count,offset,segment=struct.unpack('<5H',trace[1:11]);trace=trace[11:]
    assert trace[:1]==b'R' and len(trace)>=5
    returned_ax,returned_flags=struct.unpack('<2H',trace[1:5]);trace=trace[5:]
    events.append(dict(ax=ax,bx=bx,cx=count,dx=offset,ds=segment,returned_ax=returned_ax,returned_cf=returned_flags&1))
   expected=[]
   for position in range(16,size+1,16):
    expected.append(0x4000)
    if position<size:expected.extend([0x0d00,0x4200,0x3f00,0x4201])
   assert [(0x0d00 if e['ax']>>8==0x0d else e['ax']) for e in events]==expected,events
   writes=[e for e in events if e['ax']==0x4000];reads=[e for e in events if e['ax']==0x3f00]
   assert all(e['bx']==5 and e['cx']==16 and e['dx']==0 and e['ds']==0x2000 for e in writes)
   assert all(e['bx']==6 and e['cx']==16 and e['dx']==0 and e['ds']==0x2000 for e in reads)
   seeks=[e for e in events if e['ax']==0x4200]
   assert [e['dx'] for e in seeks]==list(range(16,size,16))
   assert all(e['returned_cf']==fault for e in seeks)
   if fault:assert all(e['returned_ax']==5 for e in seeks)
   report['cases'].append(dict(size=size,mode=mode,seek_error_ignored=bool(fault),buffer_size=16,events=events,caller_cf=0,ds_restored=True,bp_preserved=True,stack_balanced=True))
   print(size,mode,'PASS',len(writes),'writes',len(reads),'refills',flush=True)
  report['status']='passed'
 except Exception as e:report.update(status='failed',error=repr(e)[:1000]);raise
 finally:(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()

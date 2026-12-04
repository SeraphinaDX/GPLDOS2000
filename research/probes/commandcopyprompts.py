# SPDX-License-Identifier: GPL-3.0-only
"""Native COPY overwrite UI/COPYCMD with QMP keyboard and immutable fixtures."""
import argparse,hashlib,json,struct,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
for name in ['tests','research/probes']:sys.path.insert(0,str(ROOT/name))
from driverdefaultoracle import interactive_boot
from reference import Fat12
from voldata import Volume

CASES=[('yes','COPY /-Y SRC.DAT DST.DAT','Y','',False),
 ('no','COPY /-Y SRC.DAT DST.DAT','N','',False),
 ('all','COPY /-Y S?.TXT D?.TXT','A','',False),
 ('invalid-yes','COPY /-Y SRC.DAT DST.DAT','XY','',False),
 ('direct-default','COPY SRC.DAT DST.DAT','','',False),
 ('env-yes','COPY SRC.DAT DST.DAT','','/Y',False),
 ('env-no','COPY SRC.DAT DST.DAT','N','/-Y',False),
 ('explicit-yes','COPY /Y SRC.DAT DST.DAT','','/-Y',False),
 ('explicit-no','COPY /-Y SRC.DAT DST.DAT','Y','/Y',False),
 ('batch-default','COPY SRC.DAT DST.DAT','','',True),
 ('batch-force','COPY /-Y SRC.DAT DST.DAT','N','',True),
 ('batch-env-no','COPY SRC.DAT DST.DAT','Y','/-Y',True),
 ('primary-default','COPY SRC.DAT DST.DAT','Y','','primary'),
 ('primary-env-yes','COPY SRC.DAT DST.DAT','','/Y','primary'),
 ('primary-env-no','COPY SRC.DAT DST.DAT','N','/-Y','primary'),
 ('primary-explicit-yes','COPY /Y SRC.DAT DST.DAT','','/-Y','primary')]

def launcher(tail, command='COMMAND.COM'):
 return f'''.intel_syntax noprefix
.code16
.global _start
_start:
cli
mov sp,0x1000
sti
mov bx,0x100
mov ah,0x4a
int 0x21
jc failed
push cs
pop es
mov word ptr [params+4],cs
mov dx,offset command
mov bx,offset params
mov ax,0x4b00
int 0x21
jc failed
mov ah,0x4d
int 0x21
mov word ptr [status],ax
mov si,offset marker
mov cx,7
emit:
lodsb
out 0xe9,al
loop emit
mov si,offset done
mov cx,9
emit_done:
lodsb
out 0xe9,al
loop emit_done
stop:
jmp stop
failed:
mov si,offset failure
mov cx,9
jmp emit_done
marker: .ascii "CPST!"
status: .word 0
done: .ascii "COPY DONE"
failure: .ascii "COPY FAIL"
command: .asciz "{command}"
params: .word 0,tail,0,0,0,0,0
tail: .byte {len(tail)}
.byte {','.join(str(value) for value in tail.encode('ascii'))}
.byte 13
'''

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'build/command-copy-prompts-v1-reference.json')
 p.add_argument('--case');p.add_argument('--command',type=Path);p.add_argument('--image',type=Path)
 a=p.parse_args();rows=[]
 source=a.image or ROOT/'images/pcdos2000/disk01.img';original=source.read_bytes()
 command=a.command or ROOT/'COMMAND.COM'
 with tempfile.TemporaryDirectory(prefix='native-copy-prompts-') as tmp:
  work=Path(tmp)
  for name,line,choices,copycmd,batch in CASES:
   if a.case and a.case!=name:continue
   # Native startup requires its own interpreter. Launch the clone by EXEC,
   # matching commandmatrix; primary clone cases use the GPL-DOS image.
   if a.command and not a.image and batch=='primary':continue
   child='GPLCMD.COM' if a.command and not a.image else 'COMMAND.COM'
   disk=Fat12(original);disk.replace('COMMAND.COM',(ROOT/'COMMAND.COM').read_bytes() if child=='GPLCMD.COM' else command.read_bytes())
   if child=='GPLCMD.COM':disk.replace(child,command.read_bytes())
   tail=' /C I0.BAT' if batch else ' /C '+line
   (work/'p.s').write_text(launcher(tail,child));subprocess.run(['as','--32','-o',str(work/'p.o'),str(work/'p.s')],check=True)
   subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'p.com'),str(work/'p.o')],check=True)
   disk.replace('CPRUN.COM',(work/'p.com').read_bytes());disk.replace('I0.BAT',('@ECHO OFF\r\n'+line+'\r\n').encode())
   if batch=='primary':
    from shelllookup import program
    disk.replace('READY.COM',program('COPY READY'));disk.replace('COPYDONE.COM',program('COPY DONE'))
   for filename,data in [('SRC.DAT',b'new source\r\n'),('DST.DAT',b'old destination\r\n'),
     ('S0.TXT',b'new zero\r\n'),('S1.TXT',b'new one\r\n'),('D0.TXT',b'old zero\r\n'),('D1.TXT',b'old one\r\n')]:disk.replace(filename,data)
   # The clone does not implement PROMPT yet; use its existing A> prompt.
   return_prompt='A>' if a.command else 'CPREADY>'
   startup=('READY.COM' if a.command else 'PROMPT CPREADY$G\r\nREADY.COM') if batch=='primary' else 'CPRUN.COM'
   disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',('@ECHO OFF\r\nSET COPYCMD='+copycmd+'\r\n'+startup+'\r\n').encode())
   image=work/'a.img';image.write_bytes(disk.data)
   try:
    primary=batch=='primary'
    output,screens,queues=interactive_boot(image,b'COPY READY' if primary else b'COPY DONE',choices,
      commands=[(line.lower(),b'COPY DONE')] if primary else (),
      prompt_text='Overwrite ',prompt_anchor='Overwrite ',allowed_choices='YNA',capture_final=True,choice_terminator='ret',
      return_prompt=return_prompt if primary else None,after_prompt_command='copydone' if primary else None)
   except Exception as error:
    a.output.write_text(json.dumps(dict(status='probe failed',rows=rows,case=name,failure=repr(error)),indent=2)+'\n')
    a.output.with_suffix('.failure.img').write_bytes(image.read_bytes());raise
   status=None if primary else struct.unpack_from('<H',output,output.index(b'CPST!')+5)[0]
   v=Volume(image.read_bytes());files={}
   for filename in ['SRC.DAT','DST.DAT','S0.TXT','S1.TXT','D0.TXT','D1.TXT']:
    files[filename]=dict(entry=v.lookup(filename),data_hex=v.read_file(filename).hex())
   assert v.mirrors_equal() and source.read_bytes()==original
   rows.append(dict(name=name,line=line,choices=choices,copycmd=copycmd,batch=batch,
     execution_mode='primary-interactive' if primary else 'batch-file' if batch else 'secondary-/C-line',
     typed_command=line.lower() if primary else None,launcher_executed=not primary,
     exec_status=status,screens=screens,keyboard_queues=queues,files=files,
     probe_sha256=hashlib.sha256((work/'p.com').read_bytes()).hexdigest()))
   print(name,status,flush=True)
   a.output.write_text(json.dumps(dict(status='observed',source_sha256=hashlib.sha256(original).hexdigest(),
     command_sha256=hashlib.sha256(command.read_bytes()).hexdigest(),cases=rows,
     limitations=['Overwrite UI/fixtures only; other COPY grammar/recovery remains open',
                  'VGA captures, not separate stdout/stderr byte streams']),indent=2)+'\n')
if __name__=='__main__':main()

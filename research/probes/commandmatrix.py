# SPDX-License-Identifier: GPL-3.0-only
"""Disposable grouped shell oracle with exact EXEC status and VGA capture."""
import hashlib,json,struct,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'research/probes'))
from boot import boot
from reference import Fat12
from voldata import Volume
from shelllookup import program,entry
from fdiskstatus import SCREEN

def launcher(command,index,capture_stderr=False,stdin_path=None):
 redirect_input = '''mov dx,offset input_name
mov ax,0x3d00
int 0x21
jc fail
mov bx,ax
xor cx,cx
mov ah,0x46
int 0x21
jc fail
mov ah,0x3e
int 0x21
jc fail
''' if stdin_path is not None else ''
 input_data = ('input_name: .byte ' + ','.join(str(value) for value in stdin_path.encode('ascii')+b'\0')) if stdin_path is not None else ''
 redirect_error = f'''
mov bx,2
mov ah,0x45
int 0x21
jc fail
mov word ptr [saved_error],ax
mov dx,offset error_name
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov cx,2
mov ah,0x46
int 0x21
jc fail
mov ah,0x3e
int 0x21
jc fail
''' if capture_stderr else ''
 restore_error = '''
mov bx,word ptr [saved_error]
mov cx,2
mov ah,0x46
int 0x21
jc fail
mov ah,0x3e
int 0x21
jc fail
''' if capture_stderr else ''
 tail=f' /C I{index}.BAT';return f'''.intel_syntax noprefix
.code16
.global _start
_start:
cli
mov sp,0x1000
sti
mov bx,0x100
mov ah,0x4a
int 0x21
jc fail
{redirect_input}
mov bx,1
mov ah,0x45
int 0x21
jc fail
mov word ptr [saved],ax
mov dx,offset output_name
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov cx,1
mov ah,0x46
int 0x21
jc fail
mov ah,0x3e
int 0x21
{redirect_error}
push cs
pop es
mov word ptr [params+4],cs
mov dx,offset command
mov bx,offset params
mov ax,0x4b00
int 0x21
jc fail
mov ah,0x4d
int 0x21
mov word ptr [status],ax
{restore_error}
mov dx,offset root_directory
mov ah,0x3b
int 0x21
jc fail
mov bx,word ptr [saved]
mov cx,1
mov ah,0x46
int 0x21
jc fail
mov ah,0x3e
int 0x21
mov dx,offset status_name
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov dx,offset status
mov cx,2
mov ah,0x40
int 0x21
jc fail
cmp ax,2
jne fail
mov ah,0x3e
int 0x21
jc fail
{SCREEN}
mov ax,0x4c00
int 0x21
fail:
mov si,offset failure
emit:
lodsb
test al,al
jz failed
out 0xe9,al
jmp emit
failed:
mov ax,0x4c01
int 0x21
root_directory: .asciz "\\\\"
saved_error: .word 0
error_name: .asciz "ZERR{index}.TXT"
saved: .word 0
status: .word 0
params: .word 0,tail,0,0,0,0,0
tail: .byte {len(tail)}
.ascii "{tail}"
.byte 13
command: .asciz "{command}"
output_name: .asciz "O{index}.TXT"
status_name: .asciz "S{index}.BIN"
screen_name: .asciz "V{index}.TXT"
failure: .asciz "MATRIX LAUNCH FAILED"
screen: .space 2000
{input_data}
'''

def run(cases,stem,clone=False,runtime='PC DOS',files=None,prepare=None,finalize=None,target_path=None,image_path=None,observe=None,capture_stderr=False,stdin_path=None):
 source=Path(image_path) if image_path is not None else ROOT/('images/pcdos2000/disk01.img' if runtime=='PC DOS' else 'build/bootfloppy/gpldos-boot.img');before=source.read_bytes();supplied=ROOT/'COMMAND.COM';target=Path(target_path) if target_path is not None else ROOT/'build/command.com' if clone else supplied;command='GPLCMD.COM' if clone else 'COMMAND.COM';rows=[];logs=[]
 observations=[]
 with tempfile.TemporaryDirectory(prefix=f'gpldos-{stem}-matrix-') as temp:
  work=Path(temp)
  for base in range(0,len(cases),8):
   disk=Fat12(before)
   if runtime=='PC DOS':
    disk.replace('SETUP1.OVL',b'');disk.replace('SETUP2.OVL',b'');disk.replace('COMMAND.COM',supplied.read_bytes())
   if clone:disk.replace('GPLCMD.COM',target.read_bytes())
   disk.replace('PRESENT.DAT',b'present\r\n');disk.replace('SECRET.DAT',b'hidden\r\n');disk.data[entry(disk,'SECRET.DAT')+11]=0x02
   disk.replace('IFDIR',bytes(512));pos=entry(disk,'IFDIR');cluster=struct.unpack_from('<H',disk.data,pos+26)[0];disk.data[pos+11]=0x10;struct.pack_into('<I',disk.data,pos+28,0);offset=(cluster+31)*512;disk.data[offset:offset+11]=b'.          ';disk.data[offset+11]=0x10;struct.pack_into('<H',disk.data,offset+26,cluster);disk.data[offset+32:offset+43]=b'..         ';disk.data[offset+43]=0x10
   for code in [0,7,255]:disk.replace(f'ERR{code}.COM',program(f'MATRIX ERR {code}').replace(b'\xb8\x00\x4c\xcd\x21',bytes([0xb8,code,0x4c,0xcd,0x21])))
   for name,body in (files or {}).items():disk.replace(name,body)
   if prepare:prepare(disk)
   lines=['@ECHO OFF'];group=cases[base:base+8]
   for i,case in enumerate(group,base):
    disk.replace(f'I{i}.BAT',('@ECHO OFF\r\n'+case['body']+'\r\n').encode());asm=work/f'l{i}.s';asm.write_text(launcher(command,i,capture_stderr,stdin_path));obj=work/f'l{i}.o';binary=work/f'l{i}.com';subprocess.run(['as','--32',str(asm),'-o',str(obj)],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(binary),str(obj)],check=True);assert len(binary.read_bytes())+256<=0xd00;disk.replace(f'L{i}.COM',binary.read_bytes());lines.append(f'L{i}.COM')
   marker=f'{stem.upper()} MATRIX DONE {base}';disk.replace('DONE.COM',program(marker));lines.append('DONE.COM');disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',('\r\n'.join(lines)+'\r\n').encode());
   if finalize:finalize(disk)
   assert sum(disk.get(n)==0 for n in range(2,2849))>=128
   image=work/'a.img';image.write_bytes(disk.data);log=boot(image,marker.encode(),floppy_writable=True,startup_timeout=20);assert b'MATRIX LAUNCH FAILED' not in log,log;logs.append(log.decode(errors='replace'));v=Volume(image.read_bytes())
   if observe:observations.append(observe(v,group,base))
   try:
    for i,case in enumerate(group,base):
     status=v.read_file(f'S{i}.BIN');screen=v.read_file(f'V{i}.TXT');assert len(status)==2 and len(screen)==2000,(case['name'],status,len(screen));rows.append(dict(**case,output_hex=v.read_file(f'O{i}.TXT').hex(),exec_status=struct.unpack('<H',status)[0],screen=screen.decode('cp437')))
    if capture_stderr:
     for row,i in zip(rows[-len(group):],range(base,base+len(group))):row['stderr_hex']=v.read_file(f'ZERR{i}.TXT').hex()
   except Exception as error:
    snapshot=image.read_bytes();failure=ROOT/'build'/f'command-{stem}-failure-{base}-{hashlib.sha256(snapshot).hexdigest()[:12]}'
    failure.mkdir(exist_ok=True);(failure/'disk.img').write_bytes(snapshot);(failure/'console.bin').write_bytes(log)
    (failure/'manifest.json').write_text(json.dumps(dict(status='result extraction failed',failure=repr(error),runtime=runtime,
        source_image_sha256=hashlib.sha256(before).hexdigest(),executed_command_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        group_start=base,group=group,partial_cases=rows,disk_observations=observations),indent=2)+'\n')
    raise
 assert source.read_bytes()==before
 report=dict(status='observed',runtime=runtime,source_image_sha256=hashlib.sha256(before).hexdigest(),supplied_command_sha256=hashlib.sha256(supplied.read_bytes()).hexdigest(),executed_command_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),cases=rows,console=logs,group_size=8,method='Original launcher redirects stdout, EXECs the interpreter, captures full AX=4Dh status, restores stdout and saves VGA text')
 report['stderr_capture']=capture_stderr
 if stdin_path is not None:report['launcher_stdin_path']=stdin_path
 if capture_stderr:report['method']+='; stderr separately redirected to ZERR{i}.TXT and restored'
 if observe:report['disk_observations']=observations
 suffix='reference' if not clone else ('clone-native' if runtime=='PC DOS' else 'clone-gpldos');(ROOT/f'build/command-{stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
 for row in rows:print(row['name'],repr(bytes.fromhex(row['output_hex'])),hex(row['exec_status']))
 return report

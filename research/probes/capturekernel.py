# SPDX-License-Identifier: GPL-3.0-only
"""Freeze a disposable PC DOS boot and preserve RAM plus measured kernel pointers."""
import pathlib,sys,tempfile,subprocess,json,hashlib,time,struct,argparse
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12
from voldata import Volume
ASM='''.intel_syntax noprefix
.code16
.global _start
_start:
mov ax,0x3521
int 0x21
mov word ptr [record],bx
mov word ptr [record+2],es
mov ah,0x52
int 0x21
mov word ptr [record+4],bx
mov word ptr [record+6],es
mov ah,0x34
int 0x21
mov word ptr [record+8],bx
mov word ptr [record+10],es
mov ah,0x30
int 0x21
mov word ptr [record+12],ax
mov ax,cs
mov word ptr [record+14],ax
mov si,offset marker
mov cx,7
emit_marker:
lodsb
out 0xe9,al
loop emit_marker
mov si,offset record
mov cx,16
emit_record:
lodsb
out 0xe9,al
loop emit_record
mov si,offset trailer
mov cx,4
emit_trailer:
lodsb
out 0xe9,al
loop emit_trailer
cli
halt:
hlt
jmp halt
marker: .ascii "GLKCAP!"
record: .space 16
trailer: .ascii "DONE"
'''
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('output',type=pathlib.Path);parser.add_argument('--trace-blocks',action='store_true');args=parser.parse_args()
 out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
 if any(out.iterdir()):raise SystemExit('Output directory must be empty')
 (out/'capture.s').write_text(ASM);subprocess.run(['as','--32','-o',str(out/'capture.o'),str(out/'capture.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'capture.com'),str(out/'capture.o')],check=True)
 src=ROOT/'images/pcdos2000/disk01.img';original=src.read_bytes();vol=Volume(original);kernel=vol.read_file('IBMDOS.COM');disk=Fat12(original);config=b'BUFFERS=15\r\n'
 for name,data in [('KCAP.COM',(out/'capture.com').read_bytes()),('CONFIG.SYS',config),('AUTOEXEC.BAT',b'@ECHO OFF\r\nKCAP\r\n')]:disk.replace(name,data)
 image=out/'disposable.img';image.write_bytes(disk.data);log=out/'debug.bin';cmd=['qemu-system-i386','-machine','pc','-accel','tcg','-m','16M','-display','none','-serial','none','-monitor','none','-no-reboot','-boot','a','-qmp','stdio','-drive',f'file={image},format=raw,if=floppy,index=0,readonly=off','-debugcon',f'file:{log}']
 if args.trace_blocks:cmd+=['-d','in_asm','-D',str(out/'executed-blocks.log')]
 with (out/'qemu-stderr.log').open('wb') as err:
  proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err)
  def request(execute,args=None):
   msg={'execute':execute}
   if args is not None:msg['arguments']=args
   proc.stdin.write(json.dumps(msg).encode()+b'\n');proc.stdin.flush()
   while True:
    reply=json.loads(proc.stdout.readline())
    if 'error' in reply:raise RuntimeError(reply)
    if 'return' in reply:return reply['return']
  try:
   json.loads(proc.stdout.readline());request('qmp_capabilities');deadline=time.monotonic()+25
   while True:
    data=log.read_bytes() if log.exists() else b'';i=data.find(b'GLKCAP!')
    if i>=0 and data[i+23:i+27]==b'DONE':break
    if proc.poll() is not None or time.monotonic()>deadline:raise RuntimeError('Capture marker absent: '+repr(data))
    time.sleep(.05)
   request('stop');request('pmemsave',{'val':0,'size':1048576,'filename':str(out/'ram.bin')});request('quit');proc.wait(timeout=5)
  finally:
   if proc.poll() is None:proc.kill();proc.wait()
 ram=(out/'ram.bin').read_bytes();assert len(ram)==1048576;values=struct.unpack('<8H',data[i+7:i+23]);ip,cs,lists,ds,indos,indosseg,version,psp=values;assert struct.unpack_from('<2H',ram,0x84)==(ip,cs)
 (out/'resident-code-segment.bin').write_bytes(ram[cs*16:cs*16+65536]);(out/'resident-data-segment.bin').write_bytes(ram[ds*16:ds*16+65536]);(out/'IBMDOS-from-image.bin').write_bytes(kernel)
 manifest={'source_image':str(src.relative_to(ROOT)),'source_image_sha256':sha(original),'disk_kernel_sha256':sha(kernel),'supplied_kernel_sha256':sha((ROOT/'IBMDOS.COM').read_bytes()),'supplied_kernel_matches_disk':kernel==(ROOT/'IBMDOS.COM').read_bytes(),'ram_sha256':sha(ram),'int21':{'segment':cs,'offset':ip,'physical':cs*16+ip},'lists':{'segment':ds,'offset':lists,'physical':ds*16+lists},'indos':{'segment':indosseg,'offset':indos},'version_ax':version,'probe_cs':psp,'config':config.decode(),'qemu_command':cmd,'scope':'Frozen runtime bytes after authored probe returns from DOS and halts; static interpretation remains separate.'};assert src.read_bytes()==original
 (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest,indent=2))
if __name__=='__main__':main()

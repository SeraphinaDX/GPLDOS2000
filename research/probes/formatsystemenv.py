# SPDX-License-Identifier: GPL-3.0-only
"""Observe native FORMAT/S command-source selection with explicit EXEC environment."""
from pathlib import Path
import argparse,subprocess,struct,hashlib,json,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12
from boot import boot
from voldata import Volume

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--environment',choices=['alternate','missing','absent'],default='alternate');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 source=(ROOT/'build/format-system-native-v1/launcher.s').read_text();source=source.replace('mov dx,offset utility\n','mov ax,cs\nmov dx,offset child_env\nshr dx,4\nadd ax,dx\nmov word ptr [params],ax\nmov dx,offset utility\n',1);source+='\n.balign 16\nchild_env:\n.asciz "COMSPEC=A:\\\\ALT.COM"\n.byte 0\n.word 1\n.asciz "A:\\\\RUNFMT.COM"\n';(out/'launcher.s').write_text(source)
 environment={'alternate':b'COMSPEC=A:\\ALT.COM','missing':b'COMSPEC=A:\\MISSING.COM','absent':b'PATH=A:\\'}[a.environment]
 source=source[:source.index('\nchild_env:')]+ '\nchild_env:\n.byte '+','.join(str(c) for c in environment+b'\0\0\1\0A:\\RUNFMT.COM\0')+'\n';(out/'launcher.s').write_text(source)
 subprocess.run(['as','--32',str(out/'launcher.s'),'-o',str(out/'launcher.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),str(out/'launcher.o'),'-o',str(out/'launcher.com')],check=True)
 original=(ROOT/'images/pcdos2000/disk01.img').read_bytes();disk=Fat12(original);alternate=bytes.fromhex('b8004ccd21')
 for name,data in [('FORMAT.COM',(ROOT/'DOS/FORMAT.COM').read_bytes()),('ALT.COM',alternate),('RUNFMT.COM',(out/'launcher.com').read_bytes()),('CONFIG.SYS',b'FILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nRUNFMT.COM\r\n')]:disk.replace(name,data)
 image=out/'boot.img';image.write_bytes(disk.data);before=(ROOT/'build/format-fat99-fixture-v2/input.img').read_bytes();hard=out/'target.img';hard.write_bytes(before)
 report=dict(status='running',child_environment=environment.decode('ascii'),alternate_sha256=hashlib.sha256(alternate).hexdigest(),input_sha256=hashlib.sha256(before).hexdigest(),source_media_sha256=hashlib.sha256(original).hexdigest())
 def save():(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
 def capture_prompt(proc):
  try:
   assert 'QMP' in json.loads(proc.stdout.readline())
   def request(execute,arguments=None):
    m=dict(execute=execute)
    if arguments is not None:m['arguments']=arguments
    proc.stdin.write(json.dumps(m).encode()+b'\n');proc.stdin.flush()
    while True:
     r=json.loads(proc.stdout.readline())
     if 'error' in r:raise AssertionError(r)
     if 'return' in r:return
   request('qmp_capabilities');vga=out/'timeout-vga.bin';request('human-monitor-command',{'command-line':f'pmemsave 0xb8000 4000 "{vga}"'});chars=vga.read_bytes()[::2];(out/'timeout-screen.txt').write_text('\n'.join(chars[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n')
  except Exception as e:report['prompt_capture_error']=repr(e)
 save()
 try:
  log=boot(image,b'NATIVE FORMAT DONE',floppy_writable=True,hard_disk=hard,hard_disk_readonly=False,hard_disk_geometry=(100,16,63),startup_timeout=12,on_failure=capture_prompt);(out/'console.bin').write_bytes(log);v=Volume(image.read_bytes());result=struct.unpack('<3H',v.read_file('FRES.BIN'));screen=v.read_file('FDSTAT.TXT');(out/'screen.txt').write_text('\n'.join(screen[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n');b=hard.read_bytes();entries=[]
  for i in range(262*512,262*512+96,32):
   e=b[i:i+32];entries.append(dict(name=e[:11].decode('ascii'),size=struct.unpack_from('<I',e,28)[0],cluster=struct.unpack_from('<H',e,26)[0]))
  report.update(status='observed',exit_words=list(result),root_entries=entries,output_sha256=hashlib.sha256(b).hexdigest());save();print(json.dumps(report))
 except Exception as e:report.update(status='failed',error=repr(e));save();raise
if __name__=='__main__':main()

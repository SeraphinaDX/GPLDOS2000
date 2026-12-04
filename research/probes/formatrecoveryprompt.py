# SPDX-License-Identifier: GPL-3.0-only
"""Deliver a live key after native FORMAT displays its recovery-save prompt."""
from pathlib import Path
import argparse,subprocess,json,time,hashlib,struct,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12
from voldata import Volume

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--answer',choices=['Y','N','X'],default='N');p.add_argument('--key');p.add_argument('--boot-image',type=Path);p.add_argument('--swap-image',type=Path);p.add_argument('--input',type=Path,default=ROOT/'build/format-control-search-bound-fixtures-v1/6281.img');p.add_argument('--prompt',default='Proceed with Format (Y/N)?');p.add_argument('--timeout',type=float,default=30);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 source=(ROOT/'build/format-search-6281-native-v1/launcher.s').read_bytes();(out/'launcher.s').write_bytes(source)
 subprocess.run(['as','--32',str(out/'launcher.s'),'-o',str(out/'launcher.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),str(out/'launcher.o'),'-o',str(out/'launcher.com')],check=True)
 media=ROOT/'images/pcdos2000/disk01.img';original=media.read_bytes();disk=Fat12(original)
 if not a.boot_image:
  for n,b in [('FORMAT.COM',(ROOT/'DOS/FORMAT.COM').read_bytes()),('RUNFMT.COM',(out/'launcher.com').read_bytes()),('CONFIG.SYS',b'FILES=40\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nRUNFMT.COM\r\n')]:disk.replace(n,b)
 image=out/'boot.img';image.write_bytes(a.boot_image.read_bytes() if a.boot_image else disk.data);before=a.input.read_bytes();hard=out/'target.img';hard.write_bytes(before);log=out/'debug.log'
 cmd=['qemu-system-i386','-machine','pc','-accel','tcg','-m','16M','-display','none','-serial','none','-monitor','none','-no-reboot','-boot','a','-qmp','stdio','-drive',f'file={image},format=raw,if=floppy,index=0','-drive',f'file={hard},format=raw,if=ide,index=0','-global','ide-hd.cyls=100','-global','ide-hd.heads=16','-global','ide-hd.secs=63','-global','ide-hd.bios-chs-trans=none','-debugcon',f'file:{log}']
 report=dict(status='running',answer=a.key or a.answer,prompt=a.prompt,boot_template=str(a.boot_image) if a.boot_image else None,command=cmd,input_sha256=hashlib.sha256(before).hexdigest(),source_sha256=hashlib.sha256((ROOT/'DOS/FORMAT.COM').read_bytes()).hexdigest(),scope='Native FORMAT, live response after selected screen prompt')
 active_image=image
 if a.swap_image:
  active_image=out/'replacement.img';active_image.write_bytes(a.swap_image.read_bytes());report['replacement_source_sha256']=hashlib.sha256(active_image.read_bytes()).hexdigest()
 def save():(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
 save();proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 try:
  assert 'QMP' in json.loads(proc.stdout.readline())
  def request(execute,arguments=None):
   m=dict(execute=execute)
   if arguments is not None:m['arguments']=arguments
   proc.stdin.write(json.dumps(m).encode()+b'\n');proc.stdin.flush()
   while True:
    r=json.loads(proc.stdout.readline())
    if 'error' in r:raise AssertionError(r)
    if 'return' in r:return r['return']
  request('qmp_capabilities');until=time.monotonic()+a.timeout;sent=False
  while time.monotonic()<until:
   assert proc.poll() is None
   if b'NATIVE FORMAT DONE' in (log.read_bytes() if log.exists() else b''):break
   if not sent:
    vga=out/'vga.bin'
    request('human-monitor-command',{'command-line':f'pmemsave 0xb8000 4000 "{vga}"'})
    chars=vga.read_bytes()[::2]
    if a.prompt.encode('ascii') in chars:
     (out/'prompt.txt').write_text('\n'.join(chars[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n')
     if a.swap_image:
      blocks=request('query-block');devices=[b['device'] for b in blocks if b.get('inserted',{}).get('file')==str(image)];assert len(devices)==1,blocks
      request('blockdev-change-medium',{'device':devices[0],'filename':str(active_image),'format':'raw'});report['medium_changed_after_prompt']=True
      time.sleep(1)
     request('human-monitor-command',{'command-line':'sendkey '+(a.key or a.answer.lower())+' 1'});time.sleep(.1);request('human-monitor-command',{'command-line':'sendkey ret 1'});sent=True;report['live_key_sent_after_prompt']=True;save()
   time.sleep(.1)
  else:raise AssertionError('native completion marker missing after live prompt response')
  assert sent
 except Exception as error:
  report.update(status='incomplete',error=repr(error))
  try:
   raw=out/'incomplete-vga.bin';request('human-monitor-command',{'command-line':f'pmemsave 0xb8000 4000 "{raw}"'});chars=raw.read_bytes()[::2];(out/'incomplete-screen.txt').write_text('\n'.join(chars[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n')
  except Exception as capture_error:report['screen_capture_error']=repr(capture_error)
  raise
 finally:
  proc.terminate();_,errors=proc.communicate(timeout=5);report['qemu_returncode']=proc.returncode
  report['output_sha256']=hashlib.sha256(hard.read_bytes()).hexdigest();save()
 assert media.read_bytes()==original
 after=hard.read_bytes();volume=Volume(active_image.read_bytes());result=volume.read_file('FRES.BIN');screen=volume.read_file('FDSTAT.TXT');(out/'screen.txt').write_text('\n'.join(screen[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n');report.update(status='observed',exit_words=list(struct.unpack('<3H',result)),changed_sectors=[i for i in range(len(before)//512) if before[i*512:(i+1)*512]!=after[i*512:(i+1)*512]]);save();print(json.dumps({k:v for k,v in report.items() if k!='command'}))
if __name__=='__main__':main()

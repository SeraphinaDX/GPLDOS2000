# SPDX-License-Identifier: GPL-3.0-only
"""Verify the delivered kernel/COMMAND-only floppy and persisted shell writes."""
import argparse,hashlib,json,tempfile
from pathlib import Path
from boot import ROOT,boot
from voldata import Volume

def main():
 p=argparse.ArgumentParser();p.add_argument('--package',type=Path,default=ROOT/'build/bootfloppy');p.add_argument('--copy',action='store_true');p.add_argument('--prompt',default='A> ');a=p.parse_args();prompt=a.prompt.encode('ascii');expected=lambda value:value.replace(b'A> ',prompt);package=a.package.resolve();image=package/'gpldos-boot.img';before=image.read_bytes();m=json.loads((package/'manifest.json').read_text());assert len(before)==1474560 and hashlib.sha256(before).hexdigest()==m['payloads']['gpldos-boot.img']['sha256'];volume=Volume(before)
 for name in ['KERNEL.SYS','COMMAND.COM','CONFIG.SYS','AUTOEXEC.BAT','README.TXT']:assert volume.read_file(name)==(package/name).read_bytes()
 with tempfile.TemporaryDirectory(prefix='gpldos-boot-verify-') as temp:
  disk=Path(temp)/'disposable.img';disk.write_bytes(before)
  commands=[('ver',b'GPL-DOS'),('echo boot shell',b'boot shell\r\nA> '),('type readme.txt',b'GPL-DOS 2000 development boot floppy'),('echo persistent>saved.txt',b'A> '),('type saved.txt',b'persistent\r\nA> '),('command /c echo child',b'child\r\nA> '),('command',b'GPL-DOS 2000 command interpreter\r\nA> '),('exit',b'A> '),('echo parent restored',b'parent restored\r\nA> '),('exit',b'A> '),('echo primary alive',b'primary alive\r\nA> ')]
  if a.copy:
   assert b'TYPE, COPY,' in volume.read_file('README.TXT')
   commands.extend([('help',b'TYPE COPY MD'),('copy /y saved.txt copied.txt',b'        1 file(s) copied\r\nA> '),('type copied.txt',b'persistent\r\nA> ')])
  first=boot(disk,expected(b'GPL-DOS 2000 command interpreter\r\nA> '),[(cmd,expected(response)) for cmd,response in commands],floppy_writable=True,command_prompt_suffix=prompt)
  assert Volume(disk.read_bytes()).read_file('SAVED.TXT')==b'persistent\r\n'
  reboot_commands=[('type saved.txt',b'persistent\r\nA> '),('command /c echo reboot child',b'reboot child\r\nA> ')]
  if a.copy:
   assert Volume(disk.read_bytes()).read_file('COPIED.TXT')==b'persistent\r\n'
   reboot_commands.append(('type copied.txt',b'persistent\r\nA> '))
  second=boot(disk,expected(b'GPL-DOS 2000 command interpreter\r\nA> '),[(cmd,expected(response)) for cmd,response in reboot_commands],floppy_writable=True,command_prompt_suffix=prompt)
 assert image.read_bytes()==before
 report=dict(status='passed',image_sha256=hashlib.sha256(before).hexdigest(),checks=['packaged payload bytes','boot to permanent COMMAND','version and text commands','secondary shell and return','primary EXIT suppression','file redirection and reboot persistence','child execution after reboot'],console=first.decode('ascii',errors='replace'),reboot_console=second.decode('ascii',errors='replace'),limitations=['Bootable development floppy acceptance; not full kernel or COMMAND compatibility'])
 if a.copy:report['checks'].append('COPY help/README discovery and copied-file reboot persistence')
 (package/'boot-validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS: packaged boot, primary/secondary COMMAND, child execution and reboot persistence')
if __name__=='__main__':main()

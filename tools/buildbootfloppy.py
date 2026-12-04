# SPDX-License-Identifier: GPL-3.0-only
"""Build a reproducible original kernel/COMMAND boot floppy in isolation."""
import argparse,hashlib,json,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
README=(
 'GPL-DOS 2000 development boot floppy\r\n'
 '\r\nBoots KERNEL.SYS and the permanent COMMAND.COM shell.\r\n'
 'Commands: VER, HELP, ECHO, CD, CHDIR, TRUENAME, VOL, TYPE, COPY, MD, MKDIR, RD, RMDIR, SET, PATH, PROMPT, REM, GOTO, CALL, SHIFT, IF, FOR, CTTY, LH, LOADHIGH, DIR, BREAK, VERIFY, CHCP, DATE, TIME, CLS, PAUSE, DEL, ERASE, REN, RENAME, STATUS, EXIT.\r\n'
 'COPY copies files; /A, /B, /V and /Y select text, binary, verification and overwrite options.\r\n'
 'SET lists the environment; SET NAME=value edits it; SET NAME= deletes.\r\n'
 'PATH dir1;dir2 selects COM/EXE/BAT search directories after the current one.\r\n'
 'Batch GOTO label branches; CALL returns; SHIFT advances arguments.\r\n'
 'DIR lists files; /B, /W, /L, /A, /O, /S and /P select listing options.\r\n'
 'IF supports NOT, ERRORLEVEL, EXIST and string comparisons.\r\n'
 'Batch %0 through %9 and %NAME% expand arguments and environment values.\r\n'
 'Startup runs AUTOEXEC.BAT; edit it to configure the shell.\r\n'
 'COMMAND starts a secondary shell; EXIT returns to its parent.\r\n'
 'COMMAND /C executes one command. EXIT keeps the boot shell running.\r\n'
 'File redirection: ECHO hello > HELLO.TXT, then TYPE HELLO.TXT.\r\n'
 '\r\nThis is a development system. Full PC DOS compatibility, full path parsing,\r\n'
 'advanced batch commands, remaining builtin compatibility, pipes and Windows support remain unfinished.\r\n'
).encode('ascii')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'build/bootfloppy');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
 sources=[ROOT/'Makefile',Path(__file__).resolve(),ROOT/'tools/mkimage.c',*sorted((ROOT/'src').rglob('*'))];sources=[p for p in sources if p.is_file()]
 hashes={str(p.relative_to(ROOT)):sha(p) for p in sources}
 with tempfile.TemporaryDirectory(prefix='gpldos-boot-build-') as temp:
  work=Path(temp);shutil.copytree(ROOT/'src',work/'src');(work/'tools').mkdir();shutil.copyfile(ROOT/'tools/mkimage.c',work/'tools/mkimage.c');shutil.copyfile(ROOT/'Makefile',work/'Makefile')
  subprocess.run(['make','-C',str(work),'build/boot.bin','build/kernel.bin','build/command.com','build/mkimage'],check=True)
  build=work/'build';(build/'CONFIG.SYS').write_bytes(b'FILES=40\r\nLASTDRIVE=Z\r\n');(build/'README.TXT').write_bytes(README);(build/'AUTOEXEC.BAT').write_bytes(b'@ECHO OFF\r\nREM GPL-DOS 2000 startup\r\n')
  subprocess.run([str(build/'mkimage'),str(build/'boot.bin'),str(build/'kernel.bin'),str(build/'gpldos-boot.img'),'COMMAND.COM',str(build/'command.com'),'CONFIG.SYS',str(build/'CONFIG.SYS'),'AUTOEXEC.BAT',str(build/'AUTOEXEC.BAT'),'README.TXT',str(build/'README.TXT')],check=True)
  for source,dest in [('boot.bin','boot.bin'),('kernel.bin','KERNEL.SYS'),('command.com','COMMAND.COM'),('CONFIG.SYS','CONFIG.SYS'),('AUTOEXEC.BAT','AUTOEXEC.BAT'),('README.TXT','README.TXT'),('gpldos-boot.img','gpldos-boot.img')]:shutil.copyfile(build/source,out/dest)
 assert hashes=={str(p.relative_to(ROOT)):sha(p) for p in sources},'Sources changed during build'
 shutil.copyfile(ROOT/'COPYING',out/'COPYING')
 # Keep validation tied to the exact image it exercised when rebuilding.
 current_image_hash=sha(out/'gpldos-boot.img')
 for name in ['boot-validation.json','reproducibility.json']:
  path=out/name
  if path.exists():
   prior=json.loads(path.read_text())
   if prior.get('image_sha256')!=current_image_hash:
    archive=out/'previous-validation'/prior.get('image_sha256','unknown');archive.mkdir(parents=True,exist_ok=True);shutil.move(str(path),str(archive/name))
 manifest=dict(format='1.44MiB FAT12 floppy',image='gpldos-boot.img',build='Isolated GNU source build; no supplied PC DOS binaries or recovered vendor code packaged',sources=hashes,payloads={name:dict(bytes=(out/name).stat().st_size,sha256=sha(out/name)) for name in ['boot.bin','KERNEL.SYS','COMMAND.COM','CONFIG.SYS','AUTOEXEC.BAT','README.TXT','gpldos-boot.img']},tools={cmd:subprocess.check_output([cmd,'--version'],text=True).splitlines()[0] for cmd in ['as','ld','gcc','make']},limitations=['Development kernel and shell; full PC DOS2000 compatibility remains unfinished','Advanced batch, remaining builtin compatibility, pipes, full path parsing and Windows remain unfinished'])
 (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print('Built',out/'gpldos-boot.img',flush=True)
if __name__=='__main__':main()

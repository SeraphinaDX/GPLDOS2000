# SPDX-License-Identifier: GPL-3.0-only
"""Build an original development DOS utility using the supplied compiler."""
import pathlib,tempfile,zipfile,os,subprocess,json,hashlib,shutil,argparse
ROOT=pathlib.Path(__file__).resolve().parents[2]
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--output',type=pathlib.Path);parser.add_argument('--utility',choices=['format','fdisk','find','fc'],default='format');parser.add_argument('--source-root',type=pathlib.Path,default=ROOT);args=parser.parse_args();source_root=args.source_root.resolve();assert source_root.is_relative_to(ROOT)
 output=(args.output or ROOT/('build/format-prototype-v2' if args.utility=='format' else 'build/'+args.utility+'-prototype')).resolve();assert not output.exists();output.mkdir()
 with tempfile.TemporaryDirectory(prefix='gpldos-format-build-') as temp:
  work=pathlib.Path(temp);watcom=work/'watcom'
  with zipfile.ZipFile(ROOT/'compiler/open-watcom-2_0-c-linux-x64') as archive:
   for name in archive.namelist():
    if name.startswith(('binl64/','h/','lib286/')):
     assert (watcom/name).resolve().is_relative_to(watcom.resolve());archive.extract(name,watcom)
  for p in (watcom/'binl64').iterdir():
   if p.is_file():p.chmod(0o755)
  subprocess.run(['as','--32','-o',str(work/'boot.o'),str(source_root/'src/utils/formatboot.s')],check=True)
  subprocess.run(['ld','-T',str(source_root/'src/boot.ld'),'-o',str(work/'boot.bin'),str(work/'boot.o')],check=True)
  boot=(work/'boot.bin').read_bytes();assert len(boot)==512 and boot[-2:]==b'\x55\xaa'
  (work/'formatboot.h').write_text('static const unsigned char format_boot[512] = {\n'+','.join(str(b) for b in boot)+'\n};\n')
  if args.utility=='fdisk':
   subprocess.run(['as','--32','-o',str(work/'mbr.o'),str(source_root/'src/utils/mbr.s')],check=True)
   subprocess.run(['ld','-T',str(source_root/'src/utils/mbr.ld'),'-o',str(work/'mbr.bin'),str(work/'mbr.o')],check=True)
   mbr=(work/'mbr.bin').read_bytes();assert len(mbr)==512 and mbr[446:510]==bytes(64) and mbr[-2:]==b'\x55\xaa'
   (work/'mbr.h').write_text('static const unsigned char original_mbr[512] = {\n'+','.join(str(b) for b in mbr)+'\n};\n')
   shutil.copy2(work/'mbr.bin',output/'mbr.bin')
  env=dict(os.environ,WATCOM=str(watcom),INCLUDE=str(work)+os.pathsep+str(watcom/'h'),PATH=str(watcom/'binl64')+os.pathsep+os.environ['PATH'])
  subprocess.run([str(watcom/'binl64/wcl'),'-q','-bt=dos','-ml','-k8192','-fe='+args.utility+'.exe','-fo='+args.utility+'.obj',str(source_root/('src/utils/'+args.utility+'.c'))],cwd=work,env=env,check=True)
  shutil.copy2(work/(args.utility+'.exe'),output/(args.utility.upper()+'.EXE'));shutil.copy2(work/'boot.bin',output/'boot.bin')
 report={'scope':'Original development '+args.utility+' utility; full compatibility and diagnostic packaging unfinished','files':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [source_root/('src/utils/'+args.utility+'.c'),source_root/'src/utils/formatboot.s',output/(args.utility.upper()+'.EXE'),output/'boot.bin']}}
 if args.utility=='fdisk':
  for p in [source_root/'src/utils/mbr.s',source_root/'src/utils/mbr.ld',output/'mbr.bin']:
   report['files'][str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
 if args.utility=='fc':
  p=source_root/'src/utils/fctext.h';report['files'][str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
 (output/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print((output/(args.utility.upper()+'.EXE')).stat().st_size)
if __name__=='__main__':main()

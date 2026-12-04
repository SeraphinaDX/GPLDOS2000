# SPDX-License-Identifier: GPL-3.0-only
"""File commit handle validation and carry/extended state across disk/devices."""
import pathlib,sys,tempfile,subprocess,json,struct,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
import driverload,systemerrorstate
CASES=[('standard'+str(i),f'mov bx,{i}\nmov ah,0x68') for i in range(5)]+[('invalid'+str(i),f'mov bx,{i}\nmov ah,0x68') for i in [255,65535]]
for name,label in [('disk','diskname'),('con','conname'),('nul','nulname'),('driver','drvname')]:
 for mode in [0,2]:CASES.append((name+str(mode),f'mov dx,offset {label}\nmov ax,{0x3d00+mode}\nint 0x21\nmov bx,ax\nmov ah,0x68'))
def main():
 kernel=pathlib.Path(sys.argv[1]).resolve();rows=[]
 with tempfile.TemporaryDirectory(prefix='gpldos-commit-edges-') as t:
  tmp=pathlib.Path(t);driver,_=driverload.build(tmp)
  for carry in [False,True]:
   for start in range(0,len(CASES),8):
    cases=CASES[start:start+8];source=systemerrorstate.program(cases,carry)+'\ndiskname: .asciz "CLEAN.DAT"\nconname: .asciz "CON"\nnulname: .asciz "NUL"\ndrvname: .asciz "GLTEST"\n';(tmp/'p.s').write_text(source);subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
    captures={}
    for native in [False,True]:
     r,_=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS\r\nFILES=64\r\n',tmp,driver,(tmp/'p.com').read_bytes(),[('CLEAN.DAT',b'clean')]+([('KERNEL.SYS',kernel.read_bytes())] if native else []));captures['native' if native else 'reference']=r
    for i,(name,_) in enumerate(cases):
     records={who:list(struct.unpack_from('<6H',data,i*16)) for who,data in captures.items()};row={'case':name,'incoming_carry':carry,**records};rows.append(row);print(json.dumps(row),flush=True)
 (ROOT/'build/commitedges-results.json').write_text(json.dumps({'kernel_sha256':hashlib.sha256(kernel.read_bytes()).hexdigest(),'rows':rows},indent=2)+'\n')
if __name__=='__main__':main()

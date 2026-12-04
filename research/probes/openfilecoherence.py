# SPDX-License-Identifier: GPL-3.0-only
"""Independent-open dirty-close metadata versus another handle's resize."""
import pathlib,sys,tempfile,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
import driverload
from voldata import Volume
from reference import Fat12

def program(dirty,size,reverse,initialized=False):
 s=driverload.output_program();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a);calls='';index=0
 def op(code):
  nonlocal calls,index
  calls+=code+f'\nmov word ptr [results+{index*4}],ax\npushf\npop ax\nand ax,1\nmov word ptr [results+{index*4+2}],ax\n';index+=1
 op('mov dx,offset name\nmov ax,0x3d02\nint 0x21\nmov word ptr [h1],ax')
 op('mov dx,offset name\nmov ax,0x3d02\nint 0x21\nmov word ptr [h2],ax')
 op('xor ax,ax\nclc' if dirty=='clean' else 'mov bx,word ptr [h1]\nmov cx,0x645c\nmov dx,0x5822\nmov ax,0x5701\nint 0x21' if dirty=='time' else 'mov bx,word ptr [h1]\nmov dx,offset payload\nmov cx,1\nmov ah,0x40\nint 0x21')
 op(f'mov bx,word ptr [h2]\nxor cx,cx\nmov dx,{4096 if initialized else size}\nmov ax,0x4200\nint 0x21')
 op('mov bx,word ptr [h2]\nmov dx,offset extension\nmov cx,4096\nmov ah,0x40\nint 0x21' if initialized else 'mov bx,word ptr [h2]\nxor cx,cx\nmov ah,0x40\nint 0x21')
 for handle in (['h1','h2'] if reverse else ['h2','h1']):op('mov bx,word ptr ['+handle+']\nmov ah,0x3e\nint 0x21')
 s=s[:a]+calls+s[b:];s=s.replace('mov cx,24\nmov ah,0x40','mov cx,208\nmov ah,0x40').replace('results: .space 24','results: .space 208\nh1: .word 0\nh2: .word 0\nname: .asciz "COHER.DAT"\npayload: .byte 0xcc\nextension: .fill 4096,1,0x58');return s

def main():
 kernel=pathlib.Path(sys.argv[1]).resolve();rows=[];ordinary=driverload.boot;initialized='--initialized-extension' in sys.argv
 with tempfile.TemporaryDirectory(prefix='gpldos-open-coherence-') as t:
  tmp=pathlib.Path(t);driver,_=driverload.build(tmp)
  for dirty in ['clean','time','data']:
   for size in ([8192] if initialized else [0,8192]):
    for reverse in [False,True]:
     (tmp/'p.s').write_text(program(dirty,size,reverse,initialized));subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
     for native in [False,True]:
      snapshot={}
      def observe(image,expected,commands=(),**kwargs):
       output=ordinary(image,expected,commands,**kwargs);v=Volume(image.read_bytes());e=v.lookup('COHER.DAT')
       try:data=v.read_file('COHER.DAT');error=None;digest=hashlib.sha256(data).hexdigest();prefix=data[:16].hex()
       except AssertionError:error='invalid chain or short allocation';digest=None;prefix=None
       snapshot.update(size=e['size'],cluster=e['cluster'],sha256=digest,prefix=prefix,read_error=error,time=e['time'],date=e['date']);return output
      driverload.boot=observe
      try:r,_=driverload.run(native,b'FILES=64\r\n',tmp,driver,(tmp/'p.com').read_bytes(),[('COHER.DAT',b'Q'*4096)]+([('KERNEL.SYS',kernel.read_bytes())] if native else []))
      finally:driverload.boot=ordinary
      rows.append({'initialized_extension':initialized,'dirty':dirty,'requested_size':size,'first_handle_closed_first':reverse,'native':native,'api':[[int.from_bytes(r[i:i+2],'little'),int.from_bytes(r[i+2:i+4],'little')] for i in range(0,28,4)],'file':snapshot,'probe_sha256':hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest(),'kernel_sha256':hashlib.sha256(kernel.read_bytes()).hexdigest() if native else None});print(json.dumps(rows[-1]),flush=True)
      (ROOT/'build'/('openfile-coherence-initialized-results.json' if initialized else 'openfile-coherence-results.json')).write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':main()

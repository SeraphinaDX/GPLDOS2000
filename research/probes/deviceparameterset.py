# SPDX-License-Identifier: GPL-3.0-only
"""Observe0840 state changes followed by0860, without disk writes."""
import pathlib,sys,subprocess,tempfile,struct,json,hashlib,argparse
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research/probes'));sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'tools'))
from deviceparameters import assembly,STRIDE
from reference import Fat12
from voldata import Volume
from boot import boot

def main():
 parser=argparse.ArgumentParser();parser.add_argument('candidate',type=pathlib.Path);parser.add_argument('--flags',type=int,choices=[0,1,2,4,5],default=0);args=parser.parse_args();candidate=args.candidate.resolve();output=ROOT/'build/deviceparameterset';output.mkdir(exist_ok=True);identity=hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest()[:12]+'-flags'+str(args.flags);target=output/(identity+'.json');assert not target.exists()
 cases=[(2,0,False),(2,1,False)]*2;source=assembly(cases=cases);needle='mov bx,23042\n';positions=[];start=0
 while True:
  start=source.find(needle,start)
  if start<0:break
  positions.append(start);start+=len(needle)
 assert len(positions)==4
 setup=f'''mov bx,2
mov cx,0x0860
mov dx,offset parameter
mov ax,0x440d
int 0x21
jc fail
mov byte ptr [parameter],{args.flags}
mov word ptr [parameter+4],77
mov byte ptr [parameter+9],2
mov word ptr [critical_calls],0
mov bx,2
mov cx,0x0840
mov dx,offset parameter
mov ax,0x440d
int 0x21
mov word ptr cs:[set_record],ax
pushf
pop word ptr cs:[set_record+2]
push cs
pop ds
mov ax,word ptr [critical_calls]
mov word ptr [set_record+4],ax
mov si,offset set_marker
mov cx,10
set_emit:
lodsb
out 0xe9,al
loop set_emit
'''
 source=source[:positions[2]]+setup+source[positions[2]:];source+='\nparameter: .space 38\n.word 18\n'
 for n in range(1,19):source+=f'.word {n},512\n'
 source+='set_marker: .ascii "SSET"\nset_record: .space 6\n';(output/(identity+'.s')).write_text(source);rows=[]
 with tempfile.TemporaryDirectory(prefix='gpldos-paramset-') as temp:
  directory=pathlib.Path(temp);(directory/'probe.s').write_text(source);subprocess.run(['as','--32','-o',str(directory/'probe.o'),str(directory/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(directory/'probe.com'),str(directory/'probe.o')],check=True);probe=(directory/'probe.com').read_bytes();b=(candidate/'build/gpldos.img').read_bytes();other=directory/'b.img';other.write_bytes(b)
  for runtime,path in [('PC DOS',ROOT/'images/pcdos2000/disk01.img'),('GPLDOS',candidate/'build/gpldos.img')]:
   before=path.read_bytes();disk=Fat12(before);disk.replace('PGET.COM',probe);disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nPGET.COM\r\n');image=directory/'a.img';image.write_bytes(disk.data)
   console=boot(image,b'PARAMETERS DONE' if runtime=='PC DOS' else b'A> ',[] if runtime=='PC DOS' else [('pget',b'PARAMETERS DONE')],floppy_writable=True,extra_image=other,command_timeout=60);pos=console.index(b'SSET')+4;set_words=struct.unpack('<3H',console[pos:pos+6]);result=Volume(image.read_bytes()).read_file('PGET.BIN');assert len(result)==4*STRIDE;assert path.read_bytes()==before and other.read_bytes()==b;(output/(identity+'-'+runtime.replace(' ','').lower()+'.bin')).write_bytes(result)
   for i in range(4):
    r=result[i*STRIDE:(i+1)*STRIDE];assert r[20:36]==r[-16:]==b'\xcc'*16;words=struct.unpack_from('<10H',r);rows.append(dict(runtime=runtime,phase='before' if i<2 else 'after',special=cases[i][1],register_words=words,buffer_hex=r[36:548].hex(),setter_words=set_words));print(runtime,i,set_words,r[36:68].hex(),flush=True)
 target.write_text(json.dumps(dict(scope='Read-only0840 state mutation onB, then default/current0860; parameter cylinder77 andSPC2. Disk bytes unchanged.',flags=args.flags,probe_sha256=hashlib.sha256(probe).hexdigest(),rows=rows),indent=2)+'\n')
if __name__=='__main__':main()

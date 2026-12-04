# SPDX-License-Identifier: GPL-3.0-only
"""Run segment-rebased recovered FORMAT wrapper under PC DOS with BIOS faults."""
from pathlib import Path
import argparse,hashlib,json,struct,subprocess,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'tests'),str(ROOT/'tools'),str(ROOT/'research/probes')]
from reference import Fat12
from boot import boot
from mkvol import blank
from absoluteedges import program
from absoluteerrors import instrument

def digest(b):return hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 media=ROOT/'images/pcdos2000/disk01.img';original=media.read_bytes();code=(ROOT/'build/pcdos-format-whole-v8/code-memory.bin').read_bytes();wrapper=code[0x3be1:0x3c19];assert wrapper[8:11]==bytes.fromhex('be980f') and wrapper[25:28]==bytes.fromhex('bb980f');(out/'wrapper.bin').write_bytes(wrapper)
 baseline=json.loads((ROOT/'build/absoluteerrors/pcdos/results.json').read_text());expected={r['injected_status']:r for r in baseline['records'] if r['packet'] and r['write']}
 report=dict(status='running',media_sha256=digest(original),source_sha256=digest((ROOT/'DOS/FORMAT.COM').read_bytes()),wrapper_sha256=digest(wrapper),rebase='Two data-segment immediate words at wrapper offsets9 and26 patched at runtime to probe CS; other wrapper bytes unchanged',records=[],limitations=['BIOS errors injected on final floppy track; not every native error or full FORMAT execution','Recovered wrapper rebased into original COM harness; full utility control flow not exercised','Stack result field zeroed because wrapper consumes the extra INT26 FLAGS word'])
 def save():(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
 save()
 try:
  for status in [4,0x10,0x20,0x80,0]:
   case=out/('%02x'%status);case.mkdir();source=program(True,True,0x2000,1)
   source=source.replace('_start:\ncld\n','_start:\ncld\nmov ax,cs\nmov word ptr [wrapper+9],ax\nmov word ptr [wrapper+26],ax\n',1)
   source=source.replace('mov cx,65535\n','mov cx,1\n',1)
   source=source.replace('stc\nint 38\n','mov bx,0x2000\npush ds\nmov ds,word ptr cs:[transfer+2]\nstc\ncall wrapper\npop ds\n',1)
   source=source.replace('pop word ptr cs:[result+4]\n','mov word ptr cs:[result+4],0\n',1)
   source=instrument(source,status)
   source+='\nwrapper:\n.incbin "'+str(out/'wrapper.bin')+'"\n.org 0x14d0\n.space 16\n'
   (case/'probe.s').write_text(source);subprocess.run(['as','--32',str(case/'probe.s'),'-o',str(case/'probe.o')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),str(case/'probe.o'),'-o',str(case/'probe.com')],check=True)
   disk=Fat12(original);disk.replace('EDGE.COM',(case/'probe.com').read_bytes());disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nEDGE.COM\r\n');disk.replace('CONFIG.SYS',b'FILES=40\r\n');image=case/'boot.img';image.write_bytes(disk.data)
   target=blank((ROOT/'build/boot.bin').read_bytes());other=case/'target.img';other.write_bytes(target)
   log=boot(image,b'EDGE DONE',extra_image=other,extra_floppy_writable=bool(status));(case/'console.log').write_bytes(log);end=log.index(b'EDGE DONE');ax,flags,unused,delta,first,second=struct.unpack('<4H2B',log[end-10:end]);at=log.index(b'ERRDATA!');extra=struct.unpack('<13H',log[at+8:at+34]);row=dict(status=status,ax=ax,flags=flags,stack_delta=delta,bios_faults=extra[0],critical_calls=extra[1],probe_sha256=digest((case/'probe.com').read_bytes()))
   assert delta==0 and flags&1 and ax==expected[status]['ax'],row
   assert extra[0]==expected[status]['bios_faults'] and extra[1]==0,row
   assert other.read_bytes()==target and image.read_bytes()==disk.data
   report['records'].append(row);save();print(row,flush=True)
  assert media.read_bytes()==original;report['status']='passed';save()
 except Exception as e:report.update(status='failed',error=repr(e));save();raise
if __name__=='__main__':main()

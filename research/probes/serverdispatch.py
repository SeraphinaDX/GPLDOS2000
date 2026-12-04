# SPDX-License-Identifier: GPL-3.0-only
"""Observe one AH5D return-dispatch selection and inventory its bounded table."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--entry-proof',type=Path);p.add_argument('--separate-ds',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 assembly='.intel_syntax noprefix\n.code16\n.global _start\n_start:\npush cs\npop ds\nmov ax,cs\nmov word ptr [packet+0x12],ax\nmov dx,offset packet\nmov ax,0x5d06\nint 0x21\nuser_return:\nmov ax,0x4c00\nint 0x21\npacket: .space 32\n'
 if a.separate_ds:
  assembly='.intel_syntax noprefix\n.code16\n.global _start\n_start:\nmov ax,cs\nadd ax,0x100\nmov ds,ax\nmov es,ax\nxor ax,ax\nmov di,0x100\nmov cx,16\ncld\nrep stosw\nmov ax,cs\nmov word ptr [0x112],ax\nmov dx,0x100\nmov ax,0x5d06\nint 0x21\nuser_return:\nmov ax,0x4c00\nint 0x21\n'
 (out/'probe.s').write_text(assembly);subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True);source=ROOT/'images/pcdos2000/disk01.img';disk=Fat12(source.read_bytes())
 for name,data in [('SERVER.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nSERVER\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);points=[dict(name=n,physical=0x60+ip,prefix_hex=b) for n,ip,b in [('before',0xa122,'e8f2ad'),('dispatcher',0x4f17,'558bec53'),('dispatch-ret',0x4f3c,'c35b5d'),('selected',0xa1d7,'1607bf2003')]]
 if a.entry_proof:
  prior=json.loads(a.entry_proof.read_text());assert prior['status']=='native AH5D selector6 return dispatch and full static table inventoried'
  prior_capture=a.entry_proof.parent/'capture';assert sha(prior_capture/'manifest.json')==prior['capture_manifest_sha256'];pm=json.loads((prior_capture/'manifest.json').read_text());pr=pm['checkpoints'][0]['registers'];pram=(prior_capture/'before/ram.bin').read_bytes();user_cs=struct.unpack_from('<H',pram,pr['ds']*16+(pr['esi']&65535)+0x12)[0];symbols={r.split()[-1]:int(r.split()[0],16)+256 for r in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(r.split())==3}
  assert sha(out/'probe.com')==sha(a.entry_proof.parent/'probe.com')
  points.extend([dict(name='helper-before',physical=0xa24d,prefix_hex='e8889f'),dict(name='helper-after',physical=0xa250,prefix_hex='8c440e'),dict(name='frame-written',physical=0xa1f4,prefix_hex='ebd6'),dict(name='user-return',physical=user_cs*16+symbols['user_return'],prefix_hex='b8004ccd21')])
 (out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured';regs=[r['registers'] for r in m['checkpoints']];ram=(out/'capture/before/ram.bin').read_bytes();code=ram[0x60:0x10060];assert code[0xa0da:0xa0de].hex()=='dea02da1' and code[0xa0de]==11;targets=list(struct.unpack_from('<11H',code,0xa0df))
 original=(ROOT/'IBMDOS.COM').read_bytes();assert code[0xa0da:0xa0f5]==original[0xa0da-0x3d60:0xa0f5-0x3d60]
 sp=regs[0]['esp'];assert [r['esp']-sp for r in regs[:4]]==[0,-2,2,4] and all(r['cs']==6 and r['ss']==regs[0]['ss'] for r in regs[:4])
 words=struct.unpack_from('<3H',ram,regs[0]['ss']*16+sp);assert words==((regs[0]['eax']&0xff00)|6,0xa0de,0xa12d)
 for name,expected in [('dispatch-ret',[0xa1d7,0xa12d]),('selected',[0xa12d])]:
  row=next(r for r in m['checkpoints'] if r['name']==name);r=row['registers'];memory=(out/'capture'/name/'ram.bin').read_bytes();assert list(struct.unpack_from('<'+'H'*len(expected),memory,r['ss']*16+r['esp']))==expected
 report=dict(status='native AH5D selector6 return dispatch and full static table inventoried',kernel_sha256=sha(ROOT/'IBMDOS.COM'),capture_manifest_sha256=sha(out/'capture/manifest.json'),table_offset=0xa0de,table_count=11,table_targets=targets,continuation_offset=0xa12d,selected_offset=0xa1d7,selector=6,limitations=['Only selector6 entry observed; stops before executing the selected handler','Other table targets are static candidates; stack/FLAGS semantics and caller return remain open'])
 if a.entry_proof:
  byname={r['name']:r['registers'] for r in m['checkpoints']};frame,user=byname['frame-written'],byname['user-return'];hb,ha=byname['helper-before'],byname['helper-after']
  assert hb['esp']==ha['esp'] and (hb['eflags']^ha['eflags'])&0xfd5==0
  for register in ('eax','ebx','ecx','edx','edi','ebp','es','ss'):assert hb[register]==ha[register]
  memory=(out/'capture/frame-written/ram.bin').read_bytes();base=frame['ds']*16+(frame['esi']&65535)
  expected={'ds':0xee,'esi':0x320,'ecx':0x78c,'edx':0x1a}
  for name,value in expected.items():assert user[name]&65535==value,(name,user)
  assert not user['eflags']&1 and user['esp']==0xfffe
  for offset,value in [(0xe,0xee),(8,0x320),(4,0x78c),(6,0x1a)]:assert struct.unpack_from('<H',memory,base+offset)[0]==value
  report.update(status='native AH5D selector6 saved-frame writes and caller return observed',entry_proof_sha256=sha(a.entry_proof),registers=regs,helper_before=hb,helper_after=ha,frame_address=base,separate_caller_ds=a.separate_ds,returned_values=expected,limitations=['One default selector6 call; other services, altered register packets and hooks remain open','Saved-frame writes observed, not full dispatcher or generated-C equivalence'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()

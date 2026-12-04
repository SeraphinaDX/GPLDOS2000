# SPDX-License-Identifier: GPL-3.0-only
"""Observe disk-backed COMMAND error table and text reads on a missing-file error."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--probe',action='store_true');p.add_argument('--return-proof',type=Path);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);source=ROOT/'images/pcdos2000/disk01.img';disk=Fat12(source.read_bytes());disk.replace('CONFIG.SYS',b'BUFFERS=15\r\n');batch=b'@ECHO OFF\r\nTYPE ZZNOFILE.ZZZ\r\n';disk.replace('AUTOEXEC.BAT',batch)
 if a.probe:
  assembly='.intel_syntax noprefix\n.code16\n.global _start\n_start:\npush cs\npop ds\nmov ax,2\nmov di,0xc71\ncld\nlcall cs:[provider]\nuser_return:\nmov ax,0x4c00\nint 0x21\nprovider: .word 0x189,0xdd5\n'
  (out/'probe.s').write_text(assembly);subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True);disk.replace('MSGREAD.COM',(out/'probe.com').read_bytes());batch=b'@ECHO OFF\r\nMSGREAD\r\n';disk.replace('AUTOEXEC.BAT',batch)
 (out/'AUTOEXEC.BAT').write_bytes(batch);image=out/'probe.img';image.write_bytes(disk.data)
 points=[dict(name=f'read{i}-{phase}',physical=0xee9f if phase=='before' else 0xeea1,prefix_hex='cd21' if phase=='before' else '720e') for i in (1,2) for phase in ('before','after')]
 if a.return_proof:
  assert a.probe
  prior=json.loads(a.return_proof.read_text());assert prior['status']=='native COMMAND disk-backed error pointer and text reads observed' and sha(out/'probe.com')==sha(a.return_proof.parent/'probe.com')
  symbols={r.split()[-1]:int(r.split()[0],16)+256 for r in subprocess.check_output(['nm','-n',str(out/'probe.o')],text=True).splitlines() if len(r.split())==3};user_cs=prior['reads'][0]['before']['ss']
  points += [dict(name='worker-return',physical=0xeec9,prefix_hex='cb'),dict(name='user-return',physical=user_cs*16+symbols['user_return'],prefix_hex='b8004ccd21')]
 (out/'checkpoints.json').write_text(json.dumps(points,indent=2)+'\n');subprocess.run([sys.executable,str(ROOT/'research/probes/capturebootstages.py'),'--output',str(out/'capture'),'--checkpoints',str(out/'checkpoints.json'),'--image',str(image)],check=True)
 m=json.loads((out/'capture/manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured';original=(ROOT/'COMMAND.COM').read_bytes();results=[]
 for index,file_offset in [(1,0xc73-0x100),(2,0xa45-0x100)]:
  before,after=[r['registers'] for r in m['checkpoints'][(index-1)*2:index*2]];assert before['cs']==after['cs']==0xdd5 and before['ecx']==0x40 and before['edx']==0x4b4 and before['eax']>>8&255==0x3f;assert after['eax']&65535==64 and not after['eflags']&1 and before['esp']==after['esp']
  memory=(out/f'capture/read{index}-after/ram.bin').read_bytes();offset=after['ds']*16+0x4b4;buffer=memory[offset:offset+64];assert buffer==original[file_offset:file_offset+64]
  results.append(dict(index=index,file_offset=file_offset,before=before,after=after,buffer_hex=buffer.hex()))
 assert struct.unpack_from('<H',bytes.fromhex(results[0]['buffer_hex']))[0]==0xa45
 payload=bytes.fromhex(results[1]['buffer_hex']);assert payload[0]==14 and payload[1:15]==b'File not found'
 report=dict(status='native COMMAND disk-backed error pointer and text reads observed',source_sha256=sha(ROOT/'COMMAND.COM'),capture_manifest_sha256=sha(out/'capture/manifest.json'),command='authored resident lookup gateway caller' if a.probe else 'TYPE ZZNOFILE.ZZZ',message_number=2,reads=results,limitations=['One selected message and two64-byte reads; open/seek failures, removed COMMAND and alternate paths remain open','Message retrieval observed; full formatting and final console output equivalence not established'])
 if a.return_proof:
  ret,user=[row['registers'] for row in m['checkpoints'][4:]];assert user['esp']==0xfffe==ret['esp']+4 and user['ss']==ret['ss']==user_cs and user['ds']==user_cs and user['es']==0xdd5 and user['edi']==0x4b4 and user['eax']&65535==2 and not user['eflags']&1
  memory=(out/'capture/user-return/ram.bin').read_bytes();address=user['es']*16+user['edi'];assert memory[address:address+15]==bytes([14])+b'File not found'
  report.update(status='native disk-backed message query and far return observed',worker_return=ret,user_return=user,return_proof_sha256=sha(a.return_proof),limitations=['One direct internal gateway query; this is not a proof that TYPE uses this path','Message2 only; alternate IDs, zero indices, removed COMMAND, open/seek/read failures and formatting remain open'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()

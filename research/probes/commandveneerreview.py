# SPDX-License-Identifier: GPL-3.0-only
"""Verify native installation and execution of the relocated INT2F veneer."""
import argparse,hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--capture',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();m=json.loads((a.capture/'manifest.json').read_text());assert m['status']=='all declared boot checkpoints captured' and m['command_sha256']==sha(ROOT/'COMMAND.COM');rows={r['name']:r for r in m['checkpoints']};memory={}
 for name,row in rows.items():
  path=a.capture/name/'ram.bin';b=path.read_bytes();assert sha(path)==row['ram_sha256'];prefix=bytes.fromhex(row['prefix_hex']);assert b[row['physical']:row['physical']+len(prefix)]==prefix;memory[name]=b
 probe,install,after,veneer,target=[rows[k]['registers'] for k in ('probe-return','install-before','installed','veneer','target')];assert probe['eax']==0x5500;assert (install['eax'],install['ds'],install['edx'])==(0x252f,0xdd6,0x1b4)
 assert struct.unpack_from('<HH',memory['installed'],0xbc)==(0x1b4,0xdd6);assert memory['installed'][0xdd50+0x1c4:0xdd50+0x1c9]==bytes.fromhex('ea3501d50d');assert memory['installed'][0xdd50+0x2768]==1
 assert (veneer['cs'],veneer['eip'])==(0xdd6,0x1b4) and (target['cs'],target['eip'])==(0xdd5,0x135)
 for key in veneer:
  if key not in ('cs','eip'):assert veneer[key]==target[key]
 assert memory['veneer']==memory['target']
 export=ROOT/'build/pcdos-command-entry-candidates-v1';proof=json.loads((export/'manifest.json').read_text());assert proof['source_sha256']==sha(ROOT/'COMMAND.COM');assert sha(export/'runtime/resident.bin')==proof['runtime_image_sha256']
 report=dict(status='native INT2F veneer installation and alias far jump verified',source_sha256=sha(ROOT/'COMMAND.COM'),capture_manifest_path=str((a.capture/'manifest.json').relative_to(ROOT)),capture_manifest_sha256=sha(a.capture/'manifest.json'),entry_export_path=str(export.relative_to(ROOT)),entry_export_sha256=sha(export/'manifest.json'),start_offset=0x1c4,end_offset_exclusive=0x1c9,bytes=5,runtime_target=[0xdd5,0x135],installed_vector=[0xdd6,0x1b4],observed_multiplex_ax=veneer['eax'],registers={k:rows[k]['registers'] for k in rows},limitations=['One primary-shell profile; startup probe returned AX5500 unchanged','Jump preserves observed register/stack/flags state; downstream interrupt handler equivalence remains open','Unreferenced1DB2/1DEC candidates are excluded'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()

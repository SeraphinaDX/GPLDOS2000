# SPDX-License-Identifier: GPL-3.0-only
"""Bind provisional FORMAT gap classifications to current image and references."""
from pathlib import Path
import argparse,csv,hashlib,json
ROOT=Path(__file__).resolve().parents[2]
def sha(b):return hashlib.sha256(b).hexdigest()
def physical(address):
 s,o=address.split(':');return int(s,16)*16+int(o,16)
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(exist_ok=False)
 current=ROOT/'build/pcdos-format-whole-v8';code=(current/'code-memory.bin').read_bytes();chain=(ROOT/'build/pcdos-format-inner-independent-v2/decoded-relocated.bin').read_bytes();assert chain[0x2630:]==code
 refs=list(csv.DictReader((current/'references/gap-references.csv').open()));scalars=list(csv.DictReader((current/'references/scalar-candidates.csv').open()));messages=json.loads((ROOT/'build/pcdos-format-whole-v3/message-tables/messages.json').read_text());tables={int(t['cs_start'],16):t for t in messages['tables']}
 special={0x1ae8:('SYSPARSE mutable scratch','supported by CS writes; detailed field map open'),0x2039:('NOP padding','single 90h byte'),0x425f:('reserved system-file startup stub and message','separately decompiled; surrounding copied-memory dependencies open'),0x58a9:('MIRROR resource strings and state','mixed region; per-field classification open'),0x5ffa:('MIRROR filenames and state','mixed region; per-field classification open'),0x6a12:('drive path template','literal x:\\ and NUL'),0x79f9:('COM/EXE search result class','79FA searches with DOS4E/4F;7A62 compares DS219D .COM and DS21A2 .EXE, returning8 or4'),0x7ad8:('RET bytes at candidate image end','padding inference; reachability audit open')}
 records=[]
 for row in csv.DictReader((current/'analysis/unclassified-ranges.csv').open()):
  start=physical(row['start'])-0x11f30;end=physical(row['end'])-0x11f30+1;data=code[start:end];assert len(data)==int(row['bytes'])
  incoming=[r for r in refs if start<=physical(r['target'])-0x11f30<end];heuristic=[r for r in scalars if start<=physical(r['candidate_target'])-0x11f30<end]
  if start in tables:
   t=tables[start];assert t['bytes']==len(data) and t['all_bytes_accounted_for'];assert data==(ROOT/('build/pcdos-format-whole-v3/message-tables/%04x.bin'%start)).read_bytes();kind='validated message table';basis='%d parsed messages; byte accounting validated by formatmessages.py'%t['count']
  elif start in special:kind,basis=special[start]
  else:
   assert not any(data),('unreviewed nonzero range',hex(start));kind='zero-filled region';basis='all bytes zero; padding versus runtime storage remains unresolved'
  records.append(dict(cs_start='%04x'%start,cs_end_exclusive='%04x'%end,bytes=len(data),sha256=sha(data),classification=kind,basis=basis,references=incoming,scalar_candidates=heuristic,scalar_candidates_are_heuristic=True))
 assert sum(r['bytes'] for r in records)==6989
 report=dict(status='provisional classifications bound to current independently decoded image',code_sha256=sha(code),classified_inventory_bytes=6989,message_table_bytes=sum(t['bytes'] for t in tables.values()),ranges=records,limitations=['Inventory classification does not prove absence of executable targets','Zero-filled and mixed resource ranges require field/reachability review','Scalar matches are hypotheses, not references or executable edges','Function-body bytes still require semantic and ABI review'])
 (a.output/'ledger.json').write_text(json.dumps(report,indent=2)+'\n');print(len(records),'ranges;',sum(len(r['references']) for r in records),'direct references;',report['message_table_bytes'],'message bytes')
if __name__=='__main__':main()

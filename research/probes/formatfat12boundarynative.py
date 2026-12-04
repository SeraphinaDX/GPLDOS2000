# SPDX-License-Identifier: GPL-3.0-only
"""Native FORMAT controls adjacent to the FAT12 cluster1365 cache boundary."""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--maxima',type=int,nargs='+',default=[1364,1366]);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);src=ROOT/'build/fixed-fat12-v5-validation/3m-spc2-input.img';original=src.read_bytes();records=[]
 (out/'analysis-script.py').write_bytes(Path(__file__).read_bytes())
 for maximum in a.maxima:
  case=out/str(maximum);case.mkdir();b=bytearray(original);total=51+(maximum-1)*2;struct.pack_into('<H',b,63*512+19,total);struct.pack_into('<I',b,63*512+32,0);struct.pack_into('<I',b,446+12,total)
  last=63+total-1;cyl=last//1008;head=last%1008//63;sector=last%63+1;b[451:454]=bytes([head,sector|((cyl>>2)&0xc0),cyl&255]);image=case/'input.img';image.write_bytes(b)
  subprocess.run([sys.executable,str(ROOT/'research/probes/formatlogicallabelreference.py'),'--input',str(image),'--output',str(case/'native'),'--tail',' C: /Q /AUTOTEST','--exec-fcbs','--timeout','30'],check=True,cwd=ROOT)
  native=json.loads((case/'native/manifest.json').read_text());assert native['exit_words'][-1]==0
  after=(case/'native/logical-formatted.img').read_bytes();positions=[pos for pos in range(63*512+4,len(after),512) if after[pos:pos+21]==b'AMSESLIFVASRORIMESAEP'];assert len(positions)==1
  observed=((positions[0]//512-63)-51)//2+2
  subprocess.run([sys.executable,str(ROOT/'research/probes/formatunformatmap.py'),'--input',str(image),'--capture',str(case/'native/logical-formatted.img'),'--output',str(case/'map'),'--control-cluster',str(observed)],check=True,cwd=ROOT)
  m=json.loads((case/'map/map.json').read_text());assert m['control_cluster']==observed and len(m['entries'])==42
  records.append(dict(maximum_cluster=maximum,observed_control_cluster=m['control_cluster'],first_free_prediction_matches=m['first_free_prediction_matches'],free_tail_clusters_skipped=m['free_tail_clusters_skipped'],exit_status=0,input_sha256=hashlib.sha256(b).hexdigest(),output_sha256=native['output_sha256'],map_entries=42,exact_saved_sectors=m['exact_sector_count'],parsed_exec_fcbs=True))
 report=dict(status='selected native FAT12 boundary layouts verified',source=str(src),source_sha256=hashlib.sha256(original).hexdigest(),cases=records,comparison='Observed control locations retained separately from first-free predictions',limitations=['Native memory not captured; boundary-byte causation not established','Selected layouts and one emulator configuration','Fixtures differ in partition/BPB total length and end CHS'])
 (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS: native control locations and maps verified',flush=True)
if __name__=='__main__':main()

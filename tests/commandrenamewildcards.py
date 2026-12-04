# SPDX-License-Identifier: GPL-3.0-only
"""Compare wildcard streams and payload-identified mutation outcomes."""
import argparse,hashlib,json
from pathlib import Path
from boot import ROOT

def main():
 p=argparse.ArgumentParser();p.add_argument('--actual',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 reference=ROOT/'build/command-rename-wildcards-v1-reference.json'
 expected=json.loads(reference.read_text());actual=json.loads(a.actual.read_text())
 for x,y in zip(expected['cases'],actual['cases'],strict=True):
  for key in ['name','body','output_hex','stderr_hex','exec_status']:
   assert x[key]==y[key],(x['name'],key,x[key],y[key])
 assert expected['disk_observations']==actual['disk_observations'],'fixture names/attributes/content/metadata differ'
 a.output.write_text(json.dumps(dict(status='passed',cases=len(expected['cases']),
  runtime=actual['runtime'],evidence_sha256={str(n):hashlib.sha256(n.read_bytes()).hexdigest() for n in [reference,a.actual]},
  checks=['exact stdout/stderr/status','payload identity and destination names','attributes and metadata',
          'per-run assertions preserve directory location and starting cluster','FAT mirrors'],
  limitations=expected['limitations']),indent=2)+'\n')
 print('PASS:16 wildcard/attribute cases and recorded mutations')
if __name__=='__main__':main()

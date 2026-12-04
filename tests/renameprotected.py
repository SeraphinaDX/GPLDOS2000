# SPDX-License-Identifier: GPL-3.0-only
"""Check protected rename contracts against paired native observations."""
import argparse,hashlib,json
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('--observations',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 data=a.observations.read_bytes();rows=json.loads(data)['rows'];differences=[]
 assert len(rows)==8
 for expected,actual in zip(rows[::2],rows[1::2],strict=True):
  for key in ['api','retry','probe_sha256']:assert expected[key]==actual[key]
  assert expected.get('primed',False)==actual.get('primed',False)
  assert expected['runtime']=='PC DOS' and actual['runtime']=='GPL-DOS'
  def contract(row):
   words=row['words']
   result=words[0] if row['api']=='AH56' else words[0]&255
   return dict(result=result,carry=words[1]&1 if row['api']=='AH56' else None,
       callbacks_before=words[2],callbacks_total=words[5],extended_error=words[6],
       critical_ax_di=row['critical_ax_di'])
  if contract(expected)!=contract(actual):
   differences.append(dict(api=expected['api'],retry=expected['retry'],
       expected=contract(expected),actual=contract(actual)))
 report=dict(status='failed' if differences else 'passed',cases=4,
     observations_sha256=hashlib.sha256(data).hexdigest(),differences=differences,
     limitations=['Protected B: only; fixed Fail/Retry-Fail policy',
                  'Probe stops before process termination and cleanup',
                  'FCB carry and high AX retained as raw evidence but not asserted'])
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
 if differences:raise SystemExit(1)
if __name__=='__main__':main()

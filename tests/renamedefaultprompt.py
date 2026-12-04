# SPDX-License-Identifier: GPL-3.0-only
"""Compare protected-rename API output and visible keyboard prompt sequence."""
import argparse,hashlib,json
from pathlib import Path

def prompt_sequence(row):
 result=[]
 for screen in row['screens']:
  lines=screen.splitlines()
  start=next(i for i,line in enumerate(lines) if 'writing drive B' in line)
  result.append('\n'.join(lines[start:]).rstrip())
 return result

def main():
 p=argparse.ArgumentParser();p.add_argument('--observations',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 data=a.observations.read_bytes();rows=json.loads(data)['rows'];assert len(rows)==16
 for x,y in zip(rows[::2],rows[1::2],strict=True):
  for key in ['api','choices','probe_sha256','words']:assert x[key]==y[key],(x['api'],x['choices'],key)
  assert prompt_sequence(x)==prompt_sequence(y),(x['api'],x['choices'],prompt_sequence(x),prompt_sequence(y))
 a.output.write_text(json.dumps(dict(status='passed',cases=8,
  observations_sha256=hashlib.sha256(data).hexdigest(),checks=['all captured API words',
   'error text, options, reply echo and invalid-input reprompt','final visible prompt region',
   'probe verifies both disks unchanged'],limitations=['UI text region compared; startup rows and absolute screen position excluded',
   'B: write-protect with F/RF/XF/IF only; no Abort, audio or other error UI coverage']),indent=2)+'\n')
 print('PASS:eight default rename prompt sequences and API results')
if __name__=='__main__':main()

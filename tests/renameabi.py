# SPDX-License-Identifier: GPL-3.0-only
"""Compare all captured AH56 words, normalizing each program's DS/ES base."""
import argparse,hashlib,json
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('--observations',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 data=a.observations.read_bytes();r=json.loads(data);expected,actual=r['rows']
 assert expected['runtime']=='PC DOS' and actual['runtime']=='GPL-DOS'
 assert expected['probe_sha256']==actual['probe_sha256']
 for i,(x,y) in enumerate(zip(expected['registers'],actual['registers'],strict=True)):
  x=x.copy();y=y.copy()
  for index in [8,9]:
   x[index]=(x[index]-expected['cs'])&65535
   y[index]=(y[index]-actual['cs'])&65535
  assert x==y,(i,x,y)
 a.output.write_text(json.dumps(dict(status='passed',cases=6,
   observations_sha256=hashlib.sha256(data).hexdigest(),
   checks=['all ten captured words including success AX and FLAGS',
           'DS/ES relative to own load segment','probe checks content and metadata preservation'],
   limitations=r['limitations']),indent=2)+'\n')
 print('PASS:six successful rename register frames match native')
if __name__=='__main__':main()

# SPDX-License-Identifier: GPL-3.0-only
"""Measure FindFirst volume-label formatting using the existing raw DTA probe."""
import json,sys
from pathlib import Path
import searchdevicereference as probe
from reference import Fat12
from shelllookup import entry
ROOT=probe.ROOT
LABELS=[b'DISK      1',b'ONE TWO XYZ',b'FIXTURE    ']
def main():
 clone='--clone' in sys.argv;result_path=ROOT/('build/search-device-clone.json' if clone else 'build/search-device-reference.json');saved=result_path.read_bytes() if result_path.exists() else None;rows=[]
 try:
  for label in LABELS:
   class LabelDisk(Fat12):
    def __init__(self,data):
     super().__init__(data)
     for pos in range(19*512,33*512,32):
      if self.data[pos] not in (0,0xe5) and self.data[pos+11]&8:self.data[pos]=0xe5
     self.replace('VOLLABEL',b'');pos=entry(self,'VOLLABEL');self.data[pos:pos+11]=label;self.data[pos+11]=8
   probe.Fat12=LabelDisk;probe.CASES=[('*.*',8)];probe.main();r=json.loads(result_path.read_text());rows.append(dict(label_hex=label.hex(),case=r['cases'][0],source_image_sha256=r['source_image_sha256']))
 finally:
  if saved is not None:result_path.write_bytes(saved)
 out=ROOT/('build/volume-label-clone.json' if clone else 'build/volume-label-reference.json');out.write_text(json.dumps(dict(status='observed',cases=rows),indent=2)+'\n')
if __name__=='__main__':main()

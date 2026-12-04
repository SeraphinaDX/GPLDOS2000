# SPDX-License-Identifier: GPL-3.0-only
"""Compare critical Abort cleanup and post-abort rename contracts."""
import argparse,hashlib,json
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('--observations',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 raw=a.observations.read_bytes();rows=json.loads(raw)['rows'];assert len(rows)==4
 for x,y in zip(rows[::2],rows[1::2],strict=True):
  for key in ['api','parent_sha256','child_sha256','followup','writable_parent','memory','default_prompt']:
   assert x.get(key)==y.get(key),key
  assert x['words'][:6]==y['words'][:6],(x['api'],'termination/vector/state/next EXEC')
  for row in [x,y]:assert row['words'][6]==row['words'][7],(row['runtime'],'SFT leak')
  if x['followup']:
   assert x['words'][9]==y['words'][9],(x['api'],'follow-up carry')
   assert x['words'][8]==y['words'][8],(x['api'],'follow-up AX')
   assert x['follow_name']==y['follow_name'],(x['api'],'follow-up mutation')
  if x.get('memory',False):
   base=10 if x['followup'] else 8
   for row in [x,y]:
    assert row['words'][base:base+2]==row['words'][base+2:base+4],(row['runtime'],row['api'],'MCB free-space leak')
  if x.get('default_prompt',False):
   from renamedefaultprompt import prompt_sequence
   assert prompt_sequence(x)==prompt_sequence(y),(x['api'],'default Abort UI')
 a.output.write_text(json.dumps(dict(status='passed',cases=2,
   observations_sha256=hashlib.sha256(raw).hexdigest(),checks=['Abort status and one-shot retrieval',
   'INT24 vector restored','critical/InDOS clear','SFT count restored','subsequent EXEC',
   'follow-up carry/error and measured disk mutation']+
   (['MCB total free paragraphs and largest block restored'] if rows[0].get('memory',False) else [])+
   (['default Abort keyboard prompt and final echo'] if rows[0].get('default_prompt',False) else []),
   limitations=([] if rows[0].get('default_prompt',False) else ['No default keyboard prompt'])+
   ([] if rows[0].get('memory',False) else ['No MCB leak accounting'])),indent=2)+'\n')
 print('PASS: protected rename Abort and follow-up cleanup')
if __name__=='__main__':main()

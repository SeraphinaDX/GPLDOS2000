# SPDX-License-Identifier: GPL-3.0-only
"""Compile research-only caller pseudocode against a controlled write contract."""
from pathlib import Path
import argparse,hashlib,json,subprocess
ROOT=Path(__file__).resolve().parents[2]
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--modeled-wrapper',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 src=ROOT/('build/pcdos-format-carry-prototype-v%d/3523.c'%(4 if a.modeled_wrapper else 3));export=src.read_text();assert 'buffer_segment_DS' not in export and 'sector_DX = sector_DX + 1;' in export
 prefix=r'''/* Vendor pseudocode replay: research only; never include in GPL-DOS distribution. */
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#define __cdecl16near
 typedef uint16_t word;
 typedef uint16_t uint;
 typedef uint32_t ulong;
static uint16_t DAT_0f98_0ebb=10,DAT_0f98_0ec3=1,DAT_0f98_1171=3,DAT_0f98_15d2;
static uint8_t DAT_0f98_0ebd=2,DAT_0f98_131c=2;
static uint32_t DAT_0f98_1102=0x20008000;
static unsigned calls,fail_at;
static bool FUN_11f3_3be1(uint8_t drive,word buffer,word count,word sector,word segment){
 ++calls;
 if(drive!=2 || buffer!=0x8000 || count!=1 || sector!=11+calls || segment!=0x2000 || DAT_0f98_15d2!=0)abort();
 return calls==fail_at;
}
'''
 if a.modeled_wrapper:
  begin=prefix.index('static bool FUN_11f3_3be1(')
  prefix=prefix[:begin]+r'''
typedef uint8_t byte;
static word DAT_0f98_15d0,DAT_0f98_15d4,DAT_0f98_15d6,DAT_0f98_15d8;
static void swi(unsigned vector){if(vector!=0x26)abort();}
static bool DOS_INT26_CONTRACT(byte drive,word packet,word extended,word segment){
 ++calls;
 if(drive!=2 || packet!=0x15d0 || extended!=0xffff || segment!=0xf98 ||
    DAT_0f98_15d0!=11+calls || DAT_0f98_15d4!=1 || DAT_0f98_15d6!=0x8000 ||
    DAT_0f98_15d8!=0x2000 || DAT_0f98_15d2!=0)abort();
 return calls==fail_at;
}
'''
  export=(src.parent/'3be1.c').read_text()+export
 suffix=r'''
int main(void){
 for(fail_at=0;fail_at<=2;++fail_at){
  calls=0;bool carry=FUN_11f3_3523();
  if(calls!=(fail_at?fail_at:3) || carry!=(fail_at!=0))return 1;
  printf("fail_at=%u calls=%u carry=%u\n",fail_at,calls,(unsigned)carry);
 }
 return 0;
}
'''
 (out/'replay.c').write_text(prefix+export+suffix);subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',str(out/'replay.c'),'-o',str(out/'replay')],check=True)
 result=subprocess.run([str(out/'replay')],capture_output=True,text=True);(out/'console.log').write_text(result.stdout+result.stderr);result.check_returncode()
 report=dict(status='passed',modeled_wrapper=a.modeled_wrapper,export_sha256=hashlib.sha256(export.encode()).hexdigest(),harness_sha256=hashlib.sha256((out/'replay.c').read_bytes()).hexdigest(),compiler=subprocess.check_output(['cc','--version'],text=True).splitlines()[0],runtime_oracle='build/pcdos-format-carry-runtime-v3/validation.json',cases=3,limitations=['Controlled external CF contract supplied by harness; no native DOS provider executed','Host integers differ from16-bit target; three bounded cases do not prove arithmetic equivalence for all inputs','AX error output remains outside this CF model','Research-only recovered vendor C; not GPL-DOS implementation'])
 (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(result.stdout,end='')
if __name__=='__main__':main()

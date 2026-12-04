# SPDX-License-Identifier: GPL-3.0-only
"""Check that repeated called-batch FOR contexts release DOS memory."""
import argparse,json,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'research/probes'))
from commandmatrix import run

SOURCE='''.intel_syntax noprefix
.code16
.global _start
_start:
cli
mov sp,0x1000
sti
mov bx,0x100
mov ah,0x4a
int 0x21
jc fail
mov bx,0xffff
mov ah,0x48
int 0x21
jnc fail
cmp ax,8
jne fail
mov word ptr [result],bx
mov dx,offset result
mov bx,1
mov cx,2
mov ah,0x40
int 0x21
jc fail
cmp ax,2
jne fail
mov ax,0x4c00
int 0x21
fail:
mov ax,0x4c01
int 0x21
result: .word 0
'''

def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    with tempfile.TemporaryDirectory(prefix='for-lifecycle-') as t:
        w=Path(t);(w/'p.s').write_text(SOURCE)
        subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
        data=(w/'p.com').read_bytes()
    files={'MEMSIZE.COM':data,'FLC.BAT':b'@ECHO OFF\r\nFOR %%j IN (1 2) DO REM %%j\r\n'}
    cases=[dict(name='for-context-release',body='@ECHO OFF\r\nMEMSIZE.COM\r\nFOR %%i IN (a b c d e f g h) DO CALL FLC\r\nMEMSIZE.COM')]
    report=run(cases,'for-lifecycle-v1',clone=True,runtime='GPL-DOS',files=files,
        target_path=a.package/'COMMAND.COM',image_path=a.package/'gpldos-boot.img',capture_stderr=True)
    c=report['cases'][0];raw=bytes.fromhex(c['output_hex'])
    assert len(raw)==4 and raw[:2]==raw[2:] and int.from_bytes(raw[:2],'little')>0,c
    assert c['exec_status']==0 and not c['stderr_hex'],c
    a.output.write_text(json.dumps(dict(status='passed',free_block_paragraphs=int.from_bytes(raw[:2],'little'),
        calls=8,evidence='build/command-for-lifecycle-v1-clone-gpldos.json',
        limitations=['Largest free block equality only; full MCB ownership/layout and low-memory failure behavior unverified']),indent=2)+'\n')
    print('PASS repeated FOR/CALL context memory release')

if __name__=='__main__':main()

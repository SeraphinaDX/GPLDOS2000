# SPDX-License-Identifier: GPL-3.0-only
"""Exercise original copied delay code with independent caller DS and flag inputs."""
import argparse,hashlib,json,shutil,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12
from boot import boot

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);proof=ROOT/'build/pcdos-template-copy-v1/manifest.json';copy=json.loads(proof.read_text());assert copy['status']=='native initialization template copy byte-verified' and copy['kernel_sha256']==sha(ROOT/'IBMDOS.COM');segment=copy['destination_segment'];assert (proof.parent/'template.bin').read_bytes()[0x120d:0x1216].hex()=='518b0e1000e2fe59cb'
 cases=[(count,cf,zf,df) for count in (0,1,2,0xffff) for cf in (0,1) for zf in (0,1) for df in (0,1)]
 asm=['.intel_syntax noprefix','.code16','.global _start','_start:','cli','push cs','pop ss','mov sp,0x1ffe','sti','push cs','pop ds','push cs','pop es','mov bx,0x200','mov ah,0x4a','int 0x21','jc failed','mov bx,0x20','mov ah,0x48','int 0x21','jc failed','mov word ptr [data_segment],ax','mov ds,ax','push cs','pop es','mov word ptr cs:[initial_sp],sp','mov ax,cs','mov word ptr cs:[image_segment],ax']
 for i,(count,cf,zf,df) in enumerate(cases):
  asm += [f'mov word ptr [0x10],{count}','mov ax,1','cmp ax,ax' if zf else 'or ax,ax','stc' if cf else 'clc','std' if df else 'cld','mov ax,0x5151','mov bx,0x2222','mov cx,0x3131','mov dx,0x6060','mov si,0x7171','mov di,0x4242','mov bp,0x8181','pushf',f'pop word ptr cs:[records+{i*26+22}]','lcall cs:[delay_ptr]']
  for j,reg in enumerate(('es','di','cx','ax','bx','dx','si','bp','ds')):asm += [f'mov word ptr cs:[records+{i*26+j*2}],{reg}']
  asm += ['pushf','pop ax',f'mov word ptr cs:[records+{i*26+18}],ax',f'mov word ptr cs:[records+{i*26+20}],sp','mov ax,word ptr [0x10]',f'mov word ptr cs:[records+{i*26+24}],ax']
 total=13+len(cases)*26+7
 asm += ['push cs','pop ds','cld','mov si,offset marker',f'mov cx,{total}','emit:','lodsb','out 0xe9,al','loop emit','cli','halt:','hlt','jmp halt','failed:','mov al,0x21','out 0xe9,al','jmp halt',f'delay_ptr: .word 0x120d,{segment}','marker: .ascii "DELAY!!"','initial_sp: .word 0','data_segment: .word 0','image_segment: .word 0',f'records: .space {len(cases)*26}','footer: .ascii "DLYDONE"']
 (out/'probe.s').write_text('\n'.join(asm)+'\n');shutil.copyfile(Path(__file__),out/'probe-builder.py');subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True);assert (out/'probe.com').stat().st_size<0x1d00
 source=ROOT/'images/pcdos2000/disk01.img';disk=Fat12(source.read_bytes())
 for name,data in [('DELAY.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nDELAY\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);console=boot(image,b'DLYDONE',startup_timeout=25,floppy_writable=True);(out/'native-console.bin').write_bytes(console);start=console.index(b'DELAY!!');payload=console[start:start+total];assert len(payload)==total and payload[-7:]==b'DLYDONE';sp,ds,cs=struct.unpack_from('<3H',payload,7);assert sp==0x1ffe and ds!=segment and ds!=cs
 results=[]
 for i,(count,cf,zf,df) in enumerate(cases):
  words=struct.unpack_from('<13H',payload,13+i*26);expected=(cs,0x4242,0x3131,0x5151,0x2222,0x6060,0x7171,0x8181,ds);assert words[:9]==expected and words[10]==sp and words[12]==count
  after,before=words[9],words[11];assert after&0xfd5==before&0xfd5;assert (before&1,(before>>6)&1,(before>>10)&1)==(cf,zf,df)
  results.append(dict(count=count,input_carry=cf,input_zero=zf,input_direction=df,registers=list(words[:9]),returned_flags=after,initial_flags=before,sp=words[10],count_after=words[12]))
 report=dict(status='32 native embedded delay register/flags/stack cases passed',kernel_sha256=sha(ROOT/'IBMDOS.COM'),copy_proof_sha256=sha(proof),probe_sha256=sha(out/'probe.com'),console_sha256=sha(out/'native-console.bin'),code_segment=segment,caller_code_segment=cs,caller_data_segment=ds,initial_sp=sp,checked_flag_mask=0xfd5,cases=results,limitations=['Calls original embedded code with a controlled caller; patched-host integration remains unverified','Zero-count completion observed; exact iteration count and wall-clock/CPU timing not measured','One boot profile and four count values; faults and interrupt reentrancy remain open'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()

# SPDX-License-Identifier: GPL-3.0-only
"""Native selector13 byte-domain oracle with returned FLAGS and caller SP."""
import argparse,hashlib,json,shutil,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from reference import Fat12
from boot import boot

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False)
 asm=['.intel_syntax noprefix','.code16','.global _start','_start:','push cs','pop ds','mov word ptr [initial_sp],sp','mov di,offset records']
 for direction in (0,1):
  asm += ['mov bx,0','mov cx,256',f'next_{direction}:','mov ax,bx','push ax','mov ax,0x1213','std' if direction else 'cld','int 0x2f','mov word ptr [di],ax','pushf','pop dx','mov word ptr [di+2],dx','pop ax','mov word ptr [di+4],ax','mov word ptr [di+6],sp','add di,8','inc bx',f'loop next_{direction}']
 asm += ['cld','mov si,offset marker','mov cx,4112','emit:','lodsb','out 0xe9,al','loop emit','cli','halt:','hlt','jmp halt','marker: .ascii "UPCASE!"','initial_sp: .word 0','records: .space 4096','footer: .ascii "UPDONE!"']
 (out/'probe.s').write_text('\n'.join(asm)+'\n');shutil.copyfile(Path(__file__),out/'probe-builder.py');subprocess.run(['as','--32','-o',str(out/'probe.o'),str(out/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(out/'probe.com'),str(out/'probe.o')],check=True)
 source=ROOT/'images/pcdos2000/disk01.img';disk=Fat12(source.read_bytes())
 for name,data in [('UPCASE.COM',(out/'probe.com').read_bytes()),('CONFIG.SYS',b'BUFFERS=15\r\n'),('AUTOEXEC.BAT',b'@ECHO OFF\r\nUPCASE\r\n')]:disk.replace(name,data)
 image=out/'probe.img';image.write_bytes(disk.data);console=boot(image,b'UPDONE!',startup_timeout=25,floppy_writable=True);(out/'native-console.bin').write_bytes(console);start=console.index(b'UPCASE!');data=console[start:start+4112];assert len(data)==4112 and data[-7:]==b'UPDONE!';initial=struct.unpack_from('<H',data,7)[0];assert initial==0xfffe
 capture=ROOT/'build/pcdos-multiplex-stack-v4/capture';m=json.loads((capture/'manifest.json').read_text());row=m['checkpoints'][0];memory=capture/row['name']/'ram.bin';assert sha(memory)==row['ram_sha256'];ram=memory.read_bytes();ds=struct.unpack_from('<H',ram,0x60+0x3d67)[0];upper=ram[ds*16+0xb31:ds*16+0xbb1];classes=ram[0x60+0x8bb4:0x60+0x8bb4+63];assert len(upper)==128 and len(classes)==63
 cases=[]
 for i in range(512):
  value=i%256;direction=i//256;actual,flags,arg,sp=struct.unpack_from('<4H',data,9+i*8);expected=value-32 if 0x61<=value<=0x7a else upper[value-128] if value>=128 else value
  category=15 if expected>=0x7e else (classes[expected//2]>>(4 if expected&1 else 0))&15;zero=int(not(category&1));mask=0xcc5;wanted=(direction<<10)|(zero<<6)|(zero<<2)
  cases.append(dict(input=value,direction=direction,returned_ax=actual,flags=flags,argument=arg,sp=sp,expected_ax=expected,expected_zero=zero))
  assert actual==expected and arg==value and sp==initial,(i,cases[-1])
  assert flags&mask==wanted,(i,hex(flags),hex(wanted),category)
 report=dict(status='all512 native selector13 byte/direction cases matched table-derived output flags and SP',kernel_sha256=sha(ROOT/'IBMDOS.COM'),source_image_sha256=sha(source),probe_sha256=sha(out/'probe.com'),console_sha256=sha(out/'native-console.bin'),table_capture_manifest_sha256=sha(capture/'manifest.json'),table_ram_sha256=sha(memory),uppercase_table_hex=upper.hex(),classification_table_hex=classes.hex(),checked_flag_mask=0xcc5,cases=cases,limitations=['One default boot/country/codepage profile; DBCS and alternate country tables unverified','CF/PF/ZF/SF/OF/DF checked; AF/IF/TF and all other registers not claimed','Native observations and table-derived oracle do not establish generated C equivalence'])
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'])
if __name__=='__main__':main()

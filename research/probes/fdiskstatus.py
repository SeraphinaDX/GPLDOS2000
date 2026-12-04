# SPDX-License-Identifier: GPL-3.0-only
"""Capture unmodified FDISK/STATUS and VGA text on disposable layouts."""
import pathlib,sys,tempfile,subprocess,struct,json,hashlib,argparse,re
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research/probes'));sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'tools'))
from formatarguments import launcher
from reference import Fat12
from voldata import Volume
from mkvol import blank
from fcbdeletes import partitioned
from boot import boot
from logicalparts import disk_image as logical_image
SCREEN='''push ds
mov ax,0xb800
mov ds,ax
push cs
pop es
xor si,si
mov di,offset screen
mov cx,2000
screen_copy:
lodsw
stosb
loop screen_copy
pop ds
mov dx,offset screen_name
xor cx,cx
mov ah,0x3c
int 0x21
jc fail
mov bx,ax
mov dx,offset screen
mov cx,2000
mov ah,0x40
int 0x21
jc fail
cmp ax,2000
jne fail
mov ah,0x3e
int 0x21
jc fail
'''
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--clone',action='store_true');parser.add_argument('--extended',action='store_true');parser.add_argument('--utility',type=pathlib.Path);parser.add_argument('--output',type=pathlib.Path);parser.add_argument('--malformed',choices=['cycle','outside']);parser.add_argument('--disk-image',type=pathlib.Path);args=parser.parse_args()
 assert not args.disk_image or (not args.extended and not args.malformed)
 assert args.malformed is None or (args.clone and args.extended)
 output=(args.output or ROOT/(('build/fdisk-status-clone' if args.clone else 'build/fdisk-status-reference')+('-extended' if args.extended else ''))).resolve();assert not output.exists();output.mkdir();utility=(args.utility or ROOT/('build/fdisk-prototype/FDISK.EXE' if args.clone else 'DOS/FDISK.COM')).resolve();original_utility=utility.read_bytes();media=ROOT/'images/pcdos2000/disk01.img';original_media=media.read_bytes();records=[]
 with tempfile.TemporaryDirectory(prefix='gpldos-fdisk-status-') as temp:
  work=pathlib.Path(temp);source=launcher(' /STATUS','FRES.BIN').replace('FORMAT.COM',utility.name);source=source.replace('mov word ptr [record+4],ax\n','mov word ptr [record+4],ax\n'+SCREEN);source=source.replace('mov ax,0x4c00\nint 0x21\nfail:', '''mov si,offset marker
emit:
lodsb
test al,al
jz done
out 0xe9,al
jmp emit
done:
mov ax,0x4c00
int 0x21
fail:''');source+='\nscreen: .space 2000\nscreen_name: .asciz "FDSTAT.TXT"\nmarker: .asciz "FDISK STATUS DONE"\n';(work/'run.s').write_text(source);(output/'launcher.s').write_text(source);subprocess.run(['as','--32','-o',str(work/'run.o'),str(work/'run.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(work/'run.com'),str(work/'run.o')],check=True)
  cases=[(layout,runtime,path) for layout in (['custom'] if args.disk_image else (['extended-only','primary-extended'] if args.extended else ['no-disk','empty','primary-fat16'])) for runtime,path in ([('PC DOS',ROOT/'images/pcdos2000/disk01.img'),('GPLDOS',ROOT/'build/gpldos.img')] if args.clone else [('PC DOS',ROOT/'images/pcdos2000/disk01.img')])]
  for layout,runtime,media in cases:
   original_media=media.read_bytes()
   stem=(runtime.replace(' ','').lower()+'-'+layout) if args.clone else layout
   disk=Fat12(original_media);disk.replace(utility.name,original_utility);disk.replace('FSTAT.COM',(work/'run.com').read_bytes());disk.replace('CONFIG.SYS',b'FILES=40\r\n');disk.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nFSTAT.COM\r\n');image=work/'a.img';image.write_bytes(disk.data);hard=None;before=None
   if layout!='no-disk':
    before=bytes(50*16*63*512) if layout=='empty' else bytes(partitioned(blank((ROOT/'build/boot.bin').read_bytes(),24)))
    if args.disk_image:before=args.disk_image.read_bytes()
    if args.extended:before=bytes(logical_image(primary=layout=='primary-extended'))
    if args.malformed:
     modified=bytearray(before);base=100800 if layout=='primary-extended' else 1008;second=base+50400;container_end=len(modified)//512
     if args.malformed=='cycle':modified[second*512+462:second*512+478]=bytes([0,0,1,0,5,0,1,0])+struct.pack('<II',50400,container_end-second)
     else:struct.pack_into('<I',modified,base*512+470,container_end)
     before=bytes(modified)
    hard=work/'c.img';hard.write_bytes(before)
   commands=[];actual_popen=subprocess.Popen
   def capture(command,*a,**kw):
    if command[0]=='qemu-system-i386':commands.append(list(command))
    return actual_popen(command,*a,**kw)
   subprocess.Popen=capture
   try:console=boot(image,b'FDISK STATUS DONE' if runtime=='PC DOS' else b'A> ',[] if runtime=='PC DOS' else [('fstat',b'FDISK STATUS DONE')],floppy_writable=True,hard_disk=hard,hard_disk_readonly=False,hard_disk_geometry=((len(before)//512)//1008,16,63) if hard else None,startup_timeout=30)
   finally:subprocess.Popen=actual_popen
   data=Volume(image.read_bytes());result=data.read_file('FRES.BIN');screen=data.read_file('FDSTAT.TXT');assert len(screen)==2000;words=struct.unpack('<3H',result);text='\n'.join(screen[i:i+80].decode('cp437').rstrip() for i in range(0,2000,80))+'\n';(output/(stem+'.screen.bin')).write_bytes(screen);(output/(stem+'.txt')).write_text(text);(output/(stem+'.result.bin')).write_bytes(result)
   record=dict(layout=layout,runtime=runtime,source_media_sha256=hashlib.sha256(original_media).hexdigest(),exit_words=words,hard_disk_sha256=hashlib.sha256(before).hexdigest() if before else None,hard_disk_unchanged=hard.read_bytes()==before if hard else True,qemu_commands=commands);
   if args.clone and not args.extended and not args.disk_image:
    assert words[2]==0
    if layout=='no-disk':assert 'No fixed disks present.' in text
    else:assert re.search(r'^\s*1\s+24\s+'+(r'24\s+0%' if layout=='empty' else r'0\s+100%'),text,re.M),text
    if layout=='primary-fat16':assert 'type 06: start 63, sectors 49152' in text
   if args.clone and args.extended and not args.malformed:
    assert words[2]==0
    assert re.search(r'^\s*1\s+'+('49' if layout=='extended-only' else '97')+r'\s+0\s+100%',text,re.M),text
    for start in ([1071,51471] if layout=='extended-only' else [100863,151263]):assert 'start '+str(start)+', sectors ' in text,text
   if args.malformed:
    assert words[2]==4 and 'invalid or cyclic extended partition chain' in text,text
   if args.disk_image:assert args.disk_image.read_bytes()==before
   records.append(record);print(record,flush=True);print(text,flush=True);assert record['hard_disk_unchanged'];assert utility.read_bytes()==original_utility and media.read_bytes()==original_media
 (output/'validation.json').write_text(json.dumps(dict(status='observed',utility_sha256=hashlib.sha256(original_utility).hexdigest(),media_sha256=hashlib.sha256(original_media).hexdigest(),records=records,scope='Original prototype /STATUS under both DOS runtimes' if args.clone else 'Unmodified supplied FDISK/STATUS; no-disk/empty/primary24MiB disposableIDE, VGAtext/exit and unchanged disk; no partition-edit claim'),indent=2)+'\n')
if __name__=='__main__':main()

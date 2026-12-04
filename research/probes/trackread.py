# SPDX-License-Identifier: GPL-3.0-only
"""Read-only original IOCTL0861 packet/sector oracle on disposable B media."""
import pathlib,sys,tempfile,subprocess,hashlib,json,struct,argparse
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research/probes'));sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'tools'))
import deviceparameters
from deviceparameters import assembly,STRIDE
from reference import Fat12
from voldata import Volume
from boot import boot
from mkvol import blank
from fcbdeletes import partitioned
CASES=[(0,0,0),(1,0,0),(0,1,0),(0,0,17)]
def main():
 parser=argparse.ArgumentParser();parser.add_argument('candidate',type=pathlib.Path);parser.add_argument('--invalid',action='store_true');parser.add_argument('--emit-only',action='store_true');parser.add_argument('--unformatted',action='store_true');parser.add_argument('--hard-disk',action='store_true');parser.add_argument('--write',action='store_true');parser.add_argument('--format-track',action='store_true');parser.add_argument('--touch-fs',action='store_true');parser.add_argument('--format-head',type=int,default=0);parser.add_argument('--format-cylinder',type=int,default=1);parser.add_argument('--trace-format',action='store_true');parser.add_argument('--trace-details',action='store_true');parser.add_argument('--trace-setup',action='store_true');parser.add_argument('--trace-setup-args',action='store_true');parser.add_argument('--format-fault',choices=['format','verify']);parser.add_argument('--fault-limit',type=int,default=0);parser.add_argument('--fault-status',type=lambda x:int(x,0),default=3);parser.add_argument('--protected',action='store_true');parser.add_argument('--set-flags',type=int,choices=range(8));parser.add_argument('--reverse-layout',action='store_true');parser.add_argument('--layout-count',type=int,choices=range(65));parser.add_argument('--count',type=int,choices=[0,1,2],default=1);parser.add_argument('--flags',type=lambda x:int(x,0),default=0);args=parser.parse_args();
 if args.trace_setup_args:args.trace_setup=True
 if args.trace_setup:args.trace_details=True
 if args.trace_details or args.format_fault:args.trace_format=True
 assert 0<=args.fault_status<=255 and 0<=args.fault_limit<=5
 if args.format_track:
  assert not args.hard_disk and not args.invalid and args.set_flags is not None and not (args.flags&1)
  args.write=True
 assert not args.trace_format or args.format_track
 assert args.layout_count is None or args.set_flags is not None;assert not args.reverse_layout or args.set_flags is not None;assert not (args.protected and (not args.write or args.hard_disk));assert not (args.hard_disk and args.unformatted);assert not (args.write and (args.count==0 or (args.hard_disk and args.invalid)));assert 0<=args.flags<=255;buffer_size=max(512,args.count*512);stride=buffer_size+52;deviceparameters.STRIDE=stride;cases=[(0,0,18),(2,0,0),(0,80,0),(0,0,65535)] if args.invalid else CASES
 if args.hard_disk and args.invalid:cases=[(0,0,63),(16,0,0),(0,50,0),(0,0,65535)]
 if args.format_track:cases=[(args.format_head,args.format_cylinder,1)]
 drive=3 if args.hard_disk else 2
 candidate=args.candidate.resolve();output=ROOT/'build/trackread';output.mkdir(exist_ok=True);identity=hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest()[:12]+('-touchfs' if args.touch_fs else '')+('-invalid' if args.invalid else '')+('-count'+str(args.count) if args.count!=1 else '')+('-flags'+str(args.flags) if args.flags else '')+('-unformatted' if args.unformatted else '')+('-hard24' if args.hard_disk else '')+('-write' if args.write else '')+('-protected' if args.protected else '')+('-set'+str(args.set_flags) if args.set_flags is not None else '')+('-reverse' if args.reverse_layout else '')+('-layout'+str(args.layout_count) if args.layout_count is not None else '')+('-format-track' if args.format_track else '')+('-trace' if args.trace_format else '')+('-details' if args.trace_details else '')+('-setup' if args.trace_setup else '')+('-args' if args.trace_setup_args else '')+('-fault'+args.format_fault+f'{args.fault_status:02x}' if args.format_fault else '')+('-limit'+str(args.fault_limit) if args.fault_limit else '')+('-hc'+str(args.format_head)+'-'+str(args.format_cylinder) if args.format_track and (args.format_head,args.format_cylinder)!=(0,1) else '');target=output/(identity+'.json');assert not target.exists()
 source=assembly(cases=[(drive,i,False) for i in range(len(cases))]);source=source.replace('mov cx,0x0860','mov cx,0x0842' if args.format_track else ('mov cx,0x0841' if args.write else 'mov cx,0x0861')).replace('mov dx,offset buffer','mov dx,offset packet')
 source=source.replace('mov cx,544',f'mov cx,{buffer_size+32}').replace('buffer: .space 512',f'buffer: .space {buffer_size}')
 needle=f'mov bx,{0x5a00+drive}\n';assert source.count(needle)==len(cases)
 for head,cylinder,sector in cases:
  setup=f'mov word ptr [packet+1],{head}\nmov word ptr [packet+3],{cylinder}\nmov word ptr [packet+5],{sector}\nmov ax,ds\nmov word ptr [packet+11],ax\n'
  source=source.replace(needle,setup+f'mov bx,0x{0x5a00+drive:04x}\n',1)
 if args.set_flags is not None:
  setup=f'''{('mov dl,'+str(drive)+'\nmov ah,0x36\nint 0x21\ncmp ax,0xffff\nje fail\n') if args.touch_fs else ''}mov bx,{drive}
mov cx,0x0860
mov dx,offset parameter
mov ax,0x440d
int 0x21
jc fail
mov byte ptr [parameter],{args.set_flags}
mov bx,{drive}
mov cx,0x0840
mov dx,offset parameter
mov ax,0x440d
int 0x21
mov word ptr cs:[set_record],ax
pushf
pop word ptr cs:[set_record+2]
push cs
pop ds
mov si,offset set_marker
mov cx,8
track_set_emit:
lodsb
out 0xe9,al
loop track_set_emit
'''
  source=source.replace(f'mov bx,0x{0x5a00+drive:04x}\n',setup+f'mov bx,0x{0x5a00+drive:04x}\n',1)
  entries=args.layout_count if args.layout_count is not None else (63 if args.hard_disk else 18)
  source+=f'\nparameter: .space 38\n.word {entries}\n'
  for n in (range(entries,0,-1) if args.reverse_layout else range(1,entries+1)):source+=f'.word {n},512\n'
  source+='set_marker: .ascii "SPUT"\nset_record: .space 4\n'
 source+=f'\npacket: .byte {args.flags}\n.word 0,0,0,{args.count},buffer,0\n'
 if args.trace_format:
  source=source.replace('_start:\n','''_start:
mov ax,0x3513
int 0x21
mov word ptr [trace_old13],bx
mov word ptr [trace_old13+2],es
mov dx,offset trace13
mov ax,0x2513
int 0x21
''',1)
  source=source.replace('push ds\nlds dx,dword ptr [old24]', '''mov si,offset trace_marker
mov cx,8
trace_emit:
lodsb
out 0xe9,al
loop trace_emit
push ds
lds dx,dword ptr [trace_old13]
mov ax,0x2513
int 0x21
pop ds
push ds
lds dx,dword ptr [old24]''',1)
  source+='''
trace13:
pushf
cmp dl,1
jne trace_chain
cmp ah,0
jne trace_setup17
inc word ptr cs:[trace_reset]
trace_setup17:
cmp ah,0x17
jne trace_setup18
inc word ptr cs:[trace_media17]
mov word ptr cs:[trace_ax17],ax
mov word ptr cs:[trace_cx17],cx
mov word ptr cs:[trace_dx17],dx
trace_setup18:
cmp ah,0x18
jne trace_format5
inc word ptr cs:[trace_media18]
mov word ptr cs:[trace_ax18],ax
mov word ptr cs:[trace_cx18],cx
mov word ptr cs:[trace_dx18],dx
trace_format5:
cmp ah,5
jne trace_verify
inc word ptr cs:[trace_count5]
mov word ptr cs:[trace_ax5],ax
mov word ptr cs:[trace_cx5],cx
mov word ptr cs:[trace_dx5],dx
push ax
push cx
push si
push di
push ds
push es
push es
pop ds
mov si,bx
push cs
pop es
mov di,offset trace_ids
mov cx,72
cld
rep movsb
pop es
pop ds
pop di
pop si
pop cx
pop ax
trace_verify:
cmp ah,4
jne trace_chain
inc word ptr cs:[trace_count4]
mov word ptr cs:[trace_ax4],ax
mov word ptr cs:[trace_cx4],cx
mov word ptr cs:[trace_dx4],dx
trace_chain:
popf
ljmp cs:[trace_old13]
trace_old13: .long 0
trace_marker: .ascii "FTRC"
trace_count5: .word 0
trace_count4: .word 0
trace_ax5: .word 0
trace_cx5: .word 0
trace_dx5: .word 0
trace_ax4: .word 0
trace_cx4: .word 0
trace_dx4: .word 0
trace_ids: .space 72
trace_reset: .word 0
trace_media17: .word 0
trace_media18: .word 0
trace_ax17: .word 0
trace_cx17: .word 0
trace_dx17: .word 0
trace_ax18: .word 0
trace_cx18: .word 0
trace_dx18: .word 0
'''
  if args.trace_details:source=source.replace('mov si,offset trace_marker\nmov cx,8','mov si,offset trace_marker\nmov cx,92')
  if args.trace_setup:source=source.replace('mov si,offset trace_marker\nmov cx,92','mov si,offset trace_marker\nmov cx,98')
  if args.trace_setup_args:source=source.replace('mov si,offset trace_marker\nmov cx,98','mov si,offset trace_marker\nmov cx,110')
  if args.format_fault:
   source=source.replace('trace_chain:\npopf\nljmp cs:[trace_old13]',f'''trace_chain:
popf
pushf
cmp dl,1
jne trace_actual_chain
cmp ah,{5 if args.format_fault=='format' else 4}
jne trace_actual_chain
{'cmp word ptr cs:[trace_fault_left],0' if args.fault_limit else ''}
{'je trace_actual_chain' if args.fault_limit else ''}
{'dec word ptr cs:[trace_fault_left]' if args.fault_limit else ''}
popf
mov ah,{args.fault_status}
stc
retf 2
trace_actual_chain:
popf
ljmp cs:[trace_old13]''')
   source+=f'\ntrace_fault_left: .word {args.fault_limit}\n'

 (output/(identity+'.s')).write_text(source)
 if args.emit_only:return
 assert not any((output/(identity+'-'+name+'.bin')).exists() for name in ['pcdos','gpldos']), 'Preserve partial raw evidence from failed probes'
 rows=[];media_results=[]
 with tempfile.TemporaryDirectory(prefix='gpldos-trackread-') as temp:
  directory=pathlib.Path(temp);(directory/'probe.s').write_text(source);subprocess.run(['as','--32','-o',str(directory/'probe.o'),str(directory/'probe.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(directory/'probe.com'),str(directory/'probe.o')],check=True);probe=(directory/'probe.com').read_bytes()
  media=bytearray((candidate/'build/gpldos.img').read_bytes())
  if not args.touch_fs:
   for sector in range(1,len(media)//512):media[sector*512:(sector+1)*512]=bytes([sector%251])*512
  if args.unformatted:media[:512]=bytes(512)
  if args.hard_disk:
   media=partitioned(blank((candidate/'build/boot.bin').read_bytes(),24))
   for sector in range(1,len(media)//512):
    if sector!=63:media[sector*512:(sector+1)*512]=bytes([sector%251])*512
  other=directory/('c.img' if args.hard_disk else 'b.img');other.write_bytes(media)
  for runtime,path in [('PC DOS',ROOT/'images/pcdos2000/disk01.img'),('GPLDOS',candidate/'build/gpldos.img')]:
   other.write_bytes(media)
   before=path.read_bytes();image=Fat12(before);image.replace('PGET.COM',probe);image.replace('CONFIG.SYS',b'FILES=40\r\n');image.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\nPGET.COM\r\n');disk=directory/'a.img';disk.write_bytes(image.data)
   console=boot(disk,b'PARAMETERS DONE' if runtime=='PC DOS' else b'A> ',[] if runtime=='PC DOS' else [('pget',b'PARAMETERS DONE')],floppy_writable=True,extra_floppy_writable=args.write and not args.protected,extra_image=None if args.hard_disk else other,hard_disk=other if args.hard_disk else None,hard_disk_readonly=False,hard_disk_geometry=(50,16,63) if args.hard_disk else None,command_timeout=60)
   trace_counts=None;trace_details=None
   if args.trace_format:
    pos=console.index(b'FTRC')+4;trace_counts=struct.unpack('<2H',console[pos:pos+4])
    if args.trace_details:trace_details=dict(register_words=struct.unpack('<6H',console[pos+4:pos+16]),descriptor_hex=console[pos+16:pos+88].hex())
    if args.trace_setup:trace_details['setup_counts']=struct.unpack('<3H',console[pos+88:pos+94])
    if args.trace_setup_args:trace_details['setup_registers']=struct.unpack('<6H',console[pos+94:pos+106])
   setter_words=None
   if args.set_flags is not None:
    pos=console.index(b'SPUT')+4;setter_words=struct.unpack('<2H',console[pos:pos+4])
   result=Volume(disk.read_bytes()).read_file('PGET.BIN');assert len(result)==len(cases)*stride;assert path.read_bytes()==before;after=other.read_bytes();assert args.write or after==media;media_results.append(dict(runtime=runtime,sha256=hashlib.sha256(after).hexdigest(),changed_sectors=[n for n in range(len(media)//512) if media[n*512:(n+1)*512]!=after[n*512:(n+1)*512]]));(output/(identity+'-'+runtime.replace(' ','').lower()+'.bin')).write_bytes(result)
   for i,(head,cylinder,sector) in enumerate(cases):
    r=result[i*stride:(i+1)*stride];words=struct.unpack_from('<10H',r);assert r[20:36]==r[-16:]==b'\xcc'*16;buf=r[36:36+buffer_size];lba=(cylinder*(16 if args.hard_disk else 2)+head)*(63 if args.hard_disk else 18)+sector;expected=media[lba*512:(lba+args.count)*512]
    rows.append(dict(runtime=runtime,format_bios_trace=trace_counts,format_bios_details=trace_details,setter_words=setter_words,count=args.count,packet_flags=args.flags,buffer_unchanged=buf==bytes([i])+bytes([0xcc])*(buffer_size-1),head=head,cylinder=cylinder,sector=sector,register_words=words,carry=words[8]&1,critical_calls=words[9],matches_expected=buf==expected,buffer_sha256=hashlib.sha256(buf).hexdigest()));print(runtime,head,cylinder,sector,words[0],words[8]&1,buf==expected,flush=True)
 (output/(identity+'.s')).write_text(source);target.write_text(json.dumps(dict(scope='Physical CHS read0861/write0841 on disposable media; supplied source unchanged and buffer guards asserted; writes reported by full-image hash/deltas',touch_filesystem=args.touch_fs,format_fault=args.format_fault,fault_limit=args.fault_limit,injected_status=args.fault_status if args.format_fault else None,format_track=args.format_track,layout_count=args.layout_count,setter_flags=args.set_flags,reverse_layout=args.reverse_layout,write=args.write,media_results=media_results,hard_disk=args.hard_disk,geometry=[50,16,63] if args.hard_disk else [80,2,18],kernel_sha256=hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest(),media_sha256=hashlib.sha256(media).hexdigest(),probe_sha256=hashlib.sha256(probe).hexdigest(),rows=rows),indent=2)+'\n')
if __name__=='__main__':main()

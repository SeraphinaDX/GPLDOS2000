# SPDX-License-Identifier: GPL-3.0-only
"""Exploratory block-read BIOS fault/INT24 capture on disposable images."""
import pathlib,sys,tempfile,subprocess,json,hashlib,argparse
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/'tests'))
import driverload
from reference import Fat12
from voldata import Volume

ASM='''
mov dx,offset faultname
mov ax,0x3d00
int 0x21
jc failed
mov word ptr [fault_handle],ax
mov ax,0x3513
int 0x21
mov word ptr [old13],bx
mov word ptr [old13+2],es
mov ax,0x3524
int 0x21
mov word ptr [old24],bx
mov word ptr [old24+2],es
mov ah,0x34
int 0x21
mov word ptr [busy_ptr],bx
mov word ptr [busy_ptr+2],es
mov dx,offset fault13
mov ax,0x2513
int 0x21
mov dx,offset fault24
mov ax,0x2524
int 0x21
mov bx,word ptr [fault_handle]
mov dx,offset faultbuffer
mov cx,1024
mov ah,0x3f
int 0x21
mov word ptr [results],ax
pushf
pop ax
and ax,1
mov word ptr [results+2],ax
xor bx,bx
mov ah,0x59
int 0x21
mov word ptr [results+4],ax
mov word ptr [results+6],bx
mov word ptr [results+8],cx
push cs
pop es
mov si,offset faultbuffer
mov di,offset results+24
mov cx,16
rep movsb
mov si,offset faultbuffer+512
mov di,offset results+40
mov cx,16
rep movsb
push ds
lds dx,dword ptr [old13]
mov ax,0x2513
int 0x21
pop ds
push ds
lds dx,dword ptr [old24]
mov ax,0x2524
int 0x21
pop ds
mov bx,word ptr [fault_handle]
mov ah,0x3e
int 0x21
'''
TAIL='''
fault13:
push ax
push bx
cmp ah,2
jne unmatched13
cmp dl,0
jne unmatched13
cmp ch,byte ptr cs:[target_cylinder]
jne unmatched13
cmp dh,byte ptr cs:[target_head]
jne unmatched13
mov bl,cl
and bl,63
cmp bl,byte ptr cs:[target_sector]
ja unmatched13
add bl,al
cmp bl,byte ptr cs:[target_sector]
jbe unmatched13
pop bx
pop ax
inc word ptr cs:[results+10]
push bp
mov bp,sp
or word ptr ss:[bp+6],1
pop bp
mov ah,0x10
iret
unmatched13:
pop bx
pop ax
chain13:
ljmp cs:[old13]
fault24:
inc word ptr cs:[results+12]
mov word ptr cs:[results+14],ax
mov word ptr cs:[results+16],di
mov word ptr cs:[results+18],bp
mov word ptr cs:[results+20],si
pushad
push ds
push es
les bx,dword ptr cs:[busy_ptr]
mov ax,word ptr es:[bx-1]
mov word ptr cs:[results+22],ax
xor bx,bx
mov cx,0xa55a
mov ah,0x59
int 0x21
mov word ptr cs:[results+56],ax
mov word ptr cs:[results+58],bx
mov word ptr cs:[results+60],cx
pop es
pop ds
popad
mov al,3
iret
target_marker: .ascii "GLFAULT!"
target_cylinder: .byte 0x55
target_head: .byte 0x66
target_sector: .byte 0x77
old13: .long 0
old24: .long 0
busy_ptr: .long 0
fault_handle: .word 0
faultname: .asciz "FAULT.DAT"
faultbuffer: .fill 1024,1,0xcc
'''
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--read-secondary',type=int);parser.add_argument('--read-sector',type=int);parser.add_argument('--reset-before-close',action='store_true');parser.add_argument('--close-only',action='store_true');parser.add_argument('--evict-metadata',action='store_true');parser.add_argument('--buffers',type=int);parser.add_argument('--subdirectory',action='store_true');parser.add_argument('--root-reads',action='store_true');parser.add_argument('--timestamp-get',action='store_true');parser.add_argument('--timestamp-set',action='store_true');parser.add_argument('--through-close',action='store_true');parser.add_argument('--root-writes',action='store_true');parser.add_argument('--all-writes',action='store_true');parser.add_argument('--write',action='store_true');parser.add_argument('--layout',choices=['existing','contiguous','fragmented'],default='existing');parser.add_argument('--count',type=int,default=1024);parser.add_argument('--offset',type=int,default=0);parser.add_argument('--report-tag',default='candidate');parser.add_argument('--sector-offset',type=int,default=0);parser.add_argument('--kernel',type=pathlib.Path);parser.add_argument('--action',type=int,default=3);parser.add_argument('--bios-code',type=lambda s:int(s,0),default=0x10);parser.add_argument('--recover',action='store_true');args=parser.parse_args();args.write=args.write or args.timestamp_set;assert not (args.timestamp_get and args.timestamp_set)
 with tempfile.TemporaryDirectory(prefix='gpldos-blockcritical-') as t:
  tmp=pathlib.Path(t);driver,_=driverload.build(tmp)
  s=driverload.output_program();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
  assert 528<=args.count<=4096
  body=ASM.replace('mov cx,1024',f'mov cx,{args.count}')
  if args.offset:body=body.replace('mov dx,offset faultbuffer',f'mov bx,word ptr [fault_handle]\nxor cx,cx\nmov dx,{args.offset}\nmov ax,0x4200\nint 0x21\nmov bx,word ptr [fault_handle]\nmov dx,offset faultbuffer',1)
  if args.write:body=body.replace('mov ax,0x3d00','mov ax,0x3d02',1).replace('mov ah,0x3f','mov ah,0x40',1)
  if args.timestamp_set:body=body.replace(f'mov dx,offset faultbuffer\nmov cx,{args.count}\nmov ah,0x40\nint 0x21','mov cx,0x645c\nmov dx,0x5822\nmov ax,0x5701\nint 0x21',1)
  if args.timestamp_get:body=body.replace(f'mov dx,offset faultbuffer\nmov cx,{args.count}\nmov ah,0x'+('40' if args.write else '3f')+'\nint 0x21','mov ax,0x5700\nint 0x21',1)
  body=body.replace('mov word ptr [results],ax','mov word ptr [results],ax\nmov word ptr [results+80],cx\nmov word ptr [results+82],dx',1)
  if args.through_close:
   ending='mov bx,word ptr [fault_handle]\nmov ah,0x3e\nint 0x21\n'
   assert body.endswith(ending);body=body[:-len(ending)]
   close=ending+'''mov word ptr [results+64],ax
pushf
pop ax
and ax,1
mov word ptr [results+66],ax
xor bx,bx
mov ah,0x59
int 0x21
mov word ptr [results+68],ax
mov word ptr [results+70],bx
mov word ptr [results+72],cx
'''
   if args.evict_metadata:close='''mov bx,word ptr [fault_handle]
mov dx,offset faultbuffer
mov cx,1
mov ah,0x3f
int 0x21
mov word ptr [results+84],ax
pushf
pop ax
and ax,1
mov word ptr [results+86],ax
'''+close
   if args.reset_before_close:close=close.replace(ending,'mov ah,0x0d\nint 0x21\n'+ending,1)
   if args.close_only:close=close.replace(ending,'mov byte ptr [fault_enabled],1\n'+ending,1)
   body=body.replace('push ds\nlds dx,dword ptr [old13]',close+'push ds\nlds dx,dword ptr [old13]',1)
   body+='''mov bx,word ptr [fault_handle]
mov ah,0x3e
int 0x21
mov word ptr [results+76],ax
pushf
pop ax
and ax,1
mov word ptr [results+78],ax
'''
  tail=TAIL.replace('faultbuffer: .fill 1024',f'faultbuffer: .fill {max(1024,args.count)}').replace('mov ah,0x10',f'mov ah,{args.bios_code}').replace('mov al,3\niret',f'mov al,{args.action}\niret')
  if args.close_only:
   assert args.through_close
   tail=tail.replace('fault13:\n','fault13:\ncmp byte ptr cs:[fault_enabled],0\nje chain13\n',1)
  tail+='\nfault_enabled: .byte 0\n'
  if args.subdirectory:
   tail=tail.replace('faultname: .asciz "FAULT.DAT"','faultname: .byte '+','.join(str(b) for b in b'SUB\\FAULT.DAT\x00'),1)
  tail+='\ndirectory_marker: .ascii "GLDIR!!?"\ndirectory_cylinder: .byte 0x11\ndirectory_head: .byte 0x22\ndirectory_sector: .byte 0x33\n'
  if args.write and not args.root_reads and args.read_sector is None:tail=tail.replace('cmp ah,2','cmp ah,3',1)
  if args.read_secondary is not None:
   assert args.read_sector is not None and not args.root_writes and not args.root_reads
   begin=tail.index('cmp ch,byte ptr cs:[target_cylinder]');end=tail.index('pop bx\npop ax\ninc word ptr',begin)
   primary=tail[begin:end].replace('unmatched13','secondary_select')
   secondary='''jmp selected_fault
secondary_select:
cmp ch,byte ptr cs:[directory_cylinder]
jne unmatched13
cmp dh,byte ptr cs:[directory_head]
jne unmatched13
mov bl,cl
and bl,63
cmp bl,byte ptr cs:[directory_sector]
ja unmatched13
add bl,al
cmp bl,byte ptr cs:[directory_sector]
jbe unmatched13
selected_fault:
'''
   tail=tail[:begin]+primary+secondary+tail[end:]
  if args.root_writes or args.root_reads:
   assert not (args.root_writes and args.root_reads) and not args.all_writes
   if args.root_writes:assert args.write
   begin=tail.index('cmp ch,byte ptr cs:[target_cylinder]');end=tail.index('pop bx\npop ax\ninc word ptr',begin)
   metadata_filter='''cmp ch,0
jne unmatched13
cmp dh,1
jne unmatched13
mov bl,cl
and bl,63
cmp bl,2
jb unmatched13
cmp bl,15
ja unmatched13
'''
   if args.subdirectory:metadata_filter='''cmp ch,byte ptr cs:[directory_cylinder]
jne unmatched13
cmp dh,byte ptr cs:[directory_head]
jne unmatched13
mov bl,cl
and bl,63
cmp bl,byte ptr cs:[directory_sector]
jne unmatched13
'''
   tail=tail[:begin]+metadata_filter+tail[end:]
  if args.all_writes:
   assert args.write
   begin=tail.index('cmp ch,byte ptr cs:[target_cylinder]');end=tail.index('pop bx\npop ax\ninc word ptr',begin);tail=tail[:begin]+tail[end:]
  if args.recover:tail=tail.replace('fault13:\n','fault13:\ncmp word ptr cs:[results+12],0\njne chain13\n',1)
  s=s[:a]+body+s[b:];s=s.replace('mov cx,24\nmov ah,0x40','mov cx,208\nmov ah,0x40').replace('results: .space 24','results: .space 208')+tail
  (tmp/'p.s').write_text(s)
  subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
  subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
  rows={};targets={};final_files={};ordinary=driverload.boot
  def targeted_boot(image,expected,commands=(),**kwargs):
   v=Volume(image.read_bytes());entry=v.lookup('FAULT.DAT');clusters=list(v.chain(entry['cluster']))
   if args.layout!='existing':
    content=v.read_file('FAULT.DAT')
    for cluster in clusters:v.put(cluster,0)
    step=1 if args.layout=='contiguous' else 2
    length=len(clusters)
    chosen=next([start+i*step for i in range(length)] for start in range(2,v.clusters+2-length*step) if (v.cluster_offset(start)//v.bps)%18+((length-1)*step)<18 and all(v.get(start+i*step)==0 for i in range(length)))
    for i,cluster in enumerate(chosen):
     v.put(cluster,chosen[i+1] if i+1<length else 0xfff);pos=v.cluster_offset(cluster);v.data[pos:pos+512]=content[i*512:(i+1)*512]
    v.data[entry['offset']+26:entry['offset']+28]=chosen[0].to_bytes(2,'little');v.mirror();image.write_bytes(v.data);entry=v.lookup('FAULT.DAT');clusters=chosen
   file_path='FAULT.DAT'
   if args.subdirectory:
    original_entry=bytes(v.data[entry['offset']:entry['offset']+32])
    cluster=next(c for c in range(2,v.clusters+2) if v.get(c)==0)
    slot=next(pos for pos in range(v.root_start*v.bps,v.data_start*v.bps,32) if v.data[pos] in (0,0xe5))
    v.put(cluster,0xfff);base=v.cluster_offset(cluster);v.data[base:base+512]=bytes(512)
    for position,name,parent in [(base,b'.          ',cluster),(base+32,b'..         ',0)]:
     v.data[position:position+11]=name;v.data[position+11]=0x10;v.data[position+26:position+28]=parent.to_bytes(2,'little')
    v.data[base+64:base+96]=original_entry
    v.data[entry['offset']]=0xe5
    v.data[slot:slot+32]=bytes(32);v.data[slot:slot+11]=b'SUB        ';v.data[slot+11]=0x10;v.data[slot+26:slot+28]=cluster.to_bytes(2,'little')
    v.mirror();image.write_bytes(v.data);file_path='SUB/FAULT.DAT';entry=v.lookup(file_path)
   ci,within=divmod(args.sector_offset,v.spc);lba=v.cluster_offset(clusters[ci])//v.bps+within
   if args.read_sector is not None:
    assert 0<=args.read_sector<v.sectors
    lba=args.read_sector
   cylinder,rem=divmod(lba,36);head,sector=divmod(rem,18)
   app=v.read_file('DPROBE.COM');marker=b'GLFAULT!'+bytes([0x55,0x66,0x77]);assert app.count(marker)==1
   app=app.replace(marker,b'GLFAULT!'+bytes([cylinder,head,sector+1]))
   directory_lba=entry['offset']//v.bps;secondary_lba=args.read_secondary if args.read_secondary is not None else directory_lba;dc,rem=divmod(secondary_lba,36);dh,ds=divmod(rem,18)
   dmarker=b'GLDIR!!?'+bytes([0x11,0x22,0x33]);assert app.count(dmarker)==1;app=app.replace(dmarker,b'GLDIR!!?'+bytes([dc,dh,ds+1]))
   disk=Fat12(image.read_bytes());disk.replace('DPROBE.COM',app);image.write_bytes(disk.data)
   targets['native' if native else 'reference']={'directory_lba':directory_lba,'secondary_lba':args.read_secondary,'file_path':file_path,'file_sector_lbas':[v.cluster_offset(c)//v.bps for c in clusters],'lba':lba,'chs':[cylinder,head,sector+1],'patched_probe_sha256':hashlib.sha256(app).hexdigest(),'source_image_sha256':hashlib.sha256((driverload.ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img')).read_bytes()).hexdigest()}
   output=ordinary(image,expected,commands,**kwargs)
   try:
    data=Volume(image.read_bytes()).read_file(file_path)
   except Exception as exc:
    # Preserve disposable evidence even when the host FAT reader rejects it.
    key='native' if native else 'reference'
    evidence=driverload.ROOT/'build'/('blockcritical-readback-'+args.report_tag+'-'+key)
    evidence.with_suffix('.img').write_bytes(image.read_bytes())
    evidence.with_suffix('.json').write_text(json.dumps({'runtime':key,'file_path':file_path,'error':repr(exc),'target':targets[key],'console':output.decode(errors='replace') if isinstance(output,bytes) else str(output),'scenario':{**vars(args),'kernel':str(args.kernel) if args.kernel else None}},indent=2)+'\n')
    raise
   final_files['native' if native else 'reference']={'sha256':hashlib.sha256(data).hexdigest(),'size':len(data),'changed_bytes':sum(byte!=ord('Q') for byte in data),**({'time':Volume(image.read_bytes()).lookup(file_path)['time'],'date':Volume(image.read_bytes()).lookup(file_path)['date']} if args.timestamp_set else {})}
   return output
  driverload.boot=targeted_boot
  for native in (False,True):
   config=b'DEVICE=A:\\GLTEST.SYS\r\n'+(f'BUFFERS={args.buffers}\r\n'.encode() if args.buffers is not None else b'')
   r,_=driverload.run(native,config,tmp,driver,(tmp/'p.com').read_bytes(),[('FAULT.DAT',b'Q'*4096)]+([('KERNEL.SYS',args.kernel.read_bytes())] if native and args.kernel else []))
   key='native' if native else 'reference';rows[key]={'result':r[:62].hex(),'buffer_first':r[24:40].hex(),'buffer_second':r[40:56].hex(),'callback_busy_word':driverload.word(r,22),'callback_extended':r[56:62].hex(),'eviction_read':r[84:88].hex(),'operation_cx_dx':r[80:84].hex(),'reclose_result':r[76:80].hex(),'close_result':r[64:74].hex(),'api_ax':driverload.word(r,0),'api_cf':driverload.word(r,2),'extended_ax':driverload.word(r,4),'extended_bx':driverload.word(r,6),'extended_ch':r[9],'bios_failures':driverload.word(r,10),'critical_calls':driverload.word(r,12),'critical_ax':driverload.word(r,14),'critical_di':driverload.word(r,16)};print(key,rows[key],flush=True)
  driverload.boot=ordinary
  rows['scenario']={**vars(args),'kernel':str(args.kernel) if args.kernel else None}
  rows['target_sectors']=targets
  rows['final_files']=final_files
  rows['driver_sha256']=hashlib.sha256(driver).hexdigest()
  rows['kernel_sha256']=hashlib.sha256((args.kernel or driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()
  rows['probe_template_sha256']=hashlib.sha256((tmp/'p.com').read_bytes()).hexdigest()
  (driverload.ROOT/(f'build/blockcritical-{args.action}-{args.bios_code}-{int(args.recover)}'+(f'-count{args.count}-offset{args.offset}' if args.count!=1024 or args.offset else '')+(f'-readsector{args.read_sector}' if args.read_sector is not None else '')+(f'-secondary{args.read_secondary}' if args.read_secondary is not None else '')+('-resetclose' if args.reset_before_close else '')+('-closeonly' if args.close_only else '')+('-evict' if args.evict_metadata else '')+(f'-buffers{args.buffers}' if args.buffers is not None else '')+('-subdirectory' if args.subdirectory else '')+('-timestampget' if args.timestamp_get else '')+('-timestampset' if args.timestamp_set else '')+('-throughclose' if args.through_close else '')+('-rootreads' if args.root_reads else '')+('-rootwrites' if args.root_writes else '')+('-allwrites' if args.all_writes else '')+('-write' if args.write else '')+(('-'+args.layout) if args.layout!='existing' else '')+(f'-sector{args.sector_offset}' if args.sector_offset else '')+('-'+args.report_tag+'.json' if args.kernel else '.json'))).write_text(json.dumps(rows,indent=2)+'\n')

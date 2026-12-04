# SPDX-License-Identifier: GPL-3.0-only
"""Target directory write failures during creation of a new pathname."""
import pathlib,sys
existing='--existing' in sys.argv
exclusive='--exclusive' in sys.argv
fat_writes='--fat-writes' in sys.argv
second_fat='--second-fat' in sys.argv
for flag in ['--existing','--exclusive','--fat-writes','--second-fat']:
 if flag in sys.argv:sys.argv.remove(flag)
base=pathlib.Path(__file__).with_name('blockcritical.py');source=base.read_text()
if fat_writes:
 source=source.replace('if args.write and not args.root_reads and args.read_sector is None:', 'if args.write and not args.root_reads:',1)
 source=source.replace('lba=args.read_sector',"lba=1+(Volume(image.read_bytes()).lookup('CRFAULT.DAT')['cluster']*3//2)//v.bps",1)
if second_fat:
 assert fat_writes
 source=source.replace("lba=1+(Volume(image.read_bytes()).lookup('CRFAULT.DAT')['cluster']*3//2)//v.bps","lba=1+v.fat_sectors+(Volume(image.read_bytes()).lookup('CRFAULT.DAT')['cluster']*3//2)//v.bps",1)
old='mov cx,0x645c\\nmov dx,0x5822\\nmov ax,0x5701\\nint 0x21'
new='mov dx,offset createname\\nxor cx,cx\\nmov ah,0x3c\\nint 0x21'
if exclusive:new=new.replace('mov ah,0x3c','mov ax,0x5b00')
assert source.count(old)==1;source=source.replace(old,new)
if existing:
 source=source.replace("[('FAULT.DAT',b'Q'*4096)]","[('FAULT.DAT',b'Q'*4096),('CRFAULT.DAT',b'R'*4096)]",1)
assert not (existing and '--subdirectory' in sys.argv), 'existing subdirectory fixture not implemented'
path=b'SUB\\CRFAULT.DAT' if '--subdirectory' in sys.argv else b'CRFAULT.DAT'
addition='\ncreatename: .byte '+','.join(str(b) for b in path+b'\x00')+'\n'
source=source.replace("tail=TAIL.replace(","tail=(TAIL+"+repr(addition)+").replace(",1)
source=source.replace("'scenario']={**vars(args)","'scenario']={'operation':'create CRFAULT.DAT','existing_fixture':"+repr(existing)+",'exclusive_create':"+repr(exclusive)+",**vars(args)")
source=source.replace('output=ordinary(image,expected,commands,**kwargs)',"pathlib.Path('/tmp/gpldos-create-before-'+('native' if native else 'reference')+'.img').write_bytes(image.read_bytes())\n   output=ordinary(image,expected,commands,**kwargs)")
source=source.replace("    data=Volume(image.read_bytes()).read_file(file_path)","    pathlib.Path('/tmp/gpldos-create-observed-'+('native' if native else 'reference')+'.img').write_bytes(image.read_bytes())\n    data=Volume(image.read_bytes()).read_file(file_path)",1)
source=source.replace("   final_files[", "   created_path='SUB/CRFAULT.DAT' if args.subdirectory else 'CRFAULT.DAT'\n   try: created=Volume(image.read_bytes()).read_file(created_path)\n   except (AssertionError,FileNotFoundError,KeyError): created=None\n   final_files[",1)
source=source.replace("'size':len(data),'changed_bytes'", "'size':len(data),'created_bytes':None if created is None else len(created),'created_sha256':None if created is None else hashlib.sha256(created).hexdigest(),'changed_bytes'")
helper="""
def creation_metadata(image,path):
 v=Volume(image.read_bytes())
 try:r=v.lookup(path)
 except FileNotFoundError:return None
 try:chain=list(v.chain(r['cluster'])) if r['cluster'] else [];failure=None
 except AssertionError:chain=[];failure='invalid chain'
 return {'size':r['size'],'cluster_count':len(chain),'chain_error':failure,'first_fat_value':v.get(r['cluster']) if r['cluster'] else None}
"""
source=source.replace("if __name__=='__main__':",helper+"\nif __name__=='__main__':",1)
source=source.replace("'created_bytes':None if created is None else len(created)","'created_metadata':creation_metadata(image,created_path),'created_bytes':None if created is None else len(created)")
exec(compile(source,str(base),'exec'),{'__name__':'__main__','__file__':str(base)})

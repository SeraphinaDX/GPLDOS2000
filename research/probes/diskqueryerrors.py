# SPDX-License-Identifier: GPL-3.0-only
# Exploratory reference/native mismatch capture, not a passing regression test.
import sys,pathlib,tempfile,subprocess,json,os
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/'tests'))
carry = bool(int(sys.argv[1])) if len(sys.argv)>1 else True
import driverload
cases=[('space_invalid','mov dl,27\nmov ah,0x36'),('space_valid','mov dl,1\nmov ah,0x36'),('dpb_invalid','mov dl,27\nmov ah,0x32'),('dpb_valid','mov dl,1\nmov ah,0x32'),('allocation_invalid','mov dl,27\nmov ah,0x1c'),('allocation_valid','mov dl,1\nmov ah,0x1c'),('default_allocation','mov ah,0x1b'),('cwd_invalid','mov dl,27\nmov si,offset results+200\nmov ah,0x47'),('cwd_valid','mov dl,1\nmov si,offset results+200\nmov ah,0x47'),('set_invalid_drive','mov dl,26\nmov ah,0x0e'),('get_drive','mov ah,0x19'),('drive_ioctl_invalid','mov bl,27\nmov ax,0x4409')]
with tempfile.TemporaryDirectory(prefix='gpldos-fserror-') as t:
 tmp=pathlib.Path(t);driver,_=driverload.build(tmp)
 s=driverload.output_program();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
 calls=''
 for i,(name,call) in enumerate(cases):
  base=i*16
  calls+='mov dx,offset absent\nmov ax,0x3d00\nint 0x21\n'+'push ds\npush es\n'+call+('\nstc' if carry else '\nclc')+f'''\nint 0x21\npop es\npop ds
mov word ptr [results+{base}],ax
pushf
pop ax
and ax,1
mov word ptr [results+{base+2}],ax
xor bx,bx
mov cx,0xa55a
mov ah,0x59
stc
int 0x21
mov word ptr [results+{base+4}],ax
mov word ptr [results+{base+6}],bx
mov word ptr [results+{base+8}],cx
pushf
pop ax
and ax,1
mov word ptr [results+{base+10}],ax
'''
 s=s[:a]+calls+s[b:]
 s=s.replace('mov cx,24\nmov ah,0x40','mov cx,208\nmov ah,0x40').replace('results: .space 24','results: .space 208')
 s+='\nabsent: .asciz "NOFILE.XYZ"\nbadpath: .asciz "NODIR\\\\NOFILE.XYZ"\n'
 (tmp/'p.s').write_text(s)
 subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True)
 subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True)
 captures={}
 for native in (False,True):
  variant=os.environ.get('GPLDOS_QUERY_CANDIDATE')
  extra=[('KERNEL.SYS',pathlib.Path(variant).read_bytes())] if native and variant else []
  r,_=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS\r\n',tmp,driver,(tmp/'p.com').read_bytes(),extra)
  captures['native' if native else 'reference']=r
 rows=[]
 for i,(name,_) in enumerate(cases):
  row={'name':name,**{k:v[i*16:i*16+12].hex() for k,v in captures.items()}};rows.append(row);print(row,flush=True)
 (driverload.ROOT/(f'build/diskquery-error-oracle-{int(carry)}'+('-candidate.json' if os.environ.get('GPLDOS_QUERY_CANDIDATE') else '.json'))).write_text(json.dumps({'incoming_carry':carry,'cases':rows,'kernel_sha256':__import__('hashlib').sha256(pathlib.Path(os.environ.get('GPLDOS_QUERY_CANDIDATE',str(driverload.ROOT/'build/kernel.bin'))).read_bytes()).hexdigest(),'probe_sha256':__import__('hashlib').sha256((tmp/'p.com').read_bytes()).hexdigest()},indent=2)+'\n')

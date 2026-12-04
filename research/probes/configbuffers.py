# SPDX-License-Identifier: GPL-3.0-only
"""Capture reference list-of-lists and buffer-info bytes across CONFIG BUFFERS."""
import pathlib,sys,tempfile,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tests'))
from consoleout import program as template
from boot import boot
from reference import Fat12
from voldata import Volume
CONFIGS=[b'',b'BUFFERS=1\r\n',b'BUFFERS=2\r\n',b'BUFFERS=4\r\n',b'BUFFERS=10\r\n',b'BUFFERS=99\r\n',b'BUFFERS=0\r\n',b'BUFFERS=100\r\n',b' buffers = 7 \r\n',b'BUFFERS=4\r\nBUFFERS=2\r\n',b'BUFFERS=4junk\r\n',b'BUFFERS=4,2\r\n']
EXTENDED='--extended' in sys.argv
if EXTENDED:CONFIGS=[b'BUFFERS=4,0\r\n',b'BUFFERS=4,8\r\n',b'BUFFERS=4,9\r\n',b'BUFFERS=4,99\r\n',b'BUFFERS=4,2junk\r\n',b'BUFFERS=4\r\nBUFFERS=0\r\n',b'BUFFERS 7\r\n',b'BUFFERS=4, 2\r\n',b'BUFFERS=4,2\r\nBUFFERS=7\r\n']
def main():
 s=template();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
 code='''mov ah,0x30
int 0x21
mov word ptr [results+192],ax
mov ah,0x52
int 0x21
push ds
mov ax,es
mov ds,ax
mov si,bx
push cs
pop es
mov di,offset results
mov cx,128
rep movsb
pop ds
les si,dword ptr [results+18]
push ds
mov ax,es
mov ds,ax
push cs
pop es
mov di,offset results+128
mov cx,64
rep movsb
pop ds
'''
 s=s[:a]+code+s[b:];s=s.replace('mov cx,24\nmov ah,0x40','mov cx,208\nmov ah,0x40',1).replace('results: .space 24','results: .space 208',1);records=[]
 with tempfile.TemporaryDirectory(prefix='gpldos-configbuffers-') as t:
  tmp=pathlib.Path(t);(tmp/'p.s').write_text(s);subprocess.run(['as','--32','-o',str(tmp/'p.o'),str(tmp/'p.s')],check=True);subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(tmp/'p.com'),str(tmp/'p.o')],check=True);probe=(tmp/'p.com').read_bytes();src=ROOT/'images/pcdos2000/disk01.img';original=src.read_bytes()
  for config in CONFIGS:
   disk=Fat12(original)
   for name,data in [('CBUF.COM',probe),('AUTOEXEC.BAT',b'@ECHO OFF\r\nCBUF\r\n'),('CONFIG.SYS',config)]:disk.replace(name,data)
   image=tmp/'a.img';image.write_bytes(disk.data);console=boot(image,b'COUT PASS',floppy_writable=True);v=Volume(image.read_bytes());raw=v.read_file('STATUS.BIN');assert len(raw)==208 and v.mirrors_equal() and src.read_bytes()==original
   row={'config':config.decode('ascii'),'sysvars':raw[:128].hex(),'buffer_info':raw[128:192].hex(),'version':raw[192:194].hex(),'console':console.decode('ascii',errors='replace')};records.append(row);print(json.dumps(row),flush=True)
 (ROOT/('build/configbuffers-reference-extended.json' if EXTENDED else 'build/configbuffers-reference.json')).write_text(json.dumps({'records':records,'probe_sha256':hashlib.sha256(probe).hexdigest(),'source_sha256':hashlib.sha256(original).hexdigest(),'scope':'Raw observed bytes; layouts/count fields require interpretation, no native equivalence claim'},indent=2)+'\n')
if __name__=='__main__':main()

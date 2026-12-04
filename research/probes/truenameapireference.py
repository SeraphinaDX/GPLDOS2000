# SPDX-License-Identifier: GPL-3.0-only
"""Observe AH60 lexical output without assuming filesystem lookup semantics."""
import argparse
import contextlib
import hashlib
import io
import json
import struct
import subprocess
import tempfile
from pathlib import Path
from commandmatrix import ROOT, run

PATHS = ['', '.', '..', '\\', 'A:', 'A:.', 'a:present.dat', 'MISSING',
         'MISSING\\CHILD.DAT', 'IFDIR\\', 'IFDIR\\..',
         'MISSING\\..\\PRESENT.DAT', '\\..\\PRESENT.DAT', 'Z:',
         '*.DAT', 'A?.*', 'CON', 'NUL', 'CON.TXT', 'AUX:',
         'LONGFILENAME.EXTENSION', '\\IFDIR\\\\CHILD', '...',
         'IFDIR/PRESENT.DAT', '.\\', 'A:\\', 'A:..', ' PR E S .DAT',
         'FOO..BAR', 'FOO.', 'FOO\\CON', '\\\\SERVER\\SHARE\\FILE',
         'A:FOO:BAR', 'A:\\FOO\\..\\', 'FOO*BAR.X*Y', 'FOO?BAR.??',
         'Z:\\MISSING', 'Z:.', 'C:PRESENT.DAT', 'CON:', 'A:CON',
         '\\CON', 'AUX', 'PRN', 'CLOCK$', 'COM1', 'LPT1', 'FOO BAR',
         '.FOO', 'FOO\\..\\..', 'FOO\\.\\BAR', 'FOO\\..\\BAR']


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--package', type=Path, required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--cwd', action='store_true')
    p.add_argument('--edges', action='store_true')
    p.add_argument('--limits', action='store_true')
    p.add_argument('--alias', choices=['same','input-after','input-before'])
    p.add_argument('--stem', default='truename-api-v1')
    a = p.parse_args()
    paths = PATHS
    width = 128
    if a.edges:
        width = 256
        paths = ['A'*n for n in (126,127,128,255,512,1024)]
        paths += ['\\'.join(['ABCDEFGH']*n) for n in (12,13,14,15,16)]
        paths += ['\\'.join(['ABCDEFGH']*14)+tail for tail in ('\\..','\\..\\X','\\.','\\')]
        paths += ['FOO'+c+'BAR' for c in ('"','<','>','|','+','=',',',';','[',']','\t','\x01')]
        paths += ['FOO ', 'FOO  .BAR', 'FOO. BAR', 'FOO.BAR ', 'FOO .',
                  'FOO..', '..X', 'CON.LONGEXTENSION', 'CON..X', 'CON.BAD:EXT',
                  'NUL\\X', '\\\\server/share/longfilename.extension',
                  '\\\\server\\share\\..\\X', '\\\\', '\\\\server',
                  '\\\\server\\share\\A*', '\\\\server\\share\\FOO..BAR']
    if a.limits:
        width = 512
        base = '\\'.join(['ABCDEFGH']*14)
        paths = [base+'\\'+'X'*n for n in range(1,9)]
        paths += ['CON.'+'X'*n for n in (120,127,128,132,133,134,255)]
        paths += ['FOO'+c+'BAR\\X' for c in ('"','<','>','|','+','=',',',';','[',']','\t')]
        paths += ['ABCDEFGH'+c+'X' for c in (':','"','<','+',' ','.')]
        paths += ['FOO.  ', 'FOO.B ', 'FOO. B ', 'FOO  BAR', ' FOO',
                  'CON. BAD', 'CON.FOO ', 'CON.', 'CON.  ', 'FOO\\..\\..\\X']
    stride = width+8
    source = '.intel_syntax noprefix\n.code16\n.global _start\n_start:\n'
    if a.cwd:
        source += 'mov dx,offset directory\nmov ah,0x3b\nint 0x21\njc failed\n'
    for i, path in enumerate(paths):
        n = i*stride
        input_address=f'path{i}'
        output_address=f'results+{n+8}'
        if a.alias:
            source_offset=16 if a.alias=='input-after' else 0
            destination_offset=16 if a.alias=='input-before' else 0
            assert len(path)+1+source_offset<=width
            input_address=f'results+{n+8+source_offset}'
            output_address=f'results+{n+8+destination_offset}'
            source += f'''mov si,offset path{i}
mov di,offset {input_address}
mov cx,{len(path)+1}
rep movsb
'''
        source += f'''mov si,offset {input_address}
mov di,offset {output_address}
mov ax,0x6000
int 0x21
mov word ptr [results+{n}],ax
pushf
pop dx
and dx,1
mov word ptr [results+{n+2}],dx
mov word ptr [results+{n+4}],si
mov word ptr [results+{n+6}],di
'''
    source += f'''mov bx,1
mov dx,offset results
mov cx,{len(paths)*stride}
mov ah,0x40
int 0x21
mov ax,0x4c00
int 0x21
failed:
mov ax,0x4c01
int 0x21
directory: .asciz "IFDIR"
results: .fill {len(paths)*stride},1,0xcc
'''
    for i,path in enumerate(paths):
        source += f'path{i}: .byte '+','.join(str(x) for x in path.encode()+b'\0')+'\n'
    with tempfile.TemporaryDirectory(prefix='truename-api-') as t:
        w=Path(t)
        (w/'p.s').write_text(source)
        subprocess.run(['as','--32','-o',str(w/'p.o'),str(w/'p.s')],check=True)
        subprocess.run(['ld','-T',str(ROOT/'tests/programs/com.ld'),'-o',str(w/'p.com'),str(w/'p.o')],check=True)
        data=(w/'p.com').read_bytes()
    artifacts=ROOT/'build'/f'{a.stem}-artifacts'
    artifacts.mkdir(exist_ok=True)
    (artifacts/'probe.s').write_text(source)
    (artifacts/'probe.com').write_bytes(data)
    with contextlib.redirect_stdout(io.StringIO()):
        report=run([dict(name='direct-truename',body='TNAPI.COM')],a.stem,
            clone=not a.native,runtime='PC DOS' if a.native else 'GPL-DOS',
            files={'TNAPI.COM':data},capture_stderr=True,
            target_path=None if a.native else a.package/'COMMAND.COM',
            image_path=None if a.native else a.package/'gpldos-boot.img')
    raw=bytes.fromhex(report['cases'][0]['output_hex'])
    assert len(raw)==len(paths)*stride
    rows=[]
    for i,path in enumerate(paths):
        ax,carry,si,di=struct.unpack_from('<4H',raw,i*stride)
        buf=raw[i*stride+8:(i+1)*stride]
        output_offset=16 if a.alias=='input-before' else 0
        rows.append(dict(path=path,ax=ax,carry=carry,si=si,di=di,
                         buffer_hex=buf.hex(),output_offset=output_offset,
                         output=buf[output_offset:].split(b'\0')[0].decode('ascii',errors='backslashreplace')))
    report.update(api_results=rows,cwd='IFDIR' if a.cwd else '',alias=a.alias,
                  probe_source_sha256=hashlib.sha256(source.encode()).hexdigest(),
                  probe_com_sha256=hashlib.sha256(data).hexdigest(),
                  artifacts=str(artifacts.relative_to(ROOT)),buffer_bytes=width,
                  limitations=['AH60 AL0 and selected lexical paths only; network, devices, locale and media behavior incomplete',
                               'Full output buffer and returned SI/DI retained; other registers and extended errors not captured'])
    suffix='reference' if a.native else 'clone-gpldos'
    (ROOT/f'build/command-{a.stem}-{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
    for row in rows:
        print(repr(row['path'][:80]),row['ax'],row['carry'],row['output'] if not row['carry'] else '(error; buffer retained)')


if __name__=='__main__':
    main()

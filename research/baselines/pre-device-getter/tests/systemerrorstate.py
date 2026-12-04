# SPDX-License-Identifier: GPL-3.0-only
"""System and legacy disk-query carry/extended-error state versus PC DOS."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
import driverload

CASES = [('space_invalid', 'mov dl,27\nmov ah,0x36'), ('space_valid', 'mov dl,1\nmov ah,0x36'), ('dpb_invalid', 'mov dl,27\nmov ah,0x32'), ('dpb_valid', 'mov dl,1\nmov ah,0x32'), ('allocation_invalid', 'mov dl,27\nmov ah,0x1c'), ('allocation_valid', 'mov dl,1\nmov ah,0x1c'), ('default_allocation', 'mov ah,0x1b'), ('cwd_invalid', 'mov dl,27\nmov si,offset results+200\nmov ah,0x47'), ('cwd_valid', 'mov dl,1\nmov si,offset results+200\nmov ah,0x47'), ('set_invalid_drive', 'mov dl,26\nmov ah,0x0e'), ('get_drive', 'mov ah,0x19'), ('drive_ioctl_invalid', 'mov bl,27\nmov ax,0x4409'), ('version', 'mov ah,0x30'), ('get_dta', 'mov ah,0x2f'), ('set_dta', 'mov dx,0x80\nmov ah,0x1a'), ('get_psp', 'mov ah,0x51'), ('get_indos', 'mov ah,0x34'), ('get_sysvars', 'mov ah,0x52'), ('get_date', 'mov ah,0x2a'), ('get_time', 'mov ah,0x2c'), ('get_break', 'mov ax,0x3300'), ('get_verify', 'mov ah,0x54'), ('allocate', 'mov bx,1\nmov ah,0x48'), ('bad_free', 'mov ax,0x1234\nmov es,ax\nmov ah,0x49')]


def program(cases,carry):
    source=driverload.output_program()
    start=source.index('mov dx,offset text\nmov ah,9\nstc')
    end=source.index('mov bx,word ptr [saved]',start)
    calls=''
    for index,(_,operation) in enumerate(cases):
        offset=index*16
        calls+='mov dx,offset absent\nmov ax,0x3d00\nint 0x21\npush ds\npush es\n'+operation
        calls+=('\nstc' if carry else '\nclc')+f'''
int 0x21
pop es
pop ds
mov word ptr [results+{offset}],ax
pushf
pop ax
and ax,1
mov word ptr [results+{offset+2}],ax
xor bx,bx
mov cx,0xa55a
mov ah,0x59
stc
int 0x21
mov word ptr [results+{offset+4}],ax
mov word ptr [results+{offset+6}],bx
mov word ptr [results+{offset+8}],cx
pushf
pop ax
and ax,1
mov word ptr [results+{offset+10}],ax
'''
    source=source[:start]+calls+source[end:]
    return source.replace('mov cx,24\nmov ah,0x40','mov cx,208\nmov ah,0x40').replace('results: .space 24','results: .space 208')+'\nabsent: .asciz "NOFILE.XYZ"\n'


if __name__=='__main__':
    rows=[]
    # AX is defined and stable for these disk queries; other services have
    # pointers, live time, intentional version reporting or unused AX bits.
    compare_ax={'space_invalid','space_valid','dpb_invalid','dpb_valid','allocation_invalid','allocation_valid','default_allocation','cwd_invalid','set_invalid_drive','get_drive','drive_ioctl_invalid','bad_free'}
    with tempfile.TemporaryDirectory(prefix='gpldos-system-error-state-') as directory:
        tmp=pathlib.Path(directory);driver,_=driverload.build(tmp)
        for carry in (False,True):
            for start in (0,12):
                cases=CASES[start:start+12]
                (tmp/'state.s').write_text(program(cases,carry))
                subprocess.run(['as','--32','-o',str(tmp/'state.o'),str(tmp/'state.s')],check=True)
                subprocess.run(['ld','-T',str(driverload.ROOT/'tests/programs/com.ld'),'-o',str(tmp/'state.com'),str(tmp/'state.o')],check=True)
                probe=(tmp/'state.com').read_bytes();captures={}
                for native in (False,True):
                    result,output=driverload.run(native,b'DEVICE=A:\\GLTEST.SYS\r\n',tmp,driver,probe)
                    assert output==b''
                    captures['native' if native else 'reference']=result
                for index,(name,_) in enumerate(cases):
                    offset=index*16
                    reference=captures['reference'][offset:offset+12]
                    native=captures['native'][offset:offset+12]
                    assert reference[2:]==native[2:],(carry,name,reference.hex(),native.hex())
                    if name in compare_ax:assert reference[:2]==native[:2],(carry,name,reference.hex(),native.hex())
                    rows.append({'name':name,'incoming_carry':carry,'reference':reference.hex(),'native':native.hex(),'compare_ax':name in compare_ax,'probe_sha256':hashlib.sha256(probe).hexdigest()})
                    print('PASS:',name,'incoming carry',carry,flush=True)
    (driverload.ROOT/'build/systemerrorstate-results.json').write_text(json.dumps({'cases':rows,'kernel_sha256':hashlib.sha256((driverload.ROOT/'build/kernel.bin').read_bytes()).hexdigest()},indent=2)+'\n')

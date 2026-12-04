# SPDX-License-Identifier: GPL-3.0-only
"""Original driver INIT packet, command line and installed-handle evidence."""
import pathlib
import tempfile
import subprocess
import hashlib
import json
from consoleout import program as output_program
from boot import ROOT,boot
from reference import Fat12
from voldata import Volume


def program(binary=False, reads=1, duplicate=False, create=False, public=False, leave_open=False, inherit=False, seek=None):
    s=output_program();a=s.index('mov dx,offset text\nmov ah,9\nstc');b=s.index('mov bx,word ptr [saved]',a)
    calls='''mov ah,0x52
int 0x21
add bx,0x22
mov cx,64
find:
cmp dword ptr es:[bx+10],0x45544c47
jne next
cmp dword ptr es:[bx+14],0x20205453
je found
next:
les bx,dword ptr es:[bx]
cmp bx,0xffff
je failed
loop find
jmp failed
found:
mov word ptr [devptr],bx
mov word ptr [devptr+2],es
mov word ptr [results+20],bx
mov word ptr [results+22],es
mov eax,dword ptr es:[bx]
mov dword ptr [results+28],eax
push es
mov ax,es
dec ax
mov es,ax
mov ax,word ptr es:[1]
mov word ptr [results+24],ax
mov ax,word ptr es:[3]
mov word ptr [results+26],ax
pop es
mov ax,word ptr es:[bx+4]
mov word ptr [results],ax
mov dx,offset devname
mov ax,0x3d02
int 0x21
mov word ptr [results+2],ax
pushf
pop dx
and dx,1
mov word ptr [results+4],dx
test dx,dx
jnz copied
mov word ptr [devhandle],ax
mov bx,ax
mov ax,0x4400
int 0x21
mov word ptr [results+6],dx
mov bx,word ptr [devhandle]
mov dx,offset results+16
mov cx,4
mov ah,0x3f
int 0x21
mov word ptr [results+8],ax
pushf
pop dx
and dx,1
mov word ptr [results+10],dx
mov bx,word ptr [devhandle]
mov dx,offset payload
mov cx,5
mov ah,0x40
int 0x21
mov word ptr [results+12],ax
pushf
pop dx
and dx,1
mov word ptr [results+14],dx
mov bx,word ptr [devhandle]
mov ah,0x3e
int 0x21
copied:
les bx,dword ptr [devptr]
mov si,word ptr es:[bx+18]
mov cx,176
mov di,offset results+32
copy_info:
mov al,byte ptr es:[si]
mov byte ptr [di],al
inc si
inc di
loop copy_info
'''
    start=calls.index('mov bx,word ptr [devhandle]\nmov dx,offset results+16')
    end=calls.index('mov bx,word ptr [devhandle]\nmov dx,offset payload',start)
    calls=calls[:start]+calls[start:end]*reads+calls[end:]
    if duplicate:
        calls=calls.replace('mov bx,word ptr [devhandle]\nmov ah,0x3e',
            'mov bx,word ptr [devhandle]\nmov ah,0x45\nint 0x21\n'
            'mov bx,ax\nmov ah,0x3e\nint 0x21\n'
            'mov bx,word ptr [devhandle]\nmov ah,0x3e')
    if create:
        calls=calls.replace('mov ax,0x3d02','xor cx,cx\nmov ax,0x3c00')
    if public:
        calls=calls.replace('mov bx,word ptr [devhandle]\nmov ah,0x3e',
            '''mov ah,0x30
int 0x21
cmp al,4
jb stride_ready
mov word ptr [stride],59
stride_ready:
mov ah,0x52
int 0x21
les si,dword ptr es:[bx+4]
mov bx,word ptr [devhandle]
movzx ax,byte ptr [bx+0x18]
sft_block:
cmp ax,word ptr es:[si+4]
jb sft_entry
sub ax,word ptr es:[si+4]
les si,dword ptr es:[si]
jmp sft_block
sft_entry:
imul ax,word ptr [stride]
add si,6
add si,ax
mov eax,dword ptr es:[si+7]
mov dword ptr [results+24],eax
mov ax,word ptr es:[si+5]
mov word ptr [results+28],ax
mov ax,word ptr es:[si+11]
or ax,word ptr es:[si+17]
or ax,word ptr es:[si+19]
mov word ptr [results+30],ax
mov bx,word ptr [devhandle]
mov ah,0x3e''')
    if seek is not None:
        calls=calls.replace('mov ax,0x4400',
                            f'mov cx,1\nmov dx,2\nmov ax,{0x4200+seek}')
        calls=calls.replace('mov word ptr [results+6],dx',
                            'mov word ptr [results+6],ax\nmov word ptr [results+20],dx')
        calls=calls.replace('mov ax,word ptr es:[si+5]',
                            'mov ax,word ptr es:[si+21]')
        calls=calls.replace('mov ax,word ptr es:[si+11]\nor ax,word ptr es:[si+17]\nor ax,word ptr es:[si+19]',
                            'mov ax,word ptr es:[si+23]')
    if inherit:
        calls=calls.replace('mov bx,word ptr [devhandle]\nmov ah,0x3e',
            '''mov ax,cs
mov es,ax
mov bx,0x1000
mov ah,0x4a
int 0x21
jc failed
mov ax,cs
mov word ptr [execparams+4],ax
mov dx,offset childname
mov bx,offset execparams
mov ax,0x4b00
int 0x21
jc failed
mov bx,word ptr [devhandle]
mov ah,0x3e''')
    if leave_open:
        calls=calls.replace('mov bx,word ptr [devhandle]\nmov ah,0x3e\nint 0x21','')
    if binary:
        calls=calls.replace('mov bx,word ptr [devhandle]\nmov dx,offset results+16', 'mov bx,word ptr [devhandle]\nmov dx,0xe0\nmov ax,0x4401\nint 0x21\nmov bx,word ptr [devhandle]\nmov dx,offset results+16')
    s=s[:a]+calls+s[b:];s=s.replace('mov cx,24\nmov ah,0x40','mov cx,208\nmov ah,0x40')
    return s.replace('results: .space 24','''results: .space 208
childname: .asciz "DCHILD.COM"
execparams: .word 0,0x80,0,0,0,0,0
stride: .word 53
devptr: .long 0
devhandle: .word 0
devname: .asciz "GLTEST"
payload: .byte 65,9,66,26,67''')


def build(tmp,driver_source=None,binary=False,**options):
    for name,source,linker in (('driver',driver_source or (ROOT/'tests/programs/testdrv.s').read_text(),ROOT/'src/kernel.ld'),
                               ('probe',program(binary,**options),ROOT/'tests/programs/com.ld')):
        (tmp/f'{name}.s').write_text(source)
        subprocess.run(['as','--32','-o',str(tmp/f'{name}.o'),str(tmp/f'{name}.s')],check=True)
        subprocess.run(['ld','-T',str(linker),'-o',str(tmp/f'{name}.bin'),str(tmp/f'{name}.o')],check=True)
    return (tmp/'driver.bin').read_bytes(),(tmp/'probe.bin').read_bytes()


def run(native,config,tmp,driver,probe,extra_files=(),runs=1):
    source=ROOT/('build/gpldos.img' if native else 'images/pcdos2000/disk01.img');original=source.read_bytes()
    floppy=Fat12(original);floppy.replace('GLTEST.SYS',driver);floppy.replace('DPROBE.COM',probe)
    for name,data in extra_files:
        floppy.replace(name,data)
    # Native DOS autoruns the probe; GPL-DOS is driven explicitly below.
    # Its implemented AUTOEXEC must not consume the driver data a second time.
    floppy.replace('CONFIG.SYS',config);floppy.replace('AUTOEXEC.BAT',b'@ECHO OFF\r\n'+(b'' if native else b'DPROBE\r\n'*runs))
    image=tmp/'boot.img';image.write_bytes(floppy.data)
    # The reference AUTOEXEC may invoke the probe twice. Wait for both
    # completions before stopping QEMU or the second STATUS write can be cut off.
    boot(image,b'A> ' if native else b'COUT PASS'*runs,[('dprobe',b'COUT PASS')]*runs if native else (),floppy_writable=True)
    v=Volume(image.read_bytes());r=v.read_file('STATUS.BIN')
    assert len(r)==208 and v.mirrors_equal() and source.read_bytes()==original
    assert v.read_file('GLTEST.SYS')==driver and v.read_file('CONFIG.SYS')==config
    return r,v.read_file('OUTPUT.DAT')

def word(data, offset):
    return int.from_bytes(data[offset:offset+2], 'little')


def check_init(r,tail=b'A:\\GLTEST.SYS /X:MIXED ARG'):
    assert word(r,0)==0x8000, r.hex()
    assert r[32:36]==b'DRIV', r.hex()
    packet=r[36:60]
    assert packet[:3]==bytes([24,0,0]) and packet[5:14]==bytes(9), packet.hex()
    assert word(packet,3) in (0,0x100), packet.hex()
    assert packet[22:]==bytes([2,0]), packet.hex()
    assert word(r,66)==len(tail)
    assert r[68:68+len(tail)]==tail


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gpldos-driver-') as t:
        tmp=pathlib.Path(t);driver,probe=build(tmp)
        config=b'DEVICE=A:\\GLTEST.SYS /X:MiXeD Arg\r\nFILES=128\r\n'
        reference,echo=run(False,config,tmp,driver,probe)
        check_init(reference)
        assert reference[:20]==bytes.fromhex('008006000000c0800200000003000000410d0000')
        assert reference[164:176]==bytes.fromhex('020003000000000001000300')
        assert reference[176:179]==b'A\tB' and echo==b''
        native,echo=run(True,config,tmp,driver,probe)
        check_init(native)
        assert native[:20]==reference[:20] and native[164:]==reference[164:]
        resident_end=word(driver,18)+176
        assert word(native,24)==8, native.hex()
        assert word(native,26)==(resident_end+15)//16, native.hex()
        assert word(native,22)>=0x2000
        assert word(native,30)==0x1000  # links back to built-in chain
        invalid=bytearray(driver);invalid[0:4]=bytes(4)
        bad_config=b'DEVICE=A:\\MISSING.SYS\r\nDEVICE=A:\\BAD.SYS\r\n'+config
        recovered,_=run(True,bad_config,tmp,driver,probe,[('BAD.SYS',invalid)])
        check_init(recovered)
        assert word(recovered,22)==word(native,22), recovered.hex()
        assert word(recovered,26)==word(native,26)
        rejected={}
        source=(ROOT/'tests/programs/testdrv.s').read_text()
        for label,modified in (
            ('invalid_end',source.replace('mov word ptr es:[bx+14],offset resident_end',
                                          'mov word ptr es:[bx+14],0')),
            ('init_error',source.rsplit('jmp okay',1)[0]+
                          'mov word ptr es:[bx+3],0x8103\n    jmp done\n')):
            bad,_=build(tmp,modified)
            capture,_=run(True,b'DEVICE=A:\\BAD.SYS\r\n'+config,tmp,driver,probe,
                          [('BAD.SYS',bad)])
            check_init(capture)
            assert word(capture,22)==word(native,22), capture.hex()
            rejected[label]=capture.hex()
        repeat,_=run(True,config+config,tmp,driver,probe)
        repeat_ref,_=run(False,config+config,tmp,driver,probe)
        assert repeat[:20]==repeat_ref[:20] and repeat[164:]==repeat_ref[164:]
        assert repeat[20:24]==native[20:24]
        duplicate_config=config+config.replace(b'GLTEST.SYS',b'GLNEXT.SYS')
        duplicate,_=run(True,duplicate_config,tmp,driver,probe,[('GLNEXT.SYS',driver)])
        duplicate_ref,_=run(False,duplicate_config,tmp,driver,probe,[('GLNEXT.SYS',driver)])
        for record in (duplicate,duplicate_ref):
            check_init(record,b'A:\\GLNEXT.SYS /X:MIXED ARG')
        assert duplicate[:20]==duplicate_ref[:20] and duplicate[164:]==duplicate_ref[164:]
        assert duplicate_ref[28:32]==reference[20:24]
        assert word(duplicate,30)==word(native,22), duplicate.hex()
        assert word(duplicate,22)==word(native,22)+word(native,26)+1
        modes={}
        for label,attributes,options in (
            ('binary',0x8000,dict(binary=True)),
            ('ctrlz',0x8000,dict(reads=2)),
            ('eof',0x8000,dict(reads=3)),
            ('openclose',0x8800,dict(duplicate=True)),
            ('create',0x8800,dict(create=True)),
            ('public_sft',0x8800,dict(public=True)),
            ('ioctl_attribute',0xc000,dict(public=True)),
            ('output_attribute',0xa000,dict(public=True)),
            ('reserved_attribute',0x9000,dict(public=True)),
            ('inherit',0x8800,dict(inherit=True)),
            ('exit_cleanup',0x8800,dict(leave_open=True)),
            ('seek_start',0x8000,dict(public=True,seek=0)),
            ('seek_current',0x8000,dict(public=True,seek=1)),
            ('seek_end',0x8000,dict(public=True,seek=2))):
            fixture,app=build(tmp,**options)
            fixture=bytearray(fixture);fixture[4:6]=attributes.to_bytes(2,'little')
            extra=[('DCHILD.COM',bytes.fromhex('b8004ccd21'))]
            runs=2 if options.get('leave_open') else 1
            expected,ref_echo=run(False,config,tmp,fixture,app,extra,runs)
            actual,our_echo=run(True,config,tmp,fixture,app,extra,runs)
            assert actual[:20]==expected[:20], (label,actual.hex(),expected.hex())
            assert actual[164:]==expected[164:], (label,actual.hex(),expected.hex())
            assert our_echo==ref_echo==b''
            if options.get('seek') is not None:
                assert actual[20:22]==expected[20:22]==bytes([1,0])
                assert actual[28:32]==expected[28:32]==bytes.fromhex('07000100')
            elif options.get('public'):
                for record in (actual,expected):
                    assert record[24:28]==record[20:24], record.hex()
                    assert word(record,28)==0x00c0 and word(record,30)==0, record.hex()
            modes[label]={'reference':expected.hex(),'native':actual.hex()}
        (ROOT/'build/driverload-results.json').write_text(json.dumps({
            'driver_sha256':hashlib.sha256(driver).hexdigest(),
            'kernel_sha256':hashlib.sha256((ROOT/'build/kernel.bin').read_bytes()).hexdigest(),
            'reference':reference.hex(), 'native':native.hex(),
            'rollback':recovered.hex(), 'duplicate':duplicate.hex(),
            'rejected_init':rejected,
            'repeat':{'native':repeat.hex(),'reference':repeat_ref.hex()},
            'duplicate_reference':duplicate_ref.hex(),
            'modes':modes,
            'scope':'flat character INIT, residency, chain, cooked/binary handles, notifications, public SFT'
        },indent=2)+'\n')
        print('PASS: DEVICE INIT, uppercase arguments, resident allocation, rollback and chain')
        print('PASS: cooked/binary I/O, Ctrl-Z EOF, DUP notifications, create and public SFT match PC DOS')

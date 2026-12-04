# SPDX-License-Identifier: GPL-3.0-only
"""Read the guest boot screen and CPU registers through a local QEMU monitor."""
import argparse,hashlib,json,shutil,socket,subprocess,tempfile,time
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('--image',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();root=a.output.resolve();root.mkdir(exist_ok=False);shutil.copyfile(a.image,root/'disposable.img')
 with tempfile.TemporaryDirectory(prefix='gpldos-c5-monitor-') as tmp:
  sock=Path(tmp)/'m';cmd=['qemu-system-i386','-machine','pc','-accel','tcg','-m','16M','-display','none','-serial','none','-monitor',f'unix:{sock},server=on,wait=off','-no-reboot','-boot','a','-drive',f'file={root}/disposable.img,format=raw,if=floppy,index=0','-debugcon',f'file:{root}/debug.bin']
  with (root/'stderr.log').open('w') as err:
   process=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=err)
   try:
    deadline=time.monotonic()+8
    while time.monotonic()<deadline and process.poll() is None:time.sleep(.05)
    client=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);client.settimeout(2);client.connect(str(sock));client.recv(8192);outputs=[]
    for command in [f'pmemsave 0xb8000 4000 "{root}/vga.bin"','info registers']:
     client.sendall(command.encode()+b'\n');text=b''
     while b'(qemu)' not in text:text+=client.recv(16384)
     outputs.append(text.decode('ascii',errors='replace'))
    (root/'monitor.log').write_text('\n'.join(outputs));client.close()
   finally:
    process.terminate()
    try:process.wait(timeout=5)
    except subprocess.TimeoutExpired:process.kill();process.wait()
 b=(root/'vga.bin').read_bytes();text='\n'.join(bytes(b[i:i+160:2]).decode('cp437').rstrip() for i in range(0,4000,160));(root/'screen.txt').write_text(text+'\n');report=dict(status='guest VGA text and CPU registers retained',image_sha256=hashlib.sha256(a.image.read_bytes()).hexdigest(),qemu_command=cmd,screen_sha256=hashlib.sha256((root/'screen.txt').read_bytes()).hexdigest());(root/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(text)
if __name__=='__main__':main()

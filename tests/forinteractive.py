# SPDX-License-Identifier: GPL-3.0-only
"""Primary-shell FOR integration, including single-percent input and redirection."""
import argparse,hashlib,json,tempfile
from pathlib import Path
from boot import boot,KEYS
from reference import Fat12

def main():
    p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    source=a.package/'gpldos-boot.img';original=source.read_bytes();disk=Fat12(original)
    KEYS.update({'%':'shift-5','(':'shift-9',')':'shift-0',
                 '[':'bracket_left',']':'bracket_right','*':'shift-8'})
    disk.replace('FA.FTX',b'a');disk.replace('FB.FTX',b'b')
    prompt=b'A:\\>'
    actions=[('for %i in (one two) do echo [%i]',b'[one]\r\n[two]\r\n'+prompt),
        ('for %i in (F*.FTX) do echo [%i]',b'[FA.FTX]\r\n[FB.FTX]\r\n'+prompt),
        ('for %i in (one two) do echo [%i]>RESULT.TXT',prompt),
        ('type RESULT.TXT',b'[two]\r\n'+prompt),
        ('for %i in (a b) do for %j in (c d) do echo [%j]',b'FOR cannot be nested\r\n'+prompt),
        ('for %i in (after) do echo [%i]',b'[after]\r\n'+prompt)]
    with tempfile.TemporaryDirectory(prefix='for-interactive-') as t:
        image=Path(t)/'a.img';image.write_bytes(disk.data)
        raw=boot(image,b'GPL-DOS 2000 command interpreter\r\n'+prompt,actions,
            floppy_writable=True,command_prompt_suffix=prompt)
    assert source.read_bytes()==original
    a.output.write_text(json.dumps(dict(status='passed',image_sha256=hashlib.sha256(original).hexdigest(),
        actions=[x[0] for x in actions],console=raw.decode('ascii',errors='backslashreplace'),
        limitations=['Primary GPL-DOS integration; native comparisons use separate batch profiles',
                     'General break/EOF/locale/memory/redirector and mutation behavior unverified']),indent=2)+'\n')
    print('PASS primary FOR literal/wildcard/redirection/nesting recovery')

if __name__=='__main__':main()

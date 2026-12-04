# SPDX-License-Identifier: GPL-3.0-only
"""Run existing disk regressions on isolated primary-shell candidate."""
import argparse
import ast
import hashlib
import importlib
import json
import pathlib
import shutil
import sys
import time

ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
import boot


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--candidate',type=pathlib.Path)
    parser.add_argument('--report',type=pathlib.Path)
    parser.add_argument('--command-timeout',type=float,default=60)
    parser.add_argument('--continue-on-error',action='store_true')
    parser.add_argument('tests',nargs='*')
    options=parser.parse_args()
    candidate=options.candidate.resolve() if options.candidate else ROOT/'build/candidates/primary-shell'
    image=candidate/'build/gpldos.img'
    before=image.read_bytes()
    for path in (ROOT/'build').iterdir():
        if path.is_file() and path.suffix.lower() in ['.com','.exe','.dat']:
            shutil.copy2(path,candidate/'build'/path.name)
    link=candidate/'images'
    if not link.exists(): link.symlink_to(ROOT/'images',target_is_directory=True)
    actual_boot=boot.boot
    def primary_boot(image,expected,*args,**kwargs):
        if expected==b'BOOT OK; INT21 console ready\r\nA> ':
            expected=b'GPL-DOS 2000 command interpreter\r\nA> '
        kwargs.setdefault('command_timeout', options.command_timeout)
        return actual_boot(image,expected,*args,**kwargs)
    boot.boot=primary_boot
    names=options.tests or ['searches','writes','renames','floppywrites']
    sys.argv=sys.argv[:1]
    for name in ['tests','tools']:
        link=candidate/name
        if not link.exists(): link.symlink_to(ROOT/name,target_is_directory=True)
    records=[]
    failed=False
    for name in names:
        module=importlib.import_module(name)
        for imported in list(sys.modules.values()):
            location=getattr(imported,'__file__',None)
            if location and pathlib.Path(location).parent==ROOT/'tests' and hasattr(imported,'ROOT'):
                imported.ROOT=candidate
        module.ROOT=candidate
        started=time.monotonic()
        try:
            if hasattr(module,'main'):
                module.main()
            else:
                # Re-executing the entire file resets ROOT to the default tree.
                # Run only its guarded entry body in the already adapted module.
                tree=ast.parse(pathlib.Path(module.__file__).read_text())
                guards=[node for node in tree.body if isinstance(node,ast.If)
                        and isinstance(node.test,ast.Compare)
                        and isinstance(node.test.left,ast.Name)
                        and node.test.left.id=='__name__'
                        and len(node.test.ops)==1
                        and isinstance(node.test.ops[0],ast.Eq)
                        and len(node.test.comparators)==1
                        and isinstance(node.test.comparators[0],ast.Constant)
                        and node.test.comparators[0].value=='__main__']
                assert len(guards)==1, (name,'expected one guarded entry')
                entry=ast.Module(body=guards[0].body,type_ignores=[])
                exec(compile(entry,module.__file__,'exec'),module.__dict__)
            record={'test':name,'status':'passed','elapsed_seconds':round(time.monotonic()-started,2)}
        except Exception as error:
            record={'test':name,'status':'failed','error':repr(error)}
            records.append(record)
            failed=True
            if not options.continue_on_error:
                raise
        finally:
            report={'image_sha256':hashlib.sha256(before).hexdigest(),'adapter':'Candidate ROOT for existing tests/helpers; initial embedded-shell banner replaced with standalone-shell greeting; API and disk assertions unchanged','records':records + ([record] if record not in records else [])}
            destination=(candidate/'build/combined-regression.json') if options.candidate else ROOT/('build/primary-disk-regression.json' if names==['searches','writes','renames','floppywrites'] else 'build/primary-lifecycle-regression.json')
            report['runner_sha256']=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()
            report['candidate']=str(candidate)
            report['kernel_sha256']=hashlib.sha256((candidate/'build/kernel.bin').read_bytes()).hexdigest()
            report['command_timeout_seconds']=options.command_timeout
            report['entry_adapter']='main(), or guarded entry body in adapted imported module; never re-execute ROOT initialization'
            if options.report:
                destination=options.report
            destination.write_text(json.dumps(report,indent=2)+'\n')
        if record not in records:
            records.append(record)
        print(name,record['status'],flush=True)
    assert image.read_bytes()==before
    if failed:
        raise SystemExit(1)


if __name__=='__main__': main()

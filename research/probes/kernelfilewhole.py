# SPDX-License-Identifier: GPL-3.0-only
"""Retain original kernel startup bytes separately from post-boot RAM exports."""
import argparse
import csv
import hashlib
import json
import os
import shutil
import struct
import subprocess
from pathlib import Path
from kernelconsoletable import console_edges
from interruptmodel import enable_interrupt_model
from registercontracts import enable_register_contracts
from mkdiredges import mkdir_edge
from openedges import open_edges
from kernelvectors import vector_seeds
from kernelpointers import pointer_seeds
from lockedges import lock_edge
from serverseeds import server_seeds
from framecontracts import frame_contracts
from charactercontracts import character_contracts

ROOT = Path(__file__).resolve().parents[2]
BIAS = 0x3d60


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--capture', type=Path,
                        help='Verified initialization capture supplies the actual startup CS')
    parser.add_argument('--relocation', type=Path,
                        help='Verified callback checkpoint supplies an externally invoked startup entry')
    parser.add_argument('--console-dispatch', type=Path)
    parser.add_argument('--interrupt-stack-proof', type=Path)
    parser.add_argument('--register-return-proof', type=Path)
    parser.add_argument('--mkdir-proof', type=Path)
    parser.add_argument('--open-proof', type=Path)
    parser.add_argument('--vector-proof', type=Path)
    parser.add_argument('--character-proof', type=Path)
    parser.add_argument('--pointer-proof', type=Path)
    parser.add_argument('--lock-proof', type=Path)
    parser.add_argument('--server-proof', type=Path)
    parser.add_argument('--frame-proof', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(exist_ok=False)
    source = ROOT / 'IBMDOS.COM'
    data = source.read_bytes()
    ledger = ROOT / 'build/pcdos-re/dispatch.json'
    dispatch = json.loads(ledger.read_text())
    assert sha(source) == dispatch['sha256']
    assert data[0] == 0xe9
    entry = BIAS + 3 + struct.unpack_from('<h', data, 1)[0]
    assert entry == 0xb5e9
    # Check the table directly in the original file. Do not copy runtime
    # patches into original bytes, and do not assume post-boot DS/SS at entry.
    targets = set()
    for index, row in enumerate(dispatch['entries']):
        assert int(row['ah_hex'], 16) == index
        assert struct.unpack_from('<H', data, dispatch['table_file_offset']+index*2)[0] == row['target_ip']
        targets.add(row['target_ip'])
    assert data[0x40e3-BIAS:0x40f5-BIAS].hex() == '2e8b9f1e3e871eea058e1eec0536ff16ea05'
    seedfile = out / 'seeds.txt'
    callback = None
    if args.relocation:
        relocation = json.loads(args.relocation.read_text())
        assert relocation['status'] == 'kernel resident copy and INT21 relocation verified'
        assert relocation['source_kernel_sha256'] == sha(source)
        evidence = ROOT/relocation['capture']
        assert sha(evidence/'manifest.json') == relocation['capture_manifest_sha256']
        callback = relocation['callback']
        assert data[callback['entry_offset']-BIAS:callback['entry_offset']-BIAS+6] == bytes.fromhex('1e2e8e1e673d')
    # The callback's high-memory branch replaces the initial no-op slots.
    # These paths were not selected by the captured DOS-only configuration,
    # but their original bytes remain part of whole-program recovery.
    later_writes = {0xb966:(0x1209,0xb3d9),0xb96c:(0x61,0xb57f),0xb979:(0x120b,0xb506)}
    for site,(slot,target) in later_writes.items():
        assert data[site-BIAS:site-BIAS+6] == bytes.fromhex('c706')+struct.pack('<HH',slot,target)
    extra = ({callback['entry_offset']} if callback else set()) | {target for slot,target in later_writes.values()}
    seedfile.write_text(''.join(f'{ip:04x}\n' for ip in sorted(targets | {BIAS, entry, 0x3ffe} | extra)))
    edges = out / 'computed-calls.txt'
    # B644..B65D initializes the shared pointer slots. Preserve both CPU
    # alternatives rather than accepting only the captured modern-CPU target.
    assert data[0xb644-BIAS:0xb660-BIAS].hex() == 'b8fe9da30912a30b12a36100e871ff3c02b883b07303b8fe9da36213'
    startup_edges = {0x9a53:{0x9dfe,0xb3d9}, 0xaf85:{0x9dfe,0xb3d9}, 0x9b3b:{0x9dfe,0xb57f},
                     0x9a58:{0x9dfe,0xb083}, 0xaf8a:{0x9dfe,0xb083}}
    edges.write_text(''.join(f'40f0 {ip:04x}\n' for ip in sorted(targets))+
                     ''.join(f'{site:04x} {ip:04x}\n' for site,ips in sorted(startup_edges.items())
                             for ip in sorted(ips)))
    console = None
    if args.console_dispatch:
        extra,console=console_edges(data,BIAS,args.console_dispatch)
        with edges.open('a') as stream:stream.write(extra)
    binary = out / 'kernel-file.bin'
    shutil.copyfile(source, binary)
    script = ROOT / 'research/ghidra/DosWholeProgram.java'
    shutil.copyfile(script, out / 'analysis-script.java')
    shutil.copyfile(Path(__file__), out / 'analysis-builder.py')
    project = out / 'project'
    project.mkdir()
    model_cs = 6
    observed = None
    if args.capture:
        capture = args.capture.resolve()
        capture_manifest = json.loads((capture/'manifest.json').read_text())
        assert capture_manifest['status'] == 'observed original kernel initialization handoff'
        assert capture_manifest['kernel_sha256'] == sha(source)
        assert capture_manifest['ram_sha256'] == sha(capture/'ram.bin')
        registers = json.loads((capture/'registers.json').read_text())
        ram = (capture/'ram.bin').read_bytes()
        model_cs = registers['cs']
        base = model_cs*16
        assert registers['eip'] == entry
        assert ram[base+BIAS:base+BIAS+len(data)] == data
        assert ram[base+0xbac0:base+0xce2a] == data[0x7d60:]
        bios_segment = struct.unpack_from('<H', ram, base+0xb5b6)[0]
        data_segment = struct.unpack_from('<H', ram, bios_segment*16+3)[0]
        observed = dict(capture_manifest_sha256=sha(capture/'manifest.json'),
                        capture=str(capture.relative_to(ROOT)), registers=registers,
                        complete_original_file_match=True, bios_pointer_segment=bios_segment,
                        initialization_data_segment=data_segment,
                        data_template=dict(model_start=0xbac0,file_start=0x7d60,bytes=0x136a),
                        note='Initial registers are observed, but are not imposed globally across routines that change segment registers.')
    cs = f'{model_cs:04x}'
    if callback:
        assert callback['segment'] == model_cs, 'Use the matching observed startup capture for this callback'
    command = ['/opt/ghidra/support/analyzeHeadless', str(project), 'KernelFile',
               '-import', str(binary), '-loader', 'BinaryLoader', '-loader-baseAddr',
               cs+':3d60', '-processor', 'x86:LE:16:CapturedDOS2', '-cspec', 'default',
               '-noanalysis', '-scriptPath', str(script.parent), '-postScript', script.name,
               str(out/'analysis'), cs, '-', f'{BIAS+len(data):x}', str(seedfile),
               '-', '-', '-', str(edges), '3d60']
    if console:
        correction=out/'same-frame-blocks.txt';correction.write_text('50c2 46f9 5142\n')
        shutil.copyfile(ROOT/'research/probes/kernelconsoletable.py',out/'console-table-analysis.py')
        command.extend(['-',str(correction)]);console['boundary_file_sha256']=sha(correction)
    snapshot = ROOT / 'build/pcdos-kernel-whole-v2/kernel-runtime.bin'
    runtime = snapshot.read_bytes()[BIAS:BIAS+len(data)]
    assert len(runtime) == len(data)
    spans = []
    start = None
    for offset in range(len(data)+1):
        differs = offset < len(data) and data[offset] != runtime[offset]
        if differs and start is None:
            start = offset
        if not differs and start is not None:
            spans.append(dict(file_start=start, file_end=offset-1,
                              model_ip_start=BIAS+start, bytes=offset-start))
            start = None
    with (out/'runtime-differences.csv').open('w') as stream:
        writer = csv.DictWriter(stream, fieldnames=['file_start', 'file_end', 'model_ip_start', 'bytes'])
        writer.writeheader()
        writer.writerows(spans)
    report = dict(status='running', source='IBMDOS.COM', source_sha256=sha(source),
                  script_sha256=sha(script), command=command, mapping_bias=BIAS,
                  startup_entry=entry, ds_context='unknown', ss_context='unknown',
                  dispatch_ledger_sha256=sha(ledger), runtime_snapshot_sha256=sha(snapshot),
                  differing_runtime_bytes=sum(s['bytes'] for s in spans),
                  differing_runtime_spans=len(spans), limitations=[
                      'File-layout address model is supported by the resident mapping and internal absolute pointers; bootstrap segment relocation is not fully verified.',
                      'Original file bytes are unpatched. BABAh/B5B5h and other loader fixups remain unresolved.',
                      'This static file pass complements the post-boot runtime pass; neither substitutes for the other.',
                      'DS and SS are deliberately not assigned the observed post-boot 00EE value.',
                      'Runtime differences may be loader fixups, mutable state, discarded code or reused memory; byte differences alone do not classify them.',
                      'Function boundaries, indirect targets, FLAGS and code/data classification still require review.'])
    report['model_cs'] = model_cs
    if console:
        report['console_dispatch'] = console
    if callback:
        report['observed_relocation_callback'] = dict(**callback, evidence_sha256=sha(args.relocation))
    report['startup_pointer_candidates'] = dict(writer_range='B644..B65D',
        slots={'1209':[0x9dfe], '0061':[0x9dfe], '1362':[0x9dfe,0xb083]},
        callback_writes=[dict(site=site,slot=slot,target=target) for site,(slot,target) in later_writes.items()],
        scope='Initial slot values, both static CPU alternatives and original callback replacements; other writes/hooks are not ruled out',
        edges_sha256=sha(edges))
    if observed:
        report['observed_startup_layout'] = observed
        report['limitations'][0] = 'Original file layout and startup CS verified at captured entry; subsequent relocations, patched pointers and segment changes still require investigation.'
    if args.mkdir_proof:
        report['mkdir_call_target']=mkdir_edge(data,BIAS,args.mkdir_proof,edges,out)
        report['startup_pointer_candidates']['edges_sha256']=sha(edges)
    if args.open_proof:
        report['open_call_targets']=open_edges(data,BIAS,args.open_proof,edges,out)
        report['startup_pointer_candidates']['edges_sha256']=sha(edges)
    if args.vector_proof:
        report['vector_entries']=vector_seeds(data,BIAS,args.vector_proof,seedfile,out)
    if args.pointer_proof:
        report['pointer_entries']=pointer_seeds(data,BIAS,args.pointer_proof,seedfile,out)
    if args.lock_proof:
        report['lock_call_target']=lock_edge(data,BIAS,args.lock_proof,edges,out)
        report['startup_pointer_candidates']['edges_sha256']=sha(edges)
    if args.server_proof:
        report['server_dispatch']=server_seeds(data,BIAS,args.server_proof,seedfile,out)
    if args.interrupt_stack_proof:
        report['interrupt_stack_model']=enable_interrupt_model(command,args.interrupt_stack_proof,out)
    if args.register_return_proof:
        assert args.interrupt_stack_proof
        report['register_return_model']=enable_register_contracts(command,args.register_return_proof,out,environment=False)
    if args.character_proof:
        assert args.register_return_proof
        report['character_register_model']=character_contracts(command,args.character_proof,out)
    if args.frame_proof:
        assert args.character_proof
        report['saved_frame_model']=frame_contracts(command,args.frame_proof,out)
    try:
        env = dict(os.environ, JAVA_TOOL_OPTIONS='-Duser.home=/tmp/gpldos-ghidra-home')
        with (out/'console.log').open('w') as log:
            result = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT)
        report['returncode'] = result.returncode
        summary = out/'analysis/summary.txt'
        assert result.returncode == 0 and summary.exists()
        original = summary.read_text()
        (out/'analysis/generic-export-summary.txt').write_text(original)
        summary.write_text(original.replace('Candidate code end is provisional, based on relocated decoder start.',
                           'Candidate bounds cover the entire original file under the declared 3D60 layout model; consult the manifest for runtime corroboration.'))
        report.update(status='original file export completed; semantic and relocation recovery open',
                      summary=summary.read_text())
        print(report['summary'])
    except Exception as error:
        report.update(status='analysis failed; inspect retained console and partial artifacts',failure=repr(error))
        raise
    finally:
        (out/'manifest.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()

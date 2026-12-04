# SPDX-License-Identifier: GPL-3.0-only
"""Inventory actual recovery gaps without treating interrupts as pointer calls."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def physical(address):
    segment, offset = address.split(':')
    return (int(segment, 16) << 4) + int(offset, 16)


def inventory(path, segment):
    functions = list(csv.DictReader((path / 'functions.csv').open()))
    flows = list(csv.DictReader((path / 'indirect-flows.csv').open()))
    interrupts = [row for row in flows if row['instruction'].startswith('INT ')]
    pointers = [row for row in flows if not row['instruction'].startswith('INT ')]
    # Ghidra may print equivalent segmented addresses differently, including
    # 0000:physical. Normalize before deriving a captured-segment offset.
    gaps = []
    for row in csv.DictReader((path / 'unclassified-ranges.csv').open()):
        start, end = (physical(row[key]) - segment * 16 for key in ('start', 'end'))
        assert 0 <= start <= end <= 0xffff
        assert end - start + 1 == int(row['bytes'])
        gaps.append(dict(start_offset=start, end_offset=end, bytes=end-start+1))
    warnings = []
    for file in sorted((path / 'functions').glob('*.c')):
        messages = [line.strip() for line in file.read_text().splitlines()
                    if 'WARNING:' in line or 'UNRECOVERED_JUMPTABLE' in line]
        if messages:
            warnings.append(dict(file=str(file.relative_to(ROOT)), messages=messages))
    result = dict(directory=str(path.relative_to(ROOT)),
                functions=len(functions),
                failed_functions=[row for row in functions if row['decompiled'] != 'true'],
                software_interrupt_sites=len(interrupts),
                interrupt_vectors=dict(Counter(row['instruction'] for row in interrupts)),
                pointer_flow_sites=len(pointers), pointer_flows=pointers,
                unclassified_bytes=sum(row['bytes'] for row in gaps),
                unclassified_ranges=gaps, functions_with_warnings=warnings,
                evidence_sha256={name: sha(path / name) for name in
                                 ('functions.csv', 'indirect-flows.csv',
                                  'unclassified-ranges.csv', 'format-recovered.c')})
    prototypes = path/'interrupt-prototypes.csv'
    if prototypes.exists():
        rows = list(csv.DictReader(prototypes.open()))
        result['interrupt_prototype_status'] = dict(Counter(row['status'] for row in rows))
        result['interrupt_prototype_evidence_sha256'] = sha(prototypes)
    contracts = path/'register-contracts.csv'
    if contracts.exists():
        rows = list(csv.DictReader(contracts.open()))
        result['register_return_contracts'] = rows
        result['register_return_contracts_sha256'] = sha(contracts)
    contracts = path/'comparator-contracts.csv'
    if contracts.exists():
        result['comparator_contracts'] = list(csv.DictReader(contracts.open()))
        result['comparator_contracts_sha256'] = sha(contracts)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kernel', type=Path, required=True)
    parser.add_argument('--command', type=Path, required=True)
    parser.add_argument('--kernel-file', type=Path)
    parser.add_argument('--runtime-command', type=Path)
    parser.add_argument('--command-resident-map', type=Path)
    parser.add_argument('--command-critical-resident', type=Path)
    parser.add_argument('--command-resident-messages', type=Path)
    parser.add_argument('--command-error-resources', type=Path)
    parser.add_argument('--command-allocation-helper', type=Path)
    parser.add_argument('--command-pointer-table', type=Path)
    parser.add_argument('--command-pointer-init', type=Path)
    parser.add_argument('--command-message-descriptors', type=Path)
    parser.add_argument('--command-startup-messages', type=Path)
    parser.add_argument('--command-startup-tables', type=Path)
    parser.add_argument('--command-numeric-constraints', type=Path)
    parser.add_argument('--command-resident-storage', type=Path)
    parser.add_argument('--command-veneer', type=Path)
    parser.add_argument('--command-resources', type=Path)
    parser.add_argument('--kernel-resources', type=Path)
    parser.add_argument('--kernel-editor-dispatch', type=Path)
    parser.add_argument('--kernel-rmdir-recovery', type=Path)
    parser.add_argument('--kernel-resident-data', type=Path)
    parser.add_argument('--kernel-error-filter', type=Path)
    parser.add_argument('--kernel-block-recovery', type=Path)
    parser.add_argument('--kernel-template-callbacks', type=Path)
    parser.add_argument('--kernel-control-tables', type=Path)
    parser.add_argument('--kernel-call5-recovery', type=Path)
    parser.add_argument('--kernel-template-gateways', type=Path)
    parser.add_argument('--kernel-eight-gateways', type=Path)
    parser.add_argument('--kernel-gateway-patch', type=Path)
    parser.add_argument('--kernel-template-helper-data', type=Path)
    parser.add_argument('--kernel-template-frame', type=Path)
    parser.add_argument('--kernel-device-tables', type=Path)
    parser.add_argument('--kernel-create-error-table', type=Path)
    parser.add_argument('--kernel-exclusive-helper', type=Path)
    parser.add_argument('--command-startup-data', type=Path)
    parser.add_argument('--interrupt-stack-proof', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    kernel, command = args.kernel.resolve(), args.command.resolve()
    km = json.loads((kernel / 'manifest.json').read_text())
    cm = json.loads((command / 'manifest.json').read_text())
    assert sha(ROOT / 'IBMDOS.COM') == km['source_sha256']
    assert sha(ROOT / 'COMMAND.COM') == cm['source_sha256']
    assert km['returncode'] == 0
    assert len(cm['passes']) == 2 and all(p['returncode'] == 0 for p in cm['passes'])
    regions = dict(kernel=inventory(kernel / 'analysis', 6),
                   command_resident=inventory(command / 'resident/analysis', 0x1000),
                   command_transient=inventory(command / 'transient/analysis', 0x2000))
    file_manifest = None
    if args.kernel_file:
        file_path = args.kernel_file.resolve()
        file_manifest = json.loads((file_path/'manifest.json').read_text())
        assert file_manifest['source_sha256'] == km['source_sha256']
        assert file_manifest['returncode'] == 0
        regions['kernel_original_file'] = inventory(file_path/'analysis', file_manifest.get('model_cs', 6))
    editor_dispatch = None
    if args.kernel_editor_dispatch:
        import struct
        editor_dispatch=json.loads(args.kernel_editor_dispatch.read_text())
        assert editor_dispatch['status']=='bounded14-key kernel editor dispatch exported in both layouts'
        assert editor_dispatch['source_sha256']==km['source_sha256']
        source=(ROOT/'IBMDOS.COM').read_bytes()
        assert source[0x46cf-0x3d60:0x46dd-0x3d60].hex()==editor_dispatch['key_bytes_hex']
        assert list(struct.unpack_from('<14H',source,0x46dd-0x3d60))==editor_dispatch['targets']
        assert source[0x46fc-0x3d60:0x4712-0x3d60].hex()=='b10e57bfcf46060e07f2ae075fd1e18be92effa6dd46'
        for record in editor_dispatch['passes']:
            label=record['region'];baseline=ROOT/record['baseline_manifest_path']
            assert sha(baseline)==record['baseline_manifest_sha256']
            expected=kernel/'manifest.json' if label=='resident' else args.kernel_file.resolve()/'manifest.json'
            assert baseline.resolve()==expected.resolve()
            previous=json.loads(baseline.read_text());binary=Path(previous['command'][previous['command'].index('-import')+1])
            recovered=args.kernel_editor_dispatch.resolve().parent/label
            assert sha(recovered/'kernel.bin')==sha(binary)
            key='kernel' if label=='resident' else 'kernel_original_file';old=regions[key]
            new=inventory(recovered/'analysis',previous.get('model_cs',6))
            before={ip for r in old['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            after={ip for r in new['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert len(before-after)==144 and not after-before
            assert new['functions']==old['functions']+11 and not new['failed_functions']
            regions[key]=new
    rmdir_recovery = None
    if args.kernel_rmdir_recovery:
        assert editor_dispatch
        rmdir_recovery=json.loads(args.kernel_rmdir_recovery.read_text())
        assert rmdir_recovery['status']=='native rmdir edge exported in both kernel layouts'
        assert rmdir_recovery['source_sha256']==km['source_sha256']
        assert sha(args.kernel_editor_dispatch)==rmdir_recovery['baseline_manifest_sha256']
        native=ROOT/rmdir_recovery['native_proof_path'];assert sha(native)==rmdir_recovery['native_proof_sha256']
        proof=json.loads(native.read_text());capture=native.parent/'capture'
        assert proof['status']=='native rmdir SI target and local path observed'
        assert sha(capture/'manifest.json')==proof['capture_manifest_sha256']
        for row in json.loads((capture/'manifest.json').read_text())['checkpoints']:
            assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
        expected=set(range(0x6f4f,0x6f81))|set(range(0x6f83,0x7010))
        for label,key,cs in [('resident','kernel',6),('startup','kernel_original_file',file_manifest.get('model_cs',6))]:
            recovered=args.kernel_rmdir_recovery.resolve().parent/label
            assert sha(recovered/'kernel.bin')==sha(args.kernel_editor_dispatch.resolve().parent/label/'kernel.bin')
            old=regions[key];new=inventory(recovered/'analysis',cs)
            before={ip for r in old['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            after={ip for r in new['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert before-after==expected and not after-before and not new['failed_functions']
            new['branch_block_seeds_not_procedure_abi_proofs']=[0x7aff,0x7b1b]
            regions[key]=new
    kernel_block_recovery = None
    if args.kernel_block_recovery:
        assert rmdir_recovery
        kernel_block_recovery=json.loads(args.kernel_block_recovery.read_text())
        assert kernel_block_recovery['status']=='directly referenced orphan kernel blocks exported in both layouts'
        assert kernel_block_recovery['source_sha256']==km['source_sha256']
        assert sha(args.kernel_rmdir_recovery)==kernel_block_recovery['baseline_manifest_sha256']
        source=(ROOT/'IBMDOS.COM').read_bytes()
        for row in kernel_block_recovery['branch_references']:
            site=row['site'];prefix=bytes.fromhex(row['prefix_hex'])
            assert source[site-0x3d60:site-0x3d60+2]==prefix and 0x70<=prefix[0]<=0x7f
            assert (site+2+int.from_bytes(prefix[1:],'little',signed=True))&65535==row['target']
        expected=set(range(0x858a,0x85ca))|set(range(0x85ce,0x85d7))|set(range(0x8817,0x881b))
        for label,key,cs in [('resident','kernel',6),('startup','kernel_original_file',file_manifest.get('model_cs',6))]:
            recovered=args.kernel_block_recovery.resolve().parent/label
            assert sha(recovered/'kernel.bin')==sha(args.kernel_rmdir_recovery.resolve().parent/label/'kernel.bin')
            old=regions[key];new=inventory(recovered/'analysis',cs)
            before={ip for r in old['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            after={ip for r in new['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert before-after==expected and not after-before and not new['failed_functions']
            new['additional_branch_block_seeds_not_procedure_abi_proofs']=kernel_block_recovery['block_seeds']
            regions[key]=new
    kernel_call5_recovery = None
    if args.kernel_call5_recovery:
        assert kernel_block_recovery
        kernel_call5_recovery=json.loads(args.kernel_call5_recovery.read_text())
        assert kernel_call5_recovery['status']=='native low-trampoline CALL5 entry exported in both layouts'
        assert kernel_call5_recovery['source_sha256']==km['source_sha256']
        assert sha(args.kernel_block_recovery)==kernel_call5_recovery['baseline_manifest_sha256']
        native=ROOT/kernel_call5_recovery['native_proof_path'];assert sha(native)==kernel_call5_recovery['native_proof_sha256']
        proof=json.loads(native.read_text());capture=native.parent/'capture'
        assert proof['status']=='native low-trampoline CALL5 entry and rebuilt return frame verified'
        assert sha(capture/'manifest.json')==proof['capture_sha256']
        for row in json.loads((capture/'manifest.json').read_text())['checkpoints']:
            assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
        for label,key,cs in [('resident','kernel',6),('startup','kernel_original_file',file_manifest.get('model_cs',6))]:
            recovered=args.kernel_call5_recovery.resolve().parent/label
            assert sha(recovered/'kernel.bin')==sha(args.kernel_block_recovery.resolve().parent/label/'kernel.bin')
            old=regions[key];new=inventory(recovered/'analysis',cs)
            before={ip for r in old['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            after={ip for r in new['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert before-after==set(range(0x3fd9,0x3ffe)) and not after-before and not new['failed_functions']
            regions[key]=new
    exclusive_helper = None
    if args.kernel_exclusive_helper:
        assert kernel_call5_recovery
        exclusive_helper=json.loads(args.kernel_exclusive_helper.read_text())
        assert exclusive_helper['status']=='exclusive-create helper exported in both kernel layouts'
        assert exclusive_helper['source_sha256']==km['source_sha256']
        assert sha(args.kernel_call5_recovery)==exclusive_helper['baseline_manifest_sha256']
        proof_path=ROOT/'build/pcdos-exclusive-helper-review.json'
        proof=json.loads(proof_path.read_text())
        assert proof['status']=='exclusive-create helper five-byte recovery and native mode branch verified'
        for name,digest in proof['evidence_sha256'].items():assert sha(ROOT/name)==digest
        assert proof['entry']==0x684d and proof['branch_target']==0x6786
        for label,key,cs in [('resident','kernel',6),('startup','kernel_original_file',file_manifest.get('model_cs',6))]:
            recovered=args.kernel_exclusive_helper.resolve().parent/label
            assert sha(recovered/'kernel.bin')==sha(args.kernel_call5_recovery.resolve().parent/label/'kernel.bin')
            old=regions[key];new=inventory(recovered/'analysis',cs)
            before={ip for r in old['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            after={ip for r in new['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert before-after==set(range(0x684d,0x6852)) and not after-before and not new['failed_functions']
            new['exclusive_create_mode_limitations']=proof['limitations']
            regions[key]=new
    runtime_manifest = None
    if args.runtime_command:
        runtime_path = args.runtime_command.resolve()
        runtime_manifest = json.loads((runtime_path/'manifest.json').read_text())
        assert runtime_manifest['source_sha256'] == cm['source_sha256']
        assert len(runtime_manifest['passes']) == 2 and all(p['returncode'] == 0 for p in runtime_manifest['passes'])
        runtime = runtime_manifest['runtime_layout']
        regions['command_runtime_resident'] = inventory(runtime_path/'resident/analysis', runtime['resident_cs'])
        regions['command_runtime_transient'] = inventory(runtime_path/'transient/analysis', runtime['transient_cs'])
    allocation_helper = None
    if args.command_allocation_helper:
        assert args.runtime_command
        allocation_helper=json.loads(args.command_allocation_helper.read_text())
        assert allocation_helper['status']=='omitted38-byte allocation helper exported in original and runtime coordinates'
        assert allocation_helper['source_sha256']==cm['source_sha256']
        assert allocation_helper['baseline_manifest_sha256']==sha(args.runtime_command/'manifest.json')
        recovered=args.command_allocation_helper.resolve().parent/'runtime'
        assert sha(recovered/'resident.bin')==sha(args.runtime_command/'resident.bin')
        old_region=regions['command_runtime_resident']
        new_region=inventory(recovered/'analysis',runtime_manifest['runtime_layout']['resident_cs'])
        old_gaps={ip for r in old_region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        new_gaps={ip for r in new_region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert old_gaps-new_gaps==set(range(0x117a,0x11a0)) and not new_gaps-old_gaps
        assert new_region['functions']==old_region['functions']+1 and not new_region['failed_functions']
        new_region['baseline_directory']=old_region['directory']
        regions['command_runtime_resident']=new_region
    command_veneer = None
    if args.command_veneer:
        assert allocation_helper
        command_veneer=json.loads(args.command_veneer.read_text())
        assert command_veneer['status']=='native INT2F veneer installation and alias far jump verified'
        assert command_veneer['source_sha256']==cm['source_sha256']
        capture_manifest=ROOT/command_veneer['capture_manifest_path']
        assert sha(capture_manifest)==command_veneer['capture_manifest_sha256']
        observations=json.loads(capture_manifest.read_text())
        assert observations['status']=='all declared boot checkpoints captured'
        for row in observations['checkpoints']:assert sha(capture_manifest.parent/row['name']/'ram.bin')==row['ram_sha256']
        entry_export=ROOT/command_veneer['entry_export_path']
        assert sha(entry_export/'manifest.json')==command_veneer['entry_export_sha256']
        assert sha(entry_export/'runtime/resident.bin')==sha(args.runtime_command/'resident.bin')
        old=regions['command_runtime_resident'];new=inventory(entry_export/'runtime/analysis',runtime_manifest['runtime_layout']['resident_cs'])
        before={ip for r in old['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        after={ip for r in new['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert before-after==set(range(0x1c4,0x1c9)) and not after-before
        assert new['functions']==old['functions']+1 and not new['failed_functions']
        regions['command_runtime_resident']=new
    resident_mapping = None
    if args.command_resident_map:
        resident_mapping=json.loads(args.command_resident_map.read_text())
        assert resident_mapping['status']=='native resident byte mapping and preserved low entry candidates verified'
        assert resident_mapping['source_sha256']==cm['source_sha256']
        copy_proof=ROOT/resident_mapping['copy_proof_path'];assert sha(copy_proof)==resident_mapping['copy_proof_sha256'];native_copy=json.loads(copy_proof.read_text());assert native_copy['status']=='full2144-byte native COMMAND resident copy observed' and native_copy['source_sha256']==cm['source_sha256']

        assert resident_mapping['source_manifest_sha256']==sha(command/'manifest.json') and args.runtime_command
        assert resident_mapping['runtime_manifest_sha256']==sha(args.runtime_command/'manifest.json')
        image=(args.runtime_command/'resident.bin').read_bytes();source=(ROOT/'COMMAND.COM').read_bytes();copy=resident_mapping['copy']
        assert source[copy['source_file_start']:copy['source_file_end']]==image[copy['runtime_start']:copy['runtime_end']]
        region=regions['command_resident'];gaps={ip for row in region['unclassified_ranges'] for ip in range(row['start_offset'],row['end_offset']+1)};mapped=set()
        for lo,hi in resident_mapping['source_gap_mapped_ranges']:mapped.update(range(lo,hi))
        assert mapped<=gaps and len(mapped)==resident_mapping['source_gap_bytes_with_runtime_body_mapping']
        runtime_region=regions['command_runtime_resident'];runtime_gaps={ip for row in runtime_region['unclassified_ranges'] for ip in range(row['start_offset'],row['end_offset']+1)}
        assert all(copy['runtime_start']<=ip-copy['shift']<copy['runtime_end'] and ip-copy['shift'] not in runtime_gaps for ip in mapped)
        region['source_gap_bytes_mapped_to_runtime_bodies']=len(mapped)
        region['remaining_unclassified_after_runtime_body_mapping']=len(gaps-mapped)
        region['synthetic_prefix_excluded_from_source_bounds']=256
    if allocation_helper:
        assert resident_mapping
        extra=set(range(0x159a,0x15c0))
        region=regions['command_resident']
        gaps={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert extra<=gaps and extra.isdisjoint(mapped)
        source_image=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670]
        runtime_image=(args.runtime_command/'resident.bin').read_bytes()
        assert source_image[0x159a:0x15c0]==runtime_image[0x117a:0x11a0]
        mapped.update(extra)
        region['supplemental_runtime_mapped_code_bytes']=38
        region['remaining_unclassified_after_runtime_body_mapping']-=38
    resident_messages = None
    if args.command_resident_messages:
        resident_messages=json.loads(args.command_resident_messages.read_text());assert resident_messages['status']=='24 resident length-prefixed messages byte-accounted and runtime-matched' and resident_messages['source_sha256']==cm['source_sha256']
        assert args.runtime_command and resident_messages['runtime_manifest_sha256']==sha(args.runtime_command/'manifest.json') and resident_messages['runtime_resident_sha256']==sha(args.runtime_command/'resident.bin')
        original=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670];runtime=(args.runtime_command/'resident.bin').read_bytes();cursor=resident_messages['start_offset']
        for entry in resident_messages['entries']:
            assert entry['offset']==cursor and original[cursor]==entry['length'];end=cursor+1+entry['length'];assert original[cursor+1:end].hex()==entry['payload_hex'] and original[cursor:end]==runtime[cursor:end];cursor=end
        assert cursor==resident_messages['end_offset_exclusive'];known_messages=set(range(resident_messages['start_offset'],cursor));assert len(known_messages)==491
        for label in ('command_resident','command_runtime_resident'):
            region=regions[label];gaps={ip for row in region['unclassified_ranges'] for ip in range(row['start_offset'],row['end_offset']+1)};assert known_messages<=gaps
            if label=='command_resident' and resident_mapping:assert known_messages.isdisjoint(mapped)
            region['classified_resident_message_bytes']=491
            region['remaining_unclassified_after_resident_classification']=region.get('remaining_unclassified_after_runtime_body_mapping',region['unclassified_bytes'])-491
    error_resources = None
    if args.command_error_resources:
        error_resources=json.loads(args.command_error_resources.read_text());assert error_resources['status']=='59 COMMAND error messages and indexed tables fully byte-accounted' and error_resources['source_sha256']==cm['source_sha256']
        assert args.runtime_command and error_resources['runtime_manifest_sha256']==sha(args.runtime_command/'manifest.json') and error_resources['runtime_resident_sha256']==sha(args.runtime_command/'resident.bin')
        original=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670];runtime=(args.runtime_command/'resident.bin').read_bytes();known_errors=set();targets=set()
        for bank in error_resources['banks'].values():
            for entry in bank:
                lo=entry['offset'];hi=lo+1+entry['length'];assert original[lo]==entry['length'] and original[lo+1:hi].hex()==entry['payload_hex'];known_errors.update(range(lo,hi));targets.add(lo)
        for table in error_resources['tables']:
            lo,hi=table['start_offset'],table['end_offset_exclusive'];assert original[lo:hi].hex()==table['payload_hex'] and set(table['targets'])<=(targets|{0});known_errors.update(range(lo,hi))
        assert known_errors==set(range(0x793,0xd54)) and len(known_errors)==1473
        lo,hi=error_resources['runtime_retained_range'];retained=set(range(lo,hi));assert len(retained)==429 and original[lo:hi]==runtime[lo:hi]
        for label,classified in [('command_resident',known_errors),('command_runtime_resident',retained)]:
            region=regions[label];gaps={ip for row in region['unclassified_ranges'] for ip in range(row['start_offset'],row['end_offset']+1)};assert classified<=gaps
            if label=='command_resident' and resident_mapping:assert classified.isdisjoint(mapped)
            if resident_messages:assert classified.isdisjoint(known_messages)
            region['classified_extended_error_resource_bytes']=len(classified)
            region['remaining_unclassified_after_resident_classification']=region.get('remaining_unclassified_after_resident_classification',region.get('remaining_unclassified_after_runtime_body_mapping',region['unclassified_bytes']))-len(classified)
    message_descriptors = None
    if args.command_message_descriptors:
        assert args.runtime_command
        message_descriptors=json.loads(args.command_message_descriptors.read_text())
        assert message_descriptors['status']=='five native message descriptors and odd-selector preservation verified'
        assert message_descriptors['source_sha256']==cm['source_sha256']
        assert message_descriptors['runtime_sha256']==sha(args.runtime_command/'resident.bin')
        original=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670]
        image=(args.runtime_command/'resident.bin').read_bytes()
        assert original[0x77f:0x793].hex()==message_descriptors['source_payload_hex']
        assert image[0x77f:0x793].hex()==message_descriptors['runtime_payload_hex']
        capture=args.command_message_descriptors.parent/'capture'
        assert sha(capture/'manifest.json')==message_descriptors['capture_sha256']
        observations=json.loads((capture/'manifest.json').read_text())
        assert observations['status']=='all declared boot checkpoints captured'
        for row in observations['checkpoints']:assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
        classified=set(range(0x77f,0x793))
        for label in ('command_resident','command_runtime_resident'):
            region=regions[label]
            gaps={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert classified<=gaps
            if label=='command_resident' and resident_mapping:assert classified.isdisjoint(mapped)
            if resident_messages:assert classified.isdisjoint(known_messages)
            if error_resources:assert classified.isdisjoint(known_errors)
            region['classified_message_descriptor_bytes']=20
            region['remaining_unclassified_after_resident_classification']=region.get('remaining_unclassified_after_resident_classification',region['unclassified_bytes'])-20
    pointer_table = None
    if args.command_pointer_table:
        assert args.command_pointer_init and args.runtime_command
        import struct
        pointer_table=json.loads(args.command_pointer_table.read_text())
        init=json.loads(args.command_pointer_init.read_text())
        assert pointer_table['status']=='eleven startup relative pointers match initialized runtime slots'
        assert init['status']=='native eleven-pointer initialization loop verified'
        assert pointer_table['source_sha256']==init['source_sha256']==cm['source_sha256']
        assert pointer_table['runtime_sha256']==sha(args.runtime_command/'resident.bin')
        assert pointer_table['entries']==init['entries']
        capture=args.command_pointer_init.parent/'capture'
        assert sha(capture/'manifest.json')==init['capture_sha256']
        capture_manifest=json.loads((capture/'manifest.json').read_text())
        assert capture_manifest['status']=='all declared boot checkpoints captured'
        for row in capture_manifest['checkpoints']:assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
        original=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670]
        for i,entry in enumerate(pointer_table['entries']):
            assert struct.unpack_from('<H',original,0x274e+i*2)[0]==entry['relative_offset']
            assert entry['target']==entry['relative_offset']+0x940 and entry['slot']==0x104+i*4
        region=regions['command_resident'];known_table=set(range(0x274e,0x2764))
        gaps={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert known_table<=gaps and (not resident_mapping or known_table.isdisjoint(mapped))
        if resident_messages:assert known_table.isdisjoint(known_messages)
        if error_resources:assert known_table.isdisjoint(known_errors)
        region['classified_startup_pointer_table_bytes']=22
        region['remaining_unclassified_after_resident_classification']=region.get('remaining_unclassified_after_resident_classification',region['unclassified_bytes'])-22
    startup_messages = None
    if args.command_startup_messages:
        import struct
        startup_messages=json.loads(args.command_startup_messages.read_text())
        assert startup_messages['status']=='20 startup messages and terminated15-entry help table byte-accounted'
        assert startup_messages['source_sha256']==cm['source_sha256']
        original=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670]
        cursor=0x2232
        for entry in startup_messages['entries']:
            assert entry['offset']==cursor and original[cursor]==entry['length']
            end=cursor+1+entry['length']
            assert original[cursor+1:end].hex()==entry['payload_hex']
            cursor=end
        assert cursor==0x272e and len(startup_messages['entries'])==20
        targets=list(struct.unpack_from('<16H',original,0x272e))
        assert targets==startup_messages['help_targets'] and targets[-1]==0
        assert targets[:-1]==[e['offset'] for e in startup_messages['entries'][5:]]
        assert original[0x272e:0x274e].hex()==startup_messages['table_payload_hex']
        assert original[0x1441:0x1448].hex()=='8bf2ac33c98ac8'
        assert original[0x1e90:0x1e9f].hex()=='be2e27ad0bc074078bd0e89df5ebf4'
        known_startup=set(range(0x2232,0x274e))
        region=regions['command_resident']
        gaps={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert known_startup<=gaps
        if resident_mapping:assert known_startup.isdisjoint(mapped)
        if resident_messages:assert known_startup.isdisjoint(known_messages)
        if error_resources:assert known_startup.isdisjoint(known_errors)
        if pointer_table:assert known_startup.isdisjoint(known_table)
        region['classified_startup_message_bytes']=1308
        region['remaining_unclassified_after_resident_classification']=region.get('remaining_unclassified_after_resident_classification',region['unclassified_bytes'])-1308
    startup_tables = None
    if args.command_startup_tables:
        import struct
        assert args.runtime_command
        startup_tables=json.loads(args.command_startup_tables.read_text())
        assert startup_tables['status']=='startup parser header and12 descriptors byte-accounted'
        assert startup_tables['source_sha256']==cm['source_sha256']
        assert startup_tables['runtime_manifest_sha256']==sha(args.runtime_command/'manifest.json')
        assert startup_tables['transient_sha256']==sha(args.runtime_command/'transient.bin')
        original=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670]
        transient=(args.runtime_command/'transient.bin').read_bytes()
        assert transient[0x4b68:0x4b73].hex()=='268a4f0832ede30d8d6f09'
        assert transient[0x4b89:0x4b95].hex()=='26807e0000740345ebf645c3'
        assert list(struct.unpack_from('<2H',original,0x216d))==startup_tables['positional_pointers']==[0x2189,0x2189]
        assert list(struct.unpack_from('<11H',original,0x2172))==startup_tables['switch_pointers']
        known_options=set()
        for row in startup_tables['ranges']:
            lo,hi=row['start'],row['end_exclusive']
            assert original[lo:hi].hex()==row['payload_hex'] and known_options.isdisjoint(range(lo,hi))
            known_options.update(range(lo,hi))
        assert len(known_options)==176 and startup_tables['bytes']==176
        for entry in startup_tables['entries']:
            base=entry['offset'];cursor=base+9
            assert list(struct.unpack_from('<4H',original,base))==entry['header_words']
            assert original[base+8]==entry['name_count']==len(entry['names'])
            for name in entry['names']:
                payload=name.encode('ascii')+b'\0'
                assert original[cursor:cursor+len(payload)]==payload
                cursor+=len(payload)
            assert cursor==entry['end_offset_exclusive']
        region=regions['command_resident']
        gaps={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert known_options<=gaps
        if resident_mapping:assert known_options.isdisjoint(mapped)
        if startup_messages:assert known_options.isdisjoint(known_startup)
        if pointer_table:assert known_options.isdisjoint(known_table)
        region['classified_startup_option_bytes']=176
        region['remaining_unclassified_after_resident_classification']=region.get('remaining_unclassified_after_resident_classification',region['unclassified_bytes'])-176
    numeric_constraints = None
    if args.command_numeric_constraints:
        assert args.runtime_command
        numeric_constraints=json.loads(args.command_numeric_constraints.read_text())
        assert numeric_constraints['status']=='11-byte startup numeric range and four native boundaries verified'
        assert numeric_constraints['source_sha256']==cm['source_sha256']
        assert numeric_constraints['transient_sha256']==sha(args.runtime_command/'transient.bin')
        original=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670]
        assert original[0x21c2:0x21cd].hex()==numeric_constraints['payload_hex']
        transient=(args.runtime_command/'transient.bin').read_bytes()
        for check in numeric_constraints['consumer_checks']:
            offset=check['offset'];prefix=bytes.fromhex(check['prefix_hex'])
            assert transient[offset:offset+len(prefix)]==prefix
        native=ROOT/numeric_constraints['native_proof_path']
        assert sha(native)==numeric_constraints['native_proof_sha256']
        proof=json.loads(native.read_text());capture=native.parent/'capture'
        assert sha(capture/'manifest.json')==proof['capture_sha256']
        for row in json.loads((capture/'manifest.json').read_text())['checkpoints']:
            assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
        known_numeric=set(range(0x21c2,0x21cd))
        region=regions['command_resident']
        gaps={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert known_numeric<=gaps
        if startup_tables:assert known_numeric.isdisjoint(known_options)
        if startup_messages:assert known_numeric.isdisjoint(known_startup)
        if resident_mapping:assert known_numeric.isdisjoint(mapped)
        region['classified_startup_numeric_bytes']=11
        region['remaining_unclassified_after_resident_classification']=region.get('remaining_unclassified_after_resident_classification',region['unclassified_bytes'])-11
    resident_storage = None
    if args.command_resident_storage:
        assert args.runtime_command
        resident_storage=json.loads(args.command_resident_storage.read_text())
        assert resident_storage['status']=='64-byte native scratch buffer and56 startup string bytes verified'
        assert resident_storage['source_sha256']==cm['source_sha256']
        assert resident_storage['runtime_sha256']==sha(args.runtime_command/'resident.bin')
        original=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670]
        image=(args.runtime_command/'resident.bin').read_bytes()
        assert original[0x1567:0x1571]==image[0x1147:0x1151]==bytes.fromhex('bab404b94000b43fcd21')
        assert original[0x4b4:0x4f4]==bytes(64)
        native=ROOT/resident_storage['native_proof_path'];assert sha(native)==resident_storage['native_proof_sha256']
        proof=json.loads(native.read_text());capture=native.parent/'capture'
        assert sha(capture/'manifest.json')==proof['capture_manifest_sha256']
        for row in json.loads((capture/'manifest.json').read_text())['checkpoints']:
            assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
        scratch=set(range(0x4b4,0x4f4));startup_strings=set()
        for string in resident_storage['strings']:
            lo,hi=string['start'],string['end_exclusive'];prefix=bytes.fromhex(string['consumer_prefix_hex']);offset=string['consumer']
            assert original[lo:hi].hex()==string['payload_hex'] and original[hi-1]==0 and 0 not in original[lo:hi-1]
            assert original[offset:offset+len(prefix)]==prefix and startup_strings.isdisjoint(range(lo,hi))
            startup_strings.update(range(lo,hi))
        assert len(startup_strings)==56 and scratch.isdisjoint(startup_strings)
        for label,classified in [('command_resident',scratch|startup_strings),('command_runtime_resident',scratch)]:
            region=regions[label];gaps={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert classified<=gaps
            if label=='command_resident':
                if resident_mapping:assert classified.isdisjoint(mapped)
                if startup_tables:assert classified.isdisjoint(known_options)
                if startup_messages:assert classified.isdisjoint(known_startup)
                if numeric_constraints:assert classified.isdisjoint(known_numeric)
            if resident_messages:assert classified.isdisjoint(known_messages)
            if error_resources:assert classified.isdisjoint(known_errors)
            region['classified_scratch_and_string_bytes']=len(classified)
            region['remaining_unclassified_after_resident_classification']=region.get('remaining_unclassified_after_resident_classification',region['unclassified_bytes'])-len(classified)
    if command_veneer:
        original=bytes(256)+(ROOT/'COMMAND.COM').read_bytes()[:0x2670]
        assert original[0x1c4:0x1c9].hex()=='ea35010000'
        assert original[0x1e23:0x1e38].hex()=='bac40183ea108cd8408ed8b82f25cd211f8c1ec701'
        region=regions['command_resident'];veneer_bytes=set(range(0x1c4,0x1c9))
        gaps={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert veneer_bytes<=gaps
        if resident_mapping:assert veneer_bytes.isdisjoint(mapped)
        region['classified_relocated_veneer_code_bytes']=5
        region['remaining_unclassified_after_resident_classification']=region.get('remaining_unclassified_after_resident_classification',region['unclassified_bytes'])-5
    resources = None
    if args.command_resources:
        resources = json.loads(args.command_resources.read_text())
        assert resources['source_sha256'] == cm['source_sha256']
        assert resources['status'] == 'message-block structure and complete byte accounting verified'
        source = (ROOT/'COMMAND.COM').read_bytes()[0x2670:]
        known = set()
        for block in resources['blocks']:
            assert block['all_block_bytes_accounted_for']
            for entry in block['entries']:
                start = entry['string_offset']
                assert source[start] == entry['length']
                assert source[start+1:start+1+entry['length']].hex() == entry['payload_hex']
            known.update(range(block['start_offset'],block['end_offset_exclusive']))
        assert len(known) == resources['classified_resource_bytes']
        for name in ('command_transient','command_runtime_transient'):
            if name not in regions:
                continue
            region = regions[name]
            gaps = set()
            for gap in region['unclassified_ranges']:
                gaps.update(range(gap['start_offset'],gap['end_offset']+1))
            assert known <= gaps
            region['classified_message_resource_bytes'] = len(known)
            region['remaining_unclassified_after_message_resources'] = len(gaps-known)
    kernel_resources = None
    if args.kernel_resources:
        kernel_resources=json.loads(args.kernel_resources.read_text())
        assert kernel_resources['status'] in ('four kernel dispatch data ranges byte-verified','five kernel dispatch data ranges byte-verified')
        assert kernel_resources['source_sha256']==km['source_sha256']
        original=(ROOT/'IBMDOS.COM').read_bytes();known=set()
        for row in kernel_resources['ranges']:
            lo,hi=row['start_offset'],row['end_offset_exclusive']
            assert original[lo-0x3d60:hi-0x3d60].hex()==row['payload_hex']
            known.update(range(lo,hi))
        assert len(known)==kernel_resources['classified_data_bytes']
        for label,export in [('kernel',kernel),('kernel_original_file',args.kernel_file)]:
            if label not in regions:continue
            record=next(r for r in kernel_resources['regions'] if (ROOT/r['export']).resolve()==export.resolve())
            assert record['manifest_sha256']==sha(export/'manifest.json')
            region=regions[label];gaps={ip for row in region['unclassified_ranges'] for ip in range(row['start_offset'],row['end_offset']+1)}
            assert known<=gaps
            region['classified_dispatch_data_bytes']=len(known)
            region['remaining_unclassified_after_dispatch_data']=len(gaps-known)
        if 'startup_replacements' in kernel_resources:
            replacement=kernel_resources['startup_replacements'];proof=ROOT/replacement['proof_path'];assert sha(proof)==replacement['proof_sha256']
            region=regions['kernel_original_file'];gaps={ip for row in region['unclassified_ranges'] for ip in range(row['start_offset'],row['end_offset']+1)}
            code_start,code_end=replacement['source_code_range'];code_bytes=set(range(code_start,code_end));signature_bytes=set()
            for row in replacement['signature_ranges']:
                lo,hi=row['start_offset'],row['end_offset_exclusive'];assert original[lo-0x3d60:hi-0x3d60].hex()==row['payload_hex'];signature_bytes.update(range(lo,hi))
            assert len(code_bytes)==102 and len(signature_bytes)==234 and code_bytes.isdisjoint(signature_bytes) and (code_bytes|signature_bytes)<=gaps
            region['classified_signature_data_bytes']=len(signature_bytes)
            region['separately_analyzed_copied_code_bytes']=len(code_bytes)
            region['remaining_unclassified_after_all_classification']=len(gaps-known-code_bytes-signature_bytes)
        if 'initialization_objects' in kernel_resources:
            objects=kernel_resources['initialization_objects'];proof=ROOT/objects['proof_path'];assert sha(proof)==objects['proof_sha256']
            region=regions['kernel_original_file'];gaps={ip for row in region['unclassified_ranges'] for ip in range(row['start_offset'],row['end_offset']+1)};template_data=set()
            for item in objects['objects']:
                lo,hi=item['source_start'],item['source_end_exclusive'];assert original[lo-0x3d60:hi-0x3d60].hex()==item['payload_hex'];template_data.update(range(lo,hi))
            lo,hi=objects['embedded_code_range'];template_code=set(range(lo,hi));assert len(template_data)==204 and len(template_code)==9 and template_code.isdisjoint(template_data) and (template_data|template_code)<=gaps
            region['classified_initialization_data_bytes']=204;region['separately_analyzed_initialization_code_bytes']=9
            region['remaining_unclassified_after_all_classification']=region.get('remaining_unclassified_after_all_classification',region['remaining_unclassified_after_dispatch_data'])-213
        if 'resident_patch_material' in kernel_resources:
            patch=kernel_resources['resident_patch_material'];proof=ROOT/patch['proof_path'];assert sha(proof)==patch['proof_sha256'];patch_data=set();patch_code=set()
            for item in patch['data_ranges']+patch['code_ranges']:
                lo,hi=item['start_offset'],item['end_offset_exclusive'];assert original[lo-0x3d60:hi-0x3d60].hex()==item['payload_hex']
            for item in patch['data_ranges']:patch_data.update(range(item['start_offset'],item['end_offset_exclusive']))
            for item in patch['code_ranges']:patch_code.update(range(item['start_offset'],item['end_offset_exclusive']))
            assert len(patch_data)==98 and len(patch_code)==68 and patch_data.isdisjoint(patch_code) and (patch_data|patch_code).isdisjoint(known)
            for label in ('kernel','kernel_original_file'):
                if label not in regions:continue
                region=regions[label];gaps={ip for row in region['unclassified_ranges'] for ip in range(row['start_offset'],row['end_offset']+1)};assert (patch_data|patch_code)<=gaps
                region['classified_host_patch_data_bytes']=98;region['separately_analyzed_host_patch_code_bytes']=68
                region['remaining_unclassified_after_all_classification']=region.get('remaining_unclassified_after_all_classification',region['remaining_unclassified_after_dispatch_data'])-166
    if editor_dispatch:
        editor_data=set(range(0x46cf,0x46f9))
        for label in ('kernel','kernel_original_file'):
            region=regions[label];gaps={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert editor_data<=gaps
            if kernel_resources:
                existing={ip for row in kernel_resources['ranges'] for ip in range(row['start_offset'],row['end_offset_exclusive'])}
            else:existing=set()
            additional=editor_data-existing
            region['verified_editor_dispatch_data_bytes']=42
            region['additional_editor_dispatch_data_bytes']=len(additional)
            region['remaining_unclassified_after_all_classification']=region.get('remaining_unclassified_after_all_classification',region.get('remaining_unclassified_after_dispatch_data',region['unclassified_bytes']))-len(additional)
    resident_kernel_data = None
    if args.kernel_resident_data:
        resident_kernel_data=json.loads(args.kernel_resident_data.read_text())
        assert resident_kernel_data['status']=='189 kernel message and character-table bytes consumer-verified'
        assert resident_kernel_data['source_sha256']==km['source_sha256']
        source=(ROOT/'IBMDOS.COM').read_bytes();classified=set()
        for row in resident_kernel_data['ranges']:
            lo,hi=row['start'],row['end_exclusive']
            assert source[lo-0x3d60:hi-0x3d60].hex()==row['payload_hex']
            assert classified.isdisjoint(range(lo,hi));classified.update(range(lo,hi))
        assert classified==set(range(0x4651,0x46cf))|set(range(0x8bb4,0x8bf3)) and len(classified)==189
        for row in resident_kernel_data['consumer_checks']:
            offset=row['offset'];prefix=bytes.fromhex(row['prefix_hex'])
            assert source[offset-0x3d60:offset-0x3d60+len(prefix)]==prefix
        native=ROOT/resident_kernel_data['native_character_proof_path']
        assert sha(native)==resident_kernel_data['native_character_proof_sha256']
        if kernel_resources:
            existing={ip for row in kernel_resources['ranges'] for ip in range(row['start_offset'],row['end_offset_exclusive'])}
            assert classified.isdisjoint(existing)
        for label in ('kernel','kernel_original_file'):
            if label not in regions:continue
            region=regions[label];gaps={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert classified<=gaps
            region['classified_fixed_messages_and_character_data_bytes']=189
            region['remaining_unclassified_after_all_classification']=region.get('remaining_unclassified_after_all_classification',region.get('remaining_unclassified_after_dispatch_data',region['unclassified_bytes']))-189
    kernel_error_filter = None
    if args.kernel_error_filter:
        kernel_error_filter=json.loads(args.kernel_error_filter.read_text())
        assert kernel_error_filter['status']=='179-byte counted kernel error-filter table fully accounted'
        assert kernel_error_filter['source_sha256']==km['source_sha256']
        source=(ROOT/'IBMDOS.COM').read_bytes();cursor=0x3d6b
        for row in kernel_error_filter['entries']:
            assert row['offset']==cursor and source[cursor-0x3d60]==row['service']
            count=source[cursor-0x3d60+1];assert count==row['count']==len(row['error_bytes'])
            assert list(source[cursor-0x3d60+2:cursor-0x3d60+2+count])==row['error_bytes']
            cursor+=count+2;assert cursor==row['end_exclusive']
        assert len(kernel_error_filter['entries'])==34 and cursor==0x3e1d and source[cursor-0x3d60]==255
        for row in kernel_error_filter['consumer_checks']:
            offset=row['offset'];prefix=bytes.fromhex(row['prefix_hex'])
            assert source[offset-0x3d60:offset-0x3d60+len(prefix)]==prefix
        classified=set(range(0x3d6b,0x3e1e))
        for label in ('kernel','kernel_original_file'):
            if label not in regions:continue
            region=regions[label];gaps={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert classified<=gaps
            region['classified_counted_error_filter_bytes']=179
            region['remaining_unclassified_after_all_classification']=region.get('remaining_unclassified_after_all_classification',region.get('remaining_unclassified_after_dispatch_data',region['unclassified_bytes']))-179
    template_callbacks = None
    if args.kernel_template_callbacks:
        import struct
        template_callbacks=json.loads(args.kernel_template_callbacks.read_text())
        assert template_callbacks['status']=='copied template callbacks exported; indirect frame semantics open'
        assert template_callbacks['source_sha256']==km['source_sha256']
        source=(ROOT/'IBMDOS.COM').read_bytes();root=args.kernel_template_callbacks.resolve().parent
        image=(root/'template.bin').read_bytes();assert sha(root/'template.bin')==template_callbacks['template_sha256']
        copy_path=ROOT/'build/pcdos-template-copy-v1/manifest.json';copy=json.loads(copy_path.read_text())
        assert sha(copy_path)==template_callbacks['copy_proof_sha256']
        assert source[copy['file_offset']:copy['file_offset']+len(image)]==image
        template_inventory=inventory(root/'analysis',copy['destination_segment'])
        gaps={ip for r in template_inventory['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        body=set(range(0x10e8,0x136a))-gaps
        expected=set(range(0x10e8,0x1116))|set(range(0x1167,0x11de))|set(range(0x120d,0x1216))
        assert body==expected and not template_inventory['failed_functions']
        extra=body-set(range(0x120d,0x1216));assert len(extra)==165
        table=set(range(0x8c54,0x8c60))
        for slot,target in [(0x8c54,0x10e8),(0x8c58,0x10fc),(0x8c5c,0x1110)]:
            assert struct.unpack_from('<HH',source,slot-0x3d60)==(target,0)
        for site,slot in [(0xb624,0x8c56),(0xb629,0x8c5a),(0xb62e,0x8c5e)]:
            assert source[site-0x3d60:site-0x3d60+5]==bytes.fromhex('2e8c1e')+struct.pack('<H',slot)
        for label in ('kernel','kernel_original_file'):
            if label not in regions:continue
            region=regions[label];unclassified={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert table<=unclassified
            classified=set(table)
            if label=='kernel_original_file':
                mapped={copy['source_offset']+ip for ip in extra};assert mapped<=unclassified and table.isdisjoint(mapped)
                classified.update(mapped);region['separately_analyzed_template_callback_code_bytes']=165
            region['classified_template_callback_pointer_bytes']=12
            region['remaining_unclassified_after_all_classification']-=len(classified)
    kernel_control_tables = None
    if args.kernel_control_tables:
        kernel_control_tables=json.loads(args.kernel_control_tables.read_text())
        assert kernel_control_tables['status']=='18 kernel control-table and segment bytes consumer-verified'
        assert kernel_control_tables['source_sha256']==km['source_sha256']
        source=(ROOT/'IBMDOS.COM').read_bytes();classified=set()
        for row in kernel_control_tables['ranges']:
            lo,hi=row['start'],row['end_exclusive']
            assert source[lo-0x3d60:hi-0x3d60].hex()==row['payload_hex'] and classified.isdisjoint(range(lo,hi))
            classified.update(range(lo,hi))
        assert classified==set(range(0x3d67,0x3d69))|set(range(0x3ef8,0x3efc))|set(range(0x4182,0x418e))
        for row in kernel_control_tables['consumer_checks']:
            offset=row['offset'];prefix=bytes.fromhex(row['prefix_hex'])
            assert source[offset-0x3d60:offset-0x3d60+len(prefix)]==prefix
        for label in ('kernel','kernel_original_file'):
            if label not in regions:continue
            region=regions[label];gaps={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert classified<=gaps
            region['classified_control_table_bytes']=18
            region['remaining_unclassified_after_all_classification']-=18
    template_gateways = None
    if args.kernel_template_gateways:
        assert template_callbacks and 'kernel_original_file' in regions
        template_gateways=json.loads(args.kernel_template_gateways.read_text())
        assert template_gateways['source_sha256']==km['source_sha256'] and len(template_gateways['gateways'])==6
        root=args.kernel_template_gateways.resolve().parent;image=(root/'template.bin').read_bytes()
        assert sha(root/'template.bin')==template_callbacks['template_sha256']
        item=inventory(root/'analysis',0xee)
        gaps={ip for r in item['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        body=set(range(0x10a0,0x136a))-gaps
        expected=set(range(0x10a0,0x10dc))|set(range(0x10e8,0x1116))|set(range(0x1167,0x11de))|set(range(0x120d,0x1216))
        assert body==expected and not item['failed_functions']
        listing=(root/'analysis/listing.asm').read_text()
        for ip in (0x10f7,0x110b,0x1115):assert f'00ee:{ip:04x}  ' in listing
        for gateway in template_gateways['gateways']:
            lo=gateway['entry'];assert image[lo:lo+10].hex()==gateway['payload_hex']
            assert image[lo:lo+2]==bytes.fromhex('eb03')
            assert image[lo+5:lo+8]==bytes.fromhex('2eff2e')
        for name,digest in template_gateways['exit_proof_sha256'].items():
            native=ROOT/'build'/name/'manifest.json';assert sha(native)==digest
            assert json.loads(native.read_text())['source_sha256']==km['source_sha256']
        copy=json.loads((ROOT/'build/pcdos-template-copy-v1/manifest.json').read_text())
        classified={copy['source_offset']+i for i in range(0x10a0,0x10dc)}|{copy['source_offset']+i for i in range(0x106c,0x1084)}
        assert len(classified)==84
        source=(ROOT/'IBMDOS.COM').read_bytes()
        for lo,hi in [(0x10a0,0x10dc),(0x106c,0x1084)]:assert source[copy['file_offset']+lo:copy['file_offset']+hi]==image[lo:hi]
        region=regions['kernel_original_file'];raw={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert classified<=raw
        region['separately_analyzed_template_gateway_code_bytes']=60
        region['classified_template_gateway_pointer_bytes']=24
        region['remaining_unclassified_after_all_classification']-=84
    eight_gateways = None
    if args.kernel_eight_gateways:
        assert template_gateways and args.kernel_gateway_patch
        eight_gateways=json.loads(args.kernel_eight_gateways.read_text())
        assert eight_gateways['source_sha256']==km['source_sha256'] and len(eight_gateways['gateways'])==8
        root=args.kernel_eight_gateways.resolve().parent;image=(root/'template.bin').read_bytes()
        assert sha(root/'template.bin')==template_gateways['template_sha256']
        recovered=inventory(root/'analysis',0xee)
        gaps={ip for r in recovered['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        body=set(range(0x108c,0x136a))-gaps
        expected=set(range(0x108c,0x10dc))|set(range(0x10e8,0x1116))|set(range(0x1167,0x11de))|set(range(0x120d,0x1216))
        assert body==expected and not recovered['failed_functions']
        source=(ROOT/'IBMDOS.COM').read_bytes();patch=json.loads(args.kernel_gateway_patch.read_text())
        assert patch['status']=='native eight-gateway patch loop and16-byte table verified'
        assert patch['source_sha256']==km['source_sha256']
        assert patch['targets']==[0x108c+i*10 for i in range(8)]
        assert source[0xba94-0x3d60:0xbaa4-0x3d60].hex()==patch['table_payload_hex']
        capture=args.kernel_gateway_patch.parent/'capture'
        assert sha(capture/'manifest.json')==patch['capture_manifest_sha256']
        for row in json.loads((capture/'manifest.json').read_text())['checkpoints']:
            assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
        extra_code=set(range(0xcb4c,0xcb60));extra_data=set(range(0xcb24,0xcb2c))|set(range(0xba94,0xbaa4))
        assert len(extra_code)==20 and len(extra_data)==24 and extra_code.isdisjoint(extra_data)
        for lo,hi in [(0x108c,0x10a0),(0x1064,0x106c)]:assert source[0xbac0+lo-0x3d60:0xbac0+hi-0x3d60]==image[lo:hi]
        region=regions['kernel_original_file'];raw={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert (extra_code|extra_data)<=raw
        region['additional_template_gateway_code_bytes']=20
        region['additional_template_gateway_pointer_bytes']=8
        region['classified_gateway_patch_table_bytes']=16
        region['remaining_unclassified_after_all_classification']-=44
    template_helper_data = None
    if args.kernel_template_helper_data:
        assert template_callbacks
        template_helper_data=json.loads(args.kernel_template_helper_data.read_text())
        assert template_helper_data['status']=='31 template helper data bytes consumer-verified'
        assert template_helper_data['source_sha256']==km['source_sha256']
        source=(ROOT/'IBMDOS.COM').read_bytes();classified=set()
        for item in template_helper_data['objects']:
            lo,hi=item['source_start'],item['source_end_exclusive']
            assert lo==0xbac0+item['template_start'] and hi==0xbac0+item['template_end_exclusive']
            assert source[lo-0x3d60:hi-0x3d60].hex()==item['payload_hex'] and classified.isdisjoint(range(lo,hi))
            classified.update(range(lo,hi))
        expected=set(range(0xcb48,0xcb4c))|set(range(0xcc23,0xcc27))|set(range(0xcd78,0xcd8f))
        assert classified==expected and len(classified)==31
        native=ROOT/template_helper_data['native_proof_path'];assert sha(native)==template_helper_data['native_proof_sha256']
        proof=json.loads(native.read_text());assert proof['status']=='native alternate template helper stack switch and restoration verified'
        capture=native.parent/'capture';assert sha(capture/'manifest.json')==proof['capture_manifest_sha256']
        for row in json.loads((capture/'manifest.json').read_text())['checkpoints']:
            assert sha(capture/row['name']/'ram.bin')==row['ram_sha256']
        region=regions['kernel_original_file'];raw={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert classified<=raw
        region['classified_template_helper_state_and_message_bytes']=31
        region['remaining_unclassified_after_all_classification']-=31
    template_frame = None
    if args.kernel_template_frame:
        assert eight_gateways
        template_frame=json.loads(args.kernel_template_frame.read_text())
        assert template_frame['status']=='native original kernel/template/child frame handoff verified'
        for name,digest in template_frame['evidence_sha256'].items():
            assert sha(ROOT/name)==digest
        root=ROOT/'build/pcdos-template-frame-candidate-v1'
        manifest=json.loads((root/'manifest.json').read_text())
        assert manifest['source_sha256']==km['source_sha256']
        assert sha(root/'template.bin')==eight_gateways['template_sha256']
        recovered=inventory(root/'analysis',0xee)
        gaps={ip for r in recovered['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        body=set(range(0x108c,0x136a))-gaps
        prior=set(range(0x108c,0x10dc))|set(range(0x10e8,0x1116))|set(range(0x1167,0x11de))|set(range(0x120d,0x1216))
        extra=set(range(0x1116,0x112e))|set(range(0x1157,0x1163))
        assert body==prior|extra and len(extra)==36 and not recovered['failed_functions']
        source=(ROOT/'IBMDOS.COM').read_bytes();image=(root/'template.bin').read_bytes()
        for lo,hi in [(0x1116,0x112e),(0x1157,0x1163)]:
            assert source[0xbac0+lo-0x3d60:0xbac0+hi-0x3d60]==image[lo:hi]
        classified={0xbac0+i for i in extra}
        region=regions['kernel_original_file'];raw={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert classified<=raw
        region['separately_analyzed_template_frame_code_bytes']=36
        region['template_frame_analysis']=recovered
        region['template_frame_semantics_limitations']=template_frame['limitations']
        region['remaining_unclassified_after_all_classification']-=36
    device_tables = None
    if args.kernel_device_tables:
        device_tables=json.loads(args.kernel_device_tables.read_text())
        assert device_tables['status']=='18 device operation table bytes consumer-verified'
        assert device_tables['source_sha256']==km['source_sha256']
        source=(ROOT/'IBMDOS.COM').read_bytes();classified=set()
        for row in device_tables['ranges']:
            lo,hi=row['start'],row['end_exclusive']
            assert source[lo-0x3d60:hi-0x3d60].hex()==row['payload_hex']
            assert classified.isdisjoint(range(lo,hi));classified.update(range(lo,hi))
        assert classified==set(range(0x81cb,0x81dd))
        for row in device_tables['consumer_checks']+device_tables['caller_checks']:
            lo=row['offset'];payload=bytes.fromhex(row['prefix_hex'])
            assert source[lo-0x3d60:lo-0x3d60+len(payload)]==payload
        assert [r['selector'] for r in device_tables['caller_checks']]==list(range(6))
        for rel,digest in device_tables['evidence_sha256'].items():
            proof=ROOT/rel;assert sha(proof)==digest
            for name,expected in json.loads(proof.read_text())['evidence_sha256'].items():
                assert sha(ROOT/name)==expected
        for label in ('kernel','kernel_original_file'):
            region=regions[label];raw={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert classified<=raw
            region['classified_device_operation_table_bytes']=18
            region['remaining_unclassified_after_all_classification']-=18
    create_error_table = None
    if args.kernel_create_error_table:
        create_error_table=json.loads(args.kernel_create_error_table.read_text())
        assert create_error_table['status']=='native CREATE internal4 to DOS error3 XLAT translation verified'
        for name,digest in create_error_table['evidence_sha256'].items():assert sha(ROOT/name)==digest
        source=(ROOT/'IBMDOS.COM').read_bytes()
        assert source[0x680e-0x3d60:0x6816-0x3d60].hex()==create_error_table['table_payload_hex']=='0005525003052002'
        assert source[0x6807-0x3d60:0x680e-0x3d60].hex()=='bb0e682ed7f9c3'
        assert source[0x6816-0x3d60:0x6819-0x3d60].hex()=='e8e8fb'
        assert [r['index'] for r in create_error_table['producer_checks']]==list(range(8))
        for row in create_error_table['producer_checks']:
            lo=row['offset'];payload=bytes.fromhex(row['prefix_hex'])
            assert source[lo-0x3d60:lo-0x3d60+len(payload)]==payload
        classified=set(range(0x680e,0x6816))
        for label in ('kernel','kernel_original_file'):
            region=regions[label];raw={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
            assert classified<=raw
            region['classified_create_error_table_bytes']=8
            region['remaining_unclassified_after_all_classification']-=8
    command_startup_data = None
    if args.command_startup_data:
        command_startup_data=json.loads(args.command_startup_data.read_text())
        assert command_startup_data['status']=='23 COMMAND startup path and parser bytes consumer-verified'
        assert command_startup_data['source_sha256']==cm['source_sha256']
        for name,digest in command_startup_data['evidence_sha256'].items():assert sha(ROOT/name)==digest
        source=(ROOT/'COMMAND.COM').read_bytes();classified=set()
        for row in command_startup_data['ranges']:
            lo,hi=row['start'],row['end_exclusive']
            assert source[lo-256:hi-256].hex()==row['payload_hex']
            assert classified.isdisjoint(range(lo,hi));classified.update(range(lo,hi))
        assert classified==set(range(0x20fd,0x210d))|set(range(0x2149,0x2150)) and len(classified)==23
        for row in command_startup_data['consumer_checks']:
            lo=row['offset'];payload=bytes.fromhex(row['prefix_hex'])
            assert source[lo-256:lo-256+len(payload)]==payload
        region=regions['command_resident'];raw={ip for r in region['unclassified_ranges'] for ip in range(r['start_offset'],r['end_offset']+1)}
        assert classified<=raw
        region['classified_startup_path_and_parser_bytes']=23
        region['remaining_unclassified_after_resident_classification']-=23
    critical_resident = None
    if args.command_critical_resident:
        assert resident_mapping and allocation_helper
        path=args.command_critical_resident.resolve()
        critical_resident=json.loads(path.read_text())
        assert critical_resident['status']=='exported' and critical_resident['returncode']==0
        assert critical_resident['source_sha256']==cm['source_sha256']
        assert critical_resident['image_sha256']==sha(command/'resident.bin')
        old=regions['command_resident']
        recovered=inventory(path.parent/'analysis',0x1000)
        gaps=lambda region:{ip for row in region['unclassified_ranges'] for ip in range(row['start_offset'],row['end_offset']+1)}
        before=gaps(old);after=gaps(recovered)
        assert not after-before and not recovered['failed_functions']
        direct=before-after
        # These source bytes already have proven runtime-copy body ownership.
        # A direct source export improves recovery evidence, not unique coverage.
        runtime_owned={ip for lo,hi in resident_mapping['source_gap_mapped_ranges'] for ip in range(lo,hi)}
        if allocation_helper:runtime_owned.update(range(0x159a,0x15c0))
        if command_veneer:runtime_owned.update(range(0x1c4,0x1c9))
        assert direct<=runtime_owned and len(direct)==1124
        assert recovered['functions']==old['functions']+17
        entries={row['entry'] for row in csv.DictReader((path.parent/'analysis/functions.csv').open())}
        assert '1000:11f5' in entries
        old['supplemental_direct_resident_recovery']=recovered
        old['supplemental_direct_body_bytes_previously_runtime_mapped']=len(direct)
        old['supplemental_direct_recovery_unique_classification_delta']=0
        old['supplemental_direct_recovery_limitations']=[
            'Direct source decompilation overlaps existing runtime-copy ownership; not additional unique classified bytes.',
            'Critical handler error selection and response loop remain subject to ABI/FLAGS and runtime review.']
    report = dict(status='incomplete recovery; explicit gap inventory', regions=regions,
                  source_sha256=dict(kernel=km['source_sha256'], command=cm['source_sha256']),
                  manifests_sha256=dict(kernel=sha(kernel / 'manifest.json'),
                                       command=sha(command / 'manifest.json')),
                  limitations=[
                      'Software interrupts remain runtime dependencies, but are separate from unresolved pointer calls.',
                      'A nonzero flow count records supplied/recovered references, not proof that the target set is complete.',
                      'Unclassified ranges contain both data and potentially unrecovered code; byte totals are not code coverage.',
                      'Function export success does not establish valid boundaries, segment semantics, FLAGS behavior or equivalence.'])
    if critical_resident:
        report['command_critical_resident_manifest_sha256']=sha(args.command_critical_resident)
    if command_startup_data:
        report['command_startup_data_sha256']=sha(args.command_startup_data)
    if create_error_table:
        report['kernel_create_error_table_sha256']=sha(args.kernel_create_error_table)
    if device_tables:
        report['kernel_device_tables_sha256']=sha(args.kernel_device_tables)
    if template_frame:
        report['kernel_template_frame_sha256']=sha(args.kernel_template_frame)
    if template_helper_data:
        report['kernel_template_helper_data_sha256']=sha(args.kernel_template_helper_data)
    if eight_gateways:
        report['kernel_eight_gateways_sha256']=sha(args.kernel_eight_gateways)
        report['kernel_gateway_patch_sha256']=sha(args.kernel_gateway_patch)
    if template_gateways:
        report['kernel_template_gateways_sha256']=sha(args.kernel_template_gateways)
    if kernel_call5_recovery:
        report['kernel_call5_recovery_sha256']=sha(args.kernel_call5_recovery)
    if exclusive_helper:
        report['kernel_exclusive_helper_sha256']=sha(args.kernel_exclusive_helper)
        report['kernel_exclusive_helper_review_sha256']=sha(ROOT/'build/pcdos-exclusive-helper-review.json')
    if kernel_control_tables:
        report['kernel_control_tables_sha256']=sha(args.kernel_control_tables)
    if template_callbacks:
        report['kernel_template_callbacks_sha256']=sha(args.kernel_template_callbacks)
    if kernel_block_recovery:
        report['kernel_block_recovery_sha256']=sha(args.kernel_block_recovery)
    if kernel_error_filter:
        report['kernel_error_filter_sha256']=sha(args.kernel_error_filter)
    if resident_kernel_data:
        report['kernel_resident_data_sha256']=sha(args.kernel_resident_data)
    if rmdir_recovery:
        report['kernel_rmdir_recovery_sha256']=sha(args.kernel_rmdir_recovery)
    if editor_dispatch:
        report['kernel_editor_dispatch_sha256']=sha(args.kernel_editor_dispatch)
    if command_veneer:
        report['command_veneer_sha256']=sha(args.command_veneer)
    if resident_storage:
        report['command_resident_storage_sha256']=sha(args.command_resident_storage)
    if numeric_constraints:
        report['command_numeric_constraints_sha256']=sha(args.command_numeric_constraints)
    if startup_tables:
        report['command_startup_tables_sha256']=sha(args.command_startup_tables)
    if startup_messages:
        report['command_startup_messages_sha256']=sha(args.command_startup_messages)
    if message_descriptors:
        report['command_message_descriptors_sha256']=sha(args.command_message_descriptors)
    if allocation_helper:
        report['command_allocation_helper_sha256']=sha(args.command_allocation_helper)
    if pointer_table:
        report['command_pointer_table_sha256']=sha(args.command_pointer_table)
        report['command_pointer_init_sha256']=sha(args.command_pointer_init)
    if error_resources:
        report['command_error_resources_sha256']=sha(args.command_error_resources)
    if resident_messages:
        report['command_resident_messages_sha256']=sha(args.command_resident_messages)
    if resident_mapping:
        report['command_resident_mapping_sha256']=sha(args.command_resident_map)
        report['limitations'].append('Projected resident body bytes refer to the same copied code in a runtime export; not additional unique code or independent semantic verification.')
    if kernel_resources:
        report['kernel_dispatch_resource_evidence_sha256']=sha(args.kernel_resources)
    if file_manifest:
        report['manifests_sha256']['kernel_original_file'] = sha(args.kernel_file/'manifest.json')
        report['limitations'].append('Original-file and runtime kernel inventories overlap and use different segment contexts; their function/byte totals must not be added as a coverage measure.')
    if runtime_manifest:
        report['manifests_sha256']['command_runtime'] = sha(args.runtime_command/'manifest.json')
        report['limitations'].append('COMMAND original-file, resident runtime and transient runtime inventories have different lifetimes and overlapping routines; do not add their totals as independent recovery coverage.')
    if resources:
        report['message_resource_evidence_sha256'] = sha(args.command_resources)
        report['limitations'].append('Message resource classification accounts for known data inside raw export gaps; the residual bytes still include code, other data and unresolved regions.')
    if args.interrupt_stack_proof:
        proof = json.loads(args.interrupt_stack_proof.read_text())
        proof_sha = sha(args.interrupt_stack_proof)
        assert proof['native_cases'] == 8
        assert next(p for p in proof['passes'] if p['mode']=='override')['matching_cases'] == 8
        for manifest in (km,cm,file_manifest,runtime_manifest):
            if not manifest:
                continue
            models = manifest['interrupt_stack_model']
            if 'proof_sha256' in models:
                models = {'kernel':models}
            assert all(model['proof_sha256']==proof_sha for model in models.values())
        report['interrupt_stack_proof_sha256'] = proof_sha
        report['limitations'].append('Eight native cases validate saved-CF/caller-stack invariants for a returning-interrupt model; they do not establish service-specific register/FLAGS contracts or full recovery.')
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    for name, region in regions.items():
        print(name, {key: region[key] for key in ('functions', 'software_interrupt_sites',
                                                'pointer_flow_sites', 'unclassified_bytes')})


if __name__ == '__main__':
    main()

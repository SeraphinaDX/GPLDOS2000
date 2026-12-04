# SPDX-License-Identifier: GPL-3.0-only
"""Broad COMMAND resident/transient decompilation from existing dispatch evidence."""
import argparse,csv,hashlib,json,os,shutil,struct,subprocess
from pathlib import Path
from interruptmodel import enable_interrupt_model
from registercontracts import enable_register_contracts
from comparatorcontracts import enable_comparator_contracts
ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def gateway_entries(resident):
 entries=[]
 for site in (0x13b,0x146,0x151,0x15c,0x166,0x170,0x17a,0x184,0x18e,0x198):
  start=site-(6 if site<=0x15c else 5);call=start+(1 if site<=0x15c else 0)
  if site<=0x15c:assert resident[start]==0xfb
  assert resident[call]==0xe8 and resident[site-2:site]==bytes.fromhex('1e0e')
  assert (call+3+struct.unpack_from('<h',resident,call+1)[0])&0xffff==0x19d
  assert resident[site:site+3]==bytes.fromhex('2eff2e')
  entries.append(start)
 return entries
def runtime_images(capture,source_data):
 manifest=json.loads((capture/'manifest.json').read_text());assert manifest['status']=='all declared boot checkpoints captured';assert manifest['command_sha256']==hashlib.sha256(source_data).hexdigest()
 records={row['name']:row for row in manifest['checkpoints']};images={}
 for name,row in records.items():
  path=capture/name/'ram.bin';assert sha(path)==row['ram_sha256'];images[name]=path.read_bytes()
 resident_cs=records['command-load']['registers']['cs'];loaded=images['command-load'];assert loaded[resident_cs*16+256:resident_cs*16+256+len(source_data)]==source_data
 row=records['transient-gateway'];transient_cs=row['registers']['cs'];ram=images['transient-gateway'];assert row['registers']['ds']==resident_cs
 mcb=resident_cs*16-16;assert ram[mcb] in (ord('M'),ord('Z'));assert struct.unpack_from('<H',ram,mcb+1)[0]==resident_cs
 resident_bytes=struct.unpack_from('<H',ram,mcb+3)[0]*16;assert 0x100<resident_bytes<=0x2770
 resident=ram[resident_cs*16:resident_cs*16+resident_bytes];transient=ram[transient_cs*16:transient_cs*16+len(source_data)-0x2670]
 assert len(transient)==len(source_data)-0x2670
 # Keep the original-file startup pass: the MCB proves that much of its
 # initial region has been released, so do not export reused bytes as code.
 static=ROOT/'build/pcdos-command-whole-v6';assert json.loads((static/'manifest.json').read_text())['source_sha256']==manifest['command_sha256']
 candidates={int(r['entry'].split(':')[1],16) for r in csv.DictReader((static/'resident/analysis/functions.csv').open())};candidates={ip for ip in candidates if 0x100<ip<resident_bytes}
 # Allocation ownership does not establish that an old entry still denotes
 # the same routine: startup moves code into former message/data storage.
 # Seed runtime gateways from their measured pointers, retaining every
 # original entry in the separate file pass and this review inventory.
 seeds=set()
 review=[dict(offset=ip,initial_prefix_matches=loaded[resident_cs*16+ip:resident_cs*16+ip+16]==resident[ip:ip+16]) for ip in sorted(candidates)]
 gateways=[]
 for label,block,offsets in [('resident',resident,range(0x104,0x130,4)),('transient',transient,(0x9e95,0x9e9d,0x9ea1,0x9b0a))]:
  for offset in offsets:
   ip,cs=struct.unpack_from('<HH',block,offset);gateways.append(dict(region=label,pointer_offset=offset,target_segment=cs,target_offset=ip))
   if cs==resident_cs and 0x100<=ip<resident_bytes:seeds.add(ip)
 resident_edges=[]
 seeds.update(gateway_entries(resident))
 for site in (0x13b,0x146,0x151,0x15c,0x166,0x170,0x17a,0x184,0x18e,0x198):
  assert resident[site:site+3]==bytes.fromhex('2eff2e')
  pointer=struct.unpack_from('<H',resident,site+3)[0];ip,cs=struct.unpack_from('<HH',resident,pointer)
  resident_edges.append(dict(site=site,pointer_offset=pointer,target_segment=cs,target_offset=ip,kind='jump'))
 transient_edges=[]
 for site,pointer,kind,opcode in ((0x11b,0x9e95,'call','2eff1e'),(0x60e,0x9ea1,'call','2eff1e'),(0x2c9e,0x9e9d,'jump','2eff2e')):
  assert transient[site:site+5]==bytes.fromhex(opcode)+struct.pack('<H',pointer)
  ip,cs=struct.unpack_from('<HH',transient,pointer);transient_edges.append(dict(site=site,pointer_offset=pointer,target_segment=cs,target_offset=ip,kind=kind))
 report=dict(capture=str(capture.relative_to(ROOT)),capture_manifest_sha256=sha(capture/'manifest.json'),complete_initial_file_match=True,resident_cs=resident_cs,transient_cs=transient_cs,resident_allocation_bytes=resident_bytes,gateways=gateways,resident_edges=resident_edges,transient_edges=transient_edges,original_entry_review=review,resident_initial_ds='unknown; observed gateway callers use multiple DS values',transient_observed_ds=resident_cs,scope='One primary-shell boot snapshot; initial startup, unverified old entries and discarded regions remain in separate source-file exports; CS-qualified edges are candidates from this snapshot, not proof that pointers never change')
 return resident,transient,seeds,report
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--resolve-dispatch',action='store_true');p.add_argument('--runtime-capture',type=Path);p.add_argument('--unknown-ds',action='store_true');p.add_argument('--prompt-proof',type=Path);p.add_argument('--interrupt-stack-proof',type=Path);p.add_argument('--register-return-proof',type=Path);p.add_argument('--comparator-proof',type=Path);p.add_argument('--enumeration-proof',type=Path);p.add_argument('--resident-map-proof',type=Path);a=p.parse_args();a.unknown_ds=a.unknown_ds or bool(a.register_return_proof);a.resolve_dispatch=a.resolve_dispatch or a.unknown_ds or bool(a.prompt_proof);out=a.output.resolve();out.mkdir(exist_ok=False)
 source=ROOT/'COMMAND.COM';data=source.read_bytes();assert sha(source)=='6bdab428500f5d57d099e63d63f5e4f4f0c1c4708920618aa734e239d1c0f239'
 ledger=ROOT/'build/pcdos-re/shell-command-table.json';table=json.loads(ledger.read_text());assert table['source_sha256']==sha(source)
 resident=bytes(256)+data[:0x2670];transient=data[0x2670:];resident_cs,transient_cs='1000','2000';resident_ds='1000';resident_seeds={0x100,0x15c0}|set(gateway_entries(resident));runtime=None
 if a.runtime_capture:
  resident,transient,resident_seeds,runtime=runtime_images(a.runtime_capture.resolve(),data);resident_cs=f"{runtime['resident_cs']:04x}";transient_cs=f"{runtime['transient_cs']:04x}";resident_ds='-';a.resolve_dispatch=True
 if a.unknown_ds:resident_ds='-'
 original_resident=bytes(256)+data[:0x2670]
 # Startup209F initializes eleven far slots from relative table274E.
 # The last code entry was omitted by the old exclusive012C slot bound.
 assert original_resident[0x2762:0x2764]==bytes.fromhex('3a08')
 assert original_resident[0x159a:0x15a2]==bytes.fromhex('8ae88ac8b80058cd')
 if not runtime:resident_seeds.add(0x159a)
 assert data[0x2670+0x13c9:0x2670+0x13d2].hex()=='baf71bb82325cd21c3'
 assert original_resident[0x1c14:0x1c2c].hex()=='b80132a30f21b87027b104d3e88cc903c1a31121ff1e0f21'
 assert data[0x2670+0x2ac5:0x2670+0x2acd].hex()=='bf8954b801aecd2f'
 assert transient[0x5489:0x5491].hex()=='e825f5cbe81000cb'
 callback_seeds={0x1bf7,0x3201,0x5489,0x548d}
 (out/'resident.bin').write_bytes(resident);(out/'transient.bin').write_bytes(transient)
 script=ROOT/'research/ghidra/DosWholeProgram.java';shutil.copyfile(script,out/'analysis-script.java');shutil.copyfile(Path(__file__),out/'analysis-builder.py')
 condition_entries=[];cursor=0x96d6
 while transient[cursor]:
  length=transient[cursor];name=transient[cursor+1:cursor+1+length].decode('ascii');target=int.from_bytes(transient[cursor+1+length:cursor+3+length],'little');condition_entries.append(dict(name=name,table_transient_offset=cursor,handler_transient_offset=target));cursor+=length+3
 assert [entry['name'] for entry in condition_entries]==['NOT','ERRORLEVEL','EXIST']
 (out/'if-dispatch.json').write_text(json.dumps(condition_entries,indent=2)+'\n')
 records=[];report=dict(if_dispatch=condition_entries,status='running',source='COMMAND.COM',source_sha256=sha(source),dispatch_sha256=sha(ledger),analysis_script_sha256=sha(script),passes=records,limitations=['Static resident1000/transient2000 mapping; no runtime segment capture','DS1000 is a model assumption; transient routines can use other segments','Broad exports require boundary, indirect-flow, data and FLAGS review; not whole-program completion'])
 report['gateway_entry_seeds']=dict(offsets=gateway_entries(resident),evidence='Verified STI/near CALL019D/PUSH DS/PUSH CS/far-jump gateway instruction sequences; the later wrappers omit STI')
 report['external_entry_seeds']=dict(offsets=sorted(callback_seeds),evidence={'1BF7':'INT23 handler selected by AH2523 at 13C9..13CF under the DIR path','3201':'Initial resident startup constructs transient CS=resident CS+0277 and calls offset3201 through slot210F','5489':'Selected by initial slot215C and registered via INT2F AXAE01 at2AC5..2ACB','548D':'Adjacent CALL/RETF veneer; candidate entry from structure, external reachability not yet established'},scope='Original startup and external entry candidates are retained; not all are live in a later resident snapshot')
 if runtime:
  report['runtime_layout']=runtime;report['limitations']=['Runtime images include mutable data; code/data boundaries and function semantics still require review','Resident region is bounded by its observed MCB allocation; discarded startup code is retained in original-file exports','Transient DS is measured at the gateway, not guaranteed globally; resident DS is deliberately unknown','One primary-shell boot does not prove reload, secondary-shell, HMA or all far-pointer paths']
 if a.unknown_ds:
  report['ds_model']='Unknown globally in both regions; explicit segment-changing instructions and separately mapped resident memory are retained'
  report['limitations']=[line for line in report['limitations'] if not line.startswith('DS1000') and not line.startswith('Transient DS')]+['Captured DS values constrain their individual checkpoints; they are not assigned to every routine']
 if a.resident_map_proof:
  assert not runtime,'Source entry additions use original-file resident coordinates'
  mapping=json.loads(a.resident_map_proof.read_text());assert mapping['status']=='native resident byte mapping and preserved low entry candidates verified' and mapping['source_sha256']==sha(source)
  mapped_export=ROOT/mapping['runtime_export'];assert sha(mapped_export/'manifest.json')==mapping['runtime_manifest_sha256'] and sha(mapped_export/'resident.bin')==mapping['runtime_resident_sha256']
  for entry in mapping['low_entry_candidates']:
   ip=entry['offset'];assert original_resident[ip:ip+16].hex()==entry['prefix_hex'];resident_seeds.add(ip)
  shutil.copyfile(a.resident_map_proof,out/'resident-map-proof.json')
  report['resident_source_mapping']=dict(proof_sha256=sha(a.resident_map_proof),added_low_entry_candidates=[e['offset'] for e in mapping['low_entry_candidates']],scope='Byte-verified preserved source code; copied block analyzed under runtime mapping separately')
 report['original_source_prefix_scope']='Synthetic0000..00FF padding excluded from original-file resident code bounds; supplied COMMAND file starts at0100'
 (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
 try:
  for region,cs,ds,image,seeds in [('resident',resident_cs,resident_ds,resident,resident_seeds),('transient',transient_cs,'-' if a.unknown_ds else resident_cs,transient,{0x100}|{e['handler_transient_offset'] for e in table['entries']}|{e['handler_transient_offset'] for e in condition_entries}|callback_seeds)]:
   dest=out/region;dest.mkdir();project=dest/'project';project.mkdir();seedpath=dest/'seeds.txt';seedpath.write_text(''.join(f'{s:04x}\n' for s in sorted(seeds)))
   command=['/opt/ghidra/support/analyzeHeadless',str(project),'CommandWhole','-import',str(out/(region+'.bin')),'-loader','BinaryLoader','-loader-baseAddr',cs+':0000','-processor','x86:LE:16:CapturedDOS2','-cspec','default','-noanalysis','-scriptPath',str(ROOT/'research/ghidra'),'-postScript','DosWholeProgram.java',str(dest/'analysis'),cs,ds,f'{len(image):x}',str(seedpath),str(out/'resident.bin') if region=='transient' else '-']
   if runtime and region=='resident':
    edges=dest/'computed-edges.txt';edges.write_text(''.join(f"{e['site']:04x} {e['target_segment']:04x}:{e['target_offset']:04x} {e['kind']}"+(' external' if e['target_segment']!=runtime['resident_cs'] else '')+'\n' for e in runtime['resident_edges']))
    command.extend(['-','-',str(edges),'0000'])
   if a.resolve_dispatch and region=='transient':
    assert transient[0x2b75:0x2b77]==bytes.fromhex('ffd3')
    assert transient[0xc0e:0xc10]==bytes.fromhex('ffe3')
    for entry in table['entries']:
     offset=entry['entry_file_offset'];length=data[offset]
     assert data[offset+1:offset+1+length].decode('ascii')==entry['name']
     assert int.from_bytes(data[offset+length+2:offset+length+4],'little')==entry['handler_transient_offset']
    calls={e['handler_transient_offset'] for e in table['entries']}
    jumps={e['handler_transient_offset'] for e in condition_entries}
    # 1893 loads DI=9998, CX=14; REPNE SCASW and SUB DI,999A
    # constrain the CS:18AD indexed call to the 14 words below. Exhaustion
    # shares the final slot, so this does not require guessing the selector.
    assert transient[0x1898:0x18a1]==bytes.fromhex('bf9899b90e00fcf2af')
    assert transient[0x18a1:0x18aa]==bytes.fromhex('81ef9a992eff95ad18')
    indexed=list(struct.unpack_from('<14H',transient,0x18ad))
    # The ordering parser at 1841 accepts N/E/D/S/G and writes values 1..5,
    # optionally ORed with 80h. At 1454 the zero sentinel stops iteration;
    # DEC/SHL AL maps either direction to table offsets 0,2,4,6,8. CF selects
    # the BP/BX exchange before the same comparator call.
    assert transient[0x9881:0x9886]==b'NEDSG'
    assert transient[0x1454:0x147c].hex()=='be22a033c08a040ac0741c4656fec8d0e08bf02e8b847c147204ffd0eb0687ddffd087dd5e74dcc3'
    comparators=list(struct.unpack_from('<5H',transient,0x147c))
    # 201B loads DS from CS before rendering PROMPT. Its lookup advances
    # three-byte records starting at 96AE and calls the word at BX+1.
    assert transient[0x201b:0x201f]==bytes.fromhex('1e0e1f06')
    assert transient[0x2067:0x2086].hex()=='bbab960ac0741c83c303e849063a077407803f0075f1ebd306570e07ff5701'
    prompt=[];cursor=0x96ae
    while transient[cursor]:
     prompt.append(dict(character=chr(transient[cursor]),entry_offset=cursor,target=struct.unpack_from('<H',transient,cursor+1)[0]));cursor+=3
    assert cursor==0x96d5 and ''.join(row['character'] for row in prompt)=='BDEGHLNPQTV_$'
    if a.prompt_proof:
     proof=json.loads(a.prompt_proof.read_text());assert proof['status']=='all thirteen native PROMPT dispatch cases observed' and proof['source_sha256']==sha(source)
     capture=a.prompt_proof.parent/'capture';assert sha(capture/'manifest.json')==proof['capture_manifest_sha256']
     assert len(proof['cases'])==len(prompt)==13
     for expected,observed in zip(prompt,proof['cases']):
      assert expected['character']==observed['character'] and expected['target']==observed['target'] and expected['entry_offset']==observed['entry']
      assert observed['ds']==observed['segment']
     report['prompt_native_proof']=dict(path=str(a.prompt_proof),sha256=sha(a.prompt_proof),cases=13,observed_ds_equals_cs=True)
    edges=dest/'computed-edges.txt'
    edges.write_text('# Static built-in, IF predicate and bounded word-selector tables; see source manifest.\n'+''.join(f'2b75 {ip:04x}\n' for ip in sorted(calls))+''.join(f'0c0e {ip:04x} jump\n' for ip in sorted(jumps))+''.join(f'18a5 {ip:04x}\n' for ip in sorted(set(indexed))))
    with edges.open('a') as stream:stream.write(''.join(f'{site:04x} {ip:04x}\n' for site in (0x146e,0x1474) for ip in comparators))
    with edges.open('a') as stream:stream.write(''.join(f"2083 {ip:04x}\n" for ip in sorted({row['target'] for row in prompt})))
    if runtime:
     with edges.open('a') as stream:stream.write(''.join(f"{e['site']:04x} {e['target_segment']:04x}:{e['target_offset']:04x} {e['kind']} external\n" for e in runtime['transient_edges']))
    command.extend(['-','-',str(edges)])
    report['resolved_dispatch']=dict(builtins=dict(site=cs+':2b75',names=len(table['entries']),unique_targets=len(calls)),predicates=dict(site=cs+':0c0e',names=len(condition_entries),unique_targets=len(jumps)),word_selector=dict(site=cs+':18a5',table_offset=0x18ad,slots=indexed,unique_targets=len(set(indexed))),edges_sha256=sha(edges),scope='Static tables; one captured runtime layout when supplied; hooks and complete target sets remain unverified')
    report['resolved_dispatch']['dir_comparators']=dict(sites=[cs+':146e',cs+':1474'],table_offset=0x147c,selectors='NEDSG',targets=comparators,scope='Valid key values written by the recovered ordering parser; corrupted sort-state memory and complete FLAGS semantics remain unverified')
    report['resolved_dispatch']['prompt']=dict(site=cs+':2083',entries=prompt,terminator_offset=cursor,scope='Static selector table under the routine explicit DS=CS prologue; complete PROMPT behavior and external hooks remain open')
    if runtime or a.unknown_ds:command.extend(['0000',resident_cs])
   if region=='resident' and not runtime:
    start=command.index('DosWholeProgram.java')+1
    while len(command)-start<10:command.append('-')
    command[start+9]='0100'
   if a.interrupt_stack_proof:report.setdefault('interrupt_stack_model',{})[region]=enable_interrupt_model(command,a.interrupt_stack_proof,dest)
   if a.register_return_proof:
    assert a.interrupt_stack_proof,'Register return analysis requires the balanced interrupt model'
    report.setdefault('register_return_model',{})[region]=enable_register_contracts(command,a.register_return_proof,dest,environment=region=='transient')
   env=os.environ.copy();env['JAVA_TOOL_OPTIONS']='-Duser.home=/tmp/gpldos-ghidra-home'
   if a.comparator_proof:
    assert a.register_return_proof
    report.setdefault('comparator_model',{})[region]=enable_comparator_contracts(command,a.comparator_proof,dest,annotate=region=='transient')
   if a.enumeration_proof and region=='transient':
    assert a.register_return_proof and a.comparator_proof
    enumeration=json.loads(a.enumeration_proof.read_text())
    assert enumeration['status']=='native DIR enumeration wrapper carry returns observed' and enumeration['source_sha256']==sha(source)
    assert len(enumeration['cases'])==3
    for case in enumeration['cases']:
     capture=a.enumeration_proof.parent/case['name']/'capture'
     assert sha(capture/'manifest.json')==case['capture_manifest_sha256']
     enumeration_records=case['checkpoints']
     for index in range(0,len(enumeration_records),2):
      before,after=[r['registers'] for r in enumeration_records[index:index+2]]
      assert before['ss']==after['ss'] and before['esp']==after['esp'] and after['eflags']&1==case['expected_carry']
     for capture_record in enumeration_records:assert sha(capture/capture_record['name']/'ram.bin')==capture_record['ram_sha256']
    start=command.index('DosWholeProgram.java')+1
    assert command[start+13]=='environment-registers'
    command[start+13]='environment-directory-registers'
    shutil.copyfile(a.enumeration_proof,dest/'enumeration-proof.json')
    report['enumeration_register_model']=dict(proof_sha256=sha(a.enumeration_proof),entries=[0x15fa,0x15ff,0x1628,0x16a2,0x16af,0x16d5,0x16ec,0x1788,0x1f8a],scope='Explicit selected register/FLAGS returns; native observations narrow and complete helper semantics remain open')
   with (dest/'console.log').open('w') as log:result=subprocess.run(command,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
   record=dict(region=region,command=command,returncode=result.returncode,seeds=len(seeds),image_sha256=sha(out/(region+'.bin')));records.append(record)
   summary=dest/'analysis/summary.txt';assert result.returncode==0 and summary.exists(),dest/'console.log'
   original_summary=summary.read_text();(dest/'analysis/generic-export-summary.txt').write_text(original_summary)
   summary.write_text(original_summary.replace('Candidate code end is provisional, based on relocated decoder start.', 'Candidate bounds follow the measured resident allocation and captured transient span; original startup code is retained separately.' if runtime else 'Candidate bounds follow the resident/transient file split; code/data boundaries remain provisional.'))
   record['summary']=summary.read_text();print(region,record['summary'],flush=True)
  assert len(report['passes'])==2 and {entry['region'] for entry in report['passes']}=={'resident','transient'}
  report['status']='broad static passes exported; semantic review remains open'
 except Exception as error:
  report.update(status='analysis failed; inspect retained console and partial artifacts',failure=repr(error));raise
 finally:(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()

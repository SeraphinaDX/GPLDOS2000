# Console control flow, DIR comparisons and message data

This investigation changes research tooling and saved analysis, not the supplied
vendor binaries or original clone implementation source. Whole-program recovery
remains incomplete.

## Kernel console-key dispatch

`research/probes/consolekeydispatch.py` builds an authored COM probe, queues
BIOS keyboard events and invokes AH=0Ah with caller CX=A500. Each case starts
with the same ABC line template. The probe image contains the unmodified native
PC DOS kernel and interpreter. `build/pcdos-console-key-dispatch-v2` retains
the assembly, COM hash, disposable image, debugger log and twelve RAM snapshots.

All distinct selector bytes in CS:46CF..46DC and one unmatched byte are covered.
At the computed jump at 0006:470D, CX has already been shifted and copied to BP:
both equal twice the REPNE SCASB remaining count. The observed slots are
0,1,3,4,5,7,8,9,10,11,12,13; first-match duplicates leave slots 2 and 6
unselected in this standard-console experiment. The selected slots contain
eleven distinct destinations. Static table bytes match the original-file and
post-boot inputs used for decompilation.

The first probe attempt exposed two analysis errors, both retained: recreating
a hardware breakpoint at the current PC retrapped without advancing, and the
validator incorrectly doubled CX a second time. The capture tool now steps
the stopped instruction before waiting for another occurrence at the same
address. The corrected validator checks the post-SHL CX/BP state and verifies
the distinct scan value at every checkpoint. These were tooling errors, not
native input failures.

Merely adding jump references did not recover a switch in Ghidra. Read-only
inspection of the saved project showed that its shared-return analyzer had
changed the real E9 B4 F5 at 5142 into a synthetic CALL_RETURN edge to 46F9.
Native instruction bytes establish an ordinary near jump from the AH0Ah input
loop; no new call frame is created. The first boundary-correction pass rejected
this contradictory flow metadata, and its failed export and inspection are
retained under `build/pcdos-kernel-whole-v5`.

The corrected exporter validates the E9 displacement and incoming references,
restores the byte-backed jump, merges the dispatch block into entry 50C2, and
writes an explicit switch override from the validated destinations. The native
standard-console cases constrain this interpretation. The generated C includes
the switch and carries Ghidra's manual-override warning. PIC/stack, FLAGS,
alternate drivers/hooks, unused slots and complete editing semantics remain
open; this is not an unconditional proof of that pseudocode's behavior.

Current passes are `build/pcdos-kernel-whole-v6` and
`build/pcdos-kernel-startup-whole-v5`. Function counts decrease by one because
of the corrected boundary. Their raw function-body byte totals do not increase;
do not describe this correction as additional byte coverage.

## DIR comparator dispatch

Transient 1454 consumes ordering keys at A022. The recovered parser at 1841
accepts N/E/D/S/G, writes values 1..5 with an optional 80h reversal bit, and
terminates with zero. DEC AL/SHL AL at 1461..1463 maps the valid keys to offsets
0,2,4,6,8 in the word table at 147C. CF chooses whether BP/BX are exchanged
before CALL AX at 146E or 1474.

Both calls receive candidate targets 1486,1495,14D4,14E7,14FA. Original-file
pass `build/pcdos-command-whole-v8` and runtime pass
`build/pcdos-command-runtime-whole-v5` export all five comparator bodies,
adding 130 function-body bytes to the preceding transient inventories. These
are shared routines in different layouts, not ten independent routines.
Comparison results depend on FLAGS; a decompiler's void return is not a
complete comparison contract. Locale/collation and invalid state still need
review before those C expressions can be treated as faithful semantics.

## Message-block classification

The code at 5749..578C establishes the resource layout: class byte at +0,
count byte at +3, four-byte records containing a message number and a string
offset relative to that record, then a byte length and payload. The word at
+1 is retained without assigning an unverified meaning. Provider routines
922D,9290,92B1 select the three blocks through LEA DI.

| Transient span, end exclusive | Class byte | Entries | Bytes |
| --- | --- | --- | --- |
| 65EB..922D | FF | 182 | 11,330 |
| 9238..9290 | 01 | 4 | 88 |
| 929A..92B1 | 02 | 1 | 23 |

`research/probes/commandmessages.py` validates every record and payload bound,
accounts for every byte of each block with no uncovered holes, and verifies
that the captured transient image has exactly the same bytes. The report
`build/pcdos-command-message-resources.json` retains numbers, offsets, original
payload hex and CP437 renderings as research material.

These 11,441 resource bytes lie inside the raw export's 17,882 unclassified
transient bytes. The audit retains both figures and separately reports 6,441
bytes still unclassified after this data classification. That remainder still
contains other data as well as potentially unrecovered code. Resource parsing
does not verify every substitution, formatting, locale or output path, and
does not incorporate vendor resources into implementation source.

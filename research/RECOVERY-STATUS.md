# Kernel and COMMAND.COM recovery

Full recovery remains incomplete. This investigation takes priority over new
clone features. The earlier successful broad exports did not satisfy the
requested whole-program decompilation: they left indirect targets, code/data
classification, segment assumptions, FLAGS and function boundaries unresolved.

## Evidence-backed dispatch recovery

Kernel pass `build/pcdos-kernel-whole-v2` retains the same captured bytes and
source identity as v1. The instructions at CS0006:40E3 load a near target from
CS:3E1E, exchange it into the SS:05EA slot, and call that slot at 40F0. The
builder verifies all 109 captured table words against the saved dispatch ledger
before supplying the 102 distinct candidate targets to Ghidra. Some service
numbers have fast paths before this call; these are candidate table edges,
not a claim that every service reaches this site. Later hooks/table mutations
and all runtime contexts remain outside this static assertion.

The resulting export has 404 function bodies versus 401 previously, but its
26,731 function-body bytes are unchanged. This improves references and function
partitioning; it does not establish additional code coverage. Stack tracking
warnings remain in the main dispatcher.

COMMAND pass v5 supplies 31 distinct targets from the 37-name built-in table to
transient:2B75 (CALL BX), and three predicate targets from the IF table to
transient:0C0E (JMP BX). The builder verifies the supplied table records against
the unchanged COMMAND.COM bytes. v5 has 353 transient function bodies versus
352 previously, with the same 24,916 function-body bytes. Functions containing
exported warnings decrease from 161 to 149; remaining warnings are not resolved
merely because the export succeeds.

COMMAND pass v6 additionally follows transient:18A5. Its preceding instructions
set DI=9998 and CX=14, scan words, subtract 999A from DI, then call through the
14-word table at CS:18AD. Match and exhausted-search paths constrain DI to the
same 14 slots. Five distinct targets include previously unclassified entries
17B0, 17D6, 1841 and 1508. This is a bounded static target derivation, independent
of guessing what a selector value means. v6 exports 358 transient functions,
25,113 function-body bytes, and 18,012 unclassified bytes. That adds 197 bytes
to the previous function-body inventory. The new 1841 pseudocode parses a
bounded sequence of ordering keys and optional reversal markers; its exact
segment assumptions and FLAGS interpretation still require review.

Current kernel artifacts are `build/pcdos-kernel-whole-v19/manifest.json` and
`build/pcdos-kernel-startup-whole-v18/manifest.json`. The COMMAND source-file
export is `build/pcdos-command-whole-v17/manifest.json`; the separate runtime
export is `build/pcdos-command-runtime-whole-v13/manifest.json`. Their inventories
and gaps are retained in `build/pcdos-recovery-audit.json`. Pointer inventories include sites with some
references as well as sites without references; nonzero reference counts do not
prove complete target sets.

The latest work verifies twelve native console-key dispatch cases, corrects
an artificial function boundary around AH0Ah, exports five DIR comparators,
and classifies three complete message blocks (187 entries, 11,441 bytes).
See [CONSOLE-AND-MESSAGE-RECOVERY.md](CONSOLE-AND-MESSAGE-RECOVERY.md) for
evidence, retained tooling failures, manual overrides and remaining limitations.

The next pass verifies all thirteen PROMPT dispatch cases natively, retains
additional startup/interrupt callbacks, and removes the global DS assumption
from the COMMAND analysis. A native diagnostic then demonstrates a wrong result
from the default interrupt stack model. The proof-bound replacement matches
eight native saved-CF/stack invariants; service-specific and ordinary-helper
FLAGS contracts remain open. See
[PROMPT-AND-INTERRUPT-ABI.md](PROMPT-AND-INTERRUPT-ABI.md).

## Original kernel and verified initialization context

The post-boot CS0006 snapshot is insufficient for startup recovery. For example,
its B57F bytes contain directory entries including CHOICE.COM and CONFIG.SYS,
while the original file's corresponding 781F offset contains executable code.
The kernel contains a call to B57F at AFC9. The original-file export
recovers a short executable compatibility check there; the post-boot export
instead produces nonsensical pseudocode from the reused bytes. Preserve both
captures and do not count that post-boot pseudocode as recovered vendor code.

`build/pcdos-kernel-file-whole-v1` retains a complete original-file analysis
under the initial 3D60 mapping hypothesis, with DS/SS deliberately unknown.
The subsequent boot experiment corroborates that mapping in the startup copy:

- `build/pcdos-kernel-boot-blocks-v1/executed-blocks.log` shows execution entering
  physical 94090, whose initial jump reaches physical 9B919.
- `build/pcdos-kernel-boot-handoff-v3` traps that entry and records
  CS:IP=9033:B5E9, DS=ES=0070 and SS:SP=8E66:0582. The entire original
  37,066-byte file exactly matches RAM at 9033:3D60, not merely its prefix.
- BABA remains unchanged and rounds to BAC0; the 136A-byte initialization
  template at 9033:BAC0 exactly matches file 7D60..90C9. CS:B5B6 contains 0070;
  the pointer at 0070:0003 selects destination segment 00EE. These are measured
  values for this disposable boot profile, not universal segment constants.
- The source template is a copied initialization region; this fact alone does
  not prove all its bytes are nonexecutable or resolve embedded stubs.

`build/pcdos-kernel-startup-whole-v2` exports the original file in the observed
9033 startup CS. It also supplies initial pointer candidates from B644..B65D:
1209 and 0061 receive 9DFE, while 1362 receives 9DFE or B083 depending on CPU
class. The saved post-boot data corroborates 1209=0061=9DFE and 1362=B083 on this
machine. Both static CPU alternatives remain in the recovery graph; later
hooks and writes are not excluded. The export contains 405 function bodies,
27,344 function-body bytes and 9,722 unclassified bytes: 519 more function-body
bytes than the first original-file pass. Its inventories overlap the runtime
export and must not be added together as a coverage figure.

The original source-file pass, high-memory startup pass and low-memory runtime
pass remain separate contexts. The later seven-checkpoint experiment verifies
the ordinary resident copy and its INT21 vector transition; see
[KERNEL-RELOCATION.md](KERNEL-RELOCATION.md). Other segment changes, placement
variants and the remaining indirect targets are still open.

## COMMAND lifetime and gateway recovery

`build/pcdos-command-layout-v1` captures the original COM entry, a resident
gateway and a later transient gateway in the same disposable boot profile.
The complete original file matches the initial RAM image byte-for-byte.
Resident CS is 0DD5 and transient CS is 9538 in this run; at the transient
gateway DS=0DD5. The resident gateway capture uses another DS, so imposing
resident DS globally would be incorrect.

The MCB at 0DD4 records owner 0DD5 and size 011A paragraphs (4,512 bytes).
The runtime export follows that allocation rather than assuming all 10,096
bytes of the initial resident-associated file span survive. Its code block at
resident 0962..119F exactly matches original file 0C82..14BF: all 2,110 bytes,
not just instruction prefixes. The ten gateway destinations independently
match their original entries with a 0420 offset shift. The binding and full
block identity are checked by `research/probes/commandlayout.py` and retained
in `build/pcdos-command-runtime-layout-analysis.json`.

Ten CS-qualified resident far jumps and three CS-qualified transient far
gateways receive explicit snapshot-backed references. Source-file and runtime
gateway wrappers are seeded from their verified CALL019D/PUSH DS/PUSH CS/jump
instruction sequences. The source-file pass retains discarded initialization
code, while the runtime pass handles the moved code and patched pointer table.
DS-qualified far pointers, reload/high-memory variants, pointer mutations,
stack/FLAGS effects and conditionally reachable discarded code remain open.

The first runtime pass seeded old file entry offsets inside the allocation;
one such entry (118B) had changed bytes, and another path reached absent
initialization space. Those warnings are retained. Later passes distinguish
measured runtime gateways from old source entries and keep the latter in a
review inventory. A byte prefix match alone does not prove runtime liveness.

## Retained failures and limitations

COMMAND v4 failed because the exporter tried to open the optional context
placeholder `-` as a filename. Its console and manifest are retained. The
exporter now checks that placeholder before opening it; v5 completed after
that correction. This was an analysis-script error, not a vendor binary error.

Boot handoff v1 disproved the assumption that 0464:0269 was the kernel entry:
it is an earlier BIOS stage. v2 then timed out waiting at low/source-copy kernel
addresses. Its logs and partial capture are retained. Executed-block tracing
located the actual high-memory entry, and v3 successfully captured it. These
failures narrow the relocation investigation; they do not establish a vendor
boot failure.

The audit script `research/probes/recoveryaudit.py` inventories all exported
function failures and warning-bearing functions, every pointer flow, and every
unclassified range. It separates INT instructions from indirect pointer flows:
software interrupts are runtime dependencies, but should not inflate the count
of unresolved pointer call/jump sites. It also normalizes Ghidra's equivalent
segmented address renderings before reporting offsets.

Remaining work includes:

1. Resolve pointer targets from static tables, pointer writers and controlled
   runtime captures. Nonzero reference counts alone do not prove completeness.
2. Classify every unclassified range using references, executable paths,
   resources and startup/reload behavior. Unclassified byte totals are not
   percentages of missing code.
3. Verify resident/transient runtime segment mapping and changing DS/ES/SS
   contexts, including far pointers and reload gateways.
4. Review function boundaries, stack effects, FLAGS dependencies and every
   decompiler warning. Re-export with evidence-backed corrections.
5. Map recovered behavior to original implementation and native runtime
   comparisons only after recording the recovery coverage and limitations.

Recovered vendor pseudocode and assembly remain research material. No recovered
vendor source is incorporated into implementation source by these passes.

## Unknown incoming direction in kernel exports

Resident v8 and startup-layout v7 use `x86:LE:16:CapturedDOSFlags`, with the
existing zero-stack-shift interrupt model bound to its repeated native matrix
v2. The processor profile does not impose incoming DF=0. No COMMAND helper
annotations are applied to kernel addresses. Both exports completed with zero
decompiler failures: 399 resident functions and 413 startup-layout functions.
Body and gap totals are unchanged. `build/pcdos-kernel-df-profile-comparison.json`
retains old/new hashes for 99 and 101 changed function exports respectively.
These textual changes reveal analysis impact; they do not establish complete
semantics or additional byte coverage. The selected native/profile mechanism
probes remain narrower than architecture-wide or kernel-wide correctness.

## Native mkdir target reaches omitted kernel code

The INT21 AH39 entry5F43 sets SI=6E10. At5F6A it calls SI after saved/restored
SI around its preparatory calls. `build/pcdos-mkdir-call-target-v1` captures
that call, entry0006:6E10, and return0006:5F6C during an ordinary native MD.
SI=6E10, caller SS:SP restoration, and the stacked return address are checked.
`research/probes/mkdiredges.py` verifies the original file and runtime target
bytes before adding the candidate edge. Only this observed target is asserted;
other hooks and paths remain open.

Resident v9 and startup-layout v8 export the newly reached code. Both complete
with zero decompiler failures; body coverage rises361 bytes, leaving3298 raw
resident gap bytes and8704 raw startup-layout gap bytes. Counts are401 and415
functions. Six entries appear (6807,6E10,6EC0,847B,8522,8545), while four earlier
entries disappear under revised partitioning; do not call this six net new
functions or assume all boundaries are correct. The exact entry changes and
hashes are in `build/pcdos-mkdir-recovery-delta.json`.
The new mkdir pseudocode visibly retains unresolved helper carry-return
placeholders and overlapping-global warnings. It is research material,
not a verified source translation or a completed mkdir compatibility claim.

## Open/create BX targets and additional recovery

`build/pcdos-open-call-targets-v1` observes CALL BX at0006:AB2C reaching68AA
and6784, with the near returnAB2E verified on the stack. Open can be observed
during boot; the capture does not attribute that first invocation to TYPE.
The create fixture first stops atAB78, where CX=6784 is selected, before
capturing the shared call. Original-file and runtime target bytes match.
`research/probes/openedges.py` binds both observed candidates to exports.

Resident v10 and startup-layout v9 complete with zero decompiler failures.
The create helper6784 replaces the former6807 entry under revised boundaries,
adding186 body bytes in each layout. Totals remain401/415 functions, with
3112/8518 raw unclassified bytes. Newly reached code exposes another pointer
call; target additions do not close the indirect-call inventory. See
`build/pcdos-open-recovery-delta.json` for normalized entry and byte deltas.
A changed segment spelling for an equivalent physical address is explicitly
excluded from added/removed function accounting. Helper boundaries, flags,
error paths, alternate targets and complete compatibility remain open.

## Captured interrupt entries recover omitted handler code

The largest resident gap began at4394. COMMAND's saved multiplex chain slot
resident0504 points at0006:4394; its gateway10BE rebuilds a far return using
that slot for unhandled requests. A separate native boot capture now observes
execution directly at0006:4394 (physical43F4), before COMMAND hooks INT2F.
`build/pcdos-kernel-vector-entries-v1` also inventories the kernel-owned IVT
pointers in that snapshot. Only multiplex entry execution was observed; the
other pointers are entry candidates. Every seeded prefix matches the retained
runtime image and original-file bytes before use.

`research/probes/kernelvectors.py` adds these captured candidates to the seed
files without inventing call edges. Resident v11 now exports419 functions,
27982 body bytes and2011 raw gap bytes; startup-layout v10 exports434 functions,
29666 body bytes and7400 raw gap bytes. Relative gains are1101/1118 body bytes.
Both exports complete with zero engine failures. Exact normalized entry deltas
are retained in `build/pcdos-vector-recovery-delta.json`. Differing layout gains
are not combined or treated as additional unique bytes. Interrupt frame/FLAGS
contracts, hooks, additional indirect paths and function boundaries remain open.

## AH12 multiplex table and proven dispatch data

The AH12 path45CA pushes continuation43A1, table pointer3EFC and AX before
calling4F17. That helper bounds the low selector by the count byte, selects
a near word, rewrites a stack return, adjusts SP and dispatches with RET.
The 48 table slots are now retained as candidate seeds by
`research/probes/kernelvectors.py`, with consumer-byte, table-byte and target
prefix checks against captured RAM and original-file bytes. Seeding targets
does not resolve this unusual stack contract or turn RET into an ordinary
indirect CALL. Complete dispatcher/callee semantics remain open.

Resident v12 and startup-layout v12 recover174 additional body bytes each,
with430/445 exported functions and1837/7226 raw gap bytes. Both complete with
zero engine failures. Startup v11 failed identity validation before export:
a16-byte prefix at8C47 crossed RET8C53 into pointer data at8C54, whose segment
word differs in runtime RAM. The retained failure report records both byte
strings. The revised startup pass verifies13 code bytes for this entry and
retains the adjacent pointer-data difference rather than treating it as code.

`research/probes/kernelresources.py` separately verifies393 data bytes in four
ranges from their consumer instructions and complete payload identity:
INT21's109 near words,14 console scan selectors plus14 near words,18 IOCTL
near words, and the48-slot multiplex count/table. These lie inside raw gaps;
they are data classification, not additional recovered code. The audit now
records1444 residual resident bytes and6833 residual startup-layout bytes
after this classification. Residuals still include code and other data.
Evidence: `build/pcdos-kernel-dispatch-resources.json`. Neither layout's counts
are added to the other, and these figures do not establish compatibility.

Native AH12 stack mechanics now have six-checkpoint evidence in
`build/pcdos-multiplex-stack-v4` and an independent hash/stack review in
`build/pcdos-multiplex-stack-review.json`. The selected handler and continuation
consume a constructed return chain and RETF2 discards original FLAGS while
preserving handler flags. This is narrower than complete dispatcher semantics;
see `PROMPT-AND-INTERRUPT-ABI.md` for exact scope and observed stack positions.

## Character byte-domain evidence and segment-context correction

`build/pcdos-multiplex-characters-v1` exercises all256 byte inputs through
native selector13 twice, with incoming DF0 and DF1. All512 outputs match the
captured uppercase table and classification table; CF/PF/ZF/SF/OF/DF and
caller SP are checked. AF/IF/TF, other registers, DBCS and alternate country
profiles are not claimed. `build/pcdos-character-contract-review.json`
independently checks native console records and table bytes. The original
runtime binaries are unchanged.

Return annotations for8BF4 and8C2C retain the selected full-register tuple
and CF/ZF/DF, using the existing authored register-return mechanism proofs.
The first kernel v13/startup v13 attempts failed because an annotation selector
incorrectly retained COMMAND helper offsets; those failed manifests are kept.
Corrected startup v14 completes with445 functions and7226 raw gap bytes.

The resident analysis previously forced DS/SS00EE globally, although this
multiplex path preserves caller segments. Resident v15 instead leaves incoming
DS/SS unknown; explicit segment instructions remain authoritative. Its8BF4
pseudocode now passes caller DS rather than an imposed00EE value. This removes
13 inferred entries and529 body bytes relative to resident v14, leaving417
functions,27627 body bytes,2366 raw gap bytes, and1973 residual bytes after
393 proven dispatch-data bytes. The stronger assumptions in earlier exports
are not reachability proof. Exact removed entries remain inventoried in
`build/pcdos-character-segment-review.json`; candidate recovery must use
separate byte/flow/runtime evidence. Both current exports complete with zero
engine failures. No whole-program or generated-C equivalence claim follows.

## Captured interface-slot candidates replace segment assumptions

`research/probes/kernelpointerentries.py` inventories the captured DOS data
segment's far slots0094..00C8 and0D32, plus near slots0061,1209,1362. The
five resulting target candidates are438E,4392,4F9B,9DFE,B083. Consumer bytes
are checked separately, including the ES override at5020, DS-based indexed
far call6421 and SS overrides for near-hook calls. The initial consumer check
rejected a missing ES prefix; the corrected inventory retains the actual26h
prefix instead of treating the call as DS-relative.

`research/probes/kernelpointers.py` verifies slot bytes, target prefixes and
consumer bytes, then adds candidate seeds only. It does not impose segment
register values or add unconditional call edges. Each consumer reaches a
candidate only under suitable segment and slot state; hooks may change.
Resident v16 retains unknown incoming DS/SS and restores the13 omitted entries
and529 body bytes. It exports430 functions,28156 body bytes and1837 raw gap
bytes (1444 residual after393 proven data bytes). Startup v15 exports448
functions,29850 body bytes and7216 raw gap bytes (6823 residual), gaining ten
body bytes. Both complete with zero engine failures. The conversion helper
still consumes caller DS in the current resident export.

Evidence: `build/pcdos-kernel-pointer-entries.json` and
`build/pcdos-kernel-pointer-recovery-delta.json`. These restore useful candidate
coverage without treating the earlier global segment context as proof.
Actual call-path coverage, full target sets, FLAGS and boundaries remain open.

## Segment-qualified lock interface observation and slot-alias correction

The previous pointer inventory associated5020's ES:A8 operand with the DOS
A8 slot under a conditional segment assumption. Reviewing5019..5020 shows
ES explicitly loaded with zero: that call reads IVT2A instead. Inventory v2
(`build/pcdos-kernel-pointer-entries-v2.json`) rejects that association and
uses AECD's DS:A8 consumer for the DOS interface. The five candidate seed
values are unchanged. Earlier inventory v1 is retained as superseded evidence.

An authored program opens COMMAND.COM read-only and requests INT21 AX5C00.
`build/pcdos-lock-call-target-v1` captures AECD, target438E, and returnAED1.
DS=SS00EE, DS:A8 contains0006:438E, target SP is caller SP minus4, the stacked
return is0006:AED1, and caller SP is restored. The default stub returns AX1
with CF1. `build/pcdos-lock-target-review.json` independently checks these
register/frame results and capture hashes. This is a default no-SHARE failure
path; installed hooks and successful locking are not covered.

Resident v17 and startup-layout v16 bind this observed target as a call
candidate without globally assigning DS/SS. Both export successfully with
unchanged body/gap counts. Full interface return contracts, alternate targets,
frame rendering and compatibility remain open. The new evidence distinguishes
identical operand offsets in different segment namespaces rather than treating
all A8 references as one slot.

## Copied startup replacement code and comparison signatures

Startup source gap B289..B3D8 contains two distinct artifact types. B289..B2EE
is102 bytes of replacement machine code copied by the patcher. B2EF..B332,
B333..B376 andB377..B3B8 are68/68/66-byte comparison sequences, consumed via
B4CD's CMPSB/checksum matching. B3B9..B3D8 is a32-byte common comparison
sequence consumed atB4BF. These234 signature bytes are not seeded as kernel
functions merely because their values also resemble executable instructions.

`research/probes/startupreplacements.py` reconstructs three emitted payloads:
direct102 bytes, word-adjusted102 bytes, and byte-adjusted100 bytes. The latter
two follow the actual copy/skip/STOSW orSTOSB sequences, replacing source bytes
at offsets3..4 and25..26 with9048 or48 respectively. Each is separately imported
and decompiled using unknown incoming segments and DF, with all bytes included
in a provisional snippet body and zero engine failures. The snippets continue
into a patched host; this does not establish ordinary function boundaries,
calling conventions or runtime stream-decoder correctness.

Artifacts: `build/pcdos-startup-replacements-v2/manifest.json` and independent
consumer/byte-transform review `build/pcdos-startup-replacement-review.json`.
The initial pre-export validation failure is retained under v1; it had an
incorrect expected JNZ displacement atB4CD, corrected against the supplied
bytes and computed targetB4EB. No original binaries were modified.

The audit now separately accounts for102 copied-code bytes analyzed outside
the main kernel export and234 comparison-data bytes inside the raw startup
gap. It does not add reconstructed variants as unique original bytes or count
them as ordinary kernel function coverage. Startup residual classification is
6487 bytes, including the still-open4970-byte initialization template and other
code/data; resident residual remains1444. Patched-host execution and the
patcher's high-memory/alternate-target paths remain open.

## Native initialization-template copy and embedded executable code

`build/pcdos-template-copy-v1` traps the REP MOVSB at9033:B60D and its
fallthroughB60F. Before the copy, DS9033:SI BAC0 supplies4970 bytes and
ES00EE:DI0000 is the destination. After it, CX0, SI CE2A and DI136A are
observed; the entire destination matches the original-file tail at7D60.
Snapshot hashes and unchanged stack state are independently checked in
`build/pcdos-template-copy-review.json`. These bytes remain a mixed image,
not a blanket data classification.

In particular, template offset120D contains the executable sequence
PUSH CX / MOV CX,[0010] / LOOP self / POP CX / RETF (nine bytes). The patcher
emits a far call toSS:120D atB550..B559. `build/pcdos-template-delay-v2`
separately decompiles this copied code under the captured code segment with
unknown incoming DS. Its count belongs to caller DS:[0010], not necessarily
the code segment. Timing and execution inside the patched host remain open.
The initial v1 writer-bound check failed because an eleven-byte slice included
the next instruction; that diagnostic is retained and the correct ten-byte
writer extent was verified for v2.

`build/pcdos-template-objects.json` separately maps204 consumer-backed data
bytes: uppercase table/count130, primary far slots56, secondary count/slots10,
and near hook fields8. It accounts for nine embedded-code bytes separately;
4757 template bytes remain unclassified rather than assumed non-executable.
The audit now reports6274 residual startup-file bytes after these additions,
including those4757 template bytes. Ordinary main-export body counts and the
resident residual1444 are unchanged. Original binaries are preserved.

## Native execution of the embedded delay routine

`build/pcdos-template-delay-native-v1` executes the original00EE:120D code
under a controlled COM caller. It shrinks its own DOS allocation, allocates
a separate data segment, and uses that DS:[0010] for counts0,1,2,FFFF. For each
count it varies CF/ZF/DF independently, yielding32 cases. Nine register values,
caller SP, count-word preservation and FLAGS mask0FD5 are checked against the
actual debug-port records. All pass. This confirms those generated input
patterns, not every possible FLAGS word or interrupt/reentrancy condition.

`build/pcdos-template-delay-zero-v1` separately traps installation, entry,
first LOOP, second LOOP and loop exit. CX3131 at entry is saved, then CX0 is
loaded from caller DS110B. The first LOOP yieldsFFFF and execution later exits
with CX0; SP stays1FF8 inside the loop, compared with far-entry1FFA and caller
1FFE. This directly demonstrates zero-count wraparound; exact timing is not
measured. Independent record and snapshot checks are retained in
`build/pcdos-template-delay-native-review.json`.

Delay export v3 adds the observed full-register and CF/ZF/DF return tuple
using __cdecl16far, preserving caller DS and CX explicitly. Its nine bytes
remain a separately analyzed template component. The pseudocode's signed
count variable is not a portable host-C specification of 16-bit wraparound,
and vendor pseudocode is not compiled into the clone. Patched-host integration,
timing fidelity and remaining template bytes stay open.

## Second RET dispatcher table recovers the A12D..A22C gap

AH5D's entryA0F5 pushes continuationA12D and tableA0DE before CALL4F17 atA122.
The count byte is0B, followed by11 near-word slots. Native evidence in
`build/pcdos-server-dispatch-v1` captures selector6 traversing the same stack
rewriting helper, dispatching toA1D7 with continuationA12D left on the stack.
SP deltas0,-2,+2,+4 match the valid transfer. The capture stops at selected
entry and does not establish the service's output or user return.

`research/probes/serverseeds.py` retains the full static table's candidates
plus the return-continuation fragment, with code/table/prefix identity checks.
Resident v18 and startup v17 recover the entire256-byte gap, yielding440/458
exported entries,28412/30106 body bytes and1581/6960 raw gap bytes. Both finish
without engine failures. A12D's one-byte RET is a continuation fragment; its
appearance in a function inventory does not establish an ordinary ABI.
`build/pcdos-server-recovery-delta.json` records added entries and newly exposed
indirect sites. Those additional pointer paths still require investigation.

The table's two pointer words, count and11 words occupy27 proven data bytes.
Combined dispatch-data classification is now420 bytes. After other separately
accounted source snippets/signatures/template objects, the audit retains1161
resident residual bytes and5991 startup residual bytes. These measures are
not complete recovery or compatibility claims; the two RET dispatch families'
stack/FLAGS models remain open.

## Saved-register-frame helper output recovered from native caller return

AH5D selector6 has now been observed through saved-frame writes and the user
return. `build/pcdos-server-dispatch-v2` covers the original caller; v3/v4 use
an independently selected caller DS. In v4, helper4178 changes DS:SI from
100A:0100 to0F0A:FFE6, loading the saved user-frame address from the DOS context.
Its before/after stack, FLAGS mask0FD5 and other checked registers agree. The
handler then writes DS00EE, SI0320, CX078C and DX001A into the saved frame.
Those values and CF0 are observed at the user return, with SPFFFE restored.
`build/pcdos-saved-frame-review.json` independently verifies snapshots and
written words. This covers one caller/service context, not arbitrary packets.

Resident v19/startup v18 add explicit register/CF/ZF/DF returns to helper4178,
using the existing validated near-return storage mechanism. The recovered
A1D7 caller now writes via returned SI instead of its stale input SI. Both
exports finish without engine failures and body/gap counts are unchanged.
The returned DS value is retained, but flat printed C still omits it from some
pointer expressions. Thus the stronger helper dataflow is not a faithful host-C
translation, full interrupt model or completed service-compatibility claim.
See `framecontracts.py` for the native proof binding and retained artifacts.

## Saved-frame segment operands retained in intermediate code

`build/pcdos-saved-frame-pcode-v1` exports A1D7 intermediate operations from
the saved resident v19 project in read-only mode. Four STORE addresses use
SEGMENTOP whose segment traces to helper4178's returned DS field (tuple16),
with offsets formed from returned SI (tuple12). `savedframepcode.py` evaluates
those four expressions using the native helper result and compares the word
writes with the v4 native frame snapshot. All agree; addresses are the saved
frame plus4,6,8,14. `build/pcdos-saved-frame-pcode-review.json` retains hashes
and results. This checks selected caller dataflow, not a general interpreter
or whole-handler equivalence. The segment survives in intermediate code even
though the flat printed C omits it.

## Resident host-patch material separately inventoried and exported

The AFD9..B082 gap is170 bytes. `residentpatchfragments.py` verifies eight
copy consumers and their B219/B22D copy helpers, three direct pattern searches,
and four five-word descriptors consumed by the B1F0 matcher. It accounts for
68 copied-code bytes,58 signature bytes and40 descriptor bytes. Four bytes
B04B..B04E remain unclassified. Two15-byte code fragments contain zero address
displacements later rewritten by the patcher; those zeros are placeholders,
not stable host globals.

`build/pcdos-resident-patch-fragments-v1` separately exports all eight copied
fragments with zero engine failures. Copy extents are not established function
boundaries: fragments rely on patched-host stack/register state and external
continuations. No native execution or full patcher compatibility is claimed.
`build/pcdos-resident-patch-inventory.json` binds source bytes and consumers.
The audit separately accounts for98 data bytes and68 analyzed snippet bytes,
leaving995 resident residual bytes and5825 startup residual bytes. Ordinary
kernel function counts/body totals are unchanged. These figures do not close
calling-convention, indirect-target, template or behavior-recovery gaps.

## COMMAND resident source/runtime byte mapping

`commandresidentmap.py` verifies the original file in the command-load RAM
snapshot and a2,110-byte subrange of the resident copy: file0C82..14BF, original loaded offsets
0D82..15BF, runtime offsets0962..119F (shift0420). Both RAM hashes and the
runtime resident image hash are checked. Runtime function bodies cover2,072
bytes of that block, of which1,768 intersect source-file export gaps. Those
bytes are mapped to their existing runtime analysis, not counted as new or
independent code. The remaining38 copied bytes stay unclassified.

Eight low resident helpers01C9..0291 preserve their original bytes and are
now seeded in source v17. It exports46 resident entries and3,746 body bytes,
up219 from the earlier source view. The transient export remains374 entries.
All exports complete without engine failures. Source resident code bounds now
start0100: the preceding256 bytes were synthetic zero padding, not supplied
COMMAND.COM bytes. Runtime PSP state is a separate object and is not silently
removed from the captured runtime inventory.

The source resident gap is6,094 bytes before mapping and4,326 after projecting
existing runtime bodies. `build/pcdos-command-resident-map-v2.json` binds this
view to source v17 and runtime v13; v1 supports the source entry additions.
A rejected contiguous identity check is retained separately: five mutable
bytes at01C4..01C8 separate the verified low code intervals, so those data
bytes are not treated as immutable code. The runtime mapping and function
boundaries still have their existing semantic and single-placement limitations.

## Full COMMAND copy extent corrects the earlier subrange map

The actual copy writer at1F40 loads SI0D60 and CX0860, then executes REP MOVSB
at1F48 with destination0940. `build/pcdos-command-copy-v1` captures that
instruction and its fallthrough: DS=ES=CS0DD5, CX2144, SI0D60 and DI0940 become
CX0, SI15C0 and DI11A0. Every copied byte matches original file0C60..14BF.
`build/pcdos-command-copy-review.json` independently checks snapshots and
byte identity. The earlier v1/v2 mapping reports checked a valid2,110-byte
subrange but omitted the34-byte source prefix0D60..0D81. They must not be used
as the full copy extent. This correction preserves those earlier artifacts.

`build/pcdos-command-resident-map-v3.json` covers the full2,144-byte region,
of which2,106 bytes have corresponding runtime function-body coverage and38
remain runtime gaps. The mapped source-gap count increases from1,768 to1,802,
without adding unique analyzed code. Original source v17 stays unchanged.

`commandresidentmessages.py` independently bounds24 length-prefixed messages
at0594..077E from the LODSB/CX length consumer and following indexed object at
077F. All491 bytes match the runtime image, including embedded NULs and
substitution placeholders. `build/pcdos-command-resident-messages.json` retains
each exact payload. This classifies structure, not formatting, locale behavior
or exact output. The audit now retains3,801 source-resident bytes after runtime
mapping and this message bank; the runtime-resident gap retains1,553 bytes,
including PSP-owned state. No ordinary function/body count changes result.

## Extended-error resources and native disk-backed message query

`commanderrormessages.py` accounts for1,473 source bytes0793..0D53:
21 critical-error strings with21 word pointers,10 parser strings with11
pointers (one duplicate),27 general-error strings with90 pointers (including
zero slots and references to critical-error strings), and one final message.
The bounds and selection arithmetic are checked against1033/1101 and the
file-offset adjustment/read code. All bytes are covered exactly by the
59 length-prefixed payloads and pointer tables. IDs0 and other invalid-index
behavior remain open; the bounded valid tables do not establish those cases.

Only429 bytes0793..093F remain identical in the captured resident image.
The other1,044 bytes0940..0D53 are overwritten by the observed resident code
copy. They are classified only in the original-file view, never as runtime
message data over live code. The runtime lookup's original-file offset is
loaded address minus0100, and it reads through a64-byte buffer.

The initial TYPE-missing fixture timed out before hitting this specific read
path; its capture failure is retained under message-reads v1. An authored
caller then directly invokes the measured resident gateway0189 with message2
and table0C71. Message-reads v2 captures pointer and text reads; v3 also
captures worker RETF and user return. First the64-byte buffer matches the
original-file table window at0B73 and begins with pointer0A45. Then it matches
the text window at0945, beginning with length14 and `File not found`. At the
user return, ES:DI points to resident buffer04B4, AX2 is preserved, CF0 is
returned and SPFFFE is restored. This does not attribute the path to TYPE.
`build/pcdos-command-message-read-review.json` independently checks snapshots,
buffers, the returned pointer and result. Other IDs, missing/changed COMMAND,
file failures and final formatter/output behavior remain open.

The audit now retains2,328 source-resident bytes after mapping and both
message banks, and1,124 runtime-resident bytes (including PSP-owned state).
Artifacts: `build/pcdos-command-error-resources.json` and
`build/pcdos-command-message-reads-v3/manifest.json`. No ordinary function or
main body count changes, compatibility completion or clone extension follows.

## Missing COMMAND file: failure reaches the internal caller

`commandmessagefailure.py` now verifies the open-failure path through a native
caller return (`build/pcdos-command-message-failure-v2/manifest.json`). An
authored caller renames COMMAND.COM to SAVECMD.COM only in its disposable
guest image, then calls resident0189 with AX5 and DI0C71. At resident1130,
DS:SI names `A:\COMMAND.COM`; DOS returns AX2/CF1 at1132. At1179 and after
RETF to the caller, AX5 is restored, CF1 remains set, ES is0DD5 and DI0C79.
The caller DS is restored and SP increases fromFFFA toFFFE across RETF.
ES:DI on failure is a table position, not a usable message-pointer result.

`build/pcdos-command-message-failure-review.json` independently checks all four
snapshot hashes, instruction prefixes, recorded registers, pathname, guest
rename and original binary/source-image hashes. The original supplied image
and COMMAND.COM remain unchanged. v1 established the worker return; v2 adds
the actual caller checkpoint with an identical authored probe binary.
This covers one direct query in one profile. Seek/read faults, invalid IDs,
changed file contents, natural command paths and final formatting remain open.
No new clone behavior or full-recovery claim follows.

## Message-index boundaries and zero-slot behavior

`research/probes/commandmessageindices.py` performs eleven native internal
gateway queries, capturing worker RETF and caller return in separate identical
boots. `build/pcdos-command-message-indices-v1/manifest.json` records all states;
`build/pcdos-command-message-index-review.json` independently validates snapshot
hashes, instruction prefixes, source table arithmetic and returned buffers.
General IDs0,1,14,90,91,FFFF and parser IDs0,1,11,12,FFFF were observed.

The unsigned upper-bound check at1115..1117 rejects general91/FFFF and
parser12/FFFF, returning CF1 and the original DI table address. It does not
reject zero. DEC/SHL/ADD at1119..111C wraps general ID0 to slot0C6F, whose
word6465 causes a64-byte result matching original file6365. Parser ID0
uses slot0A1C, word6E6F, and returns64 bytes matching original file6D6F.
Both results point to resident04B4 with CF0, despite being executable-code
bytes rather than validated messages. This is observed internal behavior,
not evidence that natural callers request zero or that a formatter handles it.

General ID14 selects a zero pointer and returns CF1/DI0. General1/90 and
parser1/11 return CF0/DI04B4 with exact source payload windows. All queries
preserve AX, restore caller DS and return SPFFFE. Reads are established here
by buffer identity plus the measured worker arithmetic, not individual DOS
read checkpoints. The existing scalar-AX pseudocode for1101 fails to express
the observed pointer/FLAGS outputs and omits the low-memory lookup's visible
result; its return contract must be corrected before using it for translation.
Seek/read faults, alternate profiles, other table inputs and natural output
paths remain open. No clone extension or full-recovery claim follows.

## Message-worker explicit register return export

`DosWholeProgram.java` now has an opt-in `command-message-registers` mode
for resident1101 only. It uses the existing validated21-byte nine-register
and CF/ZF/DF result layout with a far-return convention.
`research/probes/commandmessagecontract.py` binds the source/runtime bytes
and successful, missing-file and boundary-query proofs before producing
`build/pcdos-command-message-contract-v1/manifest.json`. The focused121-byte
worker exports with zero engine failures. The original broad exports remain
unchanged; this does not add unique code coverage or establish full recovery.

The new C retains the memory lookup at116B and returns ES:DI and FLAGS
explicitly. High p-code preserves a SEGMENTOP using stack word0 (the resident
segment pushed by gateway0189) and the indexed DI, followed by LOAD. Caller
DS restoration comes from stack word2. The prior scalar-AX return could
discard these effects. `build/pcdos-command-message-contract-review.json`
checks exact return storage, all twelve result fields and that segmented
LOAD's dataflow. Read-only intermediate exports are retained under `pcode/`.

This is a dataflow-retention improvement, not whole-function C equivalence.
The gateway pushes extra stack words before jumping to1101; the worker is
not an ordinary standalone far-call ABI. Low-memory lookup still needs native
observation. DOS-close register effects remain conservative in the interrupt
model, and seek/read failure paths and interprocedural propagation remain
open. Recovered C stays research material and is not clone implementation.

## Native retained-memory lookup and gateway stack words

`commandmessagememory.py` now observes critical table0916 queries1 and21
through six checkpoints each: gateway0189, worker1101, lookup116B, loaded
value116E, worker RETF1179 and caller return. Evidence is retained in
`build/pcdos-command-message-memory-v1/manifest.json`, with independent
snapshot/register/prefix and stack review in
`build/pcdos-command-message-memory-review.json`. Both return CF0 with
ES0DD5 and DI pointing directly to the source-identical resident payload.
The indexed table slots are read from retained memory, unlike the disk-backed
general/parser cases. Returned length-prefixed payloads match original bytes.

At gateway entry SPFFFA contains far return IP and caller CS. Worker entry
SPFFF6 contains, in order, resident0DD5, saved caller DS, return IP, return CS.
POP DS consumes the resident segment, then five saved registers leave SPFFEE
at the lookup. After register/DS restoration, RETF sees SPFFFA and restores
caller SPFFFE. Thus the intermediate export's stack word0 segment and word2
caller DS correspond to measured gateway-provided words;1101 still is not
an ordinary standalone far-call interface. The initial checker incorrectly
expected lookup SPFFEC; all twelve native captures succeeded and were reused
after correcting that arithmetic, without rerunning the emulator.

These two successful memory lookups corroborate the segmented LOAD retained
by the explicit result export. Memory zero-pointer slots, HMA transitions,
seek/read failures, natural callers and complete formatting remain open.
There is no new unique code coverage or clone extension in this pass.

## Zero-byte file reads preserve stale message success

`commandmessageshort.py` first performs a successful general message2 query,
then renames the guest COMMAND.COM to SAVECMD.COM and creates an empty
COMMAND.COM. All mutations occur only in the disposable capture disk. A
second query is captured before/after each DOS read, at worker RETF and
after return to the caller. Seven checkpoints are retained in
`build/pcdos-command-message-short-v1/manifest.json`, independently checked
by `build/pcdos-command-message-short-review.json`.

Both read calls request64 bytes and return AX0/CF0. All seven snapshots
retain exactly the same64-byte buffer as the warmed original-file window
0945: length14 followed by `File not found`. The worker does not validate
AX against the requested length after114F. Its first stale buffer word460E
is reused as a message address; the second read also returns zero bytes.
The observed surviving seek-result low bytes are73 and0E before the reads;
complete seek offsets are inferred from the retained word and disassembly,
not separately captured in this fixture. The caller receives AX2, CF0 and
ES:DI0DD5:04B4 with SPFFFE restored. Thus a short file can yield a successful
stale message result; replacing this with strict length checking would
change this observed internal behavior.

The guest empty file and byte-identical SAVECMD.COM are verified, as are
original host COMMAND.COM and supplied disk hashes. These are successful
EOF reads, not induced DOS I/O carry errors. Initial unwarmed-buffer cases,
partial nonzero reads, actual seek/read errors, natural caller/output paths
and other profiles remain open. No implementation change or completion
claim follows.

## Partial reads combine new and stale message bytes

`commandmessageshort.py --partial` extends the warmed-buffer fixture. After
renaming the guest original, the authored caller creates COMMAND.COM, seeks
to0B73 and writes pointer word0C74, leaving a file of size0B75. The first
lookup read obtains two bytes740C, replacing only the buffer's first word.
The pointer selects file0B74, where the second read obtains one byte0C.
The final buffer begins0C0C and retains62 bytes from the previous successful
message2 read. Both reads return CF0 with AX2 then AX1, respectively. The
worker returns AX2/CF0 and ES:DI0DD5:04B4, with caller SPFFFE restored.

All seven checkpoints, byte counts and mixed buffer states are retained in
`build/pcdos-command-message-partial-v1/manifest.json`; independent checks
are in `build/pcdos-command-message-partial-review.json`. This substantiates
the worker's lack of read-length validation for nonzero short reads as well
as EOF. The final length byte is12, but final formatter behavior is not
observed. The guest backup matches the original binary and host artifacts
remain unchanged.

The initial file-check assertion incorrectly required unwritten gap bytes
to be zero. The captured gap contains nonzero bytes; no zero-fill guarantee
is assumed. Review now verifies exact size and the authored tail, preserving
and reusing the successful capture. Both this correction and the gap count
are recorded in the review. This is one controlled partial-file case, not
a complete filesystem gap-semantics investigation. Actual DOS carry errors,
other initial buffer states, natural callers and formatting remain open.

## Omitted allocation helper at the end of the resident copy

The resident seed inventory used `range(0104,012C,4)`, accidentally omitting
far-pointer slot012C. The captured runtime slot contains0DD5:117A. The
38 bytes117A..119F match original loaded159A..15BF exactly, within the
verified resident copy. The original slot is zero before initialization;
its runtime value must not be attributed to the original file unchanged.
`commandwhole.py` now scans through012C by using exclusive end0130.

`commandallocationhelper.py` exports the full runtime resident region with
this added entry and separately exports its original38-byte counterpart.
Evidence: `build/pcdos-command-allocation-helper-v1/manifest.json`. Runtime
functions increase51→52, body bytes2468→2506 and raw gaps2044→2006. The
original focused export covers38/38 bytes. Independent review in
`build/pcdos-command-allocation-helper-review.json` proves the gap-set
difference is exactly117A..119F and checks original/runtime byte identity.
The existing main audit/source mapping still references earlier full
exports; this recovery delta is kept separately pending integration.

The routine saves AL in CH/CL, invokes INT21 AX5800, retains the returned
strategy except bit7, replaces that bit with input AL bit0, then invokes
AX5801. It next puts input CH shifted right one into BL, clears BH and
invokes AX5803, before RETF. These are instruction-derived semantics;
conservative interrupt clobbers still obscure some source-level expressions.
Native invocation, all error outcomes, register/FLAGS return contract and
original pointer initialization remain open. Successful export does not
prove full semantic recovery or compatibility.

## Native allocation-helper behavior and eleven-slot initialization

`commandallocationnative.py` invokes the recovered far helper117A with
AL0,1,2,3,4,FF, resetting allocation strategy before each invocation. Its
36 native checkpoints and queries are retained in
`build/pcdos-command-allocation-native-v1/manifest.json` and independently
checked by `build/pcdos-command-allocation-native-review.json`. AX5800
returns baseline0; AX5801 receives BX0/0080 according to input bit0 and
succeeds. AX5803 receives BX=input>>1, then returns AX1/CF1 for every case
in this profile without a configured UMB provider. The helper returns
that failure after leaving the strategy update in effect. Caller SPFFFE
is restored. Query5802 returns raw AX5800: state AL0 with AH58 retained.

The initial checker wrongly expected link0/1 requests to succeed and treated
full query AX as state. It was corrected against the captured results and
reviewed without repeating the successful emulator capture. All snapshot
hashes/prefixes and source image/binary hashes are verified. This covers
one no-provider profile, not UMB-enabled behavior or all strategy values.

Startup208F initializes eleven slots, not ten: it loads SI274E, DI0104,
CX11 and writes each relative word plus the resident-copy destination,
followed by the segment. `build/pcdos-command-resident-pointer-table.json`
bounds the22-byte source table274E..2763 and matches all runtime pointers.
`build/pcdos-command-pointer-init-v1/manifest.json` then traps the native
loop before209F and after20A8: SI274E→2764, DI0104→0130, CX11→0,
DX0940 and BX0DD5. Every written far pointer matches, including the last
slot012C→0DD5:117A. This directly verifies the initialization previously
left open. The original-file seed builder now retains159A as well as
fixing the runtime exclusive bound.

The38-byte code delta and22-byte original table remain separately retained
pending integration into the broad audit. No full semantic recovery,
UMB-enabled behavior, or clone extension is claimed.

## Allocation recovery integrated into the main audit

`recoveryaudit.py` now accepts the allocation-helper, startup-pointer-table
and native pointer-initialization proofs. It verifies baseline manifest and
image identity, compares old/new gap sets, and substitutes the52-function
runtime resident inventory. The source-view projection adds exactly38
previously unclassified bytes159A..15BF, corresponding to the same runtime
117A..119F code. These are not additional unique bytes in the source view.
The22-byte startup pointer table is classified only in the original-file
view after verifying all eleven entries against the native writer capture.

Current `build/pcdos-recovery-audit.json` retains2268 source-resident bytes
(6094 raw gaps minus1802 prior mapping,38 supplemental mapping,491 low
messages,1473 extended resources and22 pointer-table bytes). Runtime
resident has2006 raw gaps and1086 residual bytes after491 low messages
and429 retained error-resource bytes. The PSP remains part of runtime
state. `build/pcdos-command-allocation-audit-review.json` independently checks
the accounting. The original source broad export remains46 entries; its
extra mapped routine is explicitly supplemental rather than silently
relabeling the unchanged export. Kernel/transient totals are unchanged.

The first audit integration attempt rejected a relative analysis path in
the warning collector; resolving that path fixed the builder, and the
complete evidence-bound audit then passed. No binary or clone was modified.
Byte classification and successful exports still do not establish full
semantics, all indirect targets or PC DOS compatibility.

## Native INT2F122E message descriptors

Transient5598..5605 requests selectors0,2,4,6,8 through INT2F AX122E
and stores the returned ES:DI pairs. The resident handler10EE tests odd
DL, otherwise clears BH, doubles BL and loads a far pair from077F+BX.
`commandmessagedescriptors.py` now observes seven direct interface calls
with nonzero DX high byteAB and distinct initial ES:DI4321:1357.
`build/pcdos-command-message-descriptors-v1/manifest.json` retains fourteen
provider/caller checkpoints; independent snapshot/hash/register checks are
in `build/pcdos-command-message-descriptor-review.json`.

Selectors0/2/4/6/8 return, respectively,0001:0C71,0001:0A1E,
0001:0C71,0000:0000 and0DD5:0189. Odd selectors1/3 preserve
the input ES:DI. AX122E, BX2468, full DX, caller DS and SPFFFE are
retained. Segment1 descriptors are recorded exactly; this does not infer
that they are dereferenceable real-mode pointers. Arbitrary even selectors
are not validated or claimed bounded by this test.

The five four-byte pairs occupy077F..0792, exactly between the previous
message banks. The original and runtime bytes match except the final
relocated segment word0791..0792 (source0, runtime0DD5).
`recoveryaudit.py` verifies both payloads and native snapshots before
classifying20 bytes in each view, disjoint from all existing data/code
classifications. Main audit residuals are now2248 source-resident and1066
runtime-resident bytes. `build/pcdos-command-descriptor-audit-review.json`
checks this accounting; the earlier allocation-audit review is retained
as a historical audit snapshot. Function counts and kernel totals remain
unchanged. Full formatting, arbitrary selectors and compatibility are open.

## Startup diagnostics and help resource bank

`commandstartupmessages.py` accounts for20 length-prefixed startup strings
at2232..272D (1276 bytes), followed by a32-byte table at272E..274D
containing15 help-message addresses and a zero terminator. Five diagnostics
have direct MOV DX references at15D3,1B64,1C33,1A12,1A1D. The help loop
at1E90..1E9E loads each table word, stops on zero and calls143A. Its
consumer1441..1447 uses SI=DX, LODSB and CL=AL, establishing the stored
byte length rather than relying on printable text heuristics. All pointer
targets equal the final15 string starts, in order.

Exact payloads, CRLF and original version text are retained in
`build/pcdos-command-startup-messages.json`. Independent byte/pointer/direct
reference checks and residual ranges are in
`build/pcdos-command-startup-message-review.json`. The audit verifies the
consumer code, payload bounds and disjointness before classifying1308
original-file data bytes. Source-resident residual falls2248→940; runtime
residual remains1066 because these startup addresses are outside the later
retained allocation. No native output or formatter equivalence is claimed.

The remaining source ranges (exclusive end) are0103..0135,01C4..01C9,
02A4..036B,046D..0594,0D54..0D60,1BE1..1BE2,1DB2..1DB6,
1DEC..1DF9,20D5..2232 and2764..2770. These still require classification
and semantic review; they are not assumed to be padding or data. Kernel
and transient totals and ordinary function inventories are unchanged.

## Startup option descriptor structure

`commandstartuptables.py` follows startup174F (DI2168) through the transient
parser's table accesses. The header2168..2188 contains control pointer216B,
two positional pointers (both2189) and eleven switch pointers. Parser4A7B
loads the control pointer;4ABE uses its positional count to locate the
switch count/pointers, and4ACD walks them. Descriptor4B68 reads name count
at+8, then4B70/4B89 walks NUL-terminated names from+9. Other parser
consumers read descriptor words+0/+2/+4/+6.

The176 verified bytes comprise33 header bytes, one9-byte positional
descriptor and134 bytes in eleven switch records: /P,/F,/D,/E,/C,/MSG,
/?,/K,/Y,/H,/O. The13-byte numeric block21C2..21CE is deliberately
excluded; identifying its surrounding pointers does not establish its
constraint semantics. Result storage2225 onward is also left open.
`build/pcdos-command-startup-tables.json` retains exact ranges/fields/payloads;
`build/pcdos-command-startup-table-review.json` independently checks range
union, pointer order, switch names and residual accounting. Initial producer
checks had incorrect branch displacements and a set-union typo; these were
corrected before generating the evidence.

The main audit now classifies these startup-only bytes, leaving764
source-resident and1066 runtime-resident bytes. No runtime data is inferred
at released startup addresses. Complete native switch behavior, parser
FLAGS/register returns, numeric constraints and error recovery remain open.
The full current audit invocation is retained as an argument array in
`build/pcdos-recovery-audit-command.json` to preserve all evidence inputs
when later recovery passes extend the audit.

## Native /E numeric boundary behavior

The startup /E descriptor's word+6 points to21C2. Parser4E65 reads that
pointer, consumes a leading type byte and range count, and compares the
CX:DX value to four bound words at range offsets+1/+3/+5/+7. Its record
stride at4EC3 is9 bytes. The first11 bytes21C2..21CC therefore encode
type1, one range, tag1, lower000000A0 and upper00008000. The next two
zero bytes21CD..21CE remain unclassified.

`commandenvironmentparse.py` invokes the original transient parser5489
with a research copy of the startup table, reset for each case. Native
returned AX6 for159 and32769, AX0 for160 and32768. The result record
at2225 contains type1, statusFF/01 for rejected/accepted values, identifier
21BF and the parsed32-bit number. Captures are retained in
`build/pcdos-command-environment-parse-v1/manifest.json`. This is a direct
parser call, not a natural secondary-shell launch or environment allocation
test; the vendor data copy stays research material.

`commandnumericconstraints.py` validates source/consumer bytes, all four
RAM snapshot hashes, returned registers and result records. Its proof
`build/pcdos-command-numeric-constraints.json` is integrated into the main
audit. Source-resident residual is now753 bytes; runtime residual remains
1066. `build/pcdos-command-numeric-audit-review.json` checks the accounting.
Signed input, overflow, alternative forms, complete parser register/FLAGS
contracts and actual startup error/output behavior remain open.

## Resident message scratch and startup strings

`commandresidentstorage.py` bounds04B4..04F3 as the64-byte message scratch
buffer: original1567 and runtime1147 load DX04B4/CX0040 before AH3F,
and the saved native message-reads v3 capture verifies both full reads and
the return into that buffer. Original bytes are zero initialization, while
runtime contents mutate; byte identity between these lifetime states is
not assumed. Adjacent zeros and stack space are left unclassified.

Five original startup ASCIIZ strings have direct consumer references:
20EF..20FB (`\COMMAND.COM`),211C..2121 (`PATH=`),2122..2128
(`C:\DOS`),2129..2131 (`C:\MSDOS`),2134..2148
(`COMSPEC=\COMMAND.COM`). The last range includes its terminator, giving
56 total string bytes. Consumers19E2,2006,2037,2045,19C1 are byte-checked.
Pointer/state storage2132..2133 is not silently included.

Proof `build/pcdos-command-resident-storage.json` is integrated into the
main audit; independent bounds and accounting are retained in
`build/pcdos-command-resident-storage-review.json`. Source classification
adds120 bytes, runtime adds64, leaving633 and1002 residual bytes,
respectively. The string-size assertion was corrected from55 to56 before
proof generation. This is storage structure evidence, not complete native
path/environment behavior, stack recovery or whole-program equivalence.

## Conditional interrupt veneer and unreferenced code candidates

The five-byte original gap01C4..01C8 is a far JMP0000:0135, not mere
mutable data. Startup1E23..1E37 installs its equivalent alias
(DS+1):01B4 through INT21 AX252F, then writes the resident segment at
01C7. The captured runtime bytes are JMP0DD5:0135. The source-only
export reports bad instruction data at the uninitialized target; that
actual limitation is retained. A separate runtime pass resolves the
patched target. This branch is conditional on startup state2768; it has
not been observed executing in this pass.

`build/pcdos-command-entry-candidates-v1/manifest.json` retains both full
resident pass commands, images, summaries and warnings. Source exports
50 entries/3806 body bytes, runtime53 entries/2511 body bytes. Source
growth60 includes the38-byte allocation helper already accounted for,
the5-byte veneer and17 bytes of unreferenced entry candidates. Runtime
growth over the allocation-helper pass is exactly the5-byte veneer.
These new inventories are separate from the current broad audit pending
integration and native/semantic review.

Candidate1DB2 begins PUSH DI/CALL1DC1 and shares the existing length
calculation tail1DB6. Candidate1DEC begins ADD SP6, preserves SI, writes
word0D00 at DS:[DX+1], restores SI and IRETs. Their bytes decode cleanly,
but no incoming references were established. In particular, the latter
C export hides the stack adjustment and IRET; an ordinary return
interpretation would be wrong. Export success alone does not establish
reachability, function boundaries or recovered interrupt-frame semantics.
No new audit-gap reduction or clone extension is claimed from these
unreferenced candidates.

## Native relocated INT2F veneer

`build/pcdos-command-veneer-native-v1` now captures startup after probe1628,
before installer INT21 at1E31, after segment patch1E38, at veneer entry
and at target0135. The probe returns AX5500 unchanged in this profile,
causing state2768=1. Installer DS0DD6/DX01B4 registers vector2F through
AX252F. After patching, IVT2F contains0DD6:01B4 and the five veneer bytes
contain JMP0DD5:0135. This installation condition derives from the5500
probe, not an assumed HMA requirement.

A natural multiplex call with AX1123 reaches the alias0DD6:01B4, then
0DD5:0135. All other observed registers, SP, FLAGS and the entire RAM
snapshot are identical across the far jump. `commandveneerreview.py`
verifies all five snapshot hashes/prefixes, installation bytes/vector and
state preservation, producing the native manifest. This resolves the
previously unobserved installation/execution of the veneer for this profile.

The main audit substitutes the53-entry runtime resident inventory and
accounts for the5 source code bytes through the verified relocation.
It leaves628 source-resident and997 runtime-resident residual bytes;
`build/pcdos-command-veneer-audit-review.json` checks the totals. The17
unreferenced candidate bytes1DB2..1DB5/1DEC..1DF8 are excluded from the
added recovery accounting. Source uninitialized-target warnings remain
retained. Alternate probe outcomes, downstream interrupt-frame semantics
and unreferenced candidate reachability remain open.

## Unreferenced IRET candidate: controlled frame semantics

`commandiretcandidate.py` executes a research copy of original13 bytes
1DEC..1DF8, preserving byte/source identity. An authored frame supplies
three discard words followed by return IP, CS and FLAGS. Eight CF/ZF/DF
combinations are tested with DS=caller, SI1234 and DX naming a four-byte
buffer. Sixteen entry/return checkpoints in
`build/pcdos-command-iret-candidate-v1/manifest.json` show SPFFF2→FFFE,
SI preserved, `ABCD`→`A\0\rD`, and the supplied tracked FLAGS restored
by IRET. The first6 bytes of the frame are discarded by ADD SP6; the
remaining6 bytes are consumed by IRET.

`build/pcdos-command-iret-candidate-review.json` independently verifies
snapshot/register/prefix hashes, vendor-fragment identity, all eight flag
combinations, stack delta and memory writes. This establishes behavior
under the supplied frame, not an actual COMMAND caller or original entry
execution. The previous scalar C export still omits these frame effects;
it must not be treated as an ordinary function-return translation.

`build/pcdos-command-entry-reference-review.json` records a bounded search
for1DB2 and1DEC: no matching literal little-endian pointer words in the
original file and no incoming direct transfers in the saved original
resident/transient listings were found. Computed addresses, external
callers and undisassembled regions remain outside that negative result.
Neither candidate is declared dead or removed from unresolved accounting.
Main audit residuals remain628 source-resident/997 runtime-resident bytes;
full reachability and semantic recovery are still open.

## Kernel line-editor indirect jump edges restored

Kernel46FC..4711 loads CL14 and DI46CF, scans fourteen bytes with
REPNE SCASB, doubles remaining CX, copies it to BP and jumps through
CS:[BP+46DD]. The prior broad exports had classified the42-byte key/word
table as data but had not supplied its computed jump edges.
`kernelconsolekeys.py` validates exact consumer/table bytes and supplies
the eleven distinct targets from fourteen words at site470D. Remaining
CX selects slot13-index for the earliest match; exhaustion selects slot0.
A256-value static scan-bound check verifies all indices stay0..13.

`build/pcdos-kernel-editor-dispatch-v2/manifest.json` retains both exports:
resident451 functions/28556 body bytes/1437 raw gaps, startup469
functions/30250 body bytes/6816 raw gaps. Each gains144 matching code
bytes and eleven entries. Independent normalized gap-set and table checks
are in `build/pcdos-kernel-editor-dispatch-review.json`. The first pre-export
byte assertion expected MOV BP,CX incorrectly; v1 retains that failure.
The first gap reviewer used resident CS for startup data; correction uses
the saved9033 model, yielding identical normalized code deltas.

Main audit integration initially rejected double classification of the
already-known42 data bytes; the corrected audit adds zero new data and
only the144-byte unique code delta. Kernel residuals are now851 resident
and5681 startup bytes after existing classifications.
`build/pcdos-kernel-editor-audit-review.json` checks these totals. The two
layout code counts overlap and must not be summed as288 recovered bytes.
No new native editing-key run occurred in this pass; earlier console
observations remain separate. Whole-handler semantics, indirect target
completeness and full kernel compatibility remain open.

## Native rmdir computed-call recovery

INT21 AH3A selects entry5E85; its local branch5EC2 loads SI6F4F
before shared CALL SI at5F6A. `rmdircalltarget.py` runs MD then RD
GTRMDIR in a disposable native image. v2 observes the MD return, selected
call,6F4F entry, local6F5A path and successful return with the original
SP restored. The guest directory is absent afterward and supplied source
image/hash remains unchanged. Evidence: `build/pcdos-rmdir-call-target-v2`
and independent `build/pcdos-rmdir-call-review.json`. v1 captured the
selected target but timed out at an incorrectly placed6F5B breakpoint;
the byte/displacement-corrected v2 is retained separately.

`kernelrmdiredges.py` supplies the measured edge to both full layouts.
The first export recovered191 bytes but lost80 previously covered bytes
7AFF..7B4E from function-body ownership after repartitioning; those bytes
remained decoded. Existing branches7AC3→7AFF and7AF1→7B1B support
explicit block seeds, restoring that coverage in v2. These block entries
are not independently verified procedure ABIs.
`build/pcdos-kernel-rmdir-recovery-review.json` verifies both gap-set
differences are exactly6F4F..6F80 plus6F83..700F, with no new gaps.

`build/pcdos-kernel-rmdir-recovery-v2` exports454 resident entries/28747
body bytes/1246 raw gaps and472 startup entries/30441 body bytes/6625
raw gaps. The integrated audit leaves660 resident and5490 startup
residual bytes after prior classifications. Independent accounting is in
`build/pcdos-kernel-rmdir-audit-review.json`. The191-byte gain refers to
the same underlying code in two layouts. Nonempty/missing directories,
redirection and complete segment/FLAGS/return semantics remain open.

## Fixed kernel messages and packed character data

`kernelresidentdata.py` bounds189 previously unresolved data bytes using
actual consumers. The19-byte divide-overflow message4651..4663 has a
word count19 at4664, selected by8E35/8E38. The99-byte supporting-file
diagnostic4666..46C8 is selected by448A with CX0063 and printed by
the LODSB/DOS-output loop. Bytes46C9..46CE are the referenced Y,N,y,n,
ESC,NUL constants, selected at49D3/49DA/49E1/49E8 and5102/5119.

The63-byte table8BB4..8BF2 packs two character-class nibbles per byte.
Consumer8C2C bounds AL below7E, shifts right one for the table index,
uses the shift carry to select the upper/lower nibble, and masks0F.
Bytes7E..FF use fallback0F. The existing512 native selector13 byte/DF
cases retain this exact table and corroborate table-dependent behavior;
that narrower probe is not claimed to cover every nibble consumer.

`build/pcdos-kernel-resident-data.json` retains payloads, consumer bytes
and native-proof identity. Independent message lengths, disjoint ranges,
all-byte index bounds and audit totals are checked by
`build/pcdos-kernel-resident-data-review.json`. Main audit residuals
are now471 resident and5301 startup bytes, with no changed function
counts. The189 data bytes overlap between the layouts and are not378
unique bytes. Exceptional output, remaining data/code and complete
segment/FLAGS/compatibility semantics remain open.

## Counted kernel service/error table and exact residual inventory

The largest remaining resident region is bounded by consumer434B..4377.
It loads SI3D6B, reads service/count with CS:LODSW, tests serviceFF,
and skips `count` error bytes for unmatched services. A matched service
walks its error bytes with CS:LODSB/CMP/LOOP.
`kernelerrorfilter.py` verifies34 records,110 error bytes,68 header bytes
and oneFF sentinel at3E1D:179 bytes total3D6B..3E1D. Every count
lands exactly on the next header. Records are not sorted (68 precedes67),
and raw byte order is preserved. On sentinel detection the LODSW reads
one following dispatch-table byte as AH; that value is ignored by the
sentinel branch and is not classified as part of an extra record.

`build/pcdos-kernel-error-filter.json` retains payloads and consumer bytes;
`build/pcdos-kernel-error-filter-review.json` checks table accounting and
audit residuals. These are static structure findings, not complete native
service/error remapping semantics. Main residuals are now292 resident
kernel and5122 startup kernel bytes; function counts remain unchanged.

`recoveryresiduals.py` materializes exact current292-byte kernel and628-byte
COMMAND source-resident residual ranges, including original payloads and
input-proof hashes, in `build/pcdos-residual-ranges.json`. Source payloads
are not asserted identical to mutable runtime data. The lists identify
remaining investigation targets without labeling them padding or dead code.
Whole-program semantic, indirect-target and compatibility scope stays open.

## Directly branched-to blocks missing from body inventories

The exact residual list exposed77 decoded code bytes absent from all
function bodies:858A..85C9,85CE..85D6 and8817..881A. Direct branches
in the retained listing target these regions, including855B→858A and
87F1→8817. `kernelblockseeds.py` verifies each short-branch opcode and
signed displacement against original bytes, then seeds the six referenced
block starts858A,85B3,85CE,85CF,85D3,8817. These are analysis block
seeds, not evidence of independently callable vendor procedures.

`build/pcdos-kernel-block-recovery-v1` exports456 resident entries/28824
body bytes/1169 raw gaps and474 startup entries/30518 body bytes/6548
raw gaps. `build/pcdos-kernel-block-recovery-review.json` verifies the
same77-byte gap reduction in both layouts with no newly uncovered bytes.
The before-inventory snapshot is retained in the export to preserve the
input hash when the current residual list is regenerated.

Main audit residuals are now215 resident and5045 startup bytes after
prior classifications, checked by `build/pcdos-kernel-block-audit-review.json`.
The exact residual list is refreshed in `build/pcdos-residual-ranges.json`;
its builder now checks computed counts against the audit instead of fixed
previous totals. No native execution or complete error-path/register/FLAGS
semantics was established for the restored blocks in this pass.

## Copied callback code inside the initialization template

Kernel source8C54..8C5F contains three far pointer offsets10E8,10FC,1110
with zero segment words. StartupB624/B629/B62E explicitly writes DS into
their segment fields through CS. These offsets identify executable code
inside the byte-verified initialization template copied to segment00EE,
not merely ordinary DOS data. This establishes table structure and
initialization; native execution/DS context at every consumer is still open.

`templatecallbacks.py` seeds these entries plus the existing delay routine,
then follows direct calls in the copied template.
`build/pcdos-template-callbacks-v1` exports five entries and174 body bytes:
three callbacks (20/20/6 bytes), shared helper1167 (119 bytes) and the
previously analyzed9-byte delay. The165 additional code bytes map to
sourceCBA8..CBD5 andCC27..CC9D.
`build/pcdos-template-callback-review.json` checks template/source identity
and exact body/gap sets. Saved far-return jumps remain unresolved, and
the shared helper has explicit stack-switch/spacebase warnings.

The audit classifies12 pointer-table bytes in both layouts and165 new
template-code bytes only in the original startup layout. It excludes the
prior delay9 bytes and keeps these template functions separate from main
function counts. Residuals are203 resident and4868 startup bytes;
`build/pcdos-template-callback-audit-review.json` checks accounting.
The current exact resident residual list is refreshed. Whole callback ABI,
native stack switching, exceptional execution and full recovery remain open.

## Native installed INT23 callback and saved far-return frame

`templatecallbacknative.py` invokes the installed00EE:10E8 callback using
an authored temporary INT23 handler that increments one CS-relative word
and IRETs. Vendor code and source disk remain unchanged. The caller uses
nontrivial register values, separate DS/ES and CF/ZF/DF set in FLAGS0643.
Eight checkpoints are retained in
`build/pcdos-template-callback-native-v1/manifest.json`; independent
hash/register/instruction and source-code identity checks are in
`build/pcdos-template-callback-native-review.json`.

At callback entry SPFFFA points to the far return. POP CS:[10DC]/[10DE]
saves IP/CS and raises SP toFFFE before INT23. The handler receives a
three-word frame atFFF8 containing10F4,00EE,0643. Its IRET resumes
at10F4. The shared1167 helper comparison has ZF0 and takes the fast
restoration path. At the callback's final JMPF, the saved return pointer
matches the authored caller return. The caller receives original tracked
registers/FLAGS and SPFFFE. The handler executes once.

This corroborates the saved far-return mechanism hidden by the prior
ordinary-call-like C rendering, but does not repair its complete ABI
model. It is a direct installed callback call, not natural Ctrl-Break
handling or an observed original kernel callsite. The alternate helper
stack-switch path, nonreturning INT23 handlers, other initial states and
INT24/INT28 callbacks remain open. Audit byte counts are unchanged:
203 resident and4868 startup kernel residual bytes.

## Installed INT24 and INT28 callback frame observations

`templatecallbacknative.py --vector0x24` observes00EE:10FC with an authored
IRET handler. Like the INT23 callback it pops the far IP/CS, but saves
them at10E0/10E2. Handler entry has frame1108,00EE,0643 atSPFFF8;
its return resumes1108. The1167 helper takes the ZF0 fast path, and
the final far jump restores the authored caller with all tracked registers,
FLAGS and SPFFFE. Evidence and independent checks are retained in
`build/pcdos-template-int24-native-v1/manifest.json` and
`build/pcdos-template-int24-native-review.json`.

The INT28 callback00EE:1110 keeps its far-return frame atSPFFFA.
Its authored handler receives1112,00EE,0643 atSPFFF4; the callback
resumes1112, calls1167, then RETFs at1115. The retained far frame is
unchanged through the exit, and caller SPFFFE/registers/FLAGS are restored.
Evidence: `build/pcdos-template-int28-native-v2/manifest.json` and
`build/pcdos-template-int28-native-review.json`. The initial v1 entry
breakpoint stopped at unrelated pre-install boot bytes at the same physical
address; its rejection is retained. v2 gates completed template copying
and the authored callsite before observing the callback.

These are direct installed callback invocations with temporary returning
handlers, not natural critical-error or DOS-idle scenarios. All three
callbacks now have controlled-frame observations, while alternate helper
stack switching, real handler effects, other flag/register states and
full ABI translation remain open. Main audit byte counts are unchanged.

## Bounded control lookup, multiplex pointers and segment initialization

The lookup at4231 clears AH, loads CX6/DI4182, scans six bytes,
then reads the mapped byte atES:[DI+5] only on a match. Since DI
advances after each key, this selects the corresponding byte in the
following six-byte array4188..418D. All256 static input values keep
matched accesses within those six results; keys are unique.

Two word pointers3EF8..3EFB are explicitly pushed by45CA/45CF:
continuation43A1 and table3EFC. The resident data-segment word3D67..3D68
is explicitly written through CS at startupB61F and consumed by many
segment loads. Source zero initialization is retained; this does not
assign a global DS value to arbitrary routines. These three structures
total18 data bytes, bounded by `kernelcontroltables.py`.

Proof `build/pcdos-kernel-control-tables.json` is integrated into the audit,
with independent payload/mapping/accounting checks in
`build/pcdos-kernel-control-table-review.json`. Kernel residuals are185
resident and4850 startup bytes. Exact resident ranges are refreshed.
No new native error-path observation or callback alternate-path test
was performed; broader table semantics and neighboring fields remain open.

## CALL5 compatibility entry and rebuilt frame

StartupB811/B816 constructs the low0000:00C0 far jump to0006:3FD9.
The saved PSP5 far-call pointer isF01D:FEF0, an address above1MiB
before any alias behavior. `kernelcall5native.py` first tried the natural
PSP CALL5 path: the authored callsite was captured, but the expected
3FD9 target was not reached before timeout. v1 retains that failure;
no successful high-alias or A20 mechanism is inferred from it.

A separate --low-alias probe changes only its authored PSP pointer to
0000:00C0. `build/pcdos-call5-native-v2` captures native3FD9 execution
with CL19, the reconstructed frame, main dispatch and caller return.
Entry SPFFF8 contains000A,callerCS,nearReturnIP. The entry saves caller
DS, discards the PSP far-call IP/CS, then constructs nearReturnIP,callerCS,
FLAGS0243 atSPFFF8. MOV AH,CL selects function19; AL is the popped
caller CS low byte, not the original AL34. The call returns drive0
with SPFFFE, DS and full CX preserved. The initial checker expected the
wrong AL; it was corrected and the retained successful capture reviewed
without rerunning. Independent checks are in
`build/pcdos-call5-native-review.json`.

`build/pcdos-kernel-call5-recovery-v1` adds3FD9 to both full layouts.
Resident457 entries/28861 body bytes/1132 raw gaps and startup475
entries/30555 body bytes/6511 raw gaps each gain exactly37 code bytes.
`build/pcdos-kernel-call5-recovery-review.json` checks matching gap sets
with no losses. Integrated audit residuals are148 resident and4813
startup bytes, checked by `build/pcdos-kernel-call5-audit-review.json`.
The C export still hides frame manipulation behind ordinary parameters;
complete ABI semantics, unsupported CL values, natural high-alias operation
and other services remain open. No whole CALL5 compatibility claim follows.

## Default PSP high-destination CALL5 timeout explained for the probe profile

`capturebootstages.py` now supports an explicit RAM span up to110000
(default remains100000), permitting real-mode high-linear destinations
to be observed. New captures also retain QEMU/GDB versions. Empty-prefix
discovery checkpoints skip prefix reads because GDB rejects zero length;
checked follow-up captures use actual prefixes.

`build/pcdos-call5-high-entry-v1/capture-v3` gates completed startup and
the authored call, then observes the default PSP far destination
F01D:FEF0 (linear1000C0) and the next instruction boundary. The original
PSP pointer remains9AF0FE1DF0. At high entry the bytes are0000, while
low0000:00C0 contains EA D9 3F 06 00. CPU advances IPFEF0→FEF2
and writes0E→42 at DS:[BX+SI] (the probe's first code byte), matching
ADD byte ptr DS:[BX+SI],AL with AL34. All tracked data registers and
SP stay unchanged. Objdump with -z independently decodes the zero bytes.

The manifest and `build/pcdos-call5-high-entry-review.json` retain
snapshot/instruction hashes, observed operands and tool versions. Earlier
capture-v1 failed on a zero-length GDB read after reaching the correct
address; v2 captured discovery bytes and v3 rechecked0000 plus the
following instruction. Initial objdump output suppressed zeros, corrected
by -z before checking the decode. This is concrete execution explaining
the earlier nonarrival at3FD9 in the stripped-down probe configuration.

This profile has only BUFFERS15 and no memory driver/DOS=HIGH. The
supplied CONFIG.SYS instead requests DOS=HIGH and HIMEM/SETVER. No claim
is made about default CALL5 behavior under that configured installation,
general A20 state, or a full instruction trace beyond the first high
instruction. A configured-profile investigation remains required.
Kernel recovery counts are unchanged at148 resident/4813 startup bytes.

## Configured DOS=HIGH/HIMEM profile: default CALL5 succeeds

`call5profile.py` builds a disposable profile matching the supplied
FILES30/BUFFERS10/DOS=HIGH directives, with HIMEM.SYS and SETVER.EXE
copied unchanged and their paths adapted to A:\ root. v1 emitted no
probe marker. A local-monitor diagnosis required sandbox escalation for
the UNIX monitor socket and retained VGA text/CPU state under
`build/pcdos-call5-high-profile-v1/boot-review-v2`. Its missing marker
was a probe defect: GNU assembler interpreted the reserved helper name
`byte` as constant1, generating CALL0001 before the first output byte.
The v1 manifest is explicitly invalidated as CALL5 evidence.

Renaming the helper and checking disassembly fixes that authored probe.
`build/pcdos-call5-high-profile-v2` returns normally through the unmodified
PSP CALL5 pointer. v3 additionally records guest reads of the low and
high destinations, caller CS and vector21. XMS installation query returns
AL80. The PSP pointer remains9AF0FE1DF0, vector21 is00EE:10A0, and
both low00C0 and highFFFF:00D0 reads yieldEA D2 10 EE 00: a far jump
to00EE:10D2. Function CL19 returns AX1900 (expected drive0) and SPFFFE.

`build/pcdos-call5-high-profile-review.json` independently parses marker
boundaries, verifies returned words, embedded config/probe/driver hashes,
source-media integrity and corrected call targets. Matching guest reads
do not alone establish a general A20 state. This result applies to one
configured profile/service, while the stripped-down profile's high-zero
instruction observation remains valid for its different environment.

The observed gateway10D2 is copied-template executable code preceding
the previously analyzed interrupt callbacks. Its entry and far-pointer
state are the next recovery target. No original installation files were
changed, and full CALL5 service coverage/ABI and whole-kernel compatibility
remain open. Audit residual counts are unchanged at148/4813.

## Six copied gateways and configured high-kernel transfer

`templatecallbacks.py --gateways` now inventories six10-byte source
gateways10A0..10DB. Each has EB03, a near CALL1167 atentry+2 and
JMPF CS:[slot] atentry+5; slots106C..1083 hold six far pointers.
`build/pcdos-template-gateways-v5` retains23 analysis entries and234
body bytes, including60 new gateway bytes and the prior174 callback/
helper/delay bytes. The60 code and24 pointer bytes map to source
CB60..CB9B andCB2C..CB43, disjoint from earlier template objects.

The first gateway passes exposed a repartitioning problem: eleven native-
verified callback exit bytes disappeared from all bodies. Explicit seeds
were attempted before the later ownership change and did not fix it.
The analyzer also marked shared1167 nonreturning, contrary to native
fast returns. An opt-in script mode now clears that incorrect property,
retains call fallthroughs, disassembles the missing exits and restores
them to their owners. Earlier v1..v4 attempts and their limitations are
retained; only v5 passes both full byte-set and instruction-listing checks.
C still flattens the saved-return mechanism, so full ABI equivalence is
not established. `build/pcdos-template-gateway-review.json` records the
checked60-byte gain with no loss of prior coverage.

Native `build/pcdos-configured-call5-gateway-v3` gates authored execution
using measured caller CS:IP, added as optional capture conditions to avoid
earlier physical aliases. The configured10D2 gateway contains9090 in
place of sourceEB03, executes CALL1167 at10D4, then JMPF at10D7
through00EE:1080. The observed pointer isFDDF:3FD9; a checkpoint at
linear101DC9 confirms execution there with37 bytes identical to the
source entry. Gateway/helper/callee stack depths areFFF8/FFF6/FFF8;
caller returns AX1900 and SPFFFE. Tracked gateway registers/flags are
restored across the helper. v1's source-prefix assertion rejected the
runtime NOP patch; v2 observed the pointer and v3 verifies its target.

Main audit now accounts for60 code and24 pointer bytes only in the
original startup view, excluding previous callback165/delay9 bytes.
Kernel residuals are148 resident and4729 startup bytes, checked by
`build/pcdos-template-gateway-audit-review.json`. Main function counts
remain separate from the copied-template inventory. Native states for
other gateways, the helper's alternate stack path, complete HMA context
and full compatibility remain open.

## Eight-entry gateway patch loop and two preceding gateways

StartupBAA4..BAB9 loads SI=BA94, AX9090 and CX8, then reads each
CS-relative table word and STOSWs the destination through ES. The16-byte
tableBA94..BAA3 contains108C,1096,10A0,10AA,10B4,10BE,10C8,10D2.
This identifies two gateways preceding the six already recovered.
`templatecallbacks.py --gateways --all-gateways` now exports the eight
source entries and direct callees in
`build/pcdos-template-eight-gateways-v1`:29 analysis entries,254 body
bytes and480 candidate-gap bytes. Independent review in
`build/pcdos-eight-gateway-review.json` verifies exactly20 added code
bytes108C..109F without any lost prior body coverage. Their two
CS-relative far-pointer slots1064..106B account for eight more data bytes.

`build/pcdos-gateway-patch-native-v1` observes the configured boot before
the eight-iteration loop and after it. CS9033/ES00EE, SI BA94→BAA4,
CX8→0, AX9090 and DF0 match the writer. Each gateway's EB03 becomes
9090. All remaining bytes in the80-byte108C..10DB region are unchanged.
Snapshot hashes, source table identity and exact writes are checked in
the retained manifest. This supplies a native mechanism for the CALL5
gateway patch seen earlier, without generalizing every runtime path.

The audit adds20 copied code bytesCB4C..CB5F, eight pointer bytes
CB24..CB2B and16 patch-table bytesBA94..BAA3 only in the startup view.
It excludes all previous gateway/callback/delay ranges. Kernel residuals
remain148 resident and fall to4685 startup bytes, checked by
`build/pcdos-eight-gateway-audit-review.json`. Gateways' individual native
entry behavior, shared-helper alternate stack path and full ABI/compatibility
semantics remain open.

## Alternate shared-helper path: native stack switch and restoration

The helper's error display references the23-byte dollar-terminated string
at template12B8..12CE. CS-relative words1088/108A save SS/SP, and the
far pointer1163..1166 is initialized as the XMS entry by startupB916/B91A.
These31 data bytes are separately consumer-verified in
`build/pcdos-template-helper-data.json`, with accounting checked by
`build/pcdos-template-helper-data-review.json`. Fatal output itself is not
triggered. The startup residual falls4685→4654; resident remains148.

Before testing the alternate branch,
`build/pcdos-template-frame-candidate-v1` attempts decompilation of1116
and its direct callee1157. The latter's original instructions preserve
BX/AX around MOV AH6/CALLF CS:[1163]. Its C export obscures far-pointer
segmentation. The saved coverage report records36 added body bytes and zero lost
prior bytes; its earlier prose incorrectly claimed repartitioning loss.
The candidate remains separate while entry1116 and its frame contract
are investigated.

`templatea20transition.py` builds an authored near/far frame that enters
the original installed1157 helper and returns via the existing RETF at
1115, then issues a normal INT21 AH19. Calibration records caller0432,
AX1900 and restored SPFFFE.
`build/pcdos-template-a20-branch-v1` stops at the shared comparison and
verifies ZF1/CX0; v2 captures the entire selected alternate path.

At1189, SS:SP is0432:FFEA. After preserving BX/AX, the helper saves
0432:FFE6 at CS:1088/108A, switches to00EE:07A0, and calls XMS with
AH5. It returns AX1. The original SS/SP is restored, saved registers
and FLAGS are popped, and all tracked gateway state matches its entry
at10A0. The subsequent DOS call returns AX1900/SPFFFE. Thirteen
checked snapshots and the native manifest are retained under
`build/pcdos-template-a20-branch-v2`; independent verification is in
`build/pcdos-template-a20-transition-review.json`.

This directly observes the previously open alternate stack path under one
controlled stimulus. It does not establish naturally occurring callers
of1157, all XMS return states, hardware correctness, fatal error recovery
or a faithful compiled-C ABI. Original binaries are unchanged; no clone
implementation was extended in this pass.


### Conditional template frame transfer review

`research/probes/templateframereview.py` independently verifies the saved
range inventories: candidate1116..112D adds24 bytes and1157..1162 adds12,
with zero loss against the eight-gateway export. The stale loss warning
in the earlier coverage review is corrected.

Original kernel9C9F..9CB8 loads DS from CS:[3D67], moves that segment
through AX, restores DS, pushes the segment, pushes1116, and RETFs.
This is a conditional static code reference, not an observed invocation;
the segment value and branch prerequisites still need runtime proof.
The other MOV AX,1116 at68EC is followed by INT2F and is a service
number rather than a pointer. Template1116 directly calls1157. Exact
source bytes, inventory checks and hashes are retained in
`build/pcdos-template-frame-reference-review.json`. No candidate bytes
are newly integrated into the recovery audit, and segmented/stack
pseudocode limitations remain open.


### Native original EXEC template frame handoff

`build/pcdos-template-frame-native-v2` captures nine ordered checkpoints
in the existing DOS=HIGH/HIMEM disposable profile, without an authored
helper bridge. The original high kernel FDDF:9C9F loads its saved segment
word3D67=00EE, constructs the far frame [1116,00EE] on00EE:08FB,
and RETFs to00EE:1116 with SP08FF. Its near CALL1157 pushes1119;
return at1119 preserves every tracked entry register and FLAGS except IP.
The template clears CS:[0321], switches SS:SP to0383:FFFE, pushes
DS=0383 and SI=0100, sets ES/DS from DX and AX from BX, and RETFs
into0383:0100 with SS:SP0383:FFFE and AX0000. This establishes a
natural original caller of1157 and reachability of1116 for this boot.

`research/probes/templateframenative.py` independently verifies snapshot
hashes, segment word, both far frames, near return, preserved registers,
stack switch and child entry, retained in
`build/pcdos-template-frame-native-review.json`. The earlier six-point
capturev1 also completed; v2 adds both upstream kernel checkpoints and
the child entry. This is one initial EXEC handoff, not all EXEC modes,
error states or full ABI recovery. Candidate36-byte audit integration
and pseudocode stack/segment modeling remain to be reviewed.


### Template frame recovery audit integration

`recoveryaudit.py --kernel-template-frame` now binds the native review
and all of its hashed snapshot evidence, verifies the full candidate
body inventory against the previous eight-gateway export, and matches
template bytes back to the original kernel. Only the36 additional
source bytes CBD6..CBED and CC17..CC22 are classified. The original
startup residual becomes4618 from4654; resident148 is unchanged.
The canonical audit command retains every previous supplemental proof.
`build/pcdos-template-frame-audit-review.json` records accounting and
limitations. Native frames establish this handoff, while flattened
Ghidra stack/segment pseudocode remains unsuitable as a full ABI model.

The resident residual review identifies direct data consumers at6807
(MOV BX,680E then CS:XLAT) and8227/822E (AH selector into CS:81CB
and doubled selector into CS:81D1). The18-byte latter region plausibly
contains six byte selectors and six words, but full input-domain bounds
and callers must be traced before data classification. No classification
is made solely from this layout hypothesis.


### Resident device table selector observation

`build/pcdos-device-table-native-v1` captures a natural high-kernel
lookup at8227,822C,822E,8233 after initialization-template installation.
Input AH=1/BX=1 maps AH to0E, then doubles BX to2 and loads CX0586
from CS:[81D1+2]. All four snapshots match the original18-byte table
81CB..81DC. The intermediate commentary value0D was a reading error;
the verified selector1 byte is0E (0D is selector3).

`research/probes/devicetablereview.py` checks the native values and
source bytes, and independently decodes16 direct CALL/JMP edges to
81DD from the saved resident listing, normalizing Ghidra physical target
823D by the CS0006 base. It retains preceding instructions per caller
in `build/pcdos-device-table-review.json`. Direct setters include
selectors0..5. Retry8281..828E reloads AH from CL and calls8E83
before jumping back; its register contract and indirect callers remain
open. Therefore no global input bound or new data classification is
claimed. The candidate layout is six bytes followed by six words;
only selector1 is natively verified in this capture.


### Device retry selector comes from the saved AX frame

The retry at8281 sets AH from CL for the critical-error routine8E83,
which itself changes AH. This does not determine the next table index:
828A CALL4142 restores the AX saved by8207 CALL4159 before lookup,
then828D POP ES and828E JMP81DD retry with the original selector.
The exact4159/4142 push/pop order is AX,BX,CX,DX,SI,DI,BP,DS
as seen at the saved stack top; ES is separately pushed by8206.

`build/pcdos-device-frame-native-v1` observes a natural successful
lookup and return via8264/4142. Selector snapshot SS:SP00EE:0A80
contains [0100,0000,0007,007F,010D,01FB,0000,00EE]. At4142 the
stack adds return8267 at0A7E, while live AX has become0000. After
POP AX at414C, AX is0100; at4154 all eight saved values are restored
and SP0A90. CS:[saved DS:05EE] routes execution back to8267.
`research/probes/deviceframereview.py` verifies exact source bytes,
snapshot hashes, frames and restored values in
`build/pcdos-device-frame-review.json`. This corrects the prior open
question about relying on8E83 to preserve AH. It remains a static retry
edge plus a native successful restore, not an observed critical-error
retry, global input-domain proof or full decompiler ABI repair.


### Six device-operation table entries classified

`research/probes/devicetabledata.py` verifies immediate AH setters
0..5 followed directly by original near CALL81DD, at509F,52A2,532E,
5323,545D,506D respectively. It verifies the consumer8225..8232
(MOV BL,AH; CS byte load81CB+BX; double BX; CS word load81D1+BX),
and binds prior native lookup/frame reviews and their evidence hashes.
`build/pcdos-kernel-device-tables.json` classifies81CB..81D0 as six
bytes and81D1..81DC as six words. This layout has witnesses for every
entry; it does not require or claim a universal bound on arbitrary
indirect callers. Native table execution remains observed for selector1
only. All request/error semantics remain separate open requirements.

The optional audit argument--kernel-device-tables checks source bytes,
caller and consumer checks and nested native evidence hashes. It counts
these18 bytes once per original kernel layout. Resident residual is now
130 (was148), startup4600 (was4618); source COMMAND628 is unchanged.
The exact resident inventory is regenerated and agrees with the audit.
Accounting evidence is `build/pcdos-device-table-audit-review.json`.

For the other candidate table680E..6815, consumer6807..680D uses
CS:XLAT after a failed call8545 (67FA) and a register-preserving helper
502B (6804). The returned AL domain and8545 error paths remain to be
traced; eight adjacent bytes alone do not prove an eight-entry bound.


### Native CREATE XLAT error translation

`build/pcdos-xlat-error-image-v3` authors INT21 AX3C00/CX0 for
A:\ZZZNONE\X.X in a disposable configured floppy. The missing parent
reaches original high-kernel mapper6807 with AX0004/CF1; MOV BX680E
and CS:XLAT convert AL4 to3. At680C AX0003/BX680E, and the authored
caller returns AX0003/CF1/SPFFFE. Four ordered native snapshots are
retained in `build/pcdos-xlat-error-native-v2`; exact path, source table,
consumer bytes and native state are independently checked by
`research/probes/xlaterrorreview.py` and
`build/pcdos-xlat-error-review.json`. Only index4 is observed here.

The earlier OPEN probe capturev1 reached the authored request but timed
out at the mapper breakpoint after45s; it is incomplete evidence, not
a mapper result. Imagev1 also encoded A:ZZZNONE.XYZ after assembler
backslash escaping; subsequent images encode the path separator as an
explicit byte. V3 uses CREATE based on the saved decompilation6784,
which calls8545 then the680E mapping on failure. All failures and
intermediate artifacts are retained. No original binary or clone image
was changed. Eight table bytes are not yet integrated into the audit;
producer-domain and additional failure cases remain open.


### CREATE translation table integration and clone comparison

The native review now checks immediate internal-code producers0..7
at8585,85D3,85E0,858C,8564,85CF,85CA,857D, and the decoded
CALL6401 beginning6816 immediately after the eight-byte table.
`--kernel-create-error-table` binds the review and its native hashes,
checks source table/consumer/producer bytes, and classifies680E..6815
as data in each original kernel layout. Resident residual122 and
startup4592 agree with independently regenerated inventories.
`build/pcdos-xlat-error-audit-review.json` records the accounting.
Static producer witnesses do not prove all runtime error paths.

`build/pcdos-create-missing-parent-comparison-v2` runs the same authored
probe on disposable copies of the configured original and existing
`build/bootfloppy/gpldos-boot.img`, replacing AUTOEXEC and adding the
probe only. Both return AX3/CF1 for missing-parent CREATE. Raw FLAGS
are7247 and0247 respectively; this comparison asserts only AX and CF,
not complete flag equivalence. Probe source/object/binary retained in
comparison-v1 include the unique XLTEND completion marker. V2 manifest
records hashes, commands, full debug streams and extracted result bytes.
The first comparison attempt stopped on general kernel debug output
before the GPL-DOS result and is explicitly incomplete; v2 gates on
the probe-specific marker. Source CREATE already propagates path error3
from path_parent_error (src/fwrite.inc and src/path.inc), so no clone
change or frozen image rebuild is justified by this case.


### Exclusive-create mode helper recovered

INT21 service table3E1E selects AC5A for AH5B. AC5A pushesCX,
loadsCX684D and branches to the shared dispatcher. Authored
AX5B00/CX0 request for existing A:\COMMAND.COM naturally reaches
AB2C with BX684D, near-calls684D with returnAB2E, sets AH1 and
branches6786. Crucially this skips XOR AH,AH at6784 used by normal
CREATE. The caller returns AX0050/CF1/SPFFFE (DOS error80).
`build/pcdos-exclusive-helper-native-v2` retains six checkpoints.
Initial capturev1 waited at6784 and timed out; v2 uses source-relative
branch target6786, preserving the incomplete initial observation.

`research/probes/exclusivehelperrecovery.py` exports both full kernel
layouts with new seed684D into `build/pcdos-kernel-exclusive-helper-v1`.
Resident458 functions/28866 body bytes and startup476/30560 have exactly
five additional bytes684D..6851 and no prior loss. The saved C merges
the shared body and obscures AH1 mode propagation; original bytes and
native AX transition0000->0100 are authoritative. Independent
`research/probes/exclusivehelperreview.py` checks both gap-set deltas,
source branch displacement, snapshots, frame and caller result in
`build/pcdos-exclusive-helper-review.json`. No audit integration or
clone extension yet; full mode/error contracts remain open.


### Exclusive-create helper audit integration

`recoveryaudit.py --kernel-exclusive-helper` binds the source/baseline
manifest and independent native review hashes, checks both full layout
inventories and requires exactly684D..6851 added with no lost prior
body bytes. The canonical invocation retains all previous supplemental
proofs. Resident functions458, startup476; remaining classified-gap
counts are117 and4587 respectively. Regenerated exact resident inventory
agrees. `build/pcdos-exclusive-helper-audit-review.json` records the
accounting. The shared-body C does not faithfully express AH1 mode
propagation; only byte recovery and one existing-name native case are
established, not all exclusive-create behavior.

Follow-up direct branch/call search over all remaining resident gaps
finds no decoded near branch target inside them. Raw little-endian word
matches are not sufficient references: repeated4BBE matches are MOV
SI,054B instruction bytes;6B75 appears inside startup B3C0..B3E1
bytes without an established pointer consumer. These are rejected as
reachability evidence. The original file starts E98678 at3D60, a relative
jump toB5E9, followed by header words; native startup entry/header
consumption remains a useful separate investigation.


### Startup header ownership review

`research/probes/kernelheaderreview.py` verifies that source3D60..3D62
is already the successfully exported three-byte startup thunk toB5E9
in the latest full startup layout. Equivalent Ghidra printed target
9000:B919 has the same physical address as9033:B5E9. Existing ordered
relocation snapshots verify the first seven source bytes copied
unchanged into the resident ownership range. A resident residual here
is therefore not new unrecovered unique source code; it does not prove
the startup target remains executable there. Header words3D63=3D60,
3D65=0070,3D67=0000(source patched DS separately verified),3D69=0007
are retained as observed values without invented roles.
`build/pcdos-kernel-header-review.json` binds hashes, function inventory
and copy snapshots. No audit counts change; no new execution claim
for the jump is made. This corrects the earlier suggestion to recover
the already-exported source thunk.

The COMMAND residual review identifies a concrete startup path template:
20FD holds a drive byte, followed by :\AUTOEXEC.BAT and a NUL at210C.
At1BB4 it tests the drive byte, queries current drive via AH19 when zero,
adds CS-data214F ('A'), then copies17 bytes from20FD and opens that path
with AX3D00. Source scanner1DBC uses2149='=' and uppercase helper1DDD
uses214A='a'/214B='z'. These consumer-backed data candidates need a
separate byte/range review before classification; runtime startup path
and character cases remain to be observed.


### COMMAND AUTOEXEC path and parser constants

`build/pcdos-command-autoexec-native-v1` observes original COMMAND at
0383:1BB4,1BC6,1BD5,1BD7 under the configured DOS=HIGH profile.
At the first checkpoint the drive byte20FD is already A, so this case
does not exercise the zero-byte/current-drive fallback. The buffer
20FD..210C contains A:\AUTOEXEC.BAT plus NUL. The copy transfers17
bytes, including the adjacent CR at210D, to ES:DI startup state.
The open AX3D00/DS:DX0383:20FD succeeds with handle5/CF0.

`research/probes/commandstartupdata.py` checks source consumer bytes,
all four snapshot hashes, path bytes, copied destination, register
advancement and returned handle. It also verifies direct consumers of
2149..214F (=,a,z,space,C,K,A). Source drive byte20FD is initiallyzero;
its observed runtime value is A. The16-byte path storage and seven
constants are classified in `build/pcdos-command-startup-data.json`.
CR210D remains outside the classification. The constants have static
consumer evidence, not newly executed character/switch matrices.

Audit option--command-startup-data binds all evidence and exact source
ranges. Source COMMAND residual falls628->605; retained runtime
resident residual997 is unchanged because these are startup-only
objects outside the retained copy. Accounting is retained in
`build/pcdos-command-startup-data-review.json`. Full startup behavior,
parser semantics, transient code and kernel compatibility remain open.


### Zero-FCB-drive AUTOEXEC fallback observed

The original initialization reads PSP:005C at16FB. If nonzero it
builds the drive prefix and stores AX at20FD; if zero it skips that
store, leaving the source-zero drive byte. An explicit configured
SHELL=COMMAND.COM /P still presents a populated initial drive in this
profile, and `build/pcdos-command-autoexec-fallback-v1/capture` times
out at the fallback-only checkpoint. That is retained as incomplete
evidence, not a fallback observation.

`build/pcdos-command-zero-fcb-v1/probe.s` shrinks an authored launcher
and EXECs unchanged original COMMAND /P with explicitly zero FCBs.
Installed-template discoveryv2 identifies child0537 (after primary0383
and launcher0432); first discovery lacked installation gating and
rejected unrelated early bytes. Corrected native capture
`build/pcdos-command-zero-fcb-native-v1` observes PSP:005C=0,
20FD=0, AH19 query returningAX1900, ADD AL,[214F]='A' yielding1941,
20FD=A, and the17-byte copy of A:\AUTOEXEC.BAT/NUL/CR. It stops
at the original AX3D00 open request. Independent checks and hashes
are in `research/probes/commandautoexecfallbackreview.py` and
`build/pcdos-command-autoexec-fallback-review.json`. No count change.

Source comparison identifies a concrete pending clone gap:
`src/commandbatch.inc` command_autoexec skips execution when the
parent PSP has a nonzero parent, whereas this native secondary /P
COMMAND reaches AUTOEXEC startup. Its filename construction should
also be checked against the observed drive-qualified root path.
A differential secondary /P AUTOEXEC scenario is needed before
changing the clone and building an isolated candidate.


### Secondary permanent AUTOEXEC compatibility fix

`tests/commandautoexec.py` reproduces the baseline difference using a
root AUTOEXEC that invokes an authored port-E9 marker: native secondary
COMMAND /P runs it, the previous clone skips it. The recorded baseline
is `build/command-autoexec-baseline-v1/validation.json`. Following the
saved whole-program decompilation and native zero-FCB /P evidence,
`src/commandbatch.inc` removes the parent-PSP ancestry gate. Permanent
mode now controls AUTOEXEC startup in both primary and secondary shells.
ES is explicitly restored to CS before the existing root-path copy.
The clone already uses root-relative \AUTOEXEC.BAT, so this change
does not introduce an unneeded filename rewrite. Implementation is
original assembly, not recovered vendor code.

Isolated package `build/candidates/command-autoexec-v1` passes the native
differential test including secondary /P AUTOEXEC and /C suppression,
then packaged boot acceptance (primary/secondary shells, child execution,
EXIT behavior, redirection, persisted file and reboot). Independent
rebuild-v1-repro produces identical payloads and floppy bytes. Kernel
bytes match the existing bootfloppy package exactly. Reports are bound
in `build/command-autoexec-integration.json`; frozen build/gpldos.img,
build/kernel.bin and existing build/bootfloppy are retained. This is a
verified behavior correction, not completion of kernel/shell recovery.


### BREAK and VERIFY shared ON/OFF parser investigation

Whole-program exportv17 supplies BREAK handler3A37, VERIFY3A7A and
shared parser3A9C. Assembly maps BREAK query/set to INT21 AX3300/3301
and VERIFY query/set to AH54/AH2E. The shared C still carries input
CF/ZF and flattened parser-return state, so flags are interpreted from
original instructions and native results rather than trusted as C ABI.

`research/probes/commandonoffreference.py` installs an authored BIOS
output-forwarding EXEC launcher, runs original COMMAND /C CASES.BAT,
and observes40 cases (20 arguments per builtin) in
`build/pcdos-command-onoff-v2`. Each starts OFF and ends with a query.
Empty arguments query twice. ON/on/=ON/space-equals-space-on/tab-ON-tab
and ON-comma set ON. OFF/off/=OFF set OFF. ON-extra, OFF-extra, ON-OFF,
O,OF,NO,==ON,ON=,ON/OFF,ON-semicolon print exactly
"Must specify ON or OFF" plus CRLF and leave the OFF state unchanged.
Queries print "BREAK is off/on" or "VERIFY is off/on" plus CRLF.
Independent expected-output verification is retained in
`build/pcdos-command-onoff-review.json`. Case batch, launcher source,
object, binary, disposable disk and full console are retained.
The initialv1 used a tail length12 instead of13 and failed case-marker
assertions; it is not evidence for builtin behavior. V2 fixes the tail
length and validates every marker occurs exactly once.

The clone has the required kernel flag services in src/system.inc but
no BREAK/VERIFY builtin entries. Pending work includes native ON-state
error preservation, child exit status, help/switch/cancellation behavior,
original parser table grammar, then original clone implementation and
differential validation. These40 cases do not establish all grammar.


### BREAK/VERIFY initial implementation and native comparison

The extended native matrix `build/pcdos-command-onoff-on-v1` contains66
cases startingON, including invalid arguments and ERRORLEVEL thresholds
after an authored ERR7.COM. Every query/set/error preserves the observed
prior status7 thresholds. Invalid arguments leaveON unchanged. Bare '='
queries, a single trailing comma is accepted, while double commas,
extra words, slash/semicolon/colon/dot suffixes and abbreviations error.
`build/pcdos-command-onoff-on-review.json` independently checks expected
outputs/states and threshold markers. Exact child return codes and help
remain separate open questions.

Original implementation `src/commandonoff.inc` adds BREAK and VERIFY
with a shared parser for query/optional'='/case-insensitive ON/OFF and
tested trailing comma syntax. BREAK uses3300/3301, VERIFY uses54/2E;
errors print the observed message, preserve flag state and shell status.
No recovered vendor C is compiled. The shell dispatch, build dependency,
help list and boot README include the new commands.

Isolated package `build/candidates/command-onoff-v2` matches all106
native cases (40 startingOFF plus66 startingON) in
`tests/commandonoff.py`. The first clone test's40s limit expired after
48/66 ON cases, with no observed mismatch; the terminal run was retained
as incomplete and rerun with120s limit. V2 completes and compares every
case byte-for-byte after stripping kernel diagnostic lines.
Packaged boot/reboot/child/persistence acceptance, secondary/P AUTOEXEC
regression and independent identical-payload rebuild also pass. Kernel
bytes are unchanged. Reports are bound in
`build/command-onoff-integration.json`. Full help, scanner grammar and
PC DOS indistinguishability are not established by these subset cases.


### BREAK/VERIFY help and attached-delimiter correction

`build/pcdos-command-onoff-syntax-v1` observes38 additional cases:
/? help takes precedence in bare, ON /?, OFF /? and attached-command
forms; help leaves the tested OFF state unchanged. ON-space-comma,
ON-comma-space/tab, =OFF-comma, attached=ON/=OFF and attached='query'
are accepted. Attached comma, semicolon, colon and /ON enter the builtin
and produce its ON/OFF error rather than unknown-program behavior.
`build/pcdos-command-onoff-syntax-review.json` checks output/state
consistency. Exact child return values and arbitrary embedded help
patterns remain unverified.

The clone token parser now recognizes the observed BREAK/VERIFY
separators while retaining the separator in the argument string.
The shared original parser skips whitespace before an optional trailing
comma and recognizes help before applying flag changes. Native English
help layout is reproduced for both commands. Isolated candidate
`build/candidates/command-onoff-v3` matches all144 native cases, passes
boot/reboot/persistence and secondary/P AUTOEXEC regression, and has
an identical-payload independent rebuild. The kernel is unchanged.
`build/command-onoff-syntax-integration.json` binds all reports.
This replaces the initial candidate for these tested behaviors; complete
parser grammar and full kernel/shell compatibility remain open.


### BREAK/VERIFY stderr and full child-return correction

`commandmatrix.run` now accepts optional target_path/image_path so an
isolated shell can be tested without overwriting frozen build artifacts;
existing defaults remain unchanged. `commandonoffstatus.py` uses authored
launchers that redirect stdout, EXEC a child batch, capture the entire
AX returned by AH4D, restore stdout and save VGA text. Query, ON, invalid
ON-extra and help cases for both commands after ERR7 return0007 in
original PC DOS and the clone on both DOS runtimes.

The initial comparison exposes an actual output-channel mismatch:
native invalid-case stdout is empty while VGA contains the error; the
v3 clone writes the error into redirected stdout. Original assembly
5498 selects9B6F=2, whereas54A0 selects1;5525 loads that value into
BX before the message worker. The clone invalid path now uses an
original counted AH40 write to handle2, preserving shell status.
Query and help continue to use stdout. Initial failing evidence remains
in build/command-onoff-status-{reference,clone-native,clone-gpldos}.json.

Candidate `build/candidates/command-onoff-v4` passes all eight stdout
and full child-status cases on both runtimes; invalid output is absent
from stdout and present on VGA. Reports are
build/command-onoff-status-v4-{reference,clone-native,clone-gpldos}.json
and the validation report. Boot/reboot acceptance and independent
identical-payload rebuild pass; kernel bytes match v3 exactly. The144
console grammar cases are v3 evidence; the v4 handle correction is
covered by the targeted cross-runtime tests, not relabeled as a fresh
144-case run. `build/command-onoff-stderr-integration.json` binds evidence.
Complete scanner grammar, other initial return statuses, output-failure
recovery and whole kernel/shell compatibility remain open.


### DEL/ERASE decompilation and initial native mutation cases

Original command table maps both names to transient1C32. Existing
whole-program v17 export supplies that parser plus workers38E7
(nonprompt delete),394F (per-file prompt), path/parser/message helpers.
38E7 issues FCB AH13; full11-question-mark FCB triggers buffered
confirmation with AX0C0A.394F uses FCB AH11/12 enumeration and AH13
for confirmed entries, and reads individual responses with AX0C01.
These are observations from saved assembly; C carries unresolved
register/FLAGS contracts and is not compiled into the clone.

`research/probes/commanderasereference.py` observes15 noninteractive
cases with stdout redirection, complete child status and VGA capture.
`build/command-erase-initial-v2-reference.json` also records fixture
metadata/content and post-run FAT state through an optional observation
callback in commandmatrix.run. DEL exact and ERASE alias remove their
files; W?.TXT removes both matching files. Hidden/system/readonly
fixtures remain; readonly reports Access denied, hidden/system File
not found. Quoted name errors with Parameter format not correct,
multiple names with Too many parameters. Missing parent, invalid
switch and no-argument cases report Path not found, Invalid switch
and Required parameter missing respectively. Errors are visible on
VGA while redirected stdout is empty; help goes to stdout. All child
return words are0007 from preset ERR7.

`build/pcdos-command-erase-review.json` independently checks the15
case count/status words, expected removed fixture names, unchanged
metadata/content for all surviving fixtures and matching FAT mirrors.
It hashes17 relevant saved C exports and their warnings plus the whole
manifest. This bounded dependency inventory is not a full call graph
or semantic recovery claim. Grouped launchers create output/status/VGA
files after deletion and can reuse deleted slots and clusters; final
FAT values must not be mistaken for immediate freeing behavior.
The initial run retained its native observations but failed serializing
a lazy chain generator; v2 materializes chain lists and saves the full
fixture baseline. /P, full wildcard confirmation, devices, subdirectory
behavior, cancellation and critical errors remain open. No clone
DEL/ERASE implementation yet.


### DEL/ERASE confirmation response and mutation matrix

`commanderaseprompts.py` records13 cases each with leading and trailing
/P placement in build/command-erase-prompts-reference.json and
build/command-erase-prompts-trailing-reference.json. Authored redirected
input supplies Y,N,lowercase y, invalid-then-Y and mixed Y/N responses.
Targets are unique root files or two-file disposable subdirectories;
full wildcard tests never target the probe root. All26 child return
words are0007 from ERR7. The independent review
`build/pcdos-command-erase-prompts-review.json` checks exact prompt
bytes, expected removed names, unchanged metadata/content for surviving
fixtures and matching FAT mirrors.

Trailing/P prompts before deleting FYES, preserves FNO after N, accepts
lowercase y, repeats after X then deletes after Y, and prompts for RO
but leaves it unchanged after the failed delete. WP?.TXT with Y/N
removes only WP0. Directory-wide Y removes both files, N removes none,
and X repeats the warning before Y removes both. A directory operand
alone expands to its files and follows the full-directory confirmation.
/P on a directory prompts per file and the Y/N sequence keeps the
second file. Device NUL produces Access denied; trailing/P prompts
first but cannot delete it.

Exact full-directory stdout is warning+question then Y/CR/CRLF for
yes; no returns N/CR without LF. Per-file text begins CRLF then the
drive-qualified name and ",    Delete (Y/N)?"; character echo and line
ending are retained byte-for-byte. Native AH0C0A versus AH0C01 paths
in the saved workers explain separate buffered/character input modes.

The tested leading/P forms unexpectedly leave their targets unchanged
and have File-not-found output on VGA, whereas equivalent trailing/P
forms prompt and perform the expected mutation. This is retained as
a bounded position-dependent observation; grammar/FCB cause must be
traced before clone implementation. Real keyboard timing, EOF, Ctrl-C,
mixed attributes, output failures and critical errors remain open.
The clone still has no DEL/ERASE builtin.


### Native ERASE leading-switch stale-FCB mechanism

Saved path helper2966 reads the existing FCB drive at005C. Its
no-directory path can return through2A39..2A3F without reparsing the
FCB; the directory-path branch2A50..2A69 conditionally calls INT21
AX2902 into005C. The directory-only branch2998..29A7 instead fills
the eleven name/extension bytes with question marks. This static
distinction is now corroborated with native worker snapshots.

`build/command-erase-prompt-positions-reference.json` compares four
leading/P forms. Bare FYES.TXT and drive-relative A:FX.TXT do not
delete their existing files; dot-relative .\FNO.TXT and absolute
A:\FLOW.TXT prompt and delete. All return0007 and subsequent CD
prints A:\, confirming this profile's directory is restored.

`build/pcdos-erase-fcb-position-v2` gates on primary transient readiness
and captures both394F entries at CS=DS=ES9538. The bare path buffer
contains FYES.TXT while FCB005C is 00/P/spaces (the switch P).
The dot-relative case's FCB is00/FNO/spaces/TXT, with the path buffer
showing the temporary directory split. In both,9FFD=0 permits the
conditional reparse, but only the directory-path branch executes it.
Independent byte/snapshot/path-result checks are retained in
`research/probes/erasefcbpositionreview.py` and
`build/pcdos-erase-fcb-position-review.json`. This establishes stale
FCB state for the tested bare leading-switch case; it is not a universal
ban on leading/P. The clone must preserve this observed distinction.

First capturev1 encountered different startup instructions at the same
physical address despite a GDB CS/IP condition. V2 adds a transient-ready
gate and independently verifies captured segment context. The capture
builder now explicitly asserts requested CS/IP after each trap because
GDB does not reliably associate some real-mode SIGTRAPs with conditioned
logical breakpoints. The failed capture remains retained; no unrelated
bytes are counted as worker execution.

No clone deletion builtin yet. Native keyboard/EOF/cancellation, mixed
attributes and critical recovery remain open along with implementation.


### Original DEL/ERASE implementation and cross-runtime validation

`src/commanderase.inc` implements the observed single-operand parser,
/P mode, help, FCB mutation/search APIs, private DTA, directory save/restore,
standard-error messages and exact confirmation text. It intentionally
preserves the native leading-switch stale-first-FCB distinction, reparsing
on directory paths. It uses FCB13 for mutation,11/12 for prompted
enumeration,0C01 for individual responses and0C0A for directory-wide
confirmation. Code is original assembly; recovered vendor C remains research.
The dispatch includes DEL and ERASE.

The first shell build hit the previous4000h code/5000h stack-top guard.
`command.ld` now defines stack top6000h and allocation600 paragraphs,
with the same1000h reserved stack. Assembly uses linker-defined values
so its reservation and stack cannot drift apart. Candidate command-erase-v2
passes all45 native output/status/VGA/file-outcome cases on original
PC DOS. Independent validation is build/command-erase-native-validation-v2.json.
The existing startup/reboot/persistence acceptance also passes. This does
not establish memory-footprint equivalence with PC DOS or full ERASE scope.

GPL-DOS testing reveals kernel issues rather than a shell-only completion:
repeated buffered confirmations echo an extra CRLF, read-only deletion
reports File not found instead of Access denied, and the initial NUL
prompt case loses its O11.TXT observation file. commandmatrix now retains
the complete disk/log/partial results when extraction fails; the preserved
recapture is build/command-erase-candidate-v2-trailing-recapture-failure-8-742c26c12e7c.
No failure is relabeled as passing.

### Kernel FCB character-device result correction

The existing whole kernel exports include5C23 (FCB find) and5499
(FCB delete). Direct authored API probe fcbdeviceprobe.py finds NUL,
copies its33-byte FCB DTA result, deletes through that returned name and
queries extended error. Original PC DOS returns a NUL/attribute40 device
entry, deleteALFF/error5. The old clone copies unrelated fs_sector bytes
into the result because its device find has no on-disk directory entry.
This is recorded in build/pcdos-fcb-device-v1.

FCB search now synthesizes the device result from canonical identity,
stamped time/date and the actual driver header pointer. NUL search sets
its header offset coherently. FCB delete denies NUL and matched character
devices with error5 before disk mutation. Native/current API observations
in build/pcdos-fcb-device-v3 and independent
build/pcdos-fcb-device-review.json check identity, untouched DTA tail,
header-name coherence, AL status, extended error and probe preservation.
Other device aliases and complete error tuples remain open.

The added kernel code initially hits the unchanged E000h stack guard.
Optional filename tracing on E9 was removed from the regular kernel
(preserved in research/baselines/pre-erase-fcb-device/path-trace.s),
retaining unsupported/error diagnostics and their referenced caller
prefix. The intermediate link with the missing caller prefix is a build
failure, then corrected; kernel code/stack bounds are not relaxed.
Candidate command-erase-v5 builds and passes boot acceptance plus the
existing FCB FAT12/FAT16 reclamation, attributes, DTA and reboot suite
(build/command-erase-fcb-regression-v5.json). Its COMMAND bytes equal
the native45-case-validated v2 shell.

All13 trailing-prompt cases now extract correctly on GPL-DOS, including
NUL, with matching file outcomes and child status. The remaining
read-only error and repeated-buffered-input CRLF differences are explicit
in build/command-erase-gpldos-gaps-v5.json. Candidate is experimental
and not promoted. Last validated deliverable stays command-onoff-v4.
Next work: measure/fix FCB13 extended-error selection for read-only-only
matches and redirected buffered CRLF handling, then rerun all45 fixtures
and regressions. Keyboard, EOF, cancellation, mixed attributes and
critical recovery remain open beyond these fixtures.


### DEL/ERASE supporting kernel contracts corrected and validated

Direct probe build/pcdos-fcb-readonly-v1 confirms native read-only FCB
find/delete returnsAL0/ALFF then extended error5; old GPL-DOS returns18.
FCB delete now tracks denied read-only matches while continuing the
search. A read-only-only selection returns5; a successful writable unlink
still yields success even alongside read-only matches. Directory/label
skipping is retained. The corrected direct probe is
build/pcdos-fcb-readonly-v2. Broader error selection remains open.

Eight direct buffered-input profiles in
build/consoleline-crlf-observations-v1 distinguish initial and embedded
LF, including two initial LFs, for AH0A and AH0C0A. Original kernel
export50C2 also explicitly reads and discards one initial LF before the
ordinary edit loop. GPL-DOS now does the same; later LFs still echo
CRLF. tests/consolelinecandidate.py matches the24 existing native
carry/buffer/echo cases plus8 new LF cases (32 total) on candidatev8.
It compares complete returned buffers, guards, AL/carry, input position,
probe bytes and echo against the retained native records.

A strengthened error-message check catches an additional context bug
in the initial device fix: the early FCB delete check reads stale fs_name.
Direct NUL-after-find passed, but DEL NUL after other path calls still
reported File not found. Device denial now uses the actual search-result
attribute40 alongside read-only tracking, after restoring caller DTA.
The context-clearing probe deliberately queries FDEV.COM between NUL
find/delete; PC DOS and candidatev8 both returnALFF/error5 and preserve
the probe. Evidence is build/pcdos-fcb-device-context-v1.
Unsupported-call caller-address E9 tracing was removed (retained in
research/baselines/pre-erase-fcb-device/unsupported-caller-trace.s) to
keep the existing E000h kernel code/stack bound unchanged. Core
unsupported-function and error diagnostics remain.

Candidate build/candidates/command-erase-v8 now passes all45 recorded
ERASE cases on GPL-DOS: stdout, child return words, visible error-message
counts, file existence/content/metadata and FAT mirrors. Its COMMAND
bytes equal v7, whose identical45 cases on original PC DOS also match
full VGA screens. Public buffered-input32-case regression, FCB deletion
FAT12/FAT16 reclamation/attributes/DTA/reboot tests, packaged boot/reboot
acceptance and independent identical-payload rebuild all pass. HELP and
README list DEL/ERASE. Reports are bound in build/command-erase-integration.json.
This replaces the experimentalv5 candidate as the latest validated
development floppy, without claiming complete ERASE or DOS compatibility.
Remaining scope includes real keyboard/EOF/cancellation, mixed attributes
and failure recovery, broader parser grammar, other builtins and whole
program recovery. Kernel/COMMAND memory-footprint equivalence remains open.

Rename candidate v4 integration: all32 retained native cases match both
runtimes with exact stdout/stderr/status and logical disk outcomes. Packaged
boot, interactive rename metadata/content identity and reboot persistence,
FCB rename FAT12/FAT16 regression and independent identical-payload rebuild
pass. The FCB harness was repaired to avoid running twice under AUTOEXEC
and interactive launch; the old ERASEv8 baseline reproduced that harness
failure. See `build/command-rename-integration-v4.json`. Latest validated
development package: `build/candidates/command-rename-v4`. This does not
establish complete rename/device/error recovery or full kernel compatibility.

Renamev5 fixes the measured reserved destination mismatches in the kernel.
Expanded native tests establish COM1..4 and LPT1..3 reserved, higher tested
numbers and COM10 ordinary; CLOCK$ remains reserved with an extension. All68
expanded cases now match GPL-DOS streams/status/file outcomes. Original32
cases, FCB rename FAT12/FAT16/reboots, boot/reboot and independent rebuild
pass. COMMAND is byte-identical to v4, retaining its native-hosted validation.
Evidence: `build/command-rename-integration-v5.json`. Routine E9 error tracing
was preserved in `research/baselines/pre-rename-device/error-trace.s` and
removed from runtime to retain the existing stack guard; unsupported tracing
and public error status remain. Kernel57341bytes leaves3bytes belowE000.
Further kernel growth requires a layout review, not relaxing stack guards.
Complete grammar, critical errors, custom drivers and whole recovery remain open.

Layout integration gates now pass: original32 plus expanded68 rename cases,
12 explicit EXEC-environment observations, FAT12/FAT16 FCB rename/reboot,
A/B VERIFY writes and persistence, packaged boot, and byte-identical clean
rebuild. `build/kernel-layout-integration-v1.json` binds the evidence. Latest
validated development package is `build/candidates/kernel-layout-v1-repro`.
Its52732-byte kernel has4612bytes belowE000; stack/scratch guards unchanged.
Full driver/minimum-memory/API behavior and whole compatibility remain open.

Parser candidatev3 integration passes132 recorded cases on GPL-DOS, with64
functional/grammar cases also compared on original PC DOS. Exact streams,
full status and logical disk outcomes match; packaged boot/reboot and
independent identical-payload rebuild pass. Kernel bytes equal the validated
layout build. Evidence: `build/rename-grammar-integration-v3.json`. Latest
development package: `build/candidates/rename-grammar-v3`. This does not
establish complete grammar, custom driver, wildcard or critical recovery
coverage, nor whole kernel/COMMAND completion.

Protected renamev2 fixes first-access FCB enumeration. search_regular now
selects/mounts the volume before copying fs_media_generation into the new
DTA. Previously path resolution sampled the change latch, the DTA captured
that generation, and the first Find Next selected the cold disk, advancing
the generation again and invalidating its own search. An AH4300 prime hid
that defect. Saved native whole exports5D3C/5D94 retain Find First/Next
recovery and flag-inference limitations; clone generation storage is its
own implementation detail. Both4 cold and4 primed Fail/Retry-Fail protected
rename cases now match PC DOS return, callback AX/DI/count and extended83
contracts. Both disks remain unchanged. Reports:
`build/rename-protected-cold-validation-v2.json` and
`build/rename-protected-primed-validation-v2.json`. Broader regression and
packaging gates remain pending; latest promoted image remains grammarv3.

Protectedv2 integration now passes148 shell cases,8 protected API cases,
FAT12/FAT16 FCB rename/reboot, metadata/attribute/interleaved-DTA search
regression, packaged boot/reboot, and independent byte-identical rebuild.
Search wrapper initially omitted EMPTY.DAT from the old fixture set; after
explicit installation the same kernel passes. See
`build/rename-protected-integration-v2.json`. Latest development floppy:
`build/candidates/rename-protected-v2`. COMMAND bytes equal grammarv3,
retaining80 native-hosted shell comparisons. Full critical cleanup, Abort,
other media, grammar/custom drivers and whole compatibility remain open.

Abort/readonly correction: native AH56 permits renaming a read-only file.
The prior clone restricted that permission to an fcb_rename_active flag; an
FCB critical Abort bypassed the flag reset, changing later AH56 behavior.
Fresh protected-media Abort probes verify parent status0200, one-shot4D,
INT24 restoration, zero critical/InDOS state, restored per-runtime SFT count,
and subsequent EXEC status7. A follow-up read-only rename on writable A:
renames RO.DAT to BAD.DAT on PC DOS regardless of the aborted API. The old
clone rejects it after AH56 Abort but accepts it after FCB Abort. Candidate
rename-abort-v1 permits readonly source names for AH56 directly and removes
the obsolete FCB mode flag; deletion protection remains in its distinct API
path. Four protected/writable follow-up cases pass carry/error/mutation and
cleanup comparisons. Reports: `build/rename-abort-writable-validation-v1.json`
and `build/rename-abort-protected-validation-v1.json`. Each mutation is checked
byte-for-byte to be only the expected11-byte name change. Success AX remains
a raw discrepancy (native0012 versus clone5624), is not asserted by this gate,
and needs further recovery for complete indistinguishability. Keyboard
prompts, MCB leak accounting, full regressions and promotion remain open.

AH56 success ABI investigation: the saved native whole export42C8 explicitly
writes its AX result back to the caller frame, so the previous success-AX
difference was investigated rather than discarded. `renameabi.py` captures
AX/BX/CX/DX/SI/DI/BP/FLAGS/DS/ES for AL00/7F/FF across ordinary/read-only
root files, cross-directory file moves and directory renames. All12 native
observations return0012, retain the seeded registers and clear carry.
Candidate rename-abi-v1 sets its success AX0012. All ten captured words now
match, with DS/ES compared relative to each load segment. Payload, attributes,
starting cluster and metadata are independently checked; moves permit the
expected directory-entry relocation. Evidence:
`build/rename-success-abi-validation-v1.json` and
`build/rename-success-path-abi-validation-v1.json`. This resolves the measured
success-AX discrepancy for those fixtures. Other media/profiles, full register
domains, error returns, cleanup and whole program recovery remain open.
Broader regressions and packaging gates are pending; promoted image unchanged.

Combined rename-abi-v1 integration passes148 shell cases,12 complete
captured success frames,4 cold protected Fail/Retry cases,2 Abort/writable
follow-up cases (now including success AX), FAT12/FAT16 FCB rename/delete
regressions, packaged boot/reboot and identical-payload independent rebuild.
Read-only deletion protection is retained. Evidence and precise limits:
`build/rename-abi-integration-v1.json`. Latest validated development image:
`build/candidates/rename-abi-v1/gpldos-boot.img`. Full default prompts, MCB
leak accounting, other media, register domains and whole compatibility remain open.

Abort memory accounting now supplements the prior cleanup probe. Before
and after the child, AH48 with FFFF reports the largest available block,
and a bounded traversal from the AH52 first-MCB pointer totals all free
paragraphs. AH56 and FCB17 critical Abort restore both values exactly in
each runtime: PC DOS36159/36159 and GPL-DOS29892/29892 for largest/total.
Absolute memory footprints differ and are retained, not normalized away.
Vectors, critical/InDOS state, SFT count, subsequent EXEC and read-only
follow-up rename also match. Report:
`build/rename-abort-memory-validation-v1.json`. The current promoted ABI-v1
binary is unchanged. This addresses the tested conventional MCB leak question;
default keyboard prompts, other media and complete recovery remain open.

Default rename prompt investigation uses QMP keyboard events and VGA snapshots
before each choice and after API completion. Eight B: write-protect cases
(AH56/FCB17 times F/RF/XF/IF) expose native message wording, single-letter
echo and invalid/unavailable-key reprompt differences. Original API results
already match; initial UI snapshots are retained. Missing critical handler
11F5 was added to the saved whole resident-bank pass:46 functions become63,
body3746 becomes4870bytes, no function removed and no decompiler failure.
Manifest: `build/pcdos-command-critical-resident-v1/manifest.json`; inventory
delta: `build/pcdos-command-critical-recovery-review-v1.json`. The recovered
handler chooses its resource index from AH59 extended error minus19, falls
back to General failure for values below19, and loops over the allowed-key
menu. Register/flag inference and4970 unclassified candidate bytes remain;
this supplemental pass is not yet merged into the canonical recovery audit.
Original candidate rename-default-ui-v2 selects the recovered21-message bank,
echoes the typed letter and reprints choices on invalid/unavailable input.
Unknown extended errors retain a provisional generic fallback. Keyboard UI
comparison is running; complete error/audio/Abort coverage remains open.

Default UI candidatev2 now passes all8 keyboard cases.
`build/rename-default-prompt-validation-v2.json` compares exact API words
and every visible prompt-region snapshot, including final response echo.
Startup rows/absolute position, audio, default Abort, other errors/media
and localization are excluded explicitly. The promoted floppy remains
rename-abi-v1 pending broader critical-caller regression and packaging.

Supplemental direct resident recovery is now integrated in the canonical
audit via --command-critical-resident, retaining every pre-existing field
and proof. All1124 newly exported source-body bytes are already included
in verified runtime-copy ownership. Unique classification delta is zero;
materialized residuals remain117 kernel bytes and605 source-resident COMMAND
bytes. The baseline audit, command and residual snapshots are archived at
`build/baselines/pre-critical-audit-v1`. Integration proof:
`build/pcdos-command-critical-audit-integration-v1.json`. Functions, indirect
flows, warnings and hash-bound evidence for the63-function source pass are
attached as supplemental inventory, not substituted for prior source/runtime
inventories. Default-device caller regression is running on UIv2.

The existing7-case default-device critical-error regression now passes on
UIv2, with the same authored driver/application probes on PC DOS. Cases cover
Fail, Ignore, Retry, invalid input, unavailable options and recovery under
varying masks. Report: `build/rename-default-device-regression-v2.json`.
This gate compares established API results, empty keyboard queue, operation
counts and driver state; it does not assert every device prompt text or raw
runtime address. The8 protected-rename UI cases remain the exact visible
text/echo/reprompt comparison. Candidate promotion awaits packaging and
full recorded rename regressions.

Default UIv2 integration passes148 recorded shell cases,10 exact keyboard
prompt cases (including native default Abort for both APIs),7 existing
device critical regressions, packaged boot/reboot and independent identical
payload rebuild. Default Abort also restores vectors, critical/InDOS state,
SFT counts, largest/total free MCB space, and permits subsequent EXEC and
read-only follow-up rename with native success AX0012. Startup screen rows
and absolute placement remain different and excluded from the UI comparison;
audio, other errors/media/locales and full batch/Abort variants remain open.
Evidence: `build/rename-default-ui-integration-v2.json`. Latest validated
development package: `build/candidates/rename-default-ui-v2`. Whole recovery
and complete PC DOS behavior remain unfinished.

COPY investigation started from saved whole COMMAND transient entry3B3E.
A 187-function named pseudocode dependency inventory retains187 exports,
ten warning-bearing functions and seven pointer-flow sites; no dependency
export is missing or failed. This is not complete machine-code recovery.
Twenty-four native cases retain exact streams/status and resulting bytes/
metadata, including ASCII/binary/concatenation/wildcard/directory/device
behavior. See `research/COPY.md` and
`build/pcdos-command-copy-review-v1.json`. COPY remains unimplemented;
complete parser, prompts, I/O and critical recovery scope remains open.

COPY overwrite evidence adds16 native keyboard/COPYCMD cases across primary
interactive, secondary /C and batch contexts. Return is required after the
response; No preserves the target, All applies to both wildcard destinations,
interactive default differs from tested /C/batch defaults, and command-line
switches override COPYCMD. Screens, metadata and raw destination bytes are
retained in `build/command-copy-prompts-v3-reference.json`; fixture review
is hash-bound. COPY implementation, full parser/mode/IO/recovery and whole
semantic coverage remain open. See research/COPY.md for exact limits.

COPY register-model recovery: all374 transient functions re-exported with
18 existing helper contracts preserved and4 conservative COPY contracts
added. At3BFA the tokenizer returns BH/BP/FLAGS, disproving the old near-call
assumption that BP remained zero. All16 removed-block warnings in COPY
disappear while boundaries, gaps, pointer flows and comparator contracts
remain identical. Proof: `build/pcdos-command-copy-register-review-v1.json`.
No unique classification gain is claimed, and exact helper outputs/segments,
indirect targets and full COPY semantics remain open. No clone COPY code
has been added in this recovery correction.

Native tokenizer contract evidence is retained in
`build/pcdos-copy-parser-capture-v1/manifest.json` and
`build/pcdos-copy-parser-native-review-v1.json`. An unmodified PC DOS primary
shell executes COPY /A C00.DAT D00.DAT /B /Y. Two installation/readiness
gates precede six hardware-breakpoint call/return pairs at3BFA/3BFD, with
explicit CS9538/IP/prefix checks and full RAM hashes. BP starts zero on each
call and returns8004 for/A,8008 for/B,8040 for/Y; BH01 identifies those
options. Ordinary names return BP0/BH00 and length7; EOF returns length0
and CF1. Token buffers and DS/ES/SS/SP preservation are checked. This proves
the measured old near-call model defect, not the entire new helper model:
one profile/input line excludes other helpers, wildcards, concatenation,
invalid options and alternate segment lifetimes. COPY remains unimplemented.

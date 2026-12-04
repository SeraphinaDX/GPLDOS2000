# FDISK and FORMAT: packed-entry investigation

Both original utility clones are required for the first diagnostic floppy,
alongside COMMAND.COM and other diagnostic utilities. This is not deferred to
the complete bundled-program milestone. Partitioning and formatting must be
implemented and verified on disposable images. Initial original prototypes are
described below; neither is yet a complete compatible or packaged utility.

## Exact inputs

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| DOS/FDISK.COM |27817|b6de26517539ef523ffc8034eb7d08b668902bba7d1d6548124ec12315528cee|
| DOS/FORMAT.COM |24300|bc89f41fb5157e98cbaeb27b2856ff064669336867aca07ec622d5d8c1b6d68a|

Both have an MZ header, eight header paragraphs, one MZ relocation, CS=FFF0h,
IP=0100h, and a PKLITE marker at source001Eh. Their filenames do not imply
headerless COM loading. CS is relative to the load segment; its wrapped entry
aliases the start of the load module. Treating CS as an unsigned file offset
would produce an invalid entry beyond the file.

## Decompilation attempted first

The known REA adapter refuses the installed Ghidra12.2 (it admits12.1.x).
Direct installed headless Ghidra12.2 with `PackedDosInspect.java` produced
entry pseudocode and assembly for both raw load modules. These initial imports
do not apply the MZ relocation. The output is unpacker logic, not the utilities'
partitioning/formatting algorithms. Records live under
`build/pcdos-diskutils-analysis/{fdisk,format}/`.

## Controlled first-layer unpacking

`research/probes/capturepacked.py` runs a disposable, read-only PC DOS disk1
copy containing a patched research executable. Only the two bytes of the final
MOV DI,BX become EB FE (self-loop), preserving the following RETF and decode
tables. The copied decoder stops before control passes to its decoded image.
The script verifies the stop opcode and PSP, records registers, dumps1MiB RAM,
and reads the pending CS:IP from the stack. Original utility and disk media
hashes/bytes are checked unchanged. No hard disk is attached. The patched
capture still needs DI cleared and a RETF to reproduce application-entry state;
it is not an execution trace of the utility itself.

| Utility | Patched file offset | Outer decoder stop | Pending decoded entry | DS/PSP |
| --- | --- | --- | --- | --- |
| FDISK |02DBh|offset0207h in relocated decoder CS|1C5B:0010|0F80|
| FORMAT |0233h|offset015Fh in relocated decoder CS|180C:0010|0F80|

These addresses describe the captured DOS machine only. Capture manifests bind
RAM, extracted entry segments, exact modified bytes and QEMU command lines.
Reproduction:

```sh
python3 research/probes/capturepacked.py fdisk build/pcdos-diskutils-analysis/fdisk/capture-new
python3 research/probes/capturepacked.py format build/pcdos-diskutils-analysis/format/capture-new
```

Output directories must be empty. RAM/derived binaries retain vendor content
and are research artifacts, not GPLDOS distribution files or original source.

## A second packing/relocation layer remains

`RuntimeDosInspect.java` decompiled both captured entries using their measured
CS/DS, importing their64KiB code segments. Both entry bodies at0010h..0033h
copy a block backwards and return far to offset0034h in the new segment.
Therefore the pending entry is another loader, not yet the utility main routine.

Bounded local objdump inspection of FDISK's next stage at0034h shows reverse
copy/fill decoding with B0h/B2h tags, relocation-word updates, restored SS:SP,
and a final indirect far jump through CS:[BX] at0103h (BX=0). The captured
header contains bytes52h42h at000Eh, consistent with an EXEPACK-style inner
wrapper; this identification is an inference, not a complete format validation.
FORMAT's second entry matches the initial copy stub; its full second stage has
not yet been independently traced. Outputs under `unpacked-entry/` are named
for the outer-layer capture, not a claim that all packing is removed.

Next decompile the second-stage decoder, capture its final entry, recover the
necessary code/data segments, and locate actual command parsing/disk-service
paths. Only then derive behavior probes and original utility implementations.
No whole-utility decompilation, partitioning, formatting, option compatibility
or diagnostic-floppy acceptance is claimed by this investigation.

## Second-layer recovery (2026-11-14)

Direct Ghidra attempted both inner decoders at offset0034h. Both failed with
`Bad instruction count exceeded` and overlapping-instruction diagnostics.
Their `inner-decoder/analysis.txt` and assembly retain those exact failures;
these are not successful decoder decompilations. Static import of packed data
and unresolved segment/indirect flows still limits automatic body discovery.

`captureinner.py` reconstructs a research MZ from the first captured load-module
bytes, using no new relocation records and the prior SS:SP/CS:IP. It changes
the first two bytes of the inner final `JMP FAR CS:[BX]` (0103h) to EB FE.
The replay must load at the original measured PSP; the capture explicitly
asserts DS/PSP equality before accepting already-relocated pointers. It verifies
the stop bytes, reads the pending far pointer from relocated decoder CS:0000,
and captures RAM. The decoder executes but the utility entry does not.
No hard disk is attached. Synthetic DOS-load AX is not yet proved equal to
the outer decoder's handoff AX; these captures establish decoded code and
relocated addresses, not complete launch equivalence.

| Utility | Inner decoder stop CS:IP | Pending utility CS:IP | Initial DS | SS:SP |
| --- | --- | --- | --- | --- |
| FDISK |1DB1:0103|0F90:6CAA|0F80|20DE:0800|
| FORMAT |19A1:0103|11F3:2B30|0F80|11B3:0400|

See `build/pcdos-diskutils-analysis/{fdisk,format}/inner-capture/manifest.json`
for authoritative addresses and hashes; segment values are replay-specific.
`RuntimeDosInspect.java` successfully exported pseudocode/assembly at both
pending utility entries, stored in `application-entry/`. FDISK now shows a
DOS-version check (AH30h), a new SS183Dh, memory resize AH4Ah and C-runtime
initialization. FORMAT switches DS to0F98h and calls setup/validation routines
before its work loop. These differ from the two decoder stubs and are actual
utility startup code. Utility algorithms, options and mutation semantics are
still unverified.

Only each entry's64KiB code segment is imported. Other code/data segments are
available in captured RAM but are not yet mapped into that analysis. Some
Ghidra call targets use normalized segment aliases and appear to mishandle
16-bit near-offset wrap; verify call bytes and CS arithmetic before treating
such targets as references. Do not infer whole-program coverage from successful
entry decompilation.

Reproduction (new output directories required):

```sh
python3 research/probes/captureinner.py fdisk build/pcdos-diskutils-analysis/fdisk/inner-capture-new
python3 research/probes/captureinner.py format build/pcdos-diskutils-analysis/format/inner-capture-new
python3 research/probes/decompilecaptured.py build/pcdos-diskutils-analysis/format/inner-capture-new build/pcdos-diskutils-analysis/format/application-entry-new
```

Next map the captured data/code regions and validate relative-call targets,
then decompile the option/disk-service routines and collect disposable-disk
behavioral oracles. Both clone implementations and setup/diagnostic integration
remain open.

## Disk wrappers and unmodified help oracle

The captured FORMAT code has two matched, successfully decompiled routines:

| Routine | Replay address | Load-module offset | Instruction |
| --- | --- | --- | --- |
| absolute-read candidate |11F3:3BA9|61D9h|INT25h at11F3:3BD5|
| absolute-write candidate |11F3:3BE1|6211h|INT26h at11F3:3C0D|

Both preserve BX/CX/DX/SI/DI/BP/ES/DS, put the incoming DS:BX buffer pointer
at0F98:15D6, incoming count CX at15D4, and low sector word DX at15D0.
They set DS:BX to0F98:15D0 and CX=FFFFh before the interrupt. The high sector
word15D2 is not written by these routines; its initialization and caller
contract still require tracing. The extra POP DX immediately after INT25/26
removes the DOS absolute-I/O flags word, before restoring the saved registers.
No instruction after the interrupt changes arithmetic flags. This is static
ABI evidence, not a measured disk operation. DS0F98h for this analysis is
derived from explicit instructions, not the initial entry DS0F80h; the generic
script's phrase "measured entry" should be read as a seeded static routine
address for these two exports. Output: `format/absolute-{read,write}/`.

The current kernel source contains no INT25h/26h vector installation or handler.
Its raw filesystem/driver services do not prove that public ABI is available.
An original FORMAT clone and kernel support need independent packet, stack,
carry/error and persistence tests before this path is usable.

A bounded byte search initially found BIOS INT13h bytes in FDISK's recovered
data area. Local instruction review locates an embedded MBR boot sequence at
load-module86E0h: it copies from7C00h to0600h, searches active partition records,
reads the selected boot sector and checks55AAh. Its INT13h read/reset calls at
module8747h/874Eh are boot-code dependencies, not yet evidence of FDISK's own
partition-edit I/O. Other repeated INT13 byte hits in captured buffers are not
established instructions. FDISK's actual disk gateway remains to be found.

`python3 research/probes/diskutilhelp.py` executes the exact unmodified supplied
FORMAT.COM and FDISK.COM with `/?`, redirecting their output on a disposable
PC DOS disk1 copy. Both return to the parent batch and the independent marker
executes. Neither has a target drive argument; no other disk is attached.
Original media/utility bytes are checked unchanged. Raw outputs:
`build/pcdos-diskutils-analysis/FMTHELP.TXT` and `FDHELP.TXT`; environment,
commands, hashes and console: `help-reference.json`.

FORMAT advertises volume labels, quick/unconditional format, floppy sizes,
system-file reservation/transfer, explicit tracks/sectors, single-side/360K/
eight-sector variants and bad-block policy switches. FDISK advertises /STATUS.
Help text establishes advertised options only, not accepted argument grammar
or implemented behavior. These options must remain visible in the eventual
compatibility scope rather than silently reducing FORMAT to one floppy layout.

The kernel-side follow-up is recorded in [ABSOLUTE-IO.md](ABSOLUTE-IO.md):
both original interrupt entries have decompilation attempts and a successful
independent classic/packet read/write oracle, including extra-flags stack
behavior. Kernel implementation and broader mutation/error coverage remain open.

## FORMAT argument path and recovered option masks

Further direct Ghidra exports reuse the hash-verified inner capture and supply
static routine IP/DS overrides through decompilecaptured.py. These are not
observed calls. Exports retain commands, hashes, assembly, pseudocode and tool
console output in setup-2c44, setup-2dd8, setup-2c9e, startup-2444,
startup-254f, startup-258a and options-25f6.

The startup helper at11F3:2444 explicitly sets DS0F98, gets the PSP with
AH62 at244D..244F, and saves BX atDS0621. Helper2C44 loads that PSP into ES
and calls AH4A to resize its memory block. Helper258A loads the saved PSP
into DS, starts SI0081 at259C, and calls near1B9B at25AF. Its return AXFFFF
ends parsing, AX0000 dispatches25F6, and other values lead to an error message
and DS0F98:073A=FF. The parser grammar and side effects of1B9B remain open.

Helper25F6 restores application DS0F98 and interprets parser results. Its
compares refer to option descriptor offsets in captured data, and its OR
instructions update DS12BC. formatoptionmap.py verifies the original utility
hash, RAM/code hashes, exact descriptor strings and instruction encodings.
It writes format/option-map.json with these static correspondences:

| Option | Mask | Option | Mask |
| --- | --- | --- | --- |
| /S | 0001 | /V | 0002 |
| /BACKUP | 0004 | /Q | 0008 |
| /T | 0010 | /N | 0020 |
| /1 | 0040 | /4 | 0080 |
| /8 | 0100 | /B | 0200 |
| /SELECT | 0400 | /AUTOTEST | 0800 |
| /F | 1000 | /U | 8000 |

The /? descriptor at0826 instead dispatches2810 and marks parsing finished.
The handler stores the parsed drive minus one at131C and its letter at131D.
It guards duplicate /T, /N, /V and /F through their existing mask bits, setting
073A=FF on the duplicate branch. /T stores the result word at116E; /N zeroes
AH and stores116C. These are static findings, not accepted-value or error-code
oracles. Later validation can reject combinations and alter masks. Internal
looking /SELECT, /BACKUP and /AUTOTEST descriptors do not establish supported
user-facing behavior. No FORMAT implementation or disk mutation is implied.

Ghidra uses normalized1000 aliases for this imported code. For near calls,
subtract1F30h from the displayed1000 offset to recover the11F3-relative offset;
verify bytes/address arithmetic rather than following printed aliases blindly.
Data labels in pseudocode likewise do not preserve literal DS offsets, so
these findings use the assembly and captured0F98 data bytes.

## FORMAT validation and argument oracles

Further direct Ghidra exports cover2902,28D9,2825,24DF,28CB and the latter's
2825 validation targets283D/2870/28A1. Captured code/seed/console hashes
remain in each validation-*/manifest.json. Static observations:

- 283D invokes AH19 and AX4409 for the selected drive plus one. A carry error
  is reported through the message descriptor0459 and sets DS073A=FF.
- 2870 again invokes4409, then rejects DX bits1200 and8000 with distinct
  messages. Exact device classifications require independent runtime evidence.
- 28A1 calls AH60 on a selected-drive path and compares the first canonicalized
  byte to detect a changed drive identity; failure sets073A.
- 24DF checks multiplex4A11 with a BX444D signature and per-drive queries.
  Its external component identity is not established by this export.
- 28CB installs an INT23 vector at this replay's11F3:2F89.

formatarguments.py executes unmodified supplied FORMAT with an original EXEC
launcher. It captures immediate AH4D status before the batch can consume it.
All24 measured tails explicitly select absentZ, with only a disposable boot
floppy attached. The parent launcher duplicates redirected stdout onto stderr
before EXEC. Source utility/media hashes remain unchanged; messages, raw result
records, exact tails, launcher hashes and QEMU version are retained under
format/argument-reference-merged and format/argument-controls. An earlier
stdout-only capture is preserved: its empty files were a capture limitation.

All24 cases terminate normally with exit4. Observed messages include:

| Tail after Z: | Outcome |
| --- | --- |
| /BAD | Invalid switch naming /BAD |
| /T:80 /T:80; /N:18 /N:18 | Invalid switch naming repeated switch |
| /V:ONE /V:TWO; /F:1.44 /F:1.44 | Invalid switch naming repeated switch |
| /T:0; /N:0 | Parameter value not in allowed range |
| /Q /U | Invalid drive specification |
| Single /T:80, /N:18, /V:ONE, /F:1.44, /Q, /U | Invalid drive specification |
| /T:1, /T:81, /N:1, /N:63, /N:64, /F:1440 | Invalid drive specification |
| /BACKUP; /AUTOTEST | Invalid drive specification |
| /SELECT | No merged-stream diagnostic; exit4 |

Reaching invalid-drive handling establishes passage through this earlier parser
path, not suitability for a real drive or acceptance of every combination.
In particular, these data do not establish80 tracks or63 sectors as parser
upper bounds. They also do not prove /Q and /U are compatible on a valid drive.

The silent /SELECT case has matching static support: message helper1AB3 tests
DS12BC bit0400 at1AC1 and skips the message call at1ADD when set. The earlier
option map binds that bit to the /SELECT descriptor. This explains the measured
message suppression for this case without asserting every hidden-mode effect.
Exports are in message-1ab3; summary is format/argument-validation.json.

No vendor code enters implementation source. Next follow parameter retrieval
and formatting/mutation routines, measure disposable valid-volume operations,
and use those findings to implement the original utility.

### Device-parameter API boundary

The newly decompiled wrapper480C loads AX440D, BL=selected drive plus one and
CX0860, then executes INT21 at4818 and returns. Its caller seeds DS:DX to the
parameter area0EB1 and clears its first byte. The wrapper's pseudocode/assembly,
seed and captured-code hashes are in device-parameters-480c. No complete
parameter-block layout or error contract follows from this wrapper alone.

Current v4 file_ioctl dispatch accepts subfunctions00,01,06,07,08,09 and routes
0D to file_invalid_function. Thus the supplied FORMAT's device-parameter path
is an identified API gap. Next measure0860's buffer writes/registers/errors
on disposable PC DOS and inspect the kernel handler decompilation before
implementing original support. The utility's later track/format mutations and
the original FORMAT clone remain unfinished.

Read-only device-parameter measurements and original kernel decompilation are
now recorded in [DEVICE-PARAMETERS.md](DEVICE-PARAMETERS.md). The720KiB oracle
distinguishes device-default BPB from inserted-media BPB and shows why fixed
success AX or deriving physical type only from the mounted BPB is insufficient.


### Track-transfer and parameter-set wrappers

Fresh direct Ghidra exports at captured FORMAT CS11F3:449E,44A9,44B4 and513E
are retained under `build/pcdos-diskutils-analysis/format/track-io-followup/`
with exact commands, code hash and limitations. The first two save incoming CX
at DS1618 and select IOCTL0861/0841. The shared44B4 wrapper stores incoming AX
at packet+1, BX at+3, count1 at+7, buffer offsetDX at+9 and callerDS at+11,
then invokes AX440D with BL=selected_drive+1 and DS:DX=DS1613. Packet byte0
is not initialized by this wrapper. `packet-layout.json` retains this measured
static store layout without assigning unsupported physical field meanings.
513E wraps IOCTL0840, preserving the caller-provided DS:DX packet pointer.

Candidate direct-call sites are retained separately in `call-candidates.json`;
raw E8 matches are explicitly not established instruction-boundary evidence.
The existing saved driver tables at0226:0D6E/0D81 select CL61->1021,
CL41->1028 and CL40->0E25. Focused original-driver decompilation is the next
step before implementing these APIs. No utility or disk mutation is claimed
from static wrappers alone.


The original genericIOCTL0842 entry at driver0226:0EFB has now been attempted
with direct Ghidra and exported to `build/pcdos-track-io-analysis/0efb/`.
It obtains the caller packet, uses byte0 bit1 (value1) for a capability/query
path that writes a result back to packet byte0, and otherwise distinguishes
fixed type5 from floppy formatting. Floppy paths read packet words+1/+3,
prepare the shared table at0448, invoke BIOS operation5, then operation4 for
verification. These are static observations only; raw formatting packet
semantics and results still require disposable runtime probes before original
implementation. The complete export/hash/command manifest is retained.


### Track-format query results

`deviceparameters.py --format-query` now measures0842 only with odd special
bytes, enforcing the bit0 query path. It retains complete guarded512-byte
buffers, registers, callbacks and raw records. Baseline B andC calls using
special1,3,FF (both incoming carry states) return result byte1, preserve all
remaining511 bytes, clear carry and invoke noINT24. All source and disposable
target disk bytes remain unchanged. The clone currently rejects unsupported0842.

The newly attempted direct Ghidra113D export in
`build/pcdos-track-io-analysis/113d/` shows BIOS18 and mapping of its errors:
AH0C -> result2, AH80 -> result3, other failures ->1. BIOS success returns0,
with cached driver/BIOS state affecting subsequent calls. Fresh targeted BIOS18
failure hooks on B confirm results2 and3 with DOS carryclear and no callback.
These are query-result bytes, not DOS errors.16 reference profiles are retained
in `build/format-query-reference-validation.json`. BIOS-success/cached-state
paths and actual formatting remain unmeasured.

The hook's old `readfault` filename suffix is retained for evidence identity,
but these hook variants affect BIOS18 only. The two reports' misleading generic
read-status fields were corrected to null with an explicit annotation; raw
records remain unchanged. Future reports distinguish injected format status.


### Successful format-query initialization cache

A controlled BIOS18-success probe now returns a valid parameter-table pointer
obtained from the original BIOS08 handler. Its corrected hook preserves BX/CX/DX,
returns carryclear/AH0, and counts BIOS18 invocations. Original PC DOS returns
query byte0 on all12 B-then-C calls (special1,3,FF and both incoming carries),
with just one BIOS18 invocation total. All other caller buffer bytes and source/
target disk bytes remain unchanged. This supports the decompiled global
successful-initialization cache, including subsequent queries to another drive.
It is controlled success evidence, not native QEMU BIOS18 success support.
Raw reports and validation: `build/format-query-success-validation.json`.

The initial success hook called BIOS08 without preserving BX; unlike the BIOS18
contract expected by the driver, that changed the caller packet pointer. Its
first query buffer was unreliable despite later cached results. The failed raw
capture remains with an explicit limitation and is excluded from validation.
The corrected capture uses a distinct preserved suffix; no raw record was
replaced. No0842 query implementation has been promoted yet.


### Original0842 query candidate

`research/probes/formatquerycandidate.py` builds original query handling on the
isolated track/state candidate. It accepts packet bit0 queries, uses physical
BIOS08 geometry for BIOS18, maps failure0C to result2,80 to3, other failures to1,
and returns0 after successful BIOS initialization. Success installs the returned
ES:DI parameter-table pointer into INT1E and caches initialized state globally.
Actual formatting (bit0clear) remains unsupported. Explicit setter geometry and
BIOS parameter-table restoration/invalidation semantics remain open.

All28 paired query profiles match PC DOS: baseline B/C, injected0C/80 failures,
and corrected controlled success/cross-drive cache. Entire512-byte buffers,
AX..DI, FLAGS and callback counts match except processDS/ES. Successful queries
invoke BIOS18 once in each runtime, matching global caching. Source/target media
remain unchanged. Evidence is `build/format-query-candidate-validation.json`.
The candidate is57335 bytes with9 bytes remaining; its five selected regression
suites are running in `build/format-query-regression.log`. Generic IOCTL dispatch
loads the subfunction once rather than repeating stack-memory comparisons,
preserving the same supported branches while making room for the new routine.
This is original code informed by the retained decompilation, not vendor code.

No promotion follows from this narrow query gate. Later raw transfer/cache/
fault/VERIFY/media and variable-layout limitations remain; the9-byte headroom
also needs architectural work before further substantial kernel additions.


### First actual format/verify request on disposable media

`trackread.py --format-track --set-flags0` supplies an18-entry layout and
issues0842 to B cylinder1/head0 only, with a disposable writable target. Original
PC DOS succeeds withoutINT24 but all sector bytes remain unchanged in this QEMU
run. The follow-up `--trace-format` hook preserves registers/flags and counts
BIOS05 and04 calls, chaining to the original handler. It records exactly one
format and one verify call. Therefore unchanged image bytes do not establish
that DOS skipped the BIOS operation, nor does this run prove physical erasure.
Original source media remain unchanged; raw outputs, full target hashes and
trace counts are retained in `build/format-track-reference-validation.json`.
The clone currently returns unsupported1 and issues neither operation. The
packet is bit0clear, head0 at+1, cylinder1 at+3, with a setter-provided18-entry
table. Multi-track and invalid-format requests remain unmeasured.


### Original single-track format/verify candidate

After inspecting the saved0EFB/113D driver exports,
`research/probes/trackformatcandidate.py` builds original single-floppy-track
0842 mutation support on the scratch-sharing candidate. It checks physical
head/cylinder bounds, converts the stored sector/size descriptors into BIOS
CHRN entries in private0600 memory, invokes BIOS05 and then BIOS04, and returns
through the existing generic IOCTL path. Fixed disks, multiple tracks, BIOS
media-setup/retry/fault semantics and cache invalidation remain open. This is
an isolated prototype, not a complete FORMAT utility or promoted kernel.

The first candidate matched caller status/data, disk hash and one format/one
verify call, but detailed tracing found formatCX0101 versus PC DOS0105. Its
source and captures are retained. V2 matches the measured first-format-attempt
CL low bits5 while verification begins at1; this does not implement retries.
The trace probe now retains AX/CX/DX for both calls and72 CHRN bytes while
preserving caller registers/flags. V2 matches all those bytes and registers for
head0/cylinder1 and head1/cylinder79, plus complete caller buffer/register/
FLAGS/callback and disk hashes. Evidence: `build/track-format-v2-validation.json`.
Both runtimes issue exactly one BIOS05 and one04; QEMU image sectors remain
unchanged. No physical-erasure claim follows. V2 kernel57062 bytes,282 free.

The first format candidate passed five selected suites (kernel limits, BPBs,
logical partitions, VERIFY and writes). V2 selected regression is running
separately; no broader promotion gate has been asserted for this later chain.


### Format failures and bounded retries

The protected-image format probe still succeeds on both runtimes with one
BIOS05/04 pair and unchanged media; QEMU's format operation does not exercise
write-protection failure here. Controlled BIOS hooks therefore inject persistent
AH03 on format05 and AH10 on verify04. Original PC DOS makes five format calls
and zero verify calls for the first, and five format/verify pairs for the second,
then returns5/carry set withoutINT24. Raw v2 mismatches retain its one-attempt
behavior. These are controlled fault observations, not physical-media failures.

The original0EFB export already shows a five-iteration LOOP and reset/helper
calls on failure; bounded11DA disassembly shows AX1/INT13 reset and driver-state
updates. A focused11DA decompilation is retained separately. The original retry
also re-enters media setup; the prototype does not yet fully reproduce that
state machine.

V4 of the original format candidate adds five bounded attempts, BIOS reset after
failure and CL retry values5..1. The intermediate v3 source is retained; review
corrected its OR of the retry value with preexisting CL1 by clearing low CL bits
first. V4 matches valid and persistent format/verify-error profiles: full caller
buffer/register/FLAGS/callback and disk hashes, call counts and final BIOS
AX/CX/DX plus72 CHRN bytes. Evidence: `build/track-format-v4-validation.json`.
Intermediate reset/media-setup calls have not been completely traced, so this
is not full retry equivalence. Kernel57093 bytes,251 remaining. The preceding
v2 passed five selected suites; v4 selected regression is running separately.


### Transient recovery and media-setup gap

`--fault-limit1` injects one failure then chains normally, preserving input flags.
One format failure recovers with two format calls/one verify in both runtimes;
one verify failure recovers with two pairs. Complete buffers, disk hashes,
status/register/FLAGS/callback and last request/ID bytes match. Evidence:
`build/track-format-transient-validation.json`. V4's five selected regression
suites also completed successfully.

The extended `--trace-setup` capture counts BIOS00 reset,17 fallback media setup
and18 geometry setup. Normal original formatting counts0/1/1 versus clone0/0/0.
After one verify failure, original counts1/2/2 versus clone1/0/0. These mismatches
remain in the e4f23 setup reports. The earlier match is explicitly bounded and
does not prove complete BIOS call equivalence. Existing113D exports cover18;
focused10DD decompilation covers fallback17 and parameter-table changes before
implementation. Main remains unchanged; this candidate is isolated.


### Original media-setup candidate

After inspecting the retained113D and10DD decompilations,
`research/probes/formatmediacandidate.py` creates original shared initialization
for query/format paths. It reuses the BIOS18 result/cache routine, installs the
returned parameter table on success, and applies the measured native1.44MB
legacy BIOS17 fallback (type1) with parameter-table settle byte0F on unsupported
BIOS18. Preparation runs before formatting and again after each failed attempt/
reset, including the final failed attempt. Other physical classes, explicit
setter geometry and special setup-failure/restoration state remain open.

Three paired format profiles now match the expanded trace: normal counts
reset/17/18 =0/1/1; one-shot verify failure =1/2/2; persistent format failure
=5/6/6. Format/verify call counts, last AX/CX/DX and72 CHRN bytes, complete caller
buffer/register/FLAGS/callback and entire disk hashes match too. Setup17/18
argument payloads have not yet been fully traced, so only their counts are
claimed. Fourteen shared-query profiles (controlled success/cache and0C failure)
also match complete buffers/status and BIOS18 initialization counts. Evidence:
`build/format-media-validation.json`. Kernel57177 bytes,167 remaining.

This candidate remains isolated. Five selected regression suites are running
separately in `build/format-media-regression.log`; broader media/layout/cache/
current-BPB and fault limits prevent a full compatibility or promotion claim.

The media-preparation candidate subsequently completed all five selected suites
successfully; report `build/format-media-regression.json`. It remains isolated.


### Current versus physical setup geometry and complete request arguments

`--trace-setup-args` now retains last BIOS17/18 AX/CX/DX as well as call counts.
It found a real mismatch: PC DOS requests SPT9 from BIOS18 after a default-BPB
setter, while the clone used physical SPT18. The original113D helper reads unit
current-BPB geometry at+13, not device-default geometry at+34. The binary/saved
runtime evidence at actual A/B units0352/03B6 confirms untouched B currentSPT9
versus default18, while active A currentSPT18. Exact offsets/hashes and the list-
anchor distinction are in `build/pcdos-track-io-analysis/current-geometry-evidence.json`.
This explains the request rather than just hard-coding the trace value.

`formatgeometrycandidate.py` adds internal currentSPT in spare per-drive state,
initial A18/B9 for the supported native boot environment, updated by current
0860 boot reads or selected from explicit-current setter BPB. Shared initialization
preserves callerCX so BIOS17 sees original head/retry context. That candidate
matched normal setup arguments but still discarded failed-transfer AL on retry.
`formatargumentscandidate.py` retains that AL across reset/setup. Its initial
candidate exposed a cached-state comparison that had assumed AL0; v2 compares
cache state explicitly with0. Intermediate source/captures remain unpromoted.

The final isolated `format-media-arguments-v2` matches three paired profiles:
normal setup, one-shot verify recovery, and explicit current setter. Full last
BIOS17/18/05/04 AX/CX/DX, counts, CHRN bytes, caller buffers/registers (except
processDS/ES), FLAGS/callbacks and disk hashes match. Current setter changes the
BIOS18 SPT back to18 in both runtimes. Evidence:
`build/format-media-arguments-v2-validation.json`. Kernel57307 bytes,37 remaining.
Five selected suites are running. Other drive-class templates, filesystem-driven
current-BPB refresh, setter invalidation/restoration and complete intermediate
setup-call payloads remain open; no broad equivalence or promotion is claimed.


### Filesystem-driven current geometry refresh

The probe's new `--touch-fs` uses an intact disposable filesystem image and
requires AH36 to succeed before the setter/format sequence. PC DOS then sends
SPT18 to BIOS18, while the preceding candidate retained9. Raw paired mismatch
is retained under the9D3B touchfs prefix. This demonstrates refresh through
ordinary filesystem access, not only explicit0860 current queries/setters.

`research/probes/filesystemgeometrycandidate.py` adds original refresh after a
successful filesystem mount, sharing the current-geometry store already used
by getter reads. The helper preserves all registers and ES. The isolated
candidate matches both untouched and filesystem-touched paths, including full
last BIOS17/18/05/04 registers, call counts, CHRN bytes, caller buffers/registers
except processDS/ES, FLAGS/callbacks and disk hashes. Evidence is
`build/filesystem-geometry-validation.json`. Kernel57325 bytes,19 remaining.
The preceding setup-arguments candidate passed five selected suites; this new
candidate's five-suite regression is running separately. Failed mount refresh,
media change/invalidation, non-native classes and complete public current BPB
state remain open, so no full state-equivalence or promotion claim follows.


### Original FORMAT utility prototype

The saved utility/driver decompilation and measured interfaces precede the new
original implementation in `src/utils/format.c`. It builds as FORMAT.EXE with
Open Watcom C89; vendor recovered code is not included. The original non-system
boot stub is `src/utils/formatboot.s`, assembled independently and embedded by
`research/probes/buildformatutility.py`. `--output` selects a new retained build
directory. The current executable is `build/format-prototype-v2/FORMAT.EXE`.
The first build is preserved with its source snapshot; review corrected two
parameter-block offsets before runtime tests. This is initial implementation,
not complete PC DOS option or utility equivalence.

The prototype handles native1.44MB A/B floppies: default full track format/verify,
/Q metadata-only initialization, /U, /F:1.44, /V label and an automation path
/AUTOTEST. It obtains0860 parameters, supplies0840 layout, calls0842 for full
formatting, and0841 to publish an original boot sector, both emptyFAT12 copies
and a clean root directory. Interactive operation requires Y before mutation.
Other geometries, hard disks, /S, complete argument/status/message behavior,
unformat preservation, bad-sector accounting and richer errors remain open.
These limitations are stated in its help and keep it outside diagnostic images.

`formatutilitysmoke.py` tests the original clone executable under both supplied
PC DOS and isolated GPL-DOS. Four cases cover quick/full in both runtimes. Exit
status0, BPB geometry, both exact empty FATs, root label and untouched data area
are checked. Four additional `--fileio` cases create/write/close/reopen/read
B:\CHECK.TXT after formatting and confirm its persisted contents using an
independent host FAT reader. Reports and complete disposable images remain in
`build/format-utility-smoke/` and `build/format-utility-fileio/`. All source runtime
images are verified unchanged. Serial/time fields differ across runs, so whole
formatted images are not claimed byte-identical. Low-level QEMU formatting
leaves sector data unchanged as previously observed; this does not prove erasure.
The non-system boot stub has not separately been boot-tested here.

The filesystem-geometry candidate also completed its five selected regression
suites successfully. It remains isolated; main's earlier getter-only validation
boundary is unchanged. FORMAT prototype tests use the isolated kernel explicitly.
Packaging and full kernel integration, originalFDISK, and the complete diagnostic
and setup distribution remain unfinished. The complete bundled-program catalog
now marks FORMAT as partial, not complete.


### Prototype FORMAT error/cancellation and rebooted use

`formatutilityedges.py` adds12 original-prototype cases across PC DOS and the
isolated GPL-DOS runtime: protected quick/full targets return4 unchanged;
absentZ and invalid switch return4 unchanged; keyboardN cancels with0 unchanged;
keyboardY permits formatting. These validate prototype behavior, not exact
supplied FORMAT diagnostics/status compatibility. Source runtime bytes remain
unchanged; full target hashes are recorded in `build/format-utility-edges/`.

`formatutilityreboot.py` freshly boots each runtime and opens the16-byte
CHECK.TXT created after quick/full formatting in the prior four cases. Reads
and EOF match, and each target remains byte-identical with a readonly backend.
This confirms filesystem usability across reboot, not booting the non-system
formatted disk itself. Evidence: `build/format-utility-reboot/validation.json`.
The original FORMAT prototype remains partial and outside diagnostic packaging.

### FDISK's actual interrupt gateway located

A new bounded search followed immediate13h arguments at captured0F90:5B9B and
5D7E rather than the embedded MBR's literalINT13 bytes. At7040 the code constructs
CD, the requested interrupt byte and CB on the stack, calls that stack stub far,
and marshals AX/BX/CX/DX/SI/DI plus flags through a register structure. INT25/26
use two INCSP bytes before RETF to discard the extra flags word. This dynamic
stub explains why literalINT13 searches missed the application gateway.
7114 also handles segment-register inputs/outputs;5D72 supplies interrupt13h.

Direct Ghidra12.2 attempts at7040,7114 and5A1F all exported pseudocode. Exact
commands, source/code/export hashes and limitations are retained in
`build/pcdos-diskutils-analysis/fdisk/disk-gateway/manifest.json`. CS0F90 is the
saved unpacked segment; DS183D is statically established by startupSS->DS,
not a new runtime capture. Normalized1000 targets add0700 for actual
CS-relative offsets. Stack-generated code limits automatic call resolution.
5A1F fills a512-byte buffer withF6 and issues BIOS verify04 and write03 with
bounded retries through those gateways. It is not yet established as the MBR
partition-edit path. No FDISK implementation or full decompilation is claimed.
Next measure unmodified/STATUS on disposable layouts and trace sector-read/MBR
editing callers before writing the original partition utility.


### Unmodified FDISK/STATUS and original reporting prototype

`research/probes/fdiskstatus.py` executes the supplied utility with/STATUS on
no fixed disk, empty50/16/63 media, and a24MiB primary FAT16 partition starting
atLBA63. The parent launcher captures immediateAH4D status and25x80 VGA text
before saving the result. All three exit0; all attached disk bytes and original
runtime/utility bytes remain unchanged. Empty media reports24MiB/free24/usage0;
primary media reports24MiB/free0/usage100 andC:24. Raw text/status and exact
QEMU commands/hashes are retained in `build/fdisk-status-reference/`.

Before original source work, direct Ghidra attempts at5C94 and5CE6 completed
under `fdisk/disk-read/`, supplementing the earlier gateway exports.5CE6 prepares
BIOS02/AL1 CHS andES-buffer register structures, encodes high cylinder bits and
uses the7114 segment-aware dynamic interrupt gateway. These are static saved-
artifact findings with commands/hashes retained, not new runtime disk traces.

The new original `src/utils/fdisk.c` builds asFDISK.EXE using the supplied
Watcom compiler (`buildformatutility.py --utility fdisk`). Its initial/STATUS
path queries BIOS08 capacity, reads MBR sector0 with BIOS02 and bounded retries,
reports whole-MiB usage and raw primary entries, and never issues writes. It is
partial: no partition editing, EBR/logical reporting, EDD/large-disk geometry,
full allocation rounding, DOS-letter mapping or exact vendor console behavior.
The prototype help states its read-only scope; this is not the full FDISK clone.

`fdiskstatus.py --clone` checks the same three layouts under both supplied PC DOS
and current mainGPL-DOS. All six runs exit0 with the expected24/24/0 or24/0/100
summary, or no-disk message, and exact primary start63/type06/count49152.
Complete hard-disk bytes remain unchanged. Reports/VGA text/results are retained
in `build/fdisk-status-clone/`. Build/source hashes are in
`build/fdisk-prototype/manifest.json`. No full text-equivalence claim is made.
The prototype is not yet packaged on diagnostic/setup images. Editing remains
required for the first milestone, alongside the still-partial FORMAT utility.


### Logical-partition status and physical versus reported capacity

Two further unmodified/STATUS runs cover type05 extended-only and mixed primary/
extended layouts. PC DOS prints logical DOS drives and exits0 without any disk
changes. Raw screen/status/QEMU records are in
`build/fdisk-status-reference-extended/`. Existing fixtures encode first-logical
starts1071/51471 for extended-only and100863/151263 for mixed media.

The original status reader now has a bounded EBR walker: data starts relative
to the current EBR, links relative to the container,128 visited-LBA cap, cycle
and extent checks, signature checks and preserved primary entries across sector
reads. It reports raw logical entries; DOS letter assignment/text equivalence
and editing remain unimplemented. Sector reads remain legacy CHS, with explicit
1023-cylinder limits; this is not large-disk EDD transfer support.

The initial EBR build failed: BIOS08 usable-cylinder capacity rejected a valid
container reaching the physical end. That source/binary/capture is preserved.
V2 separates reporting geometry from EDD48 physical-sector bounds when available,
using the existing geometry bound as fallback. It also uses nearest-MiB rounding.
The original58D2,6949 and697C Ghidra attempts completed under `fdisk/capacity/`;
697C assembly adds1024 sectors then shifts11, confirming the rounding before
claiming it. The extra reserved-cylinder distinction is observed in this BIOS
environment; no universal controller-reservation rule is asserted.

`build/fdisk-ebr-v2-validation.json` consolidates18 original-prototype cases:
six basic, four extended, four cyclic-link and four out-of-container-link runs
across PC DOS and mainGPL-DOS. Valid reports include the exact logical start
sectors above; malformed clone cases return4 with a diagnostic. Every attached
hard-disk byte and source runtime remains unchanged. These malformed tests do
not establish vendor diagnostic equivalence. Binary/source hashes reside in
`build/fdisk-ebr-prototype-v2/manifest.json`; utility16594 bytes. Full compatibility,
editing, DOS letter mapping, large disks and diagnostic packaging remain open.


### FDISK sector-write helper recovered

Direct Ghidra12.2 decompilation of saved CS0F90:598B succeeded; command,
log, pseudocode, disassembly and hashes are retained in
`build/pcdos-diskutils-analysis/fdisk/partition-write/manifest.json`.
Raw instructions set BIOS AH=03, AL=01, head=0, sector=1; encode the
first argument as cylinder including CL high bits, select drive80h plus
the second argument, and pass DS183D:85DC through the segment-aware
5D72 gateway. The returned carry bit chooses AL=1 success or error
reporting followed by AL=0. No retry loop appears inside this helper.
This is static evidence, not a runtime write capture. It can address
cylinder-zero MBR and cylinder-aligned EBR locations; actual callers and
partition-table assembly remain to be traced. Bounded raw near-call
search found candidates at01F2,60A1,6390; instruction reachability is not
yet established for all three.

Corrected the earlier FDISK normalized-address note: displayed1000
relative offsets **add**0700h to obtain CS0F90-relative offsets. For
example displayed1000:5672 and actual0F90:5D72 have identical linear
address15672h. The previously stated subtraction was incorrect.


### Partition serialization and interactive menu capture

Direct saved-runtime Ghidra exports at0F90:5F49,60AC,5D8A are retained in
`build/pcdos-diskutils-analysis/fdisk/partition-assembly/manifest.json`.
5F49 zeroes the512-byte workspace, then copies the saved512-byte sector
from DS:(00B8+disk*0200). It iterates four46-byte records at
DS:(8014+(disk*4+slot)*002E), guarded by byte8027 in each record.
It serializes16-byte entries at879A+slot*16 (85DC+446): active/head,
packed start CHS, type/head/packed end CHS, little-endian start and
length. Signature87DA/87DB becomes55/AA;598B is called with cylinder0.
This preserves the saved bootstrap and any entries whose guard is clear;
what clears/deletes the saved entries must be established separately.

60AC constructs zero-initialized EBR sectors, with logical data at the
first entry and a type05 next link in the second entry. Its arithmetic
and special logical-index23 case still need independent runtime checking.
5D8A is a commit coordinator, **not a read parser**: it scans valid disks,
checks per-record change markers, invokes5F49 and60AC, and can emit a
special leading EBR. Ghidra aliases overlapping globals and arithmetic
helpers poorly; these claims are limited to verified instruction flow.

New `research/probes/fdiskmenus.py` boots the supplied program on a
separate disposable IDE image and saves raw VGA cells, decoded screens,
QEMU configuration, source hashes and whole-disk before/after hashes.
`build/fdisk-menu-reference/manifest.json` captures main/create/active/
delete/display menus. The initial24MiB FAT16 partition is already active;
the active menu says the only startable partition is already active.
All menu navigation leaves the full disk byte-for-byte unchanged and
preserves supplied source media. Capture timestamps use fixed settling
delays after keys; screenshots establish displayed state, not full
interactive timing or complete edit compatibility.


### Measured active-partition commit

`build/fdisk-active-reference-timing/validation.json` verifies the supplied
FDISK against a24MiB single-primary FAT16 fixture with its active flag
cleared. Keys2,Enter,1,Enter select partition1; Esc returns to the main
menu and a second Esc commits and displays the restart request.
Whole-disk hashes captured after each key remain equal to the inactive
fixture through return to the main menu. Only the final Esc changes the
disk. The complete resulting image hash equals an independently rebuilt
expected fixture with **only byte446 changed00->80**; changed-byte count
is1. Supplied utility and boot media remain unchanged. An earlier capture
is preserved in `build/fdisk-active-reference/` without per-key disk hashes.
Raw candidate active-record stores (MOV byte[BX+8014],80) occur at1FBF
and53CB; these candidate functions still need decompilation and mapping
to the observed selection path before implementing clone editing.


### Original interactive active-partition prototype

Before implementation, direct Ghidra12.2 attempts at1D1A and5368 succeeded;
commands, logs, pseudocode, assembly and hashes are retained in
`build/pcdos-diskutils-analysis/fdisk/active-selection/manifest.json`.
1D1A is the active menu handler: it rejects types00/05/FF as selection
candidates, clears existing80h active fields while marking affected
records dirty, sets the chosen field80h, and sets the pending-change
indicator.5368 is a creation helper and is not the interactive handler.
Displayed partition numbering uses an internal ordering table; the clone
currently displays raw slots and does not yet reproduce that ordering.

Original `src/utils/fdisk.c` now has an initial interactive path for disk1.
It stages a complete MBR copy in memory, supports Esc cancellation and
already-active reporting, commits on main-menu exit, checks for an
unexpected disk change before writing, and reads back to verify the write.
The implementation uses its own BIOS calls and data structures. It does
not include recovered vendor code. It returns to DOS with a restart
instruction after commit; the supplied program instead waits and restarts.
Create/delete, drive selection, exact screen layout, sorted partition
numbers, full error/retry semantics and additional disk layouts remain open.

`build/fdisk-active-prototype/FDISK.EXE` is18774bytes. The binary is not
packaged. `research/probes/fdiskactivevalidate.py` verifies6 interactive
cases across PC DOS and current main GPL-DOS: activation matches the
vendor's complete disk hash and every per-key commit hash; cancellation
and already-active selection leave all disk bytes unchanged.10 basic and
extended reporting cases also pass. Results are retained in
`build/fdisk-active-validation.json`. These single-primary tests do not
establish multi-primary selection or other menu compatibility.

The first GPL-DOS menu capture failed because the probe searched for a
trailing space after a screen line it had trimmed. No utility was launched.
The failed directory `build/fdisk-active-clone-gpldos/` is preserved;
fixing prompt detection yielded the successful separate-v2 capture.


### Primary creation/deletion observations and recovered deletion path

`build/fdisk-delete-prompts-reference/`, `fdisk-delete-label-reference/`
and `fdisk-delete-confirm-reference/` capture the supplied program's
primary deletion prompts: partition number (default1), volume label
(blank in this fixture), and Y/N (defaultN). All three incomplete
interactions leave the full disk unchanged. The completed Y-confirmed
sequence in `build/fdisk-delete-primary-reference/validation.json`
changes only MBR sector0, clearing exactly the selected16-byte entry;
bootstrap, signature, other entries and every data sector are unchanged.
Per-key hashes establish that writing is deferred to main-menu exit.
This is a single-primary FAT16 fixture, not a complete deletion oracle.

Direct decompilation of delete dispatch0564 retained a real limitation:
Ghidra normalized low branch/call targets through0000 and truncated
several paths as bad instructions. Its output and warning remain in
`build/pcdos-diskutils-analysis/fdisk/delete-dispatch/`. Raw near-call
bytes identify0755 as the primary handler. A separate static import
shifted CS0F90->1000 and analystDS183D->18AD (+0700 bytes, unchanged
input bytes) avoids that normalization underflow. This is an analysis
coordinate change, not a new runtime capture. Successful0755 and57D8
exports are in `fdisk/delete-primary/manifest.json`.
0755 accepts primary types01/04/06, obtains and compares the label,
requests Y/N, calls57D8 and marks global pending changes.57D8 clears
all serialized partition fields and label/derived fields in the46-byte
record and sets its dirty flag. These recovered listings remain research
material; the clone's deletion implementation is still outstanding.

`build/fdisk-create-prompts-reference/` shows that merely reaching the
maximum-size Y/N prompt changes the empty test disk (3584 bytes), while
the MBR remains all zero. Thus creation investigation itself has media
preparation writes before partition confirmation. Complete default-Y
creation in `build/fdisk-create-max-reference-v2/validation.json`
produces an active type04 partition, start63/count49329, endCHS48/15/63,
and55AA MBR signature on physical50/16/63 geometry. Changed sectors are
0,63,126,189,252,315,378,441. Their preparation contents and all timing
boundaries need further capture before reproducing this path. The
record's49329sectors equal49*16*63-63, reserving the final physical
cylinder in this observed BIOS configuration.

An earlier max-creation capture attempted keys beyond the restart screen
and lost its QMP pipe when QEMU exited under-no-reboot; its screenshots
are retained in `build/fdisk-create-max-reference/`. The improved probe
records terminal QEMU state after a key and preserves the final disk
manifest. It now records changed sector indices and key settling delays.


### Original primary deletion prototype and labelled-volume comparison

After inspecting the saved0755/57D8 decompilation, the original clone now
implements disk1 primary DOS deletion for types01/04/06. It reads the
FAT12/16 root label, accepts a matching input label, defaults confirmation
toNo, allows Esc, and stages clearing the16-byte entry until main-menu
exit. Failed BPB/root reads do not silently become a blank volume label.
The existing MBR change check and readback verification cover the commit.
The root-label parser and BIOS input loops are original implementation.
This does not implement extended/logical/non-DOS deletion, vendor sorted
partition numbering, or the full set of vendor drive restrictions.

`build/fdisk-delete-prototype/FDISK.EXE` is20548bytes. It passes8 deletion
cases and10 reporting regressions, retained in
`build/fdisk-delete-validation.json`; rerun the capture verifier with
`python3 research/probes/fdiskdeletevalidate.py`. Confirmed deletion of
blank andABC-labelled primary FAT16 volumes under both PC DOS and GPL-DOS
matches the supplied FDISK's **complete disk hash and each per-key disk
hash**, not just its partition-table bytes. Only the selected entry is
cleared on exit. Wrong-label and defaultNo tests leave the full disk
unchanged under both runtimes. The labelled oracle is retained in
`build/fdisk-delete-edge-label-reference/`. Exact prompts, restart behavior,
additional labels/characters, malformed filesystems, multiple primaries,
and write failures remain incomplete or untested. The binary is isolated,
not part of the generated diagnostic/setup images yet.

The menu capture probe can now install an explicit root-directory volume
label into the disposable fixture. An initial edge run hit an existing
output-directory name before launching QEMU; its failure is preserved in
`build/fdisk-delete-edges.log`. Distinct edge directories succeeded.


### Creation preparation, maximum commit and allocation recovered

`build/fdisk-create-preparation-reference/validation.json` now proves
that entering primary creation then cancelling writes exactly seven
512-byte sectors (63,126,189,252,315,378,441), each filled entirelyF6h.
The MBR stays zero and the full image hash equals an independently
constructed zero image with exactly those seven writes. Preparation
persists after both Esc returns. The probe now saves before/after bytes
for every changed sector, permitting content checks beyond changed counts.

Successful direct decompilation at original0F90:11C6 and1311 identifies
the creation dispatch and primary handler; retained exports/hashes are
`fdisk/create-dispatch/manifest.json` and `fdisk/create-primary/manifest.json`
beneath `build/pcdos-diskutils-analysis/`. As with the prior low-offset
recovery, static coordinates are shifted0700bytes to CS1000/DS18AD;
input binary bytes are unchanged.1311 calls allocation4688 before the
maximum-size question. DefaultYes calls record constructor5368 with
active80 on disk0; on exactly one detected disk it invokes commit5D8A
and restart2CEF immediately. **Maximum creation therefore does not defer
its commit until menu exit**, unlike the measured active/deletion paths.
The earlier sequence's later Esc was merely a restart-screen key.

Additional successful exports at4688 and1537 are retained in
`fdisk/create-allocation/manifest.json`.4688 constructs up to five
cylinder gaps from ordered primary records, chooses the largest gap,
and calls preparation5A1F; failed initial cylinders shrink/advance the
gap and cause reselection. It also contains a2048MiB cap.1537 handles
explicit sizes and percentages, calling685A or6A40 for conversions,
then5368 with inactive status. Conversion rounding, gap ordering,
limits and failures still need focused verification before implementation.
`build/fdisk-create-size-prompts-reference/` captures the defaultNo size
prompt; its changed preparation sectors are preserved, no partition claim.

Existing5A1F pseudocode and assembly explain the seven writes: for this
49329-sector gap, integer(49329+992)/1026=49, then2*49+283=381sectors,
rounded up to7tracks of63sectors. Each track is BIOS-verified and only
its first sector receives theF6 buffer; the first-cylinder head starts1.
The routine retries verify/write up to3 times and can advance cylinders
on failure. This arithmetic is checked for this fixture only; smaller
gap constants and other geometries remain to be measured. No recovered
vendor code has been placed in implementation source.


### Original primary creation and bootstrap prototype

Before implementation, saved recovered allocation/constructor listings were
inspected and additional direct Ghidra exports at685A and6A40 succeeded.
`build/pcdos-diskutils-analysis/fdisk/create-size-conversion/manifest.json`
retains commands, tool output and hashes.685A contains a special32MiB
conversion using65535sectors and otherwise rounds up to tracks/cylinders;
6A40 rounds disk-cylinder-count*percentage/100 upward. These are static
findings; only the measured10MiB/50percent cases below are runtime-checked.

The original clone now selects a largest cylinder gap, performs bounded
verify/F6 preparation, creates a primary entry with CHS and little-endian
sector fields, handles maximum/MiB/percent sizes, and commits maximum
creation immediately on a single disk. Explicit sizes create inactive
entries and defer the MBR write until exit. Existing primary DOS entries
are rejected. No recovered vendor code is compiled into the implementation.
`src/utils/mbr.s` and `mbr.ld` are a new original512-byte CHS bootstrap:
it relocates from7C00 to0600, selects exactly one80h active entry, reads
and validates its boot sector with bounded retries, then enters0000:7C00
with DL and DS:SI pointing to the selected partition. Invalid active flags,
missing/duplicate active entries or bad boot signatures stop with a message.

The utility builder now assembles this bootstrap and embeds a generated
header only for FDISK. `build/fdisk-create-prototype-v2/FDISK.EXE` is23488
bytes; its manifest hashes include both MBR sources and the standalone
MBR artifact. The first23456-byte build was kept, but an untested staging
bug was found before runtime testing: installing the bootstrap before
confirmation would have changed the MBR on cancellation. V2 delays that
installation until an entry is actually created. The current source and
snapshot match the tested-v2 build manifest.

`build/fdisk-create-validation.json` verifies10 creation cases across
PC DOS/current main GPL-DOS and10 reporting regressions. Maximum creation
matches active type04, start63/count49329. Explicit10MiB matches inactive
type01, start63/count21105;50percent matches inactive type01, start63/
count25137. All remaining disk bytes match the supplied captures after
substituting only the independently written bootstrap. Per-key hashes
before commit establish matching write timing. Cancellation matches the
supplied complete image, including persistent F6 preparation but unchanged
MBR; existing-primary rejection leaves the whole image unchanged.
`research/probes/fdiskcreatevalidate.py` reproduces these comparisons.

`build/mbr-boot-validation/validation.json` separately verifies4 QEMU IDE
boot cases: active partition handoff with DL80, DS0 and SI07BE; no active
entry; two active entries; missing partition boot signature. The test
partition is original assembled code, and all four disks remain unchanged.
This checks loader behavior rather than requiring vendor bootstrap bytes.

Limits: tested creation geometry is physical50/16/63 with BIOS usable49
cylinders. Additional gap layouts/geometries, fault recovery, limits and
rounding boundaries, multiple disks, extended/logical creation, full
number ordering and restart/menu compatibility remain incomplete. Clone
commit still returns to DOS with a restart instruction. The utility and
its bootstrap are isolated and are not yet packaged into diagnostic/setup
images. The new creation code does not establish complete FDISK support.


### Additional creation geometry and extended-container evidence

The existing creation binary passed4 more cases on physical20/100-cylinder
16-head/63-sector disks across PC DOS and GPL-DOS. Supplied maximum-size
oracles produce type01 with5 preparation writes for20cyl and type06 with8
preparation writes for100cyl; partition entries, every preparation sector,
whole-disk bytes after substituting only the original bootstrap, and write
timing match. Captures are `build/fdisk-create-geometry-*`; verifier
`research/probes/fdiskgeometryvalidate.py` writes
`build/fdisk-create-geometry-validation.json`. These test additional sizes,
not head-count/SPT changes, failure recovery or arbitrary gap layouts.

Successful saved-runtime decompilation at1770 (extended creation) and19F6
(logical creation) is retained in
`build/pcdos-diskutils-analysis/fdisk/create-extended-logical/manifest.json`.
1770 requires a primary DOS partition on disk0, rejects an existing type05
container, calls4688 with type05, accepts MiB/percentage sizes, constructs
an inactive type05 record, and invokes19F6 after the user continues.
19F6 contains the logical-drive creation loop; its lower allocation and
constructor helpers still need focused recovery and runtime comparison.
Static analyst coordinates are CS1000/DS18AD (+0700bytes), not a new run.

`build/fdisk-extended-create-prompts-reference/` verifies that attempting
extended creation on an empty disk is rejected without any disk write.
The new fixture padding option preserves the existing24MiB FAT16 primary
and appends free cylinders. A first attempt to request a10MiB FAT fixture
failed because mkvol.blank only supports24MiB FAT16; it launched no QEMU,
and its empty output directory is retained. The unsupported option was
removed; `build/fdisk-extended-size-reference-v2/` uses a100-cylinder disk.

`build/fdisk-extended-container-reference/` accepts the default25MiB
container and cancels logical setup. The supplied result preserves the
primary(start63/count49152), adds inactive type05(start49392/count50400),
and changes sectors0 and49392,49455,49518,49581,49644,49707,49770,49833.
The prospective EBR sector49392 remains **allF6, including its signature**
when no logical drive is defined. It must not be assumed to be an empty
valid55AA EBR. This is observed vendor behavior; how /STATUS and subsequent
runs handle this uninitialized container remains to be measured. The
current clone's strict logical-reporting parser may need adjustment only
once supported by that further evidence. No extended implementation is
claimed yet.


`build/fdisk-extended-logical-reference/validation.json` records accepting
that container's default logical size. The MBR entry is unchanged from
container-only creation. Sector49392 becomes a valid zero-bootstrap EBR:
first entry inactive type04, relative start63/count50337, startCHS49/1/1,
endCHS98/15/63; other entries zero and55AA signature. The logical absolute
start is49455. Type04 is used even though the absolute extent exceeds
65535sectors, so primary absolute-end type selection cannot be reused
blindly for logical records. The other seven prepared sectors remain
entirelyF6, including the logical volume's first sector. Validators for
both new extended captures also prove unchanged primary/bootstrap and
precise preparation-sector contents. Further calls after reopening and
additional logical allocation/link cases remain outstanding.


### Original extended-container creation prototype

Saved decompilation at1770/4688/5368 was inspected before extending the
original implementation. Additional successful direct Ghidra exports at
4AFF (logical gap allocation) and5622 (logical record constructor) are in
`build/pcdos-diskutils-analysis/fdisk/logical-allocation/manifest.json`.
4AFF builds gaps inside the extended cylinder range and calls5A1F with
parameter05, selecting the logical preparation path.5622 stores start
head1/sector1, relative offsetSPT and length(cylinders*heads*SPT-SPT),
chooses type01/04/06 from that relative length, and marks its record dirty.
Its type04 case includes length65536; this differs from the primary
absolute-end type test. These are static recovered findings; boundary
values and linked-chain construction still require runtime comparison.

The original utility now supports initial disk1 extended-container
creation: it requires a primary DOS partition, rejects an existing type05
container, allocates a cylinder gap, prepares media, accepts a MiB or
percentage size, stages an inactive type05 primary entry and commits on
main-menu exit. The logical-drive transition explicitly reports that
creation is unfinished. It leaves the prepared first sectorF6 when no
logical drive is defined, matching the observed supplied container state.
The new path reuses original implementation code, not recovered code.

`build/fdisk-extended-prototype/FDISK.EXE` is23852bytes and remains
isolated. `build/fdisk-extended-validation.json` verifies8 cases across
PC DOS and current main GPL-DOS: default container creation matches the
supplied **complete disk hash and per-key commit hashes**; cancellation
matches the supplied persistent preparation with unchanged MBR; missing
primary rejection changes no bytes; original maximum primary creation
still matches its prior validated disk.10 basic/extended reporting cases
also pass. `research/probes/fdiskextendedvalidate.py` checks these captures.
This does not prove other extended gaps/sizes, repeated sessions, logical
creation or the handling of a reopened allF6 initial EBR in /STATUS.

Diagnostic/setup packaging and full kernel media integration remain
unfinished. The current source snapshot and its hash match the tested
build manifest; prior creation/deletion binaries remain retained.


### Original new logical-chain creation and reopened reporting

The saved4AFF/5622/60AC decompilations were inspected before implementation.
A new supplied capture `build/fdisk-logical-two-reference/` accepts10MiB
for the first logical drive and the remaining default size for the second.
EBR49392 contains relative data start63/count21105 and type05 next link
relative21168/count29232. EBR70560 contains relative data start63/count29169,
with no next link. Both data entries are type01; both EBRs have zero
bootstrap and55AA. The absolute logical starts are49455 and70623.
These observations establish both EBR-relative data and container-relative
links rather than relying on assumed generic partition behavior.

Original `src/utils/fdisk.c` now supports initial logical creation in a
new or uninitialized aligned extended container. It prepares each selected
range, accepts MiB or percentage input, stages up to23 logical records,
constructs EBR data/link entries, checks original EBR sectors before commit,
and writes/reads back each staged EBR. Active entry flags remain zero and
type selection uses relative logical length. The source is independently
written; recovered listings remain research material. Existing nonempty
chains are explicitly refused for editing until they can be imported
fully. The initial implementation allocates consecutively, without hole
selection, and does not yet reproduce all failure recovery or size limits.

`build/fdisk-logical-prototype/FDISK.EXE` is26120bytes and remains isolated.
`build/fdisk-logical-validation.json` verifies6 creation/cancellation cases:
one logical drive, two linked drives and cancelled logical setup under
PC DOS and current main GPL-DOS match the supplied **entire disk hashes
and every per-key disk hash**. It independently checks EBR entry offsets,
lengths, link fields, signatures and empty trailing entries.
`research/probes/fdisklogicalvalidate.py` repeats the retained comparisons.

The custom-image option added to `research/probes/fdiskstatus.py` permits
fresh-boot investigation of the exact saved results. Disks reconstructed
from captured changed sectors are hash-checked against the creation
artifacts before reopening. `build/fdisk-logical-reopen/` retains those
images, supplied /STATUS captures, and clone /STATUS on both runtimes:
6 fresh boots return0, report the expected one/two logical extents in
the clone, and leave the full disks unchanged.10 existing basic/extended
reporting regressions also pass. This is persistence evidence for the new
valid chains, not evidence for editing reopened chains or treating the
allF6 no-logical container as valid in /STATUS.

Outstanding: import/update existing chains, logical-hole allocation,
remaining deletion paths, additional disk classes/counts and limits,
unsupported/malformed layouts and failure recovery. A signature guard
for the interactive logical entry path and avoiding a redundant MBR write
on logical-only commits should be addressed before broader editing tests.
Logical creation currently verifies EBR snapshots after the MBR write;
this does not provide atomic multi-sector commit. Full diagnostic/kernel
integration and all-program scope remain open.


### Logical entry/commit checks and reopened uninitialized containers

Original implementation changes in `build/fdisk-logical-commit-v2/`:
logical creation now requires55AA on the pending MBR; all staged EBR
snapshots are checked **before** any partition-table write; an unchanged
MBR is skipped for logical-only edits. The recovered5D8A dirty-record
commit flow supplies the basis for avoiding an unrelated MBR write.
These checks do not make the multi-sector commit atomic, and later write
failures can still leave a partial result. This resolves the signature,
preflight order and redundant-MBR items recorded above.

`build/fdisk-logical-commit-v2-validation.json` passes10 logical commit
cases across PC DOS/current main GPL-DOS plus10 reporting regressions.
New one/two-drive creation retains exact supplied whole-disk/per-key
hash matches. Reopening the allF6 container and creating its first logical
drive also matches the supplied result and timing; the new supplied
capture is `build/fdisk-f6-reopen-logical-reference/`.

Invalid-MBR-signature cases change no disk bytes. A new probe-only
injection changes the first EBR byteF6->F7 after logical input but before
commit. Both runtimes detect the changed sector, leave the original MBR
unchanged, and preserve the externally changed/prepared media without
writing an EBR. Per-step disk hashes show no later disk mutation. This is
one controlled stale-sector experiment, not a general concurrency proof.
`research/probes/fdiskcommitvalidate.py` verifies these retained results;
`fdiskmenus.py` records explicit injection sector and key index. Source
utility/media and input hard-image bytes remain unchanged; only the
private QEMU disk is mutated. The original26120-byte build remains saved;
the tested current binary is26294bytes with matching source/hash snapshot.

`build/fdisk-f6-status-reference/` freshly runs supplied /STATUS on the
same allF6 container. It returns0, reports49MiB/free0/usage100 and only
primary C:24MiB, without treating its invalid initial EBR as a fatal error.
The clone's strict /STATUS handling is still a known mismatch, to fix
from this evidence rather than from assumption. Before modifying that
parser, direct saved-runtime decompilation was attempted at2195 and2865;
both succeeded, with retained commands, pseudocode/assembly and hashes in
`build/pcdos-diskutils-analysis/fdisk/partition-read/manifest.json`.
2865 imports logical records only inside a55AA-signature guard and
otherwise returns; no logical record is created for this F6 sector.
Bounds/cycle handling and arbitrary malformed signatures still need
separate observations; this single F6 case does not justify broadly
accepting every malformed EBR. No new recovered vendor code is used in
implementation source.


### Unsigned EBR reporting matched beyond the F6 pattern

The saved2195/2865 reader decompilations were inspected before the change.
2195 calls2865 to import signed logical records, then scans raw EBR entries
for a type05 next link outside that signature guard. Therefore an unsigned
EBR does not necessarily terminate traversal. Additional supplied runtime
observations in `build/fdisk-signature-oracles/` confirm this behavior:
zero initial sector, F7 followed byF6, and a missing signature on a single
drive all return0 with no logical drives. With two logical drives, clearing
the first EBR signature reports only the second drive (14MiB); clearing
the second signature reports only the first (10MiB). All source images and
full disposable disks stay unchanged during /STATUS captures.

The initial F6-only development fix and its24 reporting captures are kept
in `build/fdisk-f6-status-prototype/` and `build/fdisk-f6-status-*`.
The broader observed behavior is implemented in the current original
`build/fdisk-ebr-signature-prototype/FDISK.EXE` (26372bytes): it imports
logical data only when the EBR has55AA, scans the four raw slots for the
next type05 link, follows that link within existing bounds/cycle limits,
and numbers only imported logical drives. No vendor code is compiled in.
The help text now describes the implemented creation/deletion subsets.

`build/fdisk-ebr-signature-validation.json` passes34 reporting cases
under PC DOS/current main GPL-DOS: F6/zero/F7 initial containers; one
unsigned EBR; either unsigned EBR in a two-drive chain; basic layouts;
valid extended layouts; cycles; outside-container links; and fresh saved
one/two-drive chains. The source /STATUS exits and reported surviving
volumes are compared against the new cases, clone extents and numbering
are checked directly, and every full disk remains unchanged. The cycle
and bounds cases still return4; these bounded safeguards are not a claim
that the vendor reports identical errors on malformed media.
`research/probes/fdisksignaturevalidate.py` verifies all retained results.

This resolves the measured F6 /STATUS mismatch and the immediately
related unsigned-record/link behavior. The utility remains isolated;
existing nonempty chain editing, arbitrary EBR slot/data arrangements,
CHS-versus-LBA discrepancies, remaining deletion operations, and full
utility compatibility remain open. Diagnostic/kernel integration and the
complete all-program reverse-engineering scope are still unfinished.


### Original empty extended-container deletion

Before implementation, raw dispatch call at06B5 identified09FD. Successful
saved-runtime Ghidra decompilation of09FD and its logical-presence helper
50ED is retained in `build/pcdos-diskutils-analysis/fdisk/delete-extended/`.
09FD refuses deletion if50ED finds any nonzero type in the drive's23
logical records. Otherwise it asks Y/N(defaultNo), clears type05 primary
records via57D8 and marks pending changes. These static analyst exports
use relocatedCS1000/DS18AD coordinates; original artifact bytes are unchanged.

`build/fdisk-delete-extended-*-reference/` captures empty-container Yes,
defaultNo and populated-container refusal on the supplied program.
Confirmed deletion changes only MBR sector0, clearing its second16-byte
entry on menu exit. Primary entry, bootstrap, signature and every EBR/
data sector remain unchanged. A container with logical drives is refused
before confirmation. These observations precede original implementation.

The clone now supports empty extended-container deletion with defaultNo,
confirmation, deferred entry clearing, and refusal when logical records
exist. Its bounded reader checks signed data records and raw next links;
unreadable/outside/cyclic inspection is refused without deleting entries.
Pending newly created logical records also prevent deletion. Logical-drive
and non-DOS deletion, broader malformed/multiple-container behavior and
full vendor compatibility are still incomplete.

`build/fdisk-delete-extended-validation.json` verifies8 deletion/regression
cases under PC DOS and integrated main GPL-DOS, plus10 reporting checks.
Yes/No/populated results match the supplied **whole-disk hashes and every
per-key hash**. Primary deletion still matches its saved supplied result.
`research/probes/fdiskextendeddeletevalidate.py` reruns the comparisons.
The isolated source/binary manifest and source snapshot are retained in
`build/fdisk-delete-extended-prototype/`; the tested binary is27348bytes.

Both `make diagnostic-test` and `make diagnostic-setup-test` pass with this
binary, including FORMAT persistence, FIND/FC copying/search, installed
FDISK execution and full installer protection/reboot checks. The diagnostic
kernel is unchanged from the85-command integration. The two source builds
performed by those targets yield identical diagnostic bytes, checked
against the archived prior build; current payload hashes match the setup
package. Complete DOS compatibility and both project milestones remain open.


### Original non-DOS primary partition deletion

Direct saved-runtime Ghidra attempts at0FE9 (handler) and4F9A (presence
predicate) both succeeded before implementation. Commands, logs, assembly,
pseudocode and hashes are retained in
`build/pcdos-diskutils-analysis/fdisk/delete-nondos/manifest.json`.
4F9A classifies any nonzero primary type except01/04/05/06 as non-DOS,
includingFF.0FE9 obtains a displayed partition number, rejects a DOS type,
asks defaultNo Y/N without a volume-label prompt, then invokes57D8 and
sets pending changes. The captured artifact is unmodified; static analyst
coordinates remain CS1000/DS18AD (+0700bytes from the saved real load).

`build/fdisk-nondos-*-reference/` supplies observations for type83, hidden
FAT type16, typeFF, defaultNo, a mixed DOS/non-DOS table, and a lone non-DOS
entry physically stored in MBR slot4. Successful deletion clears only the
selected16-byte entry upon main-menu exit; all boot/data/other-entry bytes
remain unchanged. Mixed selection of the DOS partition is refused. The
lone fourth-slot entry is displayed as partition1. Fixtures are retained
in `build/fdisk-nondos-fixtures/` and supplied media bytes are preserved.

The original clone now provides this path with classification, compact
nonempty-entry numbering, DOS-selection rejection, defaultNo confirmation
and deferred clearing through the existing commit checks. Its visible
ordering follows raw nonempty slots; arbitrary vendor sorting remains
incomplete. Primary, empty-extended and non-DOS deletion are implemented
subsets; logical-drive deletion and existing-chain editing remain open.
No vendor code has been placed in implementation source.

`build/fdisk-nondos-validation.json` verifies14 deletion cases across
PC DOS and integrated GPL-DOS, plus10 reporting regressions. Each direct
case matches supplied **whole-disk and per-key hashes**; explicit MBR
comparison checks that exactly the intended entry is cleared. This covers
slot1/slot2/slot4 selection, types83/16/FF, defaultNo and mixed DOS refusal.
`research/probes/fdisknondosvalidate.py` verifies retained captures. The
28156-byte binary and matching source snapshot are retained in
`build/fdisk-delete-nondos-prototype/`. Kernel bytes are unchanged from the
85-command tested main runtime. Broader slot order, additional disk classes,
invalid input UI, logical deletion and full PC DOS compatibility are unproven.

The updated `make diagnostic-test` and `make diagnostic-setup-test` both
pass, including installed FDISK reporting, formatting/persistence, FIND/FC
and installer protection checks. Current diagnostic/setup binaries match
the tested prototype; independent diagnostic and setup rebuilds reproduce
identical image bytes. Both package manifests and reproducibility reports
are updated; prior images and prototype binaries remain available.


### Logical-drive deletion handler and EBR topology recovered

Before implementation, direct Ghidra attempts at original0B2E and5854
succeeded; commands, logs, pseudocode, assembly and hashes are retained in
`build/pcdos-diskutils-analysis/fdisk/delete-logical/manifest.json`.
0B2E displays assigned logical-drive letters, obtains a letter and volume
label, asks Y/N(defaultNo), and marks selected letters for deletion. The
actual46-byte logical records are cleared with5854 when leaving that
selection loop; it then recomputes displayed letters.5854 zeroes serialized
fields, derived label/system/letter fields and sets the record dirty flag.
The saved60AC/5D8A commit paths rebuild links and can write a special empty
leading EBR when the first remaining drive starts beyond the container base.
These exports are static CS1000/DS18AD coordinates (+0700bytes), not new
runtime relocation or recovered implementation source.

`build/fdisk-logical-delete-reference-validation.json` verifies5 supplied
observations: first, middle, last, sole, and defaultNo. The two-drive source
image uses EBR49392 and70560; the additional three-drive source in
`build/fdisk-logical-three.img` uses EBR49392,70560,91728. It was rebuilt
from its captured sectors and checked against the supplied creation hash.
The underlying volumes are unformatted, reportUNKNOWN and accept a blank
label. Labelled logical volumes and alternate drive assignments remain to
be measured before claiming those cases.

Every confirmed deletion changes only sector49392 and leaves the full MBR,
container entry and all volume data unchanged. Removing the first of two
clears the leading EBR's data entry but retains its link to70560. Removing
the last clears that link and leaves the now-orphaned70560 EBR/data intact.
Removing the sole drive leaves a zero-bootstrap/zero-entry55AA EBR at49392.
Removing the middle of three copies the old70560 next-link descriptor into
49392: next relative42336/count8064, targeting91728 directly. The old middle
EBR remains untouched. No confirmation changes no disk bytes. Full expected
image hashes, not just entry bytes, establish all of these observations.

Per-key hashes show commits on Esc from **FDISK Options**, after the logical
selection/letter-change UI has finished. A first verifier assumed the final
captured key was always the commit, which failed on the sole-drive case:
it reaches the main menu one Esc earlier and the extra final key requests
restart. The verifier now locates the first actual disk-hash transition and
checks the immediately preceding screen is the main menu, rather than
ignoring this timing difference. Captures and the corrected verifier are
retained in `research/probes/fdisklogicaldeleteoracles.py` and the named
`build/fdisk-logical-delete-*-reference/` directories.

The clone still does not implement logical deletion. The next implementation
must import existing signed records with their original EBR locations,
retain an independent container-anchor snapshot, stage deletion markers,
link surviving records without erasing orphaned EBRs, and emit an empty
leading anchor when necessary. The current new-chain-only creation arrays
cannot simply compact/rebase records without violating this measured disk
layout. Multiple pending deletions, formatted labels, reordered records,
holes and other disk counts remain open, alongside the complete project scope.


### Initial logical deletion implementation; label mismatch retained

Original code now imports aligned existing EBR records with their original
sector snapshots, stores deletion markers, snapshots the container anchor
separately, skips removed records when constructing survivor links, leaves
orphaned EBRs/data alone, and emits an empty leading anchor when needed.
Logical-only changes avoid the MBR write, and No confirmation does not
commit imported records. Empty extended deletion accounts for pending
logical deletions. Existing-chain allocation remains refused until gap
handling is implemented; logical deletion is limited to the measured
single-disk aligned layouts and drive assignment.

The30746-byte binary and exact source snapshot are retained in
`build/fdisk-delete-logical-prototype/`. It matches supplied complete disk
and per-key hashes for first/middle/last/sole/No and multiple pending deletions
under both runtimes (12 cases). Six new-chain creation regressions and10
reporting cases pass. These results are recorded as **partial**, not a full
pass, in `build/fdisk-logical-delete-prototype-validation.json`.

A constructed formatted-label fixture exposes a real unresolved difference:
its FAT root containsDIAGVOL and the clone's direct root reader accepts it,
but supplied FDISK displays a blank label and refuses that input. Wrong-label
rejection is unchanged. Changing BPB hidden sectors to63 or0 still yields a
blank supplied label; those captures are retained. Exiting supplied FDISK
and running DIR D: reports a valid serial but no label. The native-label
helper6B38 was then decompiled successfully; its retained output shows DOS
FindFirst(AH4E,attribute08), not a raw root scan, followed by dot removal.
Commands, log/hashes and pseudocode are added to the logical-deletion manifest.
This difference must be resolved before packaging the new deletion feature.

`research/probes/formatlogicallabelreference.py` attempts supplied FORMAT
D: /Q /U /AUTOTEST /V:DIAGVOL on disposable hard copies to obtain an authentic
formatted fixture. Both the unformatted source and constructed BPB variant
return exit4, Invalid drive specification. Actual failure screens, raw exit
words, commands/environment metadata and resulting images are retained in
`build/native-logical-format-reference/` and
`build/native-logical-format-labelled-reference/`. These are observed failures,
not successful formatting, and source binaries/media are unchanged. The
fixture/DOS label-view discrepancy and native FORMAT drive validation need
further runtime tracing; no cause is assumed yet.

The tested packaged non-DOS deletion version remains current. The new
logical-delete prototype has not been packaged, and full compatibility,
labels, drive mapping, gaps and project milestones remain unfinished.


### Label mismatch localized to native/clone filesystem geometry

`research/probes/logicallabelview.py` records INT25 sector reads, AH32 DPBs,
and AH4E attribute08 FindFirst results on the exact constructed labelled
fixture under both runtimes. `build/logical-label-dos-view/` shows identical
C:/D: sector0/97 raw payloads and successful reads. The native D: DPB uses
50-sector FATs/root sector101/first data133, while GPL-DOS uses48-sector
FATs/root97/first data129 from the constructed BPB. Native FindFirst reports
no label; GPL-DOS returnsDIAGVOL. DPB field parsing respects the native
DOS4+ FAT-size word/root17 layout versus clone DOS3 FAT-size byte/root16.

A controlled dual-root tag confirms actual lookup behavior. DIAGVOL remains
at relative sector97; ALTROOT is added at relative101. Native FindFirst
returnsALTROOT, while GPL-DOS returnsDIAGVOL, with equal raw sector views
and unchanged full input disks. Exact result bytes and metadata are in
`build/logical-label-dual-root-view/`; the validation is
`build/logical-label-geometry-validation.json`. The deliberately dual-labelled
probe is a tracing fixture, not a suggested valid filesystem layout.

This rules out a raw disk-read discrepancy for these sectors and localizes
the mismatch to filesystem geometry/label namespace. The constructed BPB
has total49152sectors inside a50337-sector logical partition; native chosen
geometry is consistent with the larger extent, but the precise validation/
fallback condition is not yet established and must not be assumed. The
logical deletion prototype's raw BPB label scan also differs from recovered
6B38's DOS FindFirst route. Fixes need to preserve native/clone namespace
behavior rather than merely changing the label test's expected value.
The partial prototype is still not packaged. Both native FORMAT attempts
remain real exit4 failures; their reason is still unresolved.


### OEM/version control and guarded DOS label lookup

The previous geometry discrepancy now has an isolated trigger. Changing only
boot-sector OEM bytes3..10 from `GPLDOS  ` to `GPLDO5.0` (or `MSDOS5.0`)
makes native DOS accept the stored FAT48/root97 geometry and find DIAGVOL.
See `build/logical-bpb-oem-gpldo-view/` and
`build/logical-bpb-oem-msdos-view/`. Merely moving the total-sector value
between the short/long fields does not explain the mismatch. Saved BIO init
analysis at `build/pcdos-fixed-volume-init/` shows OEM/version checks at
1DAE..1DEC selecting copied BPB versus synthesized defaults. GPL-DOS does not
yet match that legacy-OEM fallback. This remains a kernel compatibility gap.
Native FORMAT attempts on the modern-OEM fixture still exit4; that separate
failure is unresolved and must not be attributed to OEM alone.

FDISK's recovered label helper6B38 uses DOS FindFirst with attribute08 and
`X:\\????????.???`, stripping the dot. Replacing the prototype raw-root scan
with this API fixes the native legacy-label disagreement, but the unguarded
v2 prototype triggers PC DOS INT24 on unformatted volumes. Earlier tentative
claims of passing those regressions were incorrect. The captures retain the
actual critical-error prompt and unchanged disks.

New decompilation `delete-logical/6bef/` identifies the missing guard:
INT21 AX440D/CX0867, BL=one-based drive, a two-byte zeroed access packet;
only a nonzero returned byte1 permits the label query. Helpers724E/71F0
are segment-register capture and INT21 wrapper. The value7C96 passed to them
is a data pointer; the attempted code decompilation of7C96 is invalid and
retained with that limitation in the analysis manifest.

Original implementation `build/fdisk-logical-access-guard/FDISK.EXE`
(30964bytes, SHA256 a08d33fe76b19ba948284613a1d71491260149fbda8968403d5a59e9a75936e7)
adds that access query before FindFirst. GPL-DOS currently lacks0867, so
only invalid-function error1 falls back to its existing FindFirst route.
This fallback is an implementation gap, not evidence of complete API parity.
`research/probes/fdisklogicalguardvalidate.py` replays first/last/sole/No/
middle/multiple deletion and modern correct/wrong labels on both runtimes,
plus legacy-label behavior on native DOS. All17 full-image and per-key commit
hash comparisons pass, with critical-error prompts explicitly checked absent.
Reports are `build/fdisk-logical-access-guard-{pcdos,gpldos}/validation.json`.
Legacy geometry parity on GPL-DOS is deliberately still unresolved, not
claimed covered by those17 cases. Existing-chain allocation, arbitrary drive
mapping/layouts, and broader FORMAT functionality remain open. This prototype
has not replaced the tested diagnostic/setup package.


### Volume-access kernel candidate and enforcement gap

Saved driver getter0226:1387 (`build/pcdos-volume-access-get-1387/`)
reads unit flag0200 at+23 and writes packet byte1 as the inverse. Setter139D
clears that bit for any nonzero packet byte1, sets it for zero; packet byte0
is not inspected in these handlers. The initially misattributed139D getter
export is retained with its corrected setter attribution.

`research/probes/volumeaccess.py` exercises default/A/B/C/D/Z getters with
packet special0/1 and D: setter values0/1/2/0. Native captures cover
unformatted, modern-OEM labelled, and legacy-OEM labelled fixtures. All
60 getter/setter packet, carry, critical-count and error-AX results match
original kernel candidate `build/candidates/volume-access-v1/`; successful AX
is incidental and not asserted equal (native values change with probe build).
Packet sentinels and complete source/hard-disk preservation are checked.
The first native harness attempt waited for the wrong shell marker despite
successful probe execution; its failure is retained and the v2 capture fixes
the marker. No failure is counted as a passing runtime observation.

The candidate adds original0867/0847 handlers and initializes fixed-volume
access from structural BPB validity. It also moves the384-byte CONFIG input
buffers to1000:F000..F17F, above the downward F000 stack and below first
MCB1FFF:0000, recovering room without relaxing the56KiB load limit. Candidate
kernel57038bytes leaves306bytes below that limit. Five CONFIG/CDS/DPB cases,
18 FILES comparisons, driver loading, primary boot and kernel-size checks
pass. An initial targeted check failed because its isolated reference-images
link was missing; that failure and the corrected run are retained separately.
All eight logical deletion/modern label replays also pass with the candidate
image, so the utility guard uses a supported query rather than its error1
fallback. Main kernel and packaged media are unchanged.

The candidate is deliberately not promoted: a subsequent native enforcement
probe demonstrates that setting access0 must prevent filesystem and absolute
reads. `build/volume-access-filesystem-reference-v2/` records AH36 returning
FFFF with one INT24 (DI7, AH1A), FindFirst returning18 with one INT24 (DI7,
AH1C), and INT25 returningAX7/CF1 withoutINT24. Access1 restores operation.
The v1 candidate still permits those operations; exact mismatches are retained
in `build/volume-access-filesystem-v1-comparison.json`. Thus the60 packet
comparisons prove state-query behavior only, not complete IOCTL semantics.
An objdump scan locates the driver's access check at0226:09A1, testing byte
unit+24 bit2 and returningAL7/CF1 through0986. A targeted decompilation of
worker098A is the next evidence for implementing enforcement. Legacy OEM
BPB namespace parity and broader disk utility coverage remain open.


### Disabled-volume enforcement candidate v2

The recovered read-worker guard has been exported successfully at
`build/pcdos-volume-access-read-098a/`. Candidate
`build/candidates/volume-access-v2/` adds an original access check before
cached filesystem selection and before INT25/26 operations. Inaccessible
metadata invokes the existing INT24 framework with unknown-medium code7;
raw absolute I/O returnsAX7/CF1 without a callback. The callback permits Retry
and uses the existing Fail/Abort normalization. Floppy flags are initialized
accessible in the binary so early boot filesystem access precedes fixed-disk
cache setup safely. No recovered implementation code is incorporated.

Expanded `volumeaccess.py --exercise` now includes absolute writes after the
read, retaining whole-disk equality even on enabled writes. Separate native
and candidate traces for Fail, Ignore, and one Retry then Fail match all96
requests, packet state, carry, specified errors and critical DI/AX. Successful
IOCTL/FindFirst/absolute AX is unspecified and is not asserted equal. Retry
causes two callbacks; Ignore is normalized to Fail for these metadata requests.
`volumeaccessvalidate.py` retains hash-linked reports
`build/volume-access-{fail,ignore,retry-once}-v2-validation.json`.

An additional experiment attempted to enable the volume via reentrant IOCTL
inside INT24. The native probe timed out without its completion marker,
whereas the candidate completed. This is not a parity success; the actual
failure is saved in `build/volume-access-retry-enable-reference/failure.json`.
Its cause remains unknown. Non-reentrant Retry-once supplies the supported
retry comparison instead.

All eight logical deletion/modern-label replays pass on v2. The primary
partition-rejection probe now installs/restores a Fail handler, allowing real
critical errors from malformed BPBs to return to the test, and adds a native
bad-BPB reference case. Its10 safety cases plus two reference cases pass on
both current main and v2; expectations were not relaxed. This source change
is separate from the previously archived85-command regression run.

Candidate kernel57134bytes remains210bytes below the unchanged56KiB limit.
Ten startup/filesystem checks are running against frozen v2 sources with
hash-tracked inputs and retained log/report. Full regression and promotion
have not happened. OEM/version BPB fallback, legacy label namespace parity,
broader enforcement contexts and cached/open-handle access coverage remain
incomplete; the tested main kernel and floppy packages stay unchanged.


The v2 targeted run is now terminal and passed all10 selected checks:
kernelimits, configstate, configfiles, primaryboot, logicalparts, logicalwrites,
logicalbad, diskinfo, allocinfo and writes. Frozen inputs stayed identical;
`build/candidates/volume-access-v2/build/targeted-validation.json` links the
verified log hash and records every command/return code. Session2089 is terminal,
not a pending job. This is a selected regression, not the complete85-command
suite. The candidate remains unpromoted pending remaining compatibility work.


### Legacy BPB geometry and namespace candidates v3 through v6

Existing fixed-volume init1C34 and OEM helper1FAD decompilations were reviewed
before implementation. The original version checks distinguish a copied BPB
from synthesized geometry even after structural boot-sector validation passes.
An original version classifier now makes that distinction. This is targeted
reconstruction; helper1FAD's legacy total/hidden overflow correction and other
extended-BPB cases remain incomplete, not claimed implemented.

New `fixedbpbview.py` retains eight0860 queries (C/D, special0/1, incoming carry
clear/set), packet sentinels, critical counts and hashes. Initial v3 captures
actually fail, exposing logical hidden-sector normalization: native returns63,
while the clone returned absolute49455. The wrong absolute value also selected
a long total instead of native short50337 in synthesized geometry. Existing
init1CE3..1CFC stores relative partition starts/sizes, and the getter exposes
unit BPBs. The clone now records logical hidden offsets independently of
absolute BIOS I/O bases, uses those offsets for BPB synthesis and query output,
and leaves physical I/O addressing unchanged. V4's16 BPB comparisons pass.

The filesystem now calculates FAT16 root/data/cluster geometry from BPB fields
rather than assuming total49152/FAT48/root97. Legacy version fields select the
synthesized in-memory BPB; modern version fields use the stored one. Actual raw
sector bytes are unchanged. Current safety bounds still require512-byte sectors,
one reserved sector, two FATs, power-of-two SPC, aligned roots up to512entries,
16-bit sector counts and at most56 FAT sectors in the existing physical9000..FFFF
scratch. Larger FATs need allocated storage, and wider sector/FAT12 profiles
remain open; these are limits, not redefined project completion gates.

Three fixtures now match native semantic DPB fields and label namespaces:
legacy FAT50/root101 returns no label, modern FAT48/root97 returns DIAGVOL,
and the deliberately dual-root legacy fixture returns ALTROOT from101. Raw
INT25 C/D sector0/97 views remain identical. `fixednamespacevalidate.py`
compares semantic fields across native DOS4+ and clone DOS3 DPB layouts, ignoring
unrelated pointer/layout bytes. V4 and v6 aggregate reports retain all three
captures and their hashes. All nine FDISK deletion/label replays, now including
the formerly failing legacy GPLDOS case, pass on both v4 and v6.

CONFIG scratch remains above the downwardF000 stack; console line bytes/widths
are also moved toF200/F300 after checking every used element is written before
read. Both buffers end well before first MCB at physical1FFF0. This recovers
512 loaded bytes without changing the stack reservation. V6 kernel56994bytes
leaves350bytes under the unchanged56KiB limit. Full console/startup regression
is still required before promotion.

V5 adds a readiness guard so initial disk discovery cannot consume a not-yet-
initialized BPB cache. Its actual writes test then exposes a regression on
unpartitioned hard-disk images: synthetic partition geometry has no partition
extent there. V6 preserves stored-BPB interpretation for those existing raw
volume extensions. The v5 failure log is retained; v6 passes the complete
existing writes.py suite including FAT12/16 persistence and full-disk behavior.

`fixedgeometrywrites.py` additionally creates a disposable, correctly laid out
FAT50/root101/data133 logical fixture and runs the existing original write
probe under native DOS and v6. Writes, truncation/extension, aliases, attributes,
fixed timestamps, FAT mirrors, partition boundaries and fresh-boot readback pass.
The first whole-file SHA comparison failed because bytes skipped by seeking
past EOF are undefined in DOS. Retained replay payloads show all1473 differing
bytes lie strictly in that unwritten range3001..4999; all defined data matches,
and the clone's zero-fill policy is checked. That failed assertion is retained,
not hidden as a kernel pass. Validation is
`build/fixed-geometry-writes-v6-replay/validation.json`.

The frozen v6 full85-command regression is running with no exclusions and
hash-tracked inputs. All supplied artifacts and tested main/package images are
unchanged. No candidate is promoted and the first milestone remains open.


### Additional OEM controls and working native FORMAT reference

`bpbversionmatrix.py` changes only the logical boot OEM/version bytes and
captures eight0860 requests per variant. All48 comparisons pass on frozen v6:
MSDOS1.0 and3.0 choose synthesized FAT50;2.0,3.1 andIBM10.0 choose storedFAT48;
MSDOS0.0's queries choose FAT50. This last query result alone does not establish
its access flag. Inputs, exact query captures and hashes are retained in
`build/bpb-version-matrix-v6/`. Extended-BPB/overflow behavior remains open.

The native FORMAT exit4 mystery has an independent cause: the original research
EXEC launcher supplied null default-FCB pointers. `formatlogicallabelreference.py
--exec-fcbs` now parses and supplies the drive FCB, leaving the original command
tail intact. The same modern fixture then exits normally with code0. This is
harness repair based on native behavior, not a change to the FORMAT binary.

That first exit0 capture also revealed the tracing fixture's absolute49455
hidden-sector field is unsuitable for native formatting a logical partition.
It wrote a boot/FAT set at98847 rather than49455 and changed EBR byte450.
Those actual mutations are retained in its mutation-analysis.json; exit0 alone
is not asserted to prove a correctly formatted filesystem. A controlled input
changes only the raw BPB hidden field to relative63. Native quick FORMAT now
writes the proper49455 boot sector with OEM IBM7.0, FAT48/root97. Native full
FORMAT on the original unformatted one-logical image also exits0, producing
50337sectors, FAT50/root101/data133 and hidden63 at the proper logical base.
The latter two captures have equal FAT mirrors, all data clusters free and
no changes outside the logical extent. Host validation is
`build/native-logical-format-fcb-validation.json`. Both /AUTOTEST runs show no
root label despite the supplied /V:DIAGVOL; the exact switch interaction still
requires further investigation rather than assuming clone parity.

The full-format output is now a genuine native-created filesystem reference.
Native and v6 DPB/label/raw views agree, and both runtimes pass the original
write/truncate/extend/alias/timestamp probe followed by fresh-boot verification
on disposable copies of that output. FAT mirrors, defined contents, volume
bounds and reboot preservation pass; skipped seek-past-EOF gaps remain undefined
in native DOS. See `build/native-formatted-namespace-v6-validation.json` and
`build/native-formatted-geometry-writes-v6/validation.json`. Clone FORMAT still
has only its earlier floppy implementation; these new references enable the
required hard-disk work but do not constitute its completion.


The geometry/access v6 full regression is now terminal: all85 Makefile test
commands passed, with no exclusions or changed frozen inputs. The retained log
SHA was independently checked against full-validation.json. This proves that
candidate's full suite, not the later EXEC/parser candidate's suite. Main and
packaged runtime artifacts are still the earlier tested version pending latest
candidate validation and integration. Milestone one is not complete.


### Verified runtime and logical-deletion package integration

The FCB-v8 runtime has passed all85 main Makefile test commands without changed
inputs or exclusions. `promotediagnosticruntime.py` preserves the previous source,
images, builder/patch metadata and reports, promotes12 verified source files,
rebuilds main from source and checks kernel/COMMAND/boot/canonical-image byte
identity against that tested candidate. Current integration evidence is
`build/fcb-main-integration-validation.json`; the prior baseline is retained in
`research/baselines/pre-fcb-runtime-integration/`.

The updated diagnostic builder validates both kernel and COMMAND source-build
hashes. Independent source builds match the new diagnostic image, and replaying
the new12-file patch onto the archived base reproduces the same runtime. Both
setup distributions pass rejection/cancellation/protection/install/reboot checks;
diagnostic setup independently rebuilds to identical bytes. The newly packaged
FDISK binary remains the exact previously tested30964-byte access-guard version,
and all nine deletion/label cases pass again using the actual distributed image.
Quick/full floppy formatting, label/FAT/file persistence and packaged FIND/FC
checks pass. `build/fcb-distribution-validation.json` links reports and hashes.

This promotion does not include the separate logical-track-v11 fix, and FORMAT
still refuses hard disks. Existing-chain allocation, broader disk layouts and
other kernel/utility completion gates remain open. The first milestone is not
complete, so its requested pause has not yet been triggered.


### Isolated hard-disk FORMAT implementation, v3

The original candidate at `build/candidates/format-fixed-v3/src/utils/format.c`
now quick-formats the existing49152-sector logical FAT16 fixture and fully
verifies/formats the initially unformatted50337-sector logical fixture under
both PC DOS and logical-track-v11 GPL-DOS. The candidate executable is19610
bytes, SHA256 `6e1878d632178ceb021b5406b90be0118aa8c3a392cffae116e67cd52fa3a685`.
This is isolated research/build implementation; main FORMAT and published
images remain the tested floppy-only version.

V1 completed under GPL-DOS but failed under PC DOS. Instrumented v2 retained
the actual failed request: metadata LBA36, AX0005. Saved original FORMAT
wrappers at11F3:513E (IOCTL0840) and original-driver analysis of the default
layout explain the failure: the initial table has36 descriptors, not63.
`build/pcdos-track-io-analysis/default-layout-table.json` contains the exact
native table evidence. V3 supplies all63 sequential512-byte-sector descriptors
through0840 before raw transfers. Both native-host captures then exit0.
Failed v1/v2 captures remain intact; no vendor pseudocode is used as source.

`build/format-fixed-v3-four-capture-validation.json` validates all four
captures: correct BPBs (FAT48/root97/data129 and FAT50/root101/data133),
mirrored empty FATs, empty root directories in AUTOTEST mode, and complete
image comparisons proving only selected-volume metadata changes. The reusable
validator is `research/probes/formatfixedvalidate.py`; its explicit fixture
bounds do not imply coverage of other partition layouts.
`build/format-fixed-v3-write-reboot/validation.json` additionally exercises
file creation, overwrite, extension, truncation, FAT mirrors and fresh-boot
persistence on the GPL-DOS-formatted FAT50 volume under both runtimes.
Seek-past-EOF gaps remain undefined in native DOS and are excluded from
cross-runtime content equality, as documented in the existing write probe.

Open work includes primary and multiple logical volumes, general fixed FAT12,
larger FAT16 layouts, quick-on-unformatted native interaction, label/prompt
switch combinations, bad-sector and failed-write behavior, filesystem cache
coherence in the same session, and /S with hard-disk boot/setup support.
Failure after access is disabled currently leaves it disabled; this is not
accepted as a measured final error contract. Track-v11 still lacks a complete
regression run and is not promoted. First milestone remains incomplete.

### Primary disks and native fallback/label behavior, isolated v4

V3 now also passes quick-existing and full-unformatted primary C formatting
under native PC DOS and track-v11 GPL-DOS. Primary fixture inputs preserve the
original disk except C's OEM marker (existing case) or selected C extent
(unformatted case). `build/format-primary-inputs.json` retains exact hashes.
The two reports `build/format-fixed-v3-primary-{quick,full}-validation.json`
prove correct FAT48 geometry and metadata-only changes within physical C63.
These are separately versioned v3 results, not full-primary acceptance of v4.

Native quick formatting an unformatted D does not immediately exit4. It prints
"Invalid existing format" and asks for unconditional formatting even with
/AUTOTEST. A prequeued BIOS Y was insufficient; native input flushes queued
keys. The failure-screen capture now retains VGA text before QEMU teardown.
`build/native-logical-quick-unformatted-screen/timeout-screen.txt` proves the
prompt and unchanged disk. Two initial interactive captures used incorrect
final-text expectations and timed out after visibly returning to A. Their
screens and explicitly marked live disk snapshots are retained; they are not
acceptance evidence. Corrected launcher captures with visible completion
markers retain immediate AH4D status: N+Enter gives5 and no disk mutation;
Y+Enter gives0 and a full FAT50 format. These are
`build/native-format-quick-unformatted-{no,yes}-exit/`.

Before implementing this path, saved application-entry decompilation was
reviewed and fresh direct Ghidra exports retained at3030,32FE and3A55 under
`build/pcdos-diskutils-analysis/format/`. The32FE export shows the quick-failure
prompt helper and setting status5 on the declined branch.3A55 invokes DOS
AX6523 for locale yes/no classification. Decompiled booleans/flags have known
limitations; actual captures establish the English Y/N behavior. A separate
2970 label workflow export shows FCB label operations; full locale and FCB
label compatibility is not claimed. All vendor output stays research material.

Original v4 adds buffered confirmation requiring Enter, a quick-to-full fallback
on invalid existing boot records, exit5 cancellation for fixed disks, and fixed
volume label attribute28h with DOS write time/date. V3's short-table fix remains.
The executable is20092bytes with SHA256
`5fb462db37a9c39149869ae49e246cb1cc8406708851e792badd62a0ad5a4754`.
Its sources remain isolated at `build/candidates/format-fixed-v4/`.

`research/probes/formatfixedinteractivevalidate.py` verifies12 captures across
the supplied utility on PC DOS and the original clone on PC DOS/GPL-DOS:
fallback yes/no and /V label-format yes/no. No disk writes occur before Enter;
N gives5 with the entire disk unchanged; Y gives0, mirrored empty FATs and only
selected metadata changes. Explicit labels have matching28h attributes,
zero cluster/size and valid DOS timestamps; AUTOTEST fallback gives no label.
The result is `build/format-fixed-v4-interactive-validation.json`. V4 primary
quick checks also pass under both runtimes. The aggregate bounded evidence is
`build/format-fixed-v4-validation.json`.

The utility builder's default behavior was replayed: the main floppy-only
formatter remains17038bytes with the same46a04e...e47ae hash. Current packaged
images and main kernel/utility sources remain unchanged. Track-v11's full85
Makefile regression has started separately; its authoritative running report
is `build/candidates/logical-track-v11/build/full-validation.json`. Passing the
interactive tests does not establish that regression or complete the milestone.
Same-session filesystem coherence, general FAT12/larger FAT16, multiple logical
volumes, faults/access recovery, label input without/V, and HDD system setup
remain required work.

### Track-v11 and FORMAT v4 distribution integration

Track-v11 finished all85 Makefile test commands without exclusions or changed
inputs. Promotion retained the prior source/media baseline and reproduced the
tested kernel, COMMAND, boot and canonical image byte-for-byte. The promoted
kernel is57120bytes, SHA25672cc2f4e94e1bc5470d7ca3cceadea764d7ed5ed597c09819a523fbc5cd9be8a.
The evidence is `build/logical-track-v11-main-integration-validation.json`.

Before FORMAT v4 integration, eight additional native/GPL-DOS floppy cases
validated quick/full structures and immediate file I/O on the promoted runtime:
`build/format-fixed-v4-floppy-{structure,fileio}/validation.json`. V4's tested
source was then copied to main and diagnostic/setup media rebuilt. The packaged
FORMAT hash matches the isolated tested executable exactly. Current diagnostic
SHA256 isf009d4500e51d634e9da34725194cb44e454d6c147e6d527564f024262fbeb78.
See `build/track-format-distribution-validation.json` for bound report hashes.

The new `formatsamesession.py` executes original FORMAT, queries space, then
runs the independent write/truncate/alias/timestamp probe in the same DOS boot.
It tests primary quick and logical full formatting under native PC DOS and
GPL-DOS, followed by fresh-boot verification. Both isolated and actual packaged
runtime/formatter pass; reports are `build/format-fixed-v4-same-session/validation.json`
and `build/format-packaged-v4-same-session/validation.json`.

A stronger replay adds a three-cluster OLD.DAT to the primary fixture, primes
DOS FAT/root caches, and checks the file disappears and all clusters become free
immediately after quick formatting. Both runtimes pass, including subsequent
writes/reboot: `build/format-packaged-v4-primed-session-v2/validation.json`.
The first attempt failed in a host fixture assertion before guest execution
(len applied to a generator); its failure is retained separately and not counted.
Open handles across FORMAT and fault/cache interactions remain unmeasured.

Packaged floppy tests, both setup installation/reboot flows, nine FDISK deletion
oracles, independent media builds and archived-base runtime patch replay also
pass. The diagnostic and setup remain development subsets. General FAT12,
larger FAT16, multiple logical layouts, bad sectors, failed-write/access recovery,
label input without/V, /S and hard-disk system installation remain open. The
first milestone is not complete and the requested completion pause is not due.

### Fixed FAT12 investigation after distribution integration

Native small fixed FAT12 layouts and the4084/4085/4086 boundary are now measured
alongside native FORMAT output and primary type01/04/06 behavior. The latest
original candidate is fixed-fat12-v5, unpromoted pending full regression. It
passes16 native/clone geometry/write/reboot pairs and preserves the existing raw
F0 profile. Native FORMAT's4085-cluster partition-type mutation is a separate
identified gap; the experimental FORMAT cutoff change was not retained.
See [FIXED-FAT12.md](FIXED-FAT12.md) for raw evidence, failed controls, decompilation
limitations, candidate hashes and remaining scope. Current diagnostic/setup
images remain the previously verified track-v11/FORMATv4 distribution.

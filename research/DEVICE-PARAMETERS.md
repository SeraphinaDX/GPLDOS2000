# Generic IOCTL device parameters for FORMAT

The supplied FORMAT calls INT21 AX440D, CX0860, BL=drive+1 and DS:DX pointing
to its parameter area. Its wrapper480C and seed/hash provenance are recorded
in FDISK-FORMAT.md. This investigation measures the missing API before original
implementation. Main/v4 currently reject subfunction0D with error1.

## Original kernel decompilation first

The frozen original CS0006 dispatch table3E1E selects5FA4 for AH44. That
entry saves caller DS in SI, switches DS to SS, bounds AL through11h and jumps
through CS5F80. Direct Ghidra12.2 failed its decompilation with overlapping
instructions at linearC169/C168; assembly, exact failure and hashes remain in
build/pcdos-deviceparameter-analysis. No failed export is called successful.

The AL0D table word selects605E. A separate targeted analysis successfully
exports pseudocode and assembly under build/pcdos-deviceparameter-worker.
Its instructions require CH08, call the drive/device resolver, test a capability
bit40 at ES:DI+4, and prepare a request with command13 (or19 for another branch).
The packet stores category/function at0389/038A and caller DS:DX at038F/0391
before dispatch through619D. Exact driver processing/returned AX still need
investigation; normalized0000 targets subtract60h for CS0006-relative seeds.
Both entry prefixes match the original IBMDOS file at2244/22FE, with file
origin3D60. The decompiler's segment labels/flags and shared tails remain partial.
Recovered vendor code stays research material.

## Baseline runtime oracle

research/probes/deviceparameters.py runs an original COM on disposable PC DOS
and v4 floppies, with an independent read-only B image. It queries default,
A, B and Z for special byte0/1 and both incoming carry values. Each call gets
a512-byte CC-filled buffer with16-byte guards; returned registers, flags,
INT24 counts and entire buffers are saved. Output-file writes are the probe's
separate capture mechanism. Source images and B bytes remain unchanged.

On the baseline1.44MiB media, PC DOS succeeds for default/A/B and fills
bytes1..31 only, preserving byte0, all remaining sentinel bytes and guards.
It reports type7, attributes0, cylinders80 and a25-byte BPB at offset7.
AbsentZ returns AX15/carry with buffer untouched. No case invokes INT24.
BX/CX/SI/DI retain their seeded values. Native v4 returns AX1/carry and
untouched buffers for every case. Baseline observed success AX8500 is recorded,
not specified as a universal success return. Reports and field-level assertions:
build/deviceparameters/8fbb3d492ac5.json and baseline-validation.json.

## Default versus inserted media

Two further paired-runtime captures use720KiB media in B, without and with
a preceding AH36 disk query. Both PC DOS runs return a1.44MiB/18-sector BPB
when input byte0 is zero, and the720KiB/9-sector BPB when it is one. Device
type7 and cylinders80 remain the same. Thus physical device defaults and
inserted-media parameters must be represented independently.

The preceding AH36 changes observed success AX from8500 to8B00, while the
parameter results remain the same. A clone must not hardcode8500 based on
only the baseline. Both input-carry variants agree on success/data. Captures
and verification: build/deviceparameters/*b720*.json and
media-selection-validation.json.

## Remaining work

Follow the original driver generic-request path and measure fixed disks,
invalid media, additional input bits, buffer boundaries and errors. Implement
original generic IOCTL support with explicit drive-default/current-media state,
then validate the same probes. No implementation of this API, FORMAT clone,
formatting mutation, or complete compatibility is claimed here.

## Partitioned FAT16 and original driver getter

The oracle now optionally attaches a partitioned24MiB FAT16 disk with start63,
49152 volume sectors and explicit BIOS geometry50/16/63. The initial attempt
used a read-only IDE backend, which QEMU refused before boot (Block node is
read-only); that failure log is preserved. The successful run uses only a
disposable writable C image and asserts complete byte equality after both
runtimes. It performs queries, not parameter setters or formatting.

All four PC DOS C profiles (input special0/1 and carryclear/set) succeed,
report type5, attributes1, cylinders49 and media-type byte0, then copy the exact
partition25-byte BPB including hidden-sector63. No INT24 occurs. Bytes32..511
and guards remain unchanged. Observed success AX4100 differs from the floppy
observations and remains an unspecified-register boundary. Both special modes
return the same BPB for this fixed-volume fixture. The49 cylinder result with
50 configured physical cylinders does not by itself establish its derivation.
V4 still returns unsupported-function1 for C. Evidence:
build/deviceparameters/8fbb3d492ac5-hard24.json and hard24-validation.json.

Saved driver-map.json locates request command decimal19 at0226:0D9D, uniquely
matching an original IBMBIO prefix at file3723h. Its successful direct Ghidra
export is in build/pcdos-deviceparameter-driver. Category08/CL60 selects the
first word in the0D6E table, target0DD9. A separate successful export of that
getter, with its own unique original-prefix verification, is retained in
build/pcdos-deviceparameter-get.

Assembly-backed getter behavior:

- LDS obtains caller buffer through request offset13h. Type comes from the
  selected unit context+22h, attributes from+23h masked with3, and cylinders
  from+25h. Caller byte0 is left intact; byte6 is zeroed.
- A clear bit0 selects25 bytes from unit+27h. A set bit0 calls media helpers
  (normalized targets2B61/2931, actual0226-relative0901/06D1), propagates carry
  failure, then selects25 bytes from unit+06h.
- REP MOVSB writes exactly25 bytes to caller+07h, followed by CLC/RET.

This corroborates separate default/current BPBs and bit0 selection. The unit
initialization, other input bits, failed-media partial buffer updates and full
returned-register path still need investigation. Vendor pseudocode/assembly
remain research artifacts; original generic IOCTL code has not yet been added.

## Extra bits and persistent read errors

The B720 probe measures input values00,01,02,03,80,81,FF with both carries.
Reference default/current BPB selection follows bit0 for these values and the
entire input byte remains unchanged. The initial56-profile capture failed while
producing its result file (only failure marker); its log is retained and no
results inferred. A separate B-only14-profile run succeeds.

A persistent BIOS AH2 status04 hook on B shows default requests still succeed.
Current-media requests return AX5/carry and zero INT24 callbacks, with bytes1..6
already published and bytes7..511 untouched. Guards and source media remain
unchanged. Captures: build/deviceparameters/8fbb3d492ac5-readfault.json and
8fbb3d492ac5-b720-untouched-s00-01-02-03-80-81-ff-d02.json.

## Original getter experiment

research/probes/devicegetter.py builds a separate candidate using only original
implementation code. It adds generic IOCTL0860 dispatch and separate physical
floppy defaults/current-media reads, preserves caller byte0, and copies25 BPB
bytes at offset7. Current floppy read errors preserve the already-published
header and return5 without INT24. Fixed-volume success fills the measured
header/BPB; its cylinder formula is a hypothesis outside the measured fixture.
Invalid drive15 and unsupported-function1 remain distinct.

The builder removes the uncalled obsolete embedded-command PSP initializer to
make room, retaining the E000 guard. Kernel57,229 leaves115 bytes below that
limit (SHA25600fb16e40ea672a24f0dfed3820c7f1cd1b9d017a811088370b6f27f67388105).
No main source or kernel is promoted.

Across66 paired profiles, data buffers, changed offsets, carry, callback count,
BX/CX/DX/SI/DI and error AX match. There are52 success-AX differences, retained
rather than waived as full register equivalence. A further20 paired profiles
with an open dirty A file match those fields and preserve its X+511 original
bytes through handle read, close and host file inspection. This proves retained
data, not absence of an early flush. Kernel limits, all18 FILES configurations,
write/reclamation oracle and buffered media-swap suites pass on the new kernel.
Evidence: build/device-getter-validation.json and device-getter-comparison.json.

The candidate intentionally remains under investigation: physical floppy types
beyond the current1.44MiB class, failed fixed-disk partial publication, other
layouts/cylinder derivation, cached-default semantics, retry/BIOS traces,
media-change interactions and success AX must be resolved before treating this
as complete API support. Setters/format requests and original utility clones
remain separate unfinished work.

## Success AX packet-overlap behavior

The successful generic return at0006:61A8 loads AX from SS038E. The request
starts037C: its word at038D stores the device-header offset, and its word at
038F stores caller DX. Therefore the loaded word has device-header offset's
high byte in AL and caller-buffer offset's low byte in AH. This is observed
original behavior, not a claim that generic IOCTL defines that return value.

The frozen list-of-lists first-DPB pointer resolves00EE:136A. At that DOS7
DPB's offset19 (decimal), the built-in header pointer is0070:006B; its high
offset byte is zero. An initial check at offset18 was misaligned and is
excluded. For these built-in drives the return consequently is
AX=(caller DX low byte)<<8. The earlier 8500/8B00/4100/A500/A700 differences
follow probe buffer placement, rather than arbitrary geometry values. All144
successful reference observations inspected satisfy this relation.

Direct Ghidra successfully exports the generic return and DOS frame-success
return under build/pcdos-deviceparameter-return. Both entry prefixes were
verified against original IBMDOS. Normalized target arithmetic remains a limit;
the byte load and packet stores above are explicit instructions.

devicegetterreturn.py builds a fresh original candidate that sets this result
from the caller's saved DX only on successful0860. Its kernel is57,238 bytes
(SHA2563855d8b113bb60b80b74e2e7be4af0aaa71e3c70323e1e6cac0f801b571b1da7),
leaving106 below E000. Original source is independently written; vendor
pseudocode remains analysis material. Main and v4 remain unmodified.

Seven fresh reports include the earlier data/error profiles, dirty-file case
and deliberately padded buffer placements17/255 bytes. Across110 paired
profiles, AX/BX/CX/DX/SI/DI, the complete captured FLAGS word, buffers, changed
offsets and INT24 count match. This does not test arbitrary initial FLAGS or
external block-driver headers. Kernel limits pass on the new build. Evidence:
build/device-getter-return-validation.json. Remaining getter hardware, fixed
error, default-cache and media-change limits still apply.

## Explicit physical floppy classes

The probe can replace only the B device's automatic attachment with an explicit
QEMU floppy device type120/144/288, preserving A boot behavior. Exact QEMU
commands are saved with each report. BIOS AH8 BL values are respectively2/4/5
on both runtimes. PC DOS getter types are1/7/9, with1.2MiB/1.44MiB/2.88MiB
default BPBs. The2.88MiB physical drive with1.44MiB inserted media retains type9
and a2.88MiB default BPB while current selection returns the1.44MiB BPB.

The BIOS type observations include a BIOS-return IF difference between PC DOS
and the clone; these diagnostic BIOS flags are not equated with getter flags.
Getter comparisons use separate profiles without that diagnostic prelude.
An additional direct Ghidra INIT1846 attempt exports a short gateway, not a
complete class initializer, in build/pcdos-deviceparameter-init.

devicegettertypes.py extends the independent source with measured BIOS mappings
and default-BPB changes; current-media BPBs remain unmodified. The initial
build endedE004 and was rejected by the unchanged E000 linker guard. Its source,
log and failure manifest are preserved. Compact byte/word stores and register
construction reduce size without wider stores that could change segment-edge
behavior. The resulting candidate is57,340 bytes, leaving4 below E000.

All64 paired profiles across physical drive types, mixed media, baseline,
fixed/dirty file and read faults match AX..DI, FLAGS, buffers and callbacks.
Kernel-limit, FILES, writes and buffered media regressions pass. Evidence:
build/device-getter-types-validation.json. Nonmeasured BIOS classes remain
explicitly unsupported; prior fixed-error/default-cache/media-change limitations
still apply. Main and stable v4 do not include this experimental API yet.

## Fixed-disk cached queries and private scratch relocation

The new fault target can reject both CHS AH2 and EDD AH42 reads on BIOS80
after boot. On all four C special/carry profiles PC DOS still succeeds with
its cached BPB and no INT24; the former native getter returns5 with untouched
output. The original driver helper06D1 supports this distinction: TEST of
unit+23h bits05h skips its media-read path for the fixed unit's bit0. This
helper's successful targeted export and original-prefix verification are in
build/pcdos-deviceparameter-current-media.

The experimental kernel had only4 image bytes free. verifybuffersegment.py
therefore moves its512-byte verification scratch to reserved physical6000..61FF.
That region is above maximum public SFT end54D1, below root environment7000
and below the user arena20000. No public pointer is relocated. Sector transfers
use the far scratch address; DS is restored before kernel errors and returns.

The first relocation build failed VERIFY tests: a forward-defined EQU in a
bare MOV operand assembled as A1 memory read rather than B8 immediate. The
failed candidate4254d183..., emitted instructions and logs are retained. The
corrected builder uses explicit OFFSET and checks the emitted immediate loads.
Its e75ec53a... kernel is56,858 bytes with486 free below E000. All44 getter
profiles match, and persistent native verification faults/recovery, protection,
kernel limits, verifyflag, writes and buffered media checks pass.

devicegettercache.py then snapshots fixed-volume boot BPBs during disk
initialization into the existing per-drive disk_bpbs slots. Subsequent0860
fixed queries read those slots, not the disk. The direct-read helper is reused
at startup without borrowing the active filesystem sector buffer. The original
implementation is independent of the recovered vendor instructions.

The cached variant e4e63f68... is56,913 bytes, leaving431 below E000. It matches
all48 measured getter profiles including persistent fixed-disk read faults.
Kernel limits, FILES, primary/extended partition mounts, logical writes/bad
chains, VERIFY state/faults, ordinary writes and buffered media/protection pass
in the selected nine-suite and separate gates. Evidence:
build/fixed-cache-and-segment-validation.json and
fixed-cache-and-segment-comparison.json.

This does not establish initialization on unformatted/invalid fixed volumes,
failed startup reads, distinct default/current state after explicit refresh or
set-parameters, all cylinder layouts or complete media-change behavior. These
remain required API work before promotion; FORMAT/FDISK and final diagnostic
media remain unfinished. The default v4 kernel is unchanged by these experiments.


### Boot-time defaults for malformed fixed volumes

The retained `e4e63f680fc9-hard24-media-unformatted-d03.json` and
`e4e63f680fc9-hard24-media-bad-bps-d03.json` reports under
`build/deviceparameters/` show PC DOS returning successful parameters for the
24 MiB partition with respectively zeroed partition contents and a 1024-byte
BPB sector-size field. Both special values and incoming carry states give the
same default BPB as the valid-volume case. The isolated getter candidate instead
returns error 5; it remains unpromoted.

The completed direct Ghidra 12.2 export in `build/pcdos-fixed-volume-init/`
starts at boot-module 1C34 (original IBMBIO.COM file offset 21DA). The imported
module is byte-identical to the original suffix from file offset 05A6. These
are static analyst-selected CS/DS 0070 addresses, not new runtime captures.
Normalized 0000 branch targets in the export require subtracting 0700.
The earlier seed 2212 export is RTC initialization (INT 1A), not disk-default
construction; its misleading directory name is retained as investigation history.

Module 1D72..1DA9 checks the boot jump (E9 or EB with 90 at byte 2), media
high nibble F, bytes/sector 0200 and power-of-two nonzero sectors/cluster.
Failures reach 1EE2, which marks unit flags 0200 and scans ten-byte entries
at 150A using the partition sector count. The table is retained with exact
raw bytes and source offsets in `default-table.json`. The first seven decoded
thresholds are 32680, 262144, 524288, 1048576, 2097152, 4194304 and 8388608
sectors; they select cluster sizes 8, 4, 8, 16, 32, 64 and 128 with 512 root
entries. This is bounded table evidence, not proof that larger sizes work.
For the observed 49152-sector volume, the second entry selects four-sector
clusters and FAT16. Module 1F42..1F68 computes its FAT size from the partition
size, root directory sectors and selected cluster size. Further BPB constructor
helper tracing and partition-size runtime comparisons are still required before
implementing the fallback. Recovered vendor pseudocode remains research only.


The new `--hard-sectors` probe option permits disposable unformatted partitions
of varying sizes while recording geometry and preserving whole-disk equality.
Fresh PC DOS runs at 32680 and 32681 sectors confirm the first table boundary:
32680 selects eight-sector clusters and 12 sectors/FAT; 32681 selects four-sector
clusters and 32 sectors/FAT. Each result succeeds for both special values and
incoming carry states without INT24 callbacks. Raw captures and register/buffer
reports remain under `build/deviceparameters/`; the decoded comparison is
`build/pcdos-fixed-volume-init/boundary-validation.json`. The isolated candidate
still returns error5 for both sizes.

The attempted constructor decompilation at module15E4 completed, but shows only
`PUSH CS:[15E2]; PUSH CS:[05A0]; PUSH BP; RETF`: a segment trampoline, not the
constructor body. Exports, exact command, hashes and limitations are retained in
`build/pcdos-fixed-bpb-constructor/`. The dynamic segment and offset at CS05A0
must be resolved before claiming the BP06A4/07FB destinations are analyzed.


The static second-module mapping resolves the helper roles: boot module23E0
corresponds to initial segment02AE and original file2986. Trampoline05A0
initially contains02AE; BP06A4 and07FB select module2A84 and2BDB. Both attempted
Ghidra decompilations completed under `build/pcdos-fixed-bpb-helpers/`.
They initialize or copy volume serial/label/filesystem-type metadata, rather
than calculating BPB geometry. This corrects the earlier constructor hypothesis.
The segment mapping remains static evidence, not a runtime measurement.

`research/probes/devicegetterdefaults.py` builds an original isolated fallback
from partition size and BIOS geometry. The candidate validates sector size,
boot jump, media nibble and power-of-two cluster size before caching a supplied
BPB, otherwise synthesizing defaults. It builds at57209 bytes (135 bytes
remaining). All16 profiles in `build/device-defaults-validation.json` match
PC DOS's complete512-byte caller buffer, AX through DI, full FLAGS and callback
count. Process-dependent DS/ES values are excluded from cross-runtime equality.
Cases cover blank24MiB, invalid1024-byte BPS, and both32680/32681 boundaries.
The main kernel is unchanged. Startup read failures, other sizes, explicit BPB
refresh/default/current divergence and regression coverage remain open.


Further candidate-v1 comparisons at262144/262145 sectors confirm the next
cluster-size boundary (four to eight sectors). A fresh65535-sector partition
exposed a v1 mismatch: PC DOS leaves the small total zero and uses the large
total, while v1 populated the small total. This matches recovered module1F85..
1F9B, which permits the small total only when both partition start and total
fit16 bits and their sum does not carry. The failed raw comparison is retained
in `build/device-defaults-extended-comparison.json` alongside passing profiles.

The corrected original builder now defaults to `device-getter-defaults-v2`
(preserving the v1 tree). V2 uses partition start plus count to select the total
field. With start63, runtime cases65472 and65473 confirm the exact boundary;
65535 also now matches. A valid-media all-drive query and a blank262145-sector
query match as well. `build/device-defaults-v2-validation.json` records36
profiles with full buffer/register/FLAGS/callback comparison except process
DS/ES. V2 is57213 bytes with131 bytes remaining. Separate regression runs
and readback/protected-media checks are still required before promotion.


V2 subsequently passed kernel limits, primary partitions, logical partitions,
VERIFY flag, writes and buffered media suites (six records in
`build/device-defaults-v2-regression.json`), plus persistent readback faults
and protected-media recovery (`build/device-defaults-v2-verify.log` and
`build/device-defaults-v2-protection.log`). Configuration and remaining logical
write/malformed-chain regressions are still running separately.


All nine selected v2 suites have now passed, including configuration/public SFT,
logical writes and malformed EBR chains. Added bad-jump, bad-media, zero-cluster
and three-sector-cluster cases add16 profiles; v2 now matches52 runtime profiles
under the comparison scope above. Startup read-failure and parameter refresh
limits remain unchanged. The original probe keeps each altered disk disposable
and checks whole-disk equality after each runtime.

`research/probes/integratedevice.py` creates a fresh integration tree using the
current main tests/tools/Makefile and the six reviewed source changes (including
private verification scratch relocation and deletion of the uncalled old shell
PSP initializer). It corrects the old synchronous-write comment without changing
bytes. The fresh kernel is byte-identical to v2, as asserted and recorded in
`build/candidates/device-integration/build/integration-manifest.json`. Full current
`make test` is running with log `build/device-integration-full-test.log`; main
source remains unchanged pending that gate.


### Parameter setters: separate default and current state

The original0840 driver export at0226:0E25 was inspected before implementing
`research/probes/deviceparameterset.py`. The export copies header fields unless
packet bit1 (value2) is set, chooses a default/current BPB destination using
bit0, copies track layout count from packet+38 and descriptor pairs from+40,
and sets unit bit8 when packet bit2 (value4) is set. These are static stores;
full setter validation and error-state rollback are not established.

Four fresh read-onlyB experiments seed the parameter packet using0860, change
cylinder count to77 and sectors/cluster to2, supply18 sector/512-byte descriptors,
invoke0840, then query0860 default/current separately. Setter flags0 changes
defaultSPC only; flags1 changes currentSPC only; flags2 leaves both BPBs and
cylinder header unchanged; flags5 changes currentSPC and cylinder header like1.
For0,1,5 both getter headers report77 cylinders; for2 they retain80. All four
setters succeed withoutINT24. All supplied runtime and target disk bytes remain
unchanged. The clone currently rejects0840 with1/carry set and retains its
original state. The32 cross-runtime getter records and setter results are
retained under `build/deviceparameterset/`; the focused reference validation
is `build/deviceparameter-set-reference-validation.json`.

This establishes the need for separate default/current resident state before
setter support. It does not establish every flag combination, track-table
mutation effects, fixed-volume setters, malformed counts or rollback behavior.
Recovered pseudocode stays research; implementation must remain original.


### Original setter-state implementation candidate

`research/probes/deviceparameterstate.py` creates original per-drive64-byte
state slots at0660:0000 (physical6600..6C7F), separate from resident BPBs at6200
and private verification scratch6000. Slots contain validity flags, six-byte
header, default25-byte BPB and current25-byte BPB. Startup explicitly clears all
slots. Setter0840 copies the requested state and retains the shared track-layout
descriptors at06D0:0000..00FF, with count<=63. Getter0860 overlays only fields
that have been explicitly set. This layout and code are original.

Review of the first candidate found that its common success exit could overlay
state onto0841/0861 packet memory as well as0860 buffers. That candidate is
retained and unpromoted. The v2 builder restricts the overlay to0860. All four
paired setter runs (flags0,1,2,5) and16 getter profiles match PC DOS, including
whole512-byte buffers, AX..DI, FLAGS and callback count, with processDS/ES
excluded. Exact setter AX/FLAGS/callbacks match too. Evidence is retained in
`build/device-parameter-state-v2-validation.json`. V2 kernel57129 bytes,215
bytes remaining; regression is running separately.

This is partial setter implementation: stored layout and bulk flags do not yet
control raw track transfers; BuildBPB public state is not updated; explicit
current queries still take the base getter path before overlay; invalid-setter
partial-state behavior and physical-device classification masking are not fully
matched. These limits prevent promotion as complete0840 compatibility. A
further paired setter-plus-transfer probe is required before integrating the
stored layout with physical read/write iteration.


The first full device-integration test attempt terminated with make exit2 at
`research/probes/bufferverifycontinuous.py .`: the isolated build lacked its
research directory. This was a runner packaging failure before that probe began,
not a passing full target. The log remains `build/device-integration-full-test.log`.
The integration builder now links research, and the remaining commands are
resumed separately with `build/device-integration-resume.py` and
`build/device-integration-resumed-test.log`; earlier completed tests are not
repeated. Final combined validation is pending.


The basic0860 getter integration is now promoted to main after all85 target
commands passed across the initial67-command run and18-command continuation.
The initial missing research-script path and make exit2 remain recorded; this
is combined completed validation, not a claim that the initial run passed.
Setup rejection/protection, verified installation and reboot passed on the same
candidate. Rebuilt main kernel/boot/COMMAND/image and setup01 image are byte-
identical to those tested artifacts, asserted in
`build/device-getter-main-validation.json`. The previous main is archived in
`research/baselines/pre-device-getter/`. Later0840/0841/0861 and external BPB/
layout candidates are not included in this promotion. Full diagnostic and
FORMAT/FDISK milestones remain unfinished.

# INT25h/26h: reference entry and public ABI

Current continuation: [ABSOLUTE-DMA.md](ABSOLUTE-DMA.md) records V12's successful
full-buffer DMA-window comparison and the discovered PC DOS INT13 shim. Earlier
version limitations below remain historical observations, not current status.
The subsequent [coherence investigation](ABSOLUTE-COHERENCE.md) records the
dirty-buffer overlay/invalidation findings and measured combined-kernel size gate.

These services are required by recovered FORMAT absolute-disk wrappers. Neither
interrupt is currently installed/implemented by the original GPLDOS kernel.
The investigation attempts decompilation before implementation, per user policy.

## Decompiled entry evidence

The existing PC DOS kernel capture `build/pcdos-kernel-analysis/capture-default/`
has RAM SHA-25627568bc6c5b28091fe5421577d4b251d0e8930b47006c2879867ee0582252997.
Its IVT points INT25h to0006:41DB and INT26h to0006:4265. Source IBMDOS.COM
SHA-2568e1283bb4421ff003a5b6097f6c3b7aa577258e7913a525b8be70acf2930bff6.
Direct headless Ghidra12.2 exported both entry pseudocode/assembly under
`build/pcdos-absolute-analysis/int{25,26}-entry/`. The capture manifests bind
extracted code bytes to the original runtime RAM. No supplied bytes are edited.

INT25 starts CLI/CLC and saves caller DS and SS:SP before switching to a DOS
stack. INT26 starts CLI/STC and jumps back into the common entry after CLC.
The common return restores SS:SP and ES, executes STI and RETF, not IRET.
Ghidra normalized near-target aliases remain a limitation; deeper callees and
critical-error paths have not been independently reconstructed. Initial DS is
caller-owned; the DOS data segment00EE was an analysis assumption for these
imports, not an assertion of the caller's actual DS.

## Independent runtime probe

`python3 research/probes/absoluteio.py` compiles an original COM probe, boots
a disposable read-only PC DOS A:, and attaches a fresh writable1.44MiB B:.
Only B:'s final data sector is written. Whole-image comparison verifies exactly
one changed byte; A: and supplied source media remain unchanged.

After an AH32h/DL2 DPB query initializes B:, both classic and extended-packet
INT25 reads obtain the seeded byte52h from sector2879. INT26 packet/classic
writes succeed and the final byte4Bh persists; the remaining511 bytes and all
other sectors remain unchanged. Extended calls use CX=FFFFh and a10-byte
DS:BX packet containing32-bit sector,16-bit count, and far buffer pointer.

All six calls preserve SI=2345h, DI=3456h and DS in the recorded run. BX/CX/DX
are recorded for further ABI comparisons. Each call leaves one additional
stack word; popping that word restores the original SP. With caller carry set,
successful calls return carry clear while the extra word retains caller carry.
The two flags words differ only in carry for these success cases. This rules
out implementing the public return as a plain IRET.

Invalid driveFFh returns carry set (AX=0000h in this profile). Extended sector
FFFFFFFFh returns carry set/AX0408h without modifying media. These are exact
observations, not general error mappings for every driver/media failure.

The early probe attempted B: access without AH32h initialization. All calls
then returned0408h/carry and B: remained unchanged; the bounded failed profile
is retained in `build/absoluteio-investigation.json`. This is a reference
initialization dependency under this machine/configuration, not evidence of a
GPLDOS implementation defect. Initial AH=55h and AH=00h attempts behaved the
same before the DPB query. The successful final source uses AH=00h.

Final assertions and records: `build/absoluteio-reference.json`. No cache
coherence, multi-sector/segment boundary, zero-count, metadata invalidation,
critical-error/Abort, FAT16/large-volume or concurrent-handle coverage is claimed.
Those paths need evidence and implementation before FORMAT compatibility.

## Original implementation candidate

`build/candidates/absoluteio-v1/src/absolute.inc` implements original INT25/26
entry/return handling, classic and packet transfer decoding, staged512-byte
BIOS/EDD transfers through the existing filesystem geometry, simple sector/
drive errors and read-cache invalidation. It registers both vectors in the
candidate kernel. No recovered IBM source is incorporated. Main source and
setup media are unchanged.

The same six public probes pass against reference PC DOS and this candidate.
All recorded fields match after excluding load-dependent DS; successful reads
and final B: byte are independently checked, as are whole-media persistence
and stack/flag assertions. The ordinary `tests/writes.py` suite also passes
using the candidate image: FAT12/FAT16 persistent writes, truncation/extension,
alias/attribute/time behavior, partial full-disk writes and PC DOS oracles.
This checks ordinary filesystem regression, not mixing raw writes with active
cached files. The candidate is47548 bytes and passes the kernel linker's limit.

Reproduction:

```sh
python3 research/probes/replayabsolute.py build/candidates/absoluteio-new
python3 research/probes/absoluteio.py
python3 research/probes/absoluteio.py build/candidates/absoluteio-new
```

The patch is `research/probes/absoluteio-candidate.patch`; its replay is
byte-identical to the tested candidate. Validation and source/record hashes:
`build/absoluteio-candidate-validation.json`. Candidate SHA-256:
`522707987e377aaed91f1d215b4e2ac6a720c2585a4263f1f8bab959b23ae22a`.

This initial path rejects nonzero high-LBA words and single sectors crossing
a caller segment boundary. General hardware errors are not fully mapped;
critical callbacks/Abort and InDOS/reentrancy still need integration. Cache/
dirty-FAT/open-handle coherence, raw metadata edits, multi-sector edge cases,
FAT16 absolute writes, zero counts and validation order need reference tests.
The separate FAT-cache candidate stack is not included in this kernel. Do not
promote or claim FORMAT compatibility from these focused passes.

## V2: distinct DS/ES and contiguous boundary transfers

The V1 candidate is superseded for further development. Its PUSH DS/PUSH ES/
PUSHA frame was decoded incorrectly: caller DS is at BP+18, not BP+16. The
earlier six probes had equal DS/ES and could not detect the error. A new
independent probe uses distinct segments and a separate owned transfer area.
V1 then wrote zero-filled data from the wrong segment in classic mode and
rejected packet calls read through the wrong segment. Complete failed records
are retained in `build/absoluteedges-v1-failure.json` and the original log.
This is a real implementation defect, not a reference/test-fixture failure.

V2 corrects the saved-DS field and normalizes far buffer addresses before
staged copies. This permits both a two-sector transfer beginning atFE00h and
a single512-byte sector beginning atFF00h without offset wrap corrupting data.
The reference accepts both forms. `absoluteedges.py` covers classic/packet,
read/write, offsets2000h/FE00h/FF00h, counts2/2/1, plus packet zero-count read:
13 fresh-boot profiles, on disposable B: with only its final two sectors used.

`compareabsoluteedges.py` compares all recorded data/media hashes, buffer bytes,
AX, extra stack flags, stack balance, input/probe identities and returned carry.
All13 profiles match after the fix. Other returned arithmetic flags differ:
PC DOS returns0246h in these success profiles, while V2 preserves the caller's
non-carry flags. These differences are retained in the comparison report and
are not claimed equivalent. Unlike the original six probes, this expanded
oracle disproves full returned-flags equivalence.

The six initial profiles still pass and the normal FAT12/FAT16 write/truncate/
reboot/full-disk regression passes again on V2. Patch replay remains byte-identical.
V2 SHA-256: `2c1246389d3fc5c17addd210dace75f23133cb64ca31407cdbda13b507ecc5a5`.
Reproduce with a new output directory:

```sh
python3 research/probes/replayabsolute.py build/candidates/absoluteio-v2-new research/probes/absoluteio-v2-candidate.patch
python3 research/probes/absoluteedges.py
python3 research/probes/absoluteedges.py build/candidates/absoluteio-v2-new
```

Reports are also stored under kernel-hash-specific filenames to keep future
candidates from replacing their predecessors' evidence. V1 failed records were
recovered from its complete log after the generic candidate JSON was replaced
by V2. Historical V1 validation manifests refer to the earlier generic files;
their original hashes must not be treated as matching the replaced files.
V2 comparison: `build/absoluteedges-v2-comparison.json`; validation:
`build/absoluteio-v2-validation.json`.

Direct Ghidra additionally decompiled the seeded kernel helper0006:418Eh,
under `build/pcdos-absolute-analysis/packet-decode/`. Its instructions increment
InDOS and handle volume selection/cooperation; the tentative directory name
does not establish that this is the packet decoder. Packet grammar and deeper
callee reconstruction remain partial. Main source/setup are still unchanged;
critical-error handling, cache/handle coherence, FAT16 absolute operations,
large-LBA limits and non-carry flags remain integration gaps.

## Partitioned FAT16 absolute-I/O follow-up

`absolutefat16.py` now runs the same independent transfer pattern on C:, a
24MiB FAT16 type06h primary partition, at bases63 and65583. For each layout,
classic/packet reads and writes use a normal two-sector buffer and a single
sector crossing offsetFFFFh; a packet zero-count read completes the9 profiles.
Each profile boots reference PC DOS and V2 separately:18 paired profiles,
36 runtime executions total. All data, AX, carry, stack and whole-hard-disk
hashes match; the known non-carry arithmetic flag difference remains.

The test checks the entire disk outside the final two volume sectors unchanged,
including MBR, partition prefix, other volume sectors and trailing sentinel
space. Writes compare the expected full512/1024-byte payloads, not just marker
bytes. At base65583, transfers address physical sectors above65535 while still
using supported16-bit volume-relative sector numbers. This establishes that
specific partition-base/EDD path, not general32-bit volume-relative LBA support.

```sh
python3 research/probes/absolutefat16.py build/candidates/absoluteio-v2-replay 63
python3 research/probes/absolutefat16.py build/candidates/absoluteio-v2-replay 65583
```

Records: `build/absolutefat16-2c1246389d3f-{63,65583}.json`. Validation:
`build/absolutefat16-validation.json`. The candidate/kernel/source media are
unchanged by this pass.

### Unresolved reference layout at base65536

An initial second layout used base65536. The reference first classic read
returned AX0003h/carry, leaving disk and buffer unchanged; an independently
selected packet-only run returned the same result. The probe's raw `D,AL`
trace shows the preceding AH32h/DL3 DPB query returned AL00h, so the error must
not be described as a proved absent-C: mount. No comparison to V2 on that
failing profile has been completed. The higher, track-aligned base65583 passes
both interfaces, narrowing the open question but not proving its cause.

`build/absolutefat16-failure-65536-False.json` retains the classic failure,
including console bytes, and
`build/absolutefat16-failure-65536-True-False.json` retains the packet failure.
The earlier `build/absolutefat16-failure.json` retains the first failed run and
the18 preceding successful base63 runtime records. Partition discovery tests
previously performed ordinary file I/O at65536, so this remains an absolute-I/O
or fixture/driver-specific discrepancy, not evidence that all PC DOS access
at that partition base fails. Next trace BIOS requests and geometry on the
failing reference layout before changing the clone to imitate its error.

## V3: InDOS lifecycle, exact tested flags, and the CHS fixture

`abstrace.py` instruments only the authored probe. A register/flags-preserving
INT13 entry hook logs input registers, public InDOS and extended disk packets,
then chains to the original vector. It restores the vector and checks idle
InDOS before and after the operation. No vendor executable is patched by this
probe. The hook is installed before AH32h, so candidate mount/FAT reads also
appear in its trace; classify those separately from the final absolute transfer.

The failing reference base65536 emits legacy AH02h read requests and resets,
even for a packet INT25 request. One request has AX0202h, CX3B5Bh, DX0080h:
cylinder315, head0, sector27, count2. InDOS is1. The corresponding base65583
success uses legacy CHS on PC DOS; V2 uses EDD and its DAPs correctly identify
physical114733/114734, but public InDOS was0 during those transfers. The
reference is therefore reaching its disk driver/BIOS, not rejecting the packet
solely at the DOS interface.

The decompiled helper0006:418Eh increments InDOS, while the common return at
4251h decrements it before RETF. V3 implements an original matching lifecycle
and retains the decrement's arithmetic flags separately from the I/O carry
result. This removes the previously recorded non-carry flag differences for
the tested idle-entry profiles. All13 floppy edge records now compare exactly;
the initial6 probes and18 FAT16 paired profiles at63/65583 also pass, with full
returned-flags comparison. The instrumented high-base profile confirms idle0,
busy1 for the real transfers, idle0 again on both runtimes. Broader reentrancy,
callbacks and Abort remain unverified.

The65536 read succeeds when QEMU's ide-hd geometry is explicitly set to the
fixture's16 heads/63 sectors per track, cylinder count derived from disk size,
with `bios-chs-trans=none`. `tests/boot.py` now accepts an optional geometry
tuple; its default leaves existing callers unchanged. Direct QEMU device help
verified these property names. This controlled geometry intervention points
to the automatically selected CHS configuration as the cause of the fixture
failure; it does not justify adding a DOS error imitation to the EDD clone.
No exact algorithm for QEMU/BIOS automatic geometry selection is claimed.

A temporary experiment queried BIOS geometry within the instrumented probe.
That added call changed flags and disturbed comparison, so those exploratory
`*-trace-geometry.json` results are retained but are not acceptance evidence.
The final logger omits that query; full probe assembly/bytes hashes and raw
records identify the accepted trace.

V3 candidate SHA-256:
`fa8f32673abbdec911f41d7f8064068db6d89deea5878a8fef2f7f20abce91ae`.
Patch/replay:

```sh
python3 research/probes/replayabsolute.py build/candidates/absoluteio-v3-new research/probes/absoluteio-v3-candidate.patch
python3 research/probes/absolutefat16.py build/candidates/absoluteio-v3-new 65583 --packet-only --trace --one-read
python3 research/probes/absolutefat16.py build/candidates/absoluteio-v3-new 65536 --fixed-geometry
```

Hash-specific reports, the retained failing reference traces and
`build/absoluteio-v3-validation.json` bind the evidence. Original main/setup
and the separate FAT-cache candidate stack remain unchanged. Raw/handle/cache
coherence, critical errors, Abort and larger volume-relative addresses remain
open before integration and FORMAT compatibility.

## V5: raw error words, retry policy and preserved extended state

`absoluteerrors.py` adds an independently assembled INT13 fault injector and
INT24 recording/Fail handler. Each profile initializes B: before installing
the faults and targets only its final track. The16 injected profiles combine
classic/packet, read/write and BIOS errors04h/10h/20h/80h. Two additional
profiles attempt real writes to a read-only B:. Whole-disk comparisons require
both images unchanged. Full original probe assembly and probe hashes are
retained under `build/absoluteerrors/`.

Direct Ghidra decompiled the seeded error-map path0006:422Eh, saved under
`build/pcdos-absolute-analysis/absolute-error-map/`. It searches six byte values
at4182h, chooses the associated high error byte, stores the result and joins
the common return. The table bytes and corresponding runtime observations
support the following implemented mappings; this is not all possible BIOS or
driver errors.

| Failure | Injected BIOS AH | Returned AX | Observed failing requests |
| --- | --- | --- | --- |
| Sector not found |04h|0408h|5|
| CRC |10h|1004h|5|
| Controller failure |20h|020Ch|5|
| Timeout/not ready |80h|8002h|1|
| Real write-protected medium |not injected|0300h|not counted by injector|

All18 reference profiles return carry and invoke INT24 zero times. This
disproves the assumption that these raw failures should use the ordinary
file-I/O critical-error callbacks. It does not prove that every driver or
absolute-I/O error bypasses INT24 in every system state.

The initial unseeded profiles showed different pre-existing DOS extended-error
state between runtimes. A second run deliberately opens a nonexistent A:
filename immediately before the absolute call, samples AH59h before and after,
and verifies preservation of AX0002h, BX0803h and locus CH02h. CL is an
unmodified input byte of AH59h, so its change from the before-query count to
the raw request count is recorded, not mistaken for a locus change. The old
unseeded results and mapping-only V4 results remain separate evidence.

V5 implements original error mapping and an absolute-I/O-only floppy retry
policy. It sets a private policy byte only around the existing sector call;
ordinary file I/O retains3 attempts. The absolute path uses5 attempts for the
tested sector/CRC/controller statuses and stops after1 timeout, matching PC DOS.
Actual protected writes return0300h. The common filesystem success paths and
EDD behavior are not otherwise changed by this patch.

All18 seeded error records match the reference exactly, including retry counts,
zero callbacks, flags, stack and extended state. The13 successful edge records
still match exactly; the original6 profiles, a traced high-partition FAT16 read,
ordinary FAT12/FAT16 write/truncate/full-disk regression and normal file verify
fault checks also pass. The verify checks specifically retain the expected
3 normal read-back retries, demonstrating that raw policy does not persist.

V5 SHA-256: `d9afd0cb6019e9797c67f6d8fa71f55e8bc3391432462aa5ea408b17173805d2`.
Reproduction:

```sh
python3 research/probes/replayabsolute.py build/candidates/absoluteio-v5-new research/probes/absoluteio-v5-candidate.patch
python3 research/probes/absoluteerrors.py --seed-error
python3 research/probes/absoluteerrors.py build/candidates/absoluteio-v5-new --seed-error
```

Reports: `build/absoluteerrors/pcdos-seed/results.json` and
`build/absoluteerrors/d9afd0cb6019-seed/results.json`. Validation/source hashes:
`build/absoluteio-v5-validation.json`. The test's initial normal-verify check
could not find the candidate's linker-script fixture; after copying that
unchanged fixture, the actual runtime check completed. That setup error is
not evidence of a kernel failure.

Main/setup remain unchanged. Partial multi-sector failures, remaining error
codes, failed mount/metadata cases, driver-specific callbacks, raw/cache/open
handle coherence and integration with the FAT-cache stack remain open. No
general FORMAT, FDISK or diagnostic-floppy completion is claimed.

## V7: partial transfers and a remaining physical-boundary discrepancy

`absolutepartial.py` requests two adjacent final-track sectors and persistently
fails requests covering the second sector. Its two BIOS fault modes either
fail before modifying the request buffer/media or first complete one sector of
a batched request through the original BIOS vector. Classic/packet, read/write,
two buffer offsets and two fault modes produce16 profiles per runtime. It
captures complete512-byte hashes for both caller-buffer halves and both disk
sectors, flags/AX/stack, seeded extended state, INT24 counts and BIOS requests.
Both disks are compared outside the permitted first-sector change.

The V5 implementation's one-sector requests produced different partial results
from PC DOS's two-sector requests in the fail-before-progress profiles. The
new original path batches floppy runs within a track, remaining volume/count
and physical64KiB DMA window. It transfers directly into the caller buffer
when safe. DMA-crossing sectors retain staging, and verified writes retain
the existing single-sector verification path. Normal file requests still use
one-sector I/O. EDD transfers are unchanged by this batching step.

Direct Ghidra first decompiled the seeded transfer-dispatch routine0006:7706h
under `build/pcdos-absolute-analysis/absolute-transfer-dispatch/`. Its role and
downstream driver coverage remain bounded; the runtime request logs establish
the actual batch sizes used in these profiles.

V6 passed the16 partial-transfer comparisons but a new physical-boundary probe
found a genuine fallback bug: DMA-size calculation left AX=0 before the staged
read, causing it to read the boot sector. V7 reloads the saved LBA at the staged
entry. The failed V6 reports remain available and are not integration evidence.

V7 matches all16 partial profiles for caller-buffer/disk contents, AX, flags,
stack, extended state and callback counts. Targeted last-track transfer requests
also match; unrelated mount traffic and reset-register low-byte values differ
in the complete BIOS logs and are retained. The18 seeded single-sector failure
profiles,13 ordinary edge profiles and initial6 profiles still pass. Patch replay
is byte-identical. Normal file write/verify regressions passed on V6's shared
batching/driver code; they were not rerun on V7's single raw-LBA reload change.

### Physical DMA-boundary profiles remain unresolved

`absoluteedges.py --dma` chooses the owned3000h transfer segment so FE00h/FF00h
actually cross a physical64KiB DMA boundary. Earlier offsets in a non-aligned
segment exercised segment-offset wrapping but did not necessarily cross DMA.
The13 profiles complete on both runtimes, but six recorded data/media outcomes
still differ after V7's fallback correction. For example, the reference FE00h
two-sector read leaves the second linear marker unchanged, while V7 fills it;
the corresponding reference write takes different second-sector data. The
single-sector FF00h write's sector hash also differs. These observations suggest
wrapping behavior but do not yet establish which address window is used.

The DMA probe currently samples two read-buffer bytes, not complete read-buffer
hashes, so even matching samples cannot prove full read equivalence. Next
capture complete linear and wrapped memory windows and BIOS addresses before
choosing compatible address semantics. Do not claim all13 DMA cases compatible
or promote V7 while this and raw/cache/handle coherence remain open.

V7 SHA-256: `eeb18d9c3dd1094b4fadef3c9af09312c3f9593c0d443c3e6145343faa11cf94`.

```sh
python3 research/probes/replayabsolute.py build/candidates/absoluteio-v7-new research/probes/absoluteio-v7-candidate.patch
python3 research/probes/absolutepartial.py
python3 research/probes/absolutepartial.py build/candidates/absoluteio-v7-new
python3 research/probes/absoluteedges.py --dma
python3 research/probes/absoluteedges.py build/candidates/absoluteio-v7-new --dma
```

Reports under `build/absolutepartial/{pcdos,eeb18d9c3dd1}/` retain authored
assembly and raw debug captures. Known differences:
`build/absoluteio-v7-dma-differences.json`. Validation:
`build/absoluteio-v7-validation.json`. Main/setup remain unchanged.

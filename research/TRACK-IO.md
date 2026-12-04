# Generic IOCTL track transfers

FORMAT uses AX440D/CX0861 and0841 through wrappers449E/44A9 and shared44B4.
Direct original-driver decompilations at0226:1021 (read),1028 (write),0E25
(set parameters) are retained with commands and hashes in
`build/pcdos-track-io-analysis/manifest.json`. Read/write entries set BIOS
operation2/3 then share packet decoding at102D. They load packet+3 into the
word atDS0133, packet+1 low byte intoDS0132, packet+5 intoAX, packet+7
intoCX and packet+9 as the far buffer pointer. Pseudocode and disassembly
are research material only. No recovered code is compiled into the clone.

`research/probes/trackread.py` supplies original COM probes and keeps A and B
disposable, with B readonly and unchanged whole-media bytes asserted. It saves
raw register/buffer records plus generated assembly and media/probe hashes in
`build/trackread/`. The retained captured-driver segment and FORMAT code provide
static provenance; these probes are fresh QEMU runtime evidence.

On1.44MiB B, packet fields head/cylinder/zero-based sector at+1/+3/+5,
count1 at+7, and caller far buffer+9 returned exact expected sectors for
(0,0,0), (1,0,0), (0,1,0), (0,0,17). All four PC DOS calls clear carry,
invoke noINT24 callback and return AXAB00 for this packet placement. The
success AX is an observed packet-return quirk, not a universal constant.
The candidate currently returns AX1/carry set, with no callback.

Invalid requests (0,0,18), (2,0,0), (0,80,0), (0,0,65535) each return
AX5/carry set withoutINT24 on PC DOS. Thus sector18 does not roll into the
next track, head2 is rejected and cylinder80 is outside this disk. These
are single-sector read observations only. Byte0 variants, count0/multisector,
segment boundaries, hard disks, I/O faults, cache coherence and writes still
need evidence. Packet immutability is not yet captured by this probe; its data
buffer guards are checked. No0861/0841 implementation has been promoted.


## Sector counts and packet byte0

Additional disposable read probes retain `-count2` and `-flags255` reports.
PC DOS returns exact1024-byte data for two-sector reads at (0,0,0), (1,0,0)
and (0,1,0), but rejects (0,0,17) with AX5/carry set instead of crossing
tracks. Packet byteFF succeeds on the four original single-sector positions;
this alone does not prove every bit is ignored on every operation.

The count0 probe failed its buffer-guard assertion. Its raw2256-byte PC DOS
output is preserved as `build/trackread/0bb823c244c0-count0-pcdos.bin`, with
parsed corruption in `-count0-failure.json` and the actual assertion traceback
in `build/trackread-count0.log`. Sector-pattern bytes overwrite the first saved
record and after-guards. This is not a complete valid zero-count oracle; later
records may reflect corrupted state. No GPLDOS comparison ran for that case.
Generated source was reconstructed using the new `--emit-only` path without
rerunning DOS. The probe now refuses overwriting partial raw evidence.

The attempted helper decompilation0A59 completed under
`build/pcdos-track-io-analysis/0a59/`. Contrary to its initial seed hypothesis,
it configures BIOS media parameters and restores no count validation; it is
not the packet-bounds validator. Retaining this exclusion avoids treating a
plausible call role as established evidence. The exact zero-count control flow
and safe compatibility policy remain unresolved.


The recovered shared handler102D loads countCX at1048 and reaches1080 without
a zero-count branch. It executes a transfer then decrements CX with LOOP at10CF;
initial CX0 therefore underflows. This statically supports the count0 corruption
observation, but does not establish the complete overwritten range or eventual
error path. The newly attempted0B16 export is retained with its manifest; it
assembles BIOS CHS and operation, retry state and transfer bookkeeping.

Before adding these interfaces, `research/probes/devicebpbsegment.py` builds an
original isolated storage change: all26 resident25-byte BPB slots move from the
kernel image to segment0620, offset0 (physical6200..6489). This is above the
private verification scratch6000..61FF and below root environment7000; the public
SFT ends54D1. Startup explicitly clears the slots, getter accesses switch DS,
cache/synthesis copies use ES0620, and BuildBPB returns segment0620 in its public
far pointer. This is an original memory-layout decision, not recovered code.
The candidate is56590 bytes with754 bytes remaining, compared with131 before.
Four selected suites and20 getter profiles passed; evidence is in
`build/device-bpb-segment-validation.json`. Full regression remains required.

Implementation constraint: raw track reads must work on unformatted volumes.
Routing them through a filesystem-mount-dependent read helper would defeat
FORMAT's purpose. Preserve raw-sector and cache-coherence behavior explicitly
when implementing0861, with invalid counts and buffer boundaries investigated
rather than inferred from the ordinary file path.


## Original raw-read candidates

`research/probes/trackreadcandidate.py` now builds original floppy0861 support
on the isolated external-BPB-storage candidate. It obtains physical geometry
through BIOS08, validates initial head/cylinder/sector, stages each BIOS02 read
through private0600 memory and copies512 bytes to the supplied far buffer.
It does not mount a filesystem. Fixed-disk physical addressing, media variants,
BIOS retries/fault mapping, buffer wraps and cache coherence remain open.
Count0 returns5 intentionally instead of reproducing the observed overwrite;
this is a stated compatibility difference, not a matching oracle result.

The first candidate matched status for the two-sector track-boundary case but
failed complete-buffer comparison: PC DOS transfers the first valid sector
before returning5, while v1 rejected the entire request. The mismatch remains
in `build/track-read-first-validation.json`; v1 source is preserved. V2 checks
the boundary for each transfer, preserving the successful prefix. V2 is56828
bytes with516 bytes remaining. All16 profiles in
`build/track-read-v2-validation.json` match full data-buffer hashes, AX through
DI, FLAGS and callback count (process DS/ES excluded). Profiles include zeroed
boot-sector media as well as valid, invalid and two-sector requests.

The probe's partial-output preservation guard initially matched other profiles
sharing a kernel prefix; the valid v2 invocation stopped before running DOS.
The guard now checks exact-profile raw filenames, preserving prior failed raw
captures while permitting independent profiles. The original rejection log is
retained as `build/track-read-v2-valid.log`; the subsequent valid run is retained
separately. V2 regression is running in `build/track-read-v2-regression.log`.
No candidate is promoted, and the earlier integration full suite is independent.


## Physical fixed-disk reads

The track probe now supports disposable24MiB IDE media with geometry50/16/63.
An initial readonlyIDE attempt was rejected by QEMU before DOS ran
(`build/track-read-fixed-reference.log`: Block node is read-only). Subsequent
probes use a disposable writable IDE backend and assert exact whole-disk bytes
after each runtime; the guest probe invokes reads only. The original startup
media remain unchanged.

The four default fixed-drive0861 calls returned physical disk sectors, including
the MBR forCHS0/0/0 and partition boot sector forCHS0/1/0 (packet head1,cyl0,
sector0, physicalLBA63). Thus partition-relative addressing would be wrong.
The initial fixed candidate correctly reads these sectors through BIOS80.
Invalid sector63, head16 and cylinder50 return5/carry set in both runtimes.
An extreme sectorFFFF call succeeds on PC DOS but returns unexpected aliased
data; the candidate rejects5. This is a retained compatibility gap, not a
successful invalid-input comparison. It remains unimplemented pending deeper
track-table index/wrap evidence.

Two-sector fixed queries revealed that this PC DOS default configuration reads
only one sector and returns success, leaving the second512-byte buffer portion
unchanged. Unlike the floppy loop, recovered1021 code has a fixed/extended
branch at1088..10A4 that calls the worker withDX1 then returns. Unit flag8 can
exchange the requested count intoDX before the branch. Its setter/default
semantics require further investigation; do not generalize to every driver.
The initial fixed candidate's full-buffer mismatch is preserved in its raw
`87181475f160-count2-hard24` report.

The corrected `track-read-fixed-v2` candidate uses one-sector fixed transfers
under the currently implemented default parameter state. It matches12 profiles
covering fixed single/count2 calls and floppy count2 behavior, including the
partial track-boundary case. Evidence is in
`build/track-read-fixed-v2-validation.json`; kernel56838 bytes,506 bytes free.
The prior floppy v2's five selected regression suites also passed, as recorded
in `build/track-read-v2-regression.json`. The corrected fixed candidate's
selected regression is running separately. Main remains unchanged.


## Original raw-write prototype

The existing original-driver1028 decompilation precedes this implementation.
`research/probes/trackwritecandidate.py` now builds original0841 support using
the reviewed physical read geometry/iteration path, with BIOS03 and private
0600 staging from the caller buffer before each sector. This bypasses filesystem
mounting. It preserves the observed fixed default count1 behavior and the
floppy successful prefix before a track-boundary error. Setter/alternate track
layout, VERIFY behavior, retry faults, cache coherence and buffer wraps remain
open; this is not a finished FORMAT clone.

`trackread.py --write` invokes0841 only on disposable images, resetting the
target before each runtime and retaining complete post-write disk hashes and
changed-sector lists. The12 initial write profiles matched PC DOS's entire
resulting disk bytes bySHA256, source buffer hashes, registers excluding process
DS/ES, FLAGS and callbacks. Floppy single writes changed sectors0,17,18,36;
count2 changed0,1,17,18,19,36,37. Fixed single writes changed0,17,63,1008.
Source runtime images were verified unchanged. The full results are under
`build/trackread/575daca430d0*-write.json`.

A further four protectedB profiles match error5/carry set, noINT24, unchanged
source buffers and unchanged entire target disk. Consolidated evidence is
`build/track-write-validation.json` (16 profiles). The candidate is56904 bytes
with440 remaining and is not promoted. Its five-suite regression is running
in `build/track-write-regression.log`. The preceding fixed-read candidate's five
selected suites finished successfully, separate from the full earlier
integration run that remains live.


## Setter state consumed by transfers

The track probe now accepts `--set-flags` and `--reverse-layout`. It first
retrieves a parameter packet, sets0840 with a complete512-byte-sector table,
records setter AX/FLAGS, then performs the original four track requests. This
makes table interpretation a paired runtime observation rather than an inference
from stored bytes. Source and target image preservation checks still apply.

On PC DOS, reversing the18-entry floppy table changes sector-index0 to read
physical sector18, and index17 to read physical sector1. Setting flag4 on the
fixed disk enables both sectors of a count2 request, unlike its default one-
sector result. The prior setter-state candidate retains table/flags but fails
these data comparisons; those raw mismatches remain under its5D5879 prefix.

`research/probes/tracklayoutcandidate.py` builds original table-index mapping
and fixed bulk-flag consumption on the isolated state candidate. It retains
logical sector indices separately from the physical sector byte selected for
each BIOS call. All12 profiles match PC DOS's complete buffer hashes, registers
(excluding processDS/ES), FLAGS, callbacks and setter AX/FLAGS. Reversed-table
writes also match the entire resulting disk hash. Results are in
`build/track-layout-validation.json`. Kernel57209 bytes,135 remaining.

This does not prove variable-sized descriptors, short/empty layout bounds,
cross-drive sharing of the original global layout, custom geometry limits,
cache coherence, BIOS failure/retry or VERIFY behavior. Those remain open.
The preceding state candidate passed all five selected suites; the new layout
candidate's selected regression is running separately. Earlier full integration
regression remains independent and live; main is unchanged.


## Short setter tails and corrected initialization boundary

New0/1-entry setter probes show PC DOS retaining the existing table tail:
sector index17 still returns physical sector18. The prior clone used zero or
uninitialized tail slots and failed those reads. Original boot-module0448
(file09EE) and saved runtime0070:0448 contain36 sequential descriptors, each
reserved word0 followed by sector1..36 and size code2. All144 bytes match.
The complete byte check rejected an initial63-entry hypothesis: bytes at04D8
are other data, not sequential descriptors. The setter's63-entry limit is a
separate observation. Exact mapping, hashes,36 rows and following bytes are
retained in `build/pcdos-track-io-analysis/default-layout-table.json`.

The isolated initialization builder now defaults to `track-layout-init-v3`,
initializing36 entries and preserving the table tail after short setters. Earlier
candidates initializing63 are retained, unpromoted. A64-entry setter probe also
corrected the prototype's assumed error12 to observed error5. V3 matches12
paired profiles covering0/1/64-entry setters and subsequent reads, including
complete buffers, setter AX/FLAGS, register/FLAGS/callback results except
processDS/ES. Evidence: `build/track-layout-init-v3-validation.json`.
The kernel is57239 bytes (105 bytes free). The extreme sector-index alias,
initial table data beyond entry36, variable sizes, geometry, cache and fault
semantics remain unresolved. No promotion or complete setter claim follows.


## Boot-only EBR scratch lifetime

The original clone's visited-EBR-LBA array occupies512 kernel-image bytes and
is used only during discovery; its sole call chain is disk_init_links ->
fs_discover -> fs_discover_extended. Device BPB cache/query/verification consumers
start after discovery. `research/probes/ebrscratchcandidate.py` reuses private
0600:0000..01FF for this boot-only list, preserves128-entry cycle detection,
and preserves ES on every discovery exit. No stack/image bound is relaxed.

The initial candidate failed a logical-partition comparison: it left ES pointing
to the list before fs_read, so the next sector destination used the wrong
segment. The failed source/log/report remain under `ebr-scratch`. V2 restores
ES=CS before the sector read and re-establishes scratchES only around visited
list access. All six selected suites pass: kernel limits, primary partitions,
logical ordering, malformed/cyclic chains, logical capacity and VERIFY flag.
Evidence: `build/ebr-scratch-v2-regression.json`. Kernel56838 bytes with506
remaining, saving497 bytes against the query candidate. This is still isolated.


## Primary/logical track origin and physical cylinder endpoints

The new `fixedtrackview.py` probe controls sector tags in disposable copies of
a100/16/63 image and compares C:/D:0861 requests. Native C: coordinates use the
physical disk origin; logical D: adds the EBR's cylinder origin49392 (49cylinders),
not the data boot offset49455. Original0226:0B16 decompilation was reviewed before
implementation:0B40..0B47 checks unit+47 and adds unit+49 to the requested cylinder
before BIOS packing. This explains why a raw logical BPB hidden value49455 made
the earlier native FORMAT probe write too far forward; relative63 is correct.

Frozen FCB-v8 maps every fixed request directly to BIOS80 without an EBR offset.
Its actual read mismatches are retained in `build/fixed-track-view-v8/`. Separate
original v9 computes the EBR origin from absolute volume base minus its relative
hidden field, divided by BIOS heads/SPT. Its translated-cylinder precheck is too
strict: BIOS08 reports a usable range smaller than the complete physical image.
V10 fixes logical cylinder50 (physical99) but still rejects primary cylinder99.
Both native endpoint observations and failed candidates remain retained.

V11 keeps floppy bounds but lets BIOS fixed-disk transfers determine cylinder
errors, matching native behavior. Native and clone both accept primary99 and
logical50 at physical99792 and reject primary100/logical51 outside the100-cylinder
image withAX5/CF1 and noINT24. Unspecified successAX is not asserted universal.
All11 read coordinates match complete expected sector payloads.

Seven controlled write requests (including duplicate access to the last physical
cylinder) and five writes on an unformatted logical fixture also match native
carry/error/callback results. Complete expected-image comparisons pass; the only
changed sectors are1008,50400,98784,99792, with identical final native/clone hashes.
This API can address physical sectors beyond the logical data extent; FORMAT
must bound its own intended volume writes. The checks operate only on disposable
copies, and canonical source/kernel images remain unchanged. Raw written sectors,
input reconstruction metadata, hashes and reports are retained.
`build/fixed-track-v11-validation.json` links all23 request comparisons.

Four existing floppy reads, four two-sector floppy writes (including the native
partial mutation before a crossing-track error), and four primary fixed reads
also match on v11. Write output hashes/deltas and guarded buffers agree. See
`build/track-v11-regression-validation.json`. V11 kernel57120bytes remains224
bytes below the unchanged56KiB limit. It is not promoted. Fault/retry policy,
cache coherence, wider/nonaligned layouts, other BIOS disks and full regression
remain open. Clone FORMAT hard-disk support has not been implemented merely by
providing this required transfer primitive.

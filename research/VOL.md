# VOL and root volume-label searches

## Decompilation inspected before implementation

Supplied COMMAND hash:
6bdab428500f5d57d099e63d63f5e4f4f0c1c4708920618aa734e239d1c0f239.
The saved command table maps VOL to transient1E9E, file offset17678, flags3.
Existing whole-program exports in build/pcdos-command-copy-registers-v1 were
reviewed first:1E9E,1EC2,2480,2469,05C4/05D3 and05EA. The far-dispatch helpers
retain incomplete target/register/FLAGS semantics. Supplied assembly1E9E..1F7A
confirms an extended attribute8 FCB at55, AH1A followed by AH11 at1F1C..1F29,
an eleven-byte label copy, and AH6900 serial query at1F5C..1F66. The optional
INT2F B7 helper path and full message/critical-error behavior remain unresolved.
Disassembly is retained in build/vol-analysis/vol.asm with provenance manifest.
The source transient is the hash-checked saved extraction under
build/prompt-hook-analysis. No new full recovery is claimed.

Before changing kernel search behavior, whole-kernel exports5C23 (AH11),5D3C
(AH4E),A6CB and6A78 were also reviewed. These retain incomplete shared path,
segment and flag assumptions. Native direct calls below establish the measured
root behavior; successful whole exports alone do not establish full recovery.
Kernel source hash remains
8e1283bb4421ff003a5b6097f6c3b7aa577258e7913a525b8be70acf2930bff6.

## Controlled native fixtures

research/probes/volreference.py controls the boot serial to1234ABCD, the BPB
label to BOOT LABEL, and the actual root label independently. It captures25
initial grammar cases,15 additional grammar cases, three queries under each
of four labels, and three subdirectory queries:55 total. Labels include short,
full eleven-character, spaces and embedded dots. Native prints the root label
as eleven bytes, preserving padding/dots; it does not substitute the BPB label.
The serial displays as1234-ABCD. No-argument and explicit drive queries preserve
cwd. Recorded successes and diagnostics preserve status7. Help wins over the
recorded malformed arguments. First-operand validation precedes extra-operand
errors; separator and diagnostic trailing-space behavior is retained exactly.

The first v1 fixtures incorrectly removed labels only when attribute equaled08.
The supplied label DISK      1 has attribute28, so it survived and was printed
instead of the requested labels. Those reports remain retained as failed fixture
evidence, not authoritative label comparisons. The corrected prepare_volume
removes entries with the label bit and asserts the resulting root labels.
Authoritative references: build/command-vol-v2-reference.json, the short/full/
spaces v2 references, dot-v1, more-v1 and cwd-v1 references.

## Original frontend and parser corrections

src/commandvol.inc uses public DOS calls: AH47 for explicit-drive validation,
an owned DTA and extended FCB AH11 for raw labels, and AH69 for the serial.
It restores its saved DTA and preserves the preceding command status. Existing
authored output buffers/messages are shared with other builtins; recovered
vendor code is not compiled or packaged. Makefile, HELP and packaged README
expose VOL. Earlier source is under research/baselines/pre-command-vol.

The first implementation missed adjacent VOL/?; its two output/error differences
remain in build/vol-before-token-validation-v1.json. Additional grammar probes
found14 differences, retained in build/vol-more-before-validation-v1.json.
Corrections include first-drive/format validation before extra operands,
comma/semicolon tails after a valid drive, adjacent comma/equals command tokens,
switch/keyword diagnostics, and the observed detail-token trailing separators.
These changes do not establish the complete parser grammar.

## Kernel root-search correction

VOL from IFDIR exposed a kernel issue: native still reports the drive's root
label; clone FCB search returned none. The three stdout differences remain in
build/vol-cwd-before-validation-v1.json. research/probes/volapireference.py
authors two direct extended-FCB searches and three AH4E attribute8 searches from
IFDIR. Native finds the root label for default/explicit FCB drives and relative,
drive-relative and rooted handle paths. Clone originally failed the four relative
forms (eight error/label differences in build/vol-api-before-validation-v1.json).
The first native direct probe could not find VAPI.COM after changing cwd because
the fixture did not control PATH. That raw failure remains in vol-api-v1; the
corrected v3 reference uses an explicit root executable path.

src/search.inc now selects root cluster0 when preparing a volume-label search,
after validating the path and mounting the drive. The FCB wrapper shares this
AH4E path. This leaves cwd unchanged. Earlier source is retained under
research/baselines/pre-volume-search-root. The v5 direct clone report matches
the five defined error/label results in build/vol-api-v5-validation.json.
Full DTA bytes and other register/FLAGS effects are retained only as raw evidence,
not asserted equivalent by this comparator.

## Extended boot-signature query follow-up

The saved whole-kernel AH69 entry4E8E and shared IOCTL dispatcher5FA4 were
inspected before this extension. The latter routes requests into the block
driver; its pseudocode does not establish all driver semantics. No new complete
recovery is claimed. Native controlled-media calls supply the measured rules.

volreference.py now accepts explicit signature/serial fixture values. Native VOL
omits the serial line for signatures00 and28, but retains the root-label line.
Signature29 prints the existing serial line. The old clone printed the serial
for all three; the two before-comparisons are retained in
build/vol-signature-*-before-validation.json. These fixtures alter disposable
BPB bytes only; source images remain hash-checked and unchanged.

research/probes/mediaidapireference.py authors direct AH6900 and IOCTL0866 calls
with a level0,25-byte caller buffer. For00/28 native returns carry1/error5 and
leaves every caller byte unchanged. For29 it succeeds and returns the controlled
serial, BPB label and filesystem identifier. The two routes produce the same
buffer/error results. Raw success AX is retained but excluded by
tests/mediaidapi.py; other registers, extended errors and FLAGS beyond carry are
not asserted equivalent. Per-stem source/COM files remain under build.

src/mediaid.inc now checks signature29 before copying to the caller. The shared
IOCTL route receives the same validation. Earlier source is under
research/baselines/pre-mediaid-signature. Candidate
build/candidates/mediaid-signature-v1 passes six direct route/signature calls,
nine VOL queries and packaged boot/COPY/reboot. COMMAND bytes are unchanged from
command-vol-v4. All seven payloads match an independent isolated rebuild.
Evidence hashes: build/mediaid-signature-integration-v1.json.

The follow-up research/probes/mediaidsweep.py runs every signature byte value
through both public query routes on independent disposable fixtures. The complete
result is build/mediaid-byte-domain-v1.json:512 native/clone comparisons pass.
For both routes,29 is the only successful byte value; all other255 values return
carry1/error5 and preserve the full caller buffer. Each comparison's evidence
hashes, report hash, image identity and complete256-value route membership were
independently rechecked after the sweep completed. This closes the signature-byte
domain for this level0 FAT12 drive/buffer fixture, not other BPB/drive/buffer or
write-subfunction behavior. No implementation or image bytes changed in this audit.

## Candidate and remaining work

build/candidates/command-vol-v4 passes55 shell cases, five direct calls, packaged
boot/COPY/reboot,43 prior batch cases and FAT12/FAT16 persistent writes. All seven
payloads match an independent isolated rebuild. Evidence hashes are recorded in
build/command-vol-integration-v4.json. No supplied binary was modified or packaged.

Further syntax, masks and explicit paths, multiple drives/drive aliases, multiple
labels, unmeasured boot signatures, missing serial support, malformed
media, critical Retry/Fail/Abort and output failures remain unverified. Full
FCB/DTA lifetime and DOS internal/TSR interactions remain open. The root-search
change is supported by the five attribute8 paths; it does not prove all search
attributes, path-error precedence or every filesystem scenario. VOL, kernel,
COMMAND and whole-program recovery remain incomplete. AH6901 setting and full
media-identifier subfunction/buffer/drive semantics also remain unfinished.

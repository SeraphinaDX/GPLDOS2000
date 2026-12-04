# TRUENAME and AH60

## Recovery inspected before implementation

The supplied COMMAND hash is
6bdab428500f5d57d099e63d63f5e4f4f0c1c4708920618aa734e239d1c0f239.
build/pcdos-re/shell-command-table.json maps TRUENAME to transient239F,
file offset18959, flags3. The existing whole-program export at
build/pcdos-command-copy-registers-v1/analysis/functions/2000_239f.c was
reviewed, along with2480,2469,1F7A,5491,5498. The frontend parses a single
operand, substitutes a dot for no operand, appends a dot to drive-only forms,
calls AH60, and emits a leading blank line on success. The export retains
incomplete register/flag assumptions and shared message-parser uncertainty.

The supplied IBMDOS hash is
8e1283bb4421ff003a5b6097f6c3b7aa577258e7913a525b8be70acf2930bff6.
The captured dispatch in build/pcdos-re/dispatch.json maps AH60 to0006:AA3D,
candidate source offset27869, with an exact32-byte prefix match. The saved
whole-kernel export build/pcdos-kernel-whole-v19 was reused: AA3D, AD0A,
A72D, A8A6, A90B, and4ED5 were inspected. The entry calls shared path
processing and copies its successful result. This is whole-export reuse,
not a claim that every function, indirect target, overlay, gap, or flag has
been fully recovered. Existing whole-program recovery limitations stay open.

## Native evidence

research/probes/truenamereference.py records44 shell cases, including six from
IFDIR. Results: build/command-truename-v1-reference.json. Each establishes
status7 first and queries cwd afterward; stdout, stderr and child status are
retained separately. TRUENAME accepts nonexistent paths without disk lookup,
truncates long components to8.3, expands stars into question marks, normalizes
case, and preserves ordinary trailing separators. Above-root traversal fails.
Unqualified device names have the form `A:/CON` and bypass cwd. Rooted and
directory-qualified device spellings remain ordinary lexical paths. Help
takes precedence over the recorded malformed tails. All recorded results
preserve the preceding status and cwd.

research/probes/truenameapireference.py authors a COM probe for52 direct AH60
AL0 calls from each of root and IFDIR. The native v2 references are
build/command-truename-api-v2-reference.json and
build/command-truename-api-cwd-v2-reference.json; initial36-call v1 reports
are also retained. The probe captures carry, AX, returned SI/DI and all128
destination bytes initialized with CC. Empty/bare-drive inputs fail2 even
for an invalid drive. Nonempty invalid-drive paths fail3. The destination
remains unchanged on measured failures. Raw success AX differs with internal
state and is retained but excluded from comparisons. Other registers and
extended errors are not captured.

## Original implementation and checks

src/truename.inc adds an independent lexical kernel service with private
input/output buffers. It does not call the filesystem lookup walker. The
original frontend in src/commandtruename.inc uses this public service and
the existing shell diagnostic emitters. Build dependencies, HELP and packaged
README include the command. No recovered vendor source or supplied binary
was modified or packaged. Earlier kernel/COMMAND/Makefile sources are retained
under research/baselines/pre-truename.

Candidate build/candidates/command-truename-v1 passes44 shell cases in
build/truename-v2-validation.json. The same kernel bytes as
build/candidates/kernel-truename-v1 pass104 direct calls in the two
build/truename-api*-v3-validation.json reports. tests/truenameapi.py compares
carry, error AX, all destination bytes and returned SI/DI; it excludes raw
success AX. All43 batch cases,32 parent-path CD/CHDIR cases and24 COPY cases
match their saved native references. Boot/COPY/reboot and FAT12/FAT16 persistent
writes pass. All seven packaged payloads match an independent isolated rebuild.
Evidence hashes: build/command-truename-integration-v1.json.

## Streaming, malformed components and buffer overlap

Before extending the service, the saved whole-kernel A928, AA9A, 8B8B, 8B25
and4EDE exports were also inspected. A928 explicitly retains warnings about
removed unreachable blocks; these exports still cannot establish all register
and flag semantics. Native calls supply the measured constraints below.

The extended probe has44 edge cases,42 length/grammar cases, and three52-call
overlap profiles. Every edge/length profile runs from both root and IFDIR.
The original service disagreed in66 and61 fields for the edge profiles;
build/truename-edge-before-validation-v1.json and its cwd counterpart retain
the failures. Raw names of126,127,128,255,512 and1024 characters all truncate
successfully to eight characters. The measured ordinary output boundary is133
characters plus NUL. Its cwd prefix counts toward that boundary. A prefix that
overflows before a later parent cancellation still fails. Malformed intermediate
components fail3; malformed final components fail2. The forbidden characters
tested after the eighth basename character are still rejected. Trailing spaces
in the retained basename/extension are trimmed, while internal and extension
leading spaces are retained in measured forms. UNC components use the same
8.3/wildcard and parent normalization rather than a verbatim uppercase copy.

The first length probe used256 destination bytes. A device suffix of255 bytes
exceeded that observation window. Its v1 reports are retained but superseded
by the v3 native reports with512-byte windows, not used as complete evidence
for that device case. The regenerated source and COM are saved under the
per-stem build/*-artifacts directories with hashes in each new report.

src/truename.inc now reads the caller's source through ES and converts ordinary
paths in a134-byte work buffer. Validated unqualified device spellings preserve
their complete suffix. Their output uses a direction-aware copy and writes the
drive prefix afterward, supporting input/output overlap. COMMAND reserves134
result bytes too. The earlier implementation is retained in
research/baselines/pre-truename-stream/truename.inc.

Candidate build/candidates/truename-stream-v3 matches432 direct calls: the104
original calls,88 edge calls,84 length/grammar calls and156 overlapping-buffer
calls. The latter cover identical buffers and a16-byte displacement in either
direction. tests/truenameapi.py compares every captured destination byte, carry,
error AX and returned SI/DI, and verifies fixture identity when hashes are
available. The input-before display decodes output at offset16; full-buffer
comparison also covers the preceding input bytes. Raw success AX remains
excluded. Final integration evidence is build/truename-stream-integration-v3.json.

## Open compatibility and recovery

The measured output boundary and long raw inputs above are covered; other
length combinations, cross-segment aliasing, segment wrap and complete path
overflow error precedence remain unverified. General malformed-name
grammar, all delimiters, adjacent command syntax, nonzero AL, all register and
extended-error effects, multi-drive/CDS mappings, DBCS/locale, custom devices,
UNC edge cases, redirector hooks and failure recovery require further evidence.
The fixed device-name list is not a complete installed-driver lookup model.
The command and kernel service remain partial. The full kernel and COMMAND
milestone is incomplete.

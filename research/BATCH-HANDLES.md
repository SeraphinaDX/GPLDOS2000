# Batch reader lifetime and child handle inheritance

Native extended-open measurements exposed an extra handle in clone children
when run directly from AUTOEXEC. The extended-open oracle now uses a completed
AUTOEXEC profile, but the shell difference remains in project scope.

Before extending the shell, saved whole COMMAND outputs were inspected:
transient05C4/05D3 are DOS gateways; native file API entries through that gateway
report caller05D0 and do not identify the batch reader's original call site.
Transient2BF3 opens a candidate file and reads its first two bytes before close;
3161 relates to pipe input. A direct resident04DD pseudocode lookup found no
separate saved function. These facts do not establish full reader recovery;
additional stack/source mapping and whole-export review remain needed.

research/probes/batchhandletrace.py starts after AUTOEXEC, then launches a
secondary interpreter running two authored children from I0.BAT. Its parent
INT21 entry hook records open/read/seek/close/EXEC and sampled pathnames; each
child records JFT occupancy before opening and closing NUL. Supplied images
remain unchanged. Reports: build/batch-handle-native-v1.json and gpldos-v1.json.
The original parent hook was extended to record AH3F/42/4B and AH6C filenames
from DS:SI; other path samples use DS:DX. It is still entry-only instrumentation.

Native opens A:\I0.BAT with AX3D20, seeks and reads in32-byte requests, then
closes handle5 before each HCHILD EXEC. Both native children have only slots0..4
occupied and obtain handle5 for NUL. Clone keeps its batch reader handle5 open
while executing each child; slots0..5 are occupied and NUL returns6. Six field
mismatches are retained in build/batch-handle-comparison-v1.json.

A noninherit flag alone would fix child JFT occupancy while retaining an open
parent file/SFT, unlike the observed close-before-execute behavior. The original
reader needs a saved filename/position and proper close/reopen semantics,
including CALL context, GOTO, drive/current-directory changes, EOF and failed
reopen handling. None of that broader implementation is claimed complete yet.

## Original reader lifetime implementation

Further whole transient inspection found saved reopen helper0E67: it loads
filename at context+20 and 32-bit position at context+8/+A, opens with AX3D20,
then seeks and resets its read buffer. Close helper0E52 issues AH3E. The saved
0A97 pseudocode/assembly advances the 32-bit position while reading a buffered
chunk. These saved exports were inspected before modifying the clone; register,
segment and whole-recovery limitations remain open.

The original clone now saves an absolute batch path and32-bit position,
closes after reading each line, then reopens/seeks before the next line. GOTO
resets saved position even while closed. CALL saves the compact reader fields;
separate bounded path slots avoid adding a full pathname to every stack frame.
Previous source is retained at research/baselines/pre-batch-reader-lifetime/.

Candidate batch-reader-v1 fixes the two-child JFT/free-handle trace: only slots
0..4 are inherited and each child obtains5. Native and clone both close their
reader before child EXEC. Thirty-eight paired CALL/SHIFT/GOTO/basic EOF/chaining
cases pass (build/batch-reader-v1-validation.json). Packaged boot/COPY/reboot
checks pass as well.

Five additional cases cover directory changes, CALL changing cwd, GOTO after
cwd changes, absolute chaining after cwd changes, and eight nested CALLs.
The cwd cases match; the eight-CALL case exposed an existing runner off-by-one:
the root reader plus eight allowed CALL frames needs nine runners, while the
clone allowed eight total. Candidate batch-reader-v2 adjusts that bound.
The failing43-case before-fix report is retained. Full native nesting/chain
limits, redirect lifetime and read/reopen/media recovery remain open; no full
batch or COMMAND completion is implied.
The corrected candidate passes all43 paired cases, including eight CALLs and
cwd-sensitive reader resumption (build/batch-reader-v3-validation.json).
The two-child handle/close trace also passes the retained native comparison
(build/batch-handle-v3-validation.json); tests/batchhandles.py makes this check
repeatable without requiring matching internal SFT IDs. These are recorded
profile passes, not complete nesting, redirection or failure recovery coverage.

## Long direct chains and batch-invocation redirection

research/probes/batchchainreference.py records four24-link native profiles:
plain/direct, redirected/direct, plain/CALL and redirected/CALL. The prior
clone stops after eight links and retains output redirections across batch
execution. Native completes all24 and leaves each batch-invocation target empty,
with script output on the preceding stdout. The before-fix report retains96
field differences (streams and observed target files).

Saved whole transient helpers2EE4/2F08/2F50 were inspected during investigation;
they contain redirection application work and are not independently proof of
cleanup timing. The native runtime streams and empty target files establish
the measured behavior used by the original implementation.

Candidate batch-chain-v1 distinguishes direct replacement from a new/CALL
reader. Direct chains return to the existing reader loop instead of recursively
allocating another runner. Before interpreting a switched batch, invocation
redirections are restored, retaining the created target files. All four long
profiles match native output/status and observed target contents/metadata in
build/batch-chain-v2-validation.json. All43 prior batch cases also pass in
build/batch-reader-v4-validation.json. Earlier source is retained under
research/baselines/pre-batch-chain/. Input redirection, failure/media recovery,
complete nesting/chain limits and full COMMAND compatibility remain open.

## Controlled inherited stdin and redirect targets

The eight-case batchredirectreference.py profile records inherited stdin from
BASE.DAT, alternate stdin from ALT.DAT, direct and CALL switches, combined
input/output redirects, append output, a missing input file, and relative and
absolute paths. The parent launcher installs the controlled input handle before
EXEC; an ordinary COM input-redirection case provides a control. Targets and
input files are inspected after execution, including both FAT mirrors.

The retained native and clone reports are
build/command-batch-redirect-v1-reference.json and
build/command-batch-redirect-v1-clone-gpldos.json. Comparison in
build/batch-redirect-v1-validation.json finds one difference: missing redirected
input produces native stderr `File not found` but clone stderr `Bad command or
file name`. All other recorded streams, statuses, file contents, sizes and
attributes match. Clock timestamps are retained but excluded. The shared COPY
comparator was reused for its stream/status/logical-file comparison; its generic
limitations text names COPY and does not describe this probe's scope.
This does not establish complete redirect error recovery or batch compatibility.

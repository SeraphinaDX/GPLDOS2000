# PAUSE compatibility investigation

## Saved whole-program recovery inspected first

Before implementation, saved whole COMMAND transient functions2000:1C25,066C,
28B6 and the assembly listing were inspected in
build/pcdos-command-copy-registers-v1. 1C25 prints the message selected by936F,
calls066C, then prints the newline message. 066C saves/restores the interim DBCS
console flag through AX6302/6301 around flushed input AX0C08 and a second flush
AX0C00. Saved message resources confirm the prompt itself already ends CRLF,
so successful PAUSE output includes two CRLF sequences in total. Help text is
also retained in build/pcdos-command-message-resources.json. The whole-program
register/segment, indirect-flow and unresolved-coverage limitations remain open.

Original implementation: src/commandpause.inc. It implements the measured prompt,
flushed non-echoing byte read, final flush/newline and observed help recognition.
No recovered vendor code was copied. The original implementation does not yet
reproduce the DBCS state protocol; that remains open.

## Native profiles and implementation corrections

research/probes/pausereference.py installs a controlled inherited KEYS.DAT input.
After PAUSE, an authored COM reads four bytes, making consumed input observable.
Native PAUSE consumes one byte without echo; help consumes none. Ordinary operands
and invalid-looking switches pause rather than reporting an invalid switch.
Help requires the standalone /? form after accepted separators: /?extra and
/? /X pause, whereas = /? and adjacent comma /? select help in the recorded cases.
Output redirection captures the prompt/newlines in PAUSE.TXT. NUL input returns
without consuming the previous input file.

Initial clone runs on command-pause-v1 timed out after entering the eighth case,
PAUSE <NUL: the kernel retried NUL zero-byte reads forever. These are actual
twenty-second boot-observation failures, not missing implementation tests being
counted as passes. The console path's disk-EOF retry was being applied to NUL.

Saved kernel whole exports0006:50C2 and505E and existing console EOF research were
inspected. Those pseudocode exports retain flag/indirect-call limitations; direct
native calls establish the measured NUL behavior. nulinputreference.py independently
opens NUL on stdin and invokes AH01/07/08 and AX0C01/0C07/0C08. All return AL0,
with the two echoing calls each emitting a NUL byte. The kernel now returns the
zero character for its built-in NUL device after a zero-byte read, while disk
EOF still retries. Baseline: research/baselines/pre-console-nul-input/console.inc.

References: build/command-pause-v3-reference.json (16 cases), and
build/command-nul-character-input-v1-reference.json (six direct service calls).
Candidate build/candidates/command-pause-v2 passes in
build/pause-v4-validation.json and build/nul-character-input-validation-v2.json.
The reused COPY/batch comparators compare recorded streams/status/logical files;
their default limitations text does not describe these specific profiles.

## Live keyboard observation

pausekeyboard.py uses QMP to send an actual A key after capturing the visible
prompt. Plain PAUSE, PAUSE /X and PAUSE /X /? resume the batch without echoing A,
print the observed trailing newline and preserve preceding status7. Native and
clone prompt/final screen regions and exit statuses match in
build/pause-keyboard-validation-v3.json. Raw runs are
build/pause-keyboard-native-v2.json and build/pause-keyboard-gpldos-v3.json.
The initial keyboard fixture used status0; the later fixture explicitly seeds7.
The common keyboard harness adds an optional question-mark requirement switch;
existing callers retain their default requirement.

The disk-EOF regression uses the existing bounded consoleeof.py test with the
candidate package. AH01/07/08 must still not return during two-second observations;
the NUL correction must not fabricate data at ordinary file EOF.
All three bounded observations pass in
build/pause-kernel-disk-eof-validation-v1.json. An independent isolated rebuild
matches all payloads. build/command-pause-integration-v2.json binds the recorded
checks to the candidate image.

## Remaining scope

Ctrl-C/Break and batch termination responses, extended keys, typeahead flush
timing, DBCS state, custom devices, read/close failures, full grammar and repeated
interactive use remain unverified. Help/README discovery and the normal boot,
secondary-shell, COPY and reboot checks pass on the candidate. These are partial
PAUSE/kernel results, not completion of the first milestone.

## Extended keys and secondary /C Ctrl-C

The real-key fixture now sends F1 and Up Arrow through QMP. Both resume PAUSE
without echo. An authored following program queries AH0B and nonblocking AH06:
native and clone both report no available input, AL0/ZF1. No scan-code half remains
for the following program. build/pause-extended-validation-v3.json compares these
results and the visible prompt/final screens. The parent also verifies its INT23
vector is restored after the child interpreter exits.

For Ctrl-C during PAUSE in a secondary COMMAND /C batch, native stops the batch
without the following `resumed` line and returns normal status0007, preserving
the preceding errorlevel. The prior clone returns0100 (Ctrl-C termination).
The initial fixture incorrectly expected a subsequent Y/N confirmation and failed
because native had already completed; that failed observation is retained in
build/pause-ctrl-c-native-v1.json and its failure image. The corrected native
fixture sends only Ctrl-C and establishes the secondary /C behavior; primary
COMMAND may have different policy and is not inferred from this result.

The saved whole-program source/runtime exports remain the research basis.
Transient13BA..13D1 shows an INT23 save/install helper used on the DIR path; it
does not establish PAUSE's full break lifecycle. The resident/transient gateway
and handler recovery remains incomplete. Runtime status/continuation observations
establish the specific contract implemented here, without claiming recovery of
the full native break policy.

Candidate build/candidates/command-pause-v3 temporarily installs an original
INT23 handler around PAUSE's read only when running COMMAND /C. It exits through
public AH4C with the shell's preceding status. Normal read completion restores
the prior handler explicitly; cancellation relies on normal DOS process-vector
restoration. The permanent/interactive shell path is unchanged. Earlier PAUSE
source is retained in research/baselines/pre-pause-ctrl-c/.

build/pause-ctrl-c-validation-v4.json matches native cancellation output/status
and the caller's restored INT23 vector. The stronger follow-up profile EXECs an
authored program from that same caller after cancellation: both execute it and
receive status0009 (build/pause-ctrl-c-recovery-validation-v5.json). This verifies
the measured recovery, not all global MCB/SFT state. All16 redirected cases still
pass (build/pause-v5-validation.json); extended-key cases and boot/COPY/reboot
acceptance also pass. No kernel change was required for this correction.

Primary-shell cancellation, Ctrl-Break, other cancellation points, custom prior
handlers, DBCS and typeahead timing remain open. The passing secondary /C case
does not establish complete batch termination or PAUSE compatibility.

## Primary console batch cancellation

pauseprimary.py records PAUSE in a batch launched from the permanent shell.
Native Ctrl-C prints a blank line and `Terminate batch job (Y/N)?`. Yes cancels
the active batch and its CALL callers, prints the measured extra blank line and
returns to the prompt. No continues the batch. An invalid X is echoed followed
by a newline and another question; lowercase y is echoed in lowercase and accepted.
Status7 remains set in all recorded cases. Ordinary A resumes without a question.

The first fixture sent only Ctrl-C and correctly stopped at the native question;
its failure report/image are retained in build/pause-primary-native-v1.*.
The previous clone instead exited and reloaded COMMAND, with no question:
build/pause-primary-gpldos-before-v1.* retains that failure. The revised fixture
captures each prompt, sends the selected answer and runs CHECK.BAT afterward.
That checks ERRORLEVEL7 (including absence of ERRORLEVEL8), the environment and
a following executable. Later fixtures initialize KEEP=initial at startup and
change it to survives inside the job, so rerunning AUTOEXEC cannot imitate retained
job environment. Nested and ordinary-key profiles also compare INT23 before/after.
Probe and fixture hashes are retained in those later raw reports.

The native vector observed by the query fixture enters resident014B. Existing
runtime whole-program analysis maps its014B gateway through slot010C; the saved
resident snapshot selects096E. The saved096E export and its listing, plus
0C5F/0C89 and0DB9, were inspected before implementation. They show temporary
standard-handle routing for the prompt, repeated choice reads, CALL-context
cleanup and resident recovery. The decompiler explicitly warns about bad
instruction data, stack tracking and indirect jumps in096E; the full native
break/recovery graph is not recovered. The observed choice/status/UI contracts
are established by runtime results, not inferred from that pseudocode alone.

For primary batch PAUSE with both streams recognized as console, the original
implementation polls raw DOS input and handles Ctrl-C on its own normal stack.
It asks and echoes the native-observed choices without terminating/reloading the
interpreter. Yes sets a shared cancellation flag; every active batch reader then
closes through its normal path. The flag is outside the saved CALL context and
clears only when all runners unwind. An initial candidate accidentally saved the
flag in each CALL frame and resumed the parent; its failing native comparison is
retained in build/pause-primary-nested-before-validation-v4.json. Earlier source
is retained in research/baselines/pre-primary-pause-cancel/.

Candidate build/candidates/command-pause-primary-v3 passes seven measured primary
profiles: build/pause-primary-{yes,no,invalid,lower,nested-yes,nested-no,normal}-validation-v6.json.
The comparator normalizes only startup text and the fixture's configured prompt
prefix (native PREADY> versus the clone's fixed A> plus blank), leaving PAUSE
spacing, choice echo, continuation and following state visible. The first
comparison versions retained failures for that known configured-prompt spacing;
they were corrected in the comparator without changing the runtime evidence.
Nested Yes/No and ordinary-key profiles verify the unchanged INT23 vector.

All43 prior batch scripts,16 redirected PAUSE profiles, secondary /C Ctrl-C with
following EXEC/vector recovery, and boot/COPY/reboot also pass on this candidate.
Reports are build/batch-reader-v8-validation.json, build/pause-v6-validation.json
and build/pause-ctrl-c-validation-v6.json. The kernel is unchanged.

This does not cover primary direct PAUSE outside a batch, redirected/device
streams, custom INT23 handlers or TSR/idle-hook interaction, Ctrl-Break, nested
Ctrl-C during confirmation, full typeahead timing, DBCS or arbitrary CALL depth.
Raw-input polling differs from the native blocking internal call path; behavior
under hooks and idle callbacks remains a compatibility question. The measured
console path is partial progress rather than full PAUSE or COMMAND completion.

## Direct primary console PAUSE

pauseprimary.py now has a direct mode: a preparation batch changes KEEP from
its startup value and seeds status7, then the harness types PAUSE at the primary
prompt. Native Ctrl-C prints ^C and returns to that prompt without a Y/N question.
The following state check confirms status7 and KEEP[survives], and a query compares
the INT23 vector before/after. Ordinary A resumes without echo and has a different
measured newline sequence before the next prompt. Native reports are
build/pause-primary-direct-native-v1.json and
build/pause-primary-direct-normal-native-v2.json.

The original primary console input path now also applies outside a batch. Ctrl-C
prints the observed direct cancellation text and returns on the normal interpreter
stack; it does not set the shared batch-cancellation flag. Ordinary direct input
retains the extra observed newline. A first candidate missed that newline and its
failed comparison is retained in build/pause-primary-direct-normal-validation-v2.json.
Previous source is in research/baselines/pre-direct-primary-pause/.
Existing saved whole resident096E analysis and its incomplete stack/indirect-flow
recovery remain the research basis; no new full-handler recovery is claimed.

Candidate build/candidates/command-pause-direct-v2 passes both direct comparisons
(build/pause-primary-direct-validation-v3.json and
build/pause-primary-direct-normal-validation-v3.json), including vector/state
checks. The nested Yes profile still matches
(build/pause-primary-nested-direct-candidate-validation-v3.json), and the packaged
boot/COPY/reboot test passes. The kernel is unchanged. The comparator continues
to normalize only the fixture's configured prompt prefix and startup text.

These direct results are limited to console stdin/stdout with no custom break
handler. Redirection, custom handlers and idle hooks, Ctrl-Break, repeated nested
breaks, DBCS and complete typeahead/interactive formatting remain unverified.

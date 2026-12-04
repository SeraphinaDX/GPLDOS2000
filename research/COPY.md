# COPY recovery and compatibility

COPY is still absent from the clone. The target is the complete supplied
PC DOS 2000 command, including operand grammar, concatenation, wildcard and
directory naming, devices, attributes, timestamps, overwrite confirmation,
COPYCMD, /A and /B per operand, /V, /Y and /-Y, I/O failure, cancellation,
critical-error recovery, output streams and return status.

The saved whole COMMAND export contains transient entry 3B3E (file61AE).
`build/pcdos-command-copy-review-v1.json` records the 374-function transient
inventory and a 187-function named pseudocode dependency closure from COPY.
That closure includes shared parser/error/runtime code and is not a complete
machine-code call graph. All referenced exports are present and report no
decompiler failure; ten functions have warnings and seven pointer-flow sites
remain in this dependency set. COPY itself has unreachable-block-removal
warnings. Assembly/FLAGS review, indirect targets, overlays/lifetimes and
unrecovered regions remain open. Recovered vendor code stays research material.

The first 24 native cases are reproducible with
`research/probes/commandcopyreference.py`. The report at
`build/command-copy-initial-v1-reference.json` binds the original source image
and interpreter hashes and retains separate stdout/stderr bytes, full EXEC
status, VGA screens, and resulting file bytes/metadata. Original media is
checked unchanged. Every case preserved incoming ERRORLEVEL7; this does not
establish every incoming status or exceptional exit.

Observed data behavior:

- Ordinary and /B copies preserve embedded 1A, NUL and FF bytes.
- A trailing /A on the destination appends 1A after the full binary source.
  Prefix /A truncates input at 1A and appends an output 1A.
- Default explicit concatenation truncates each input at 1A, joins prefixes
  and appends one 1A. /B concatenation joins the complete input bytes.
- Explicit concatenation prints each source name and one copied-file total.
  The wildcard fixture prints both names and reports two copied files.
- Single-source destinations inherit the fixed source timestamp. The tested
  concatenation targets receive the current date/time. A readonly source is
  copied into a directory with archive attribute, retaining content/time.
- Missing sources and same-file copies emit stderr diagnostics and a zero
  copied-file total on stdout. Quoted source spelling is treated as a literal
  missing name in the tested case. Parser failures have no copied-file total.
- Source NUL yields zero copies without a diagnostic; destination NUL reports
  one copy. /Y overwrite, /V, comma separation and destination-star substitution
  have retained observations.

These are initial noninteractive fixtures. No COPY implementation or complete
compatibility claim follows from them. The overwrite keyboard paths, COPYCMD,
more per-operand mode interactions, complete paths, larger files, mutation
timing, open/shared files, protected media and all recovery paths remain open.

## Overwrite interaction and environment

Sixteen native overwrite scenarios are retained in
`build/command-copy-prompts-v3-reference.json`; fixture effects are checked
in `build/command-copy-prompts-review-v3.json`. The probe records keyboard
queues, each pre-response VGA screen and final screen, exact resulting file
bytes and metadata, and secondary EXEC status. Primary interactive status
is explicitly not captured. Source media and source fixture bytes remain
unchanged. The primary launcher is marked unexecuted in interactive cases;
those commands are typed at a primary prompt, with a marker helper afterward.

The prompt is `Overwrite DST.DAT (Yes/No/All)?`. Typing Y without Return
leaves it waiting (discovery failure/snapshot retained). Y plus Return
replaces; N plus Return preserves the destination. A plus Return overwrites
both wildcard destinations after one question. Invalid X plus Return returns
to the same visible question line before accepting Y plus Return.

The tested secondary `/C COPY` and `/C I0.BAT` default to replacement without
a question; the primary interactive command asks. COPYCMD=/Y suppresses the
question, COPYCMD=/-Y forces it, and explicit /Y or /-Y overrides the opposite
environment setting. The16 scenarios exercise those interactions in direct,
batch and primary contexts. Secondary interpreters return full status0000
for these fixtures, including No. The earlier24-case matrix supplied7 and
retained7. Other incoming status values and exceptional exits remain open.

The ASCII overwrite resource begins at original COMMAND file96CF; the
question contains an indexed filename placeholder and a YNA option set.
The saved whole export and187-function review remain the decompilation basis.
Discoveryv1 lacked Return; discoveryv2 assumed a question for secondary /C.
Those incomplete probe records remain superseded evidence, not clone failures.
Full buffered editing, blank/lowercase/long responses, typeahead, COPYCMD
grammar, EOF and cancellation/critical recovery remain open. COPY is still
unimplemented; this evidence does not narrow its required scope.

## Register-aware whole transient re-export

The old COPY pseudocode removed16 option-handling blocks. Assembly shows
why that inference was invalid: CALL47E9 at3BFA returns BH and BP results
that are tested at3C02/3C0C and3C14/3C26/3C45; PUSHF3BFD is restored before
the parser carry tests. The ordinary near-call model treated BP as preserved
from XOR BP,BP and simplified the entire option path away. Likewise the
COPYCMD helpers return explicit CLC/STC outcomes (4378 and438B), consumed
by carry branches at4357 and4352.

`build/pcdos-command-copy-registers-v1/manifest.json` records a new whole
374-function transient pass, retaining all18 prior environment/directory
register contracts and the comparator contracts, with conservative full
register/flag outputs added for4331,4378,438B,47E9. All374 functions export,
with unchanged function boundaries, unresolved ranges and indirect-flow
records. COPY has zero unreachable-block warnings under this profile, down
from16. `build/pcdos-command-copy-register-review-v1.json` verifies the delta.
The previous analysis-script version is preserved at
`research/baselines/pre-copy-registers/DosWholeProgram.java`.

These are conservative decompiler models, not proofs of every helper output
or preservation rule. Exact native helper traces, segment meanings, complete
COPY data flow, indirect targets and overlay lifetimes remain open. The
canonical audit still retains the baseline inventory; this supplemental
profile improves interpretation without claiming new classified bytes.
Implementation must be original and retain the complete command scope.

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
invalid options and alternate segment lifetimes. See the experimental implementation below.


## Experimental original implementation: command-copy-v1

`src/commandcopy.inc` is now connected to command dispatch and built in the
isolated `build/candidates/command-copy-v1` candidate. It includes binary and
ASCII copy, concatenation, wildcard destination templates, source timestamps,
VERIFY preservation, COPYCMD and overwrite prompting. These are implementation
features requiring continued comparison, not claims of complete compatibility.
COMMAND reservation increases from 24 KiB to 32 KiB, retaining a 4 KiB stack
allowance; exact memory footprint compatibility remains open.

The 24 recorded initial cases match native stdout, stderr, full child status,
observed file existence, contents, attributes and sizes on both PC DOS and the
GPL-DOS kernel. Fixed inherited timestamps also match. Concatenated destination
timestamps use the execution clock; the checker retains those values without
asserting their correctness across runs. Reports:
`build/command-copy-candidate-v1-native-validation.json` and
`build/command-copy-candidate-v1-gpldos-validation.json`, produced by
`tests/commandcopy.py`. Physical allocations and unobserved paths are excluded.

The overwrite probe now accepts --command and --image, retaining native
fixtures and using the clone's A> prompt for primary interactive cases because
PROMPT is still absent. Prompt comparison, partial-I/O cleanup, critical error
recovery, expanded parser/device/concatenation behavior and broader regression
checks remain open. This candidate has not replaced the last validated floppy.


Overwrite candidate-v1 runs completed: 12 secondary/batch cases hosted on
PC DOS and 16 cases on GPL-DOS including four primary interactive cases.
Observed file contents and available child status match the native v3 report;
`build/command-copy-prompts-candidate-v1-content-validation.json` retains the
comparison and source hashes. Screen text and line editing remain unverified.
The initial native startup attempt failed before COPY because PC DOS rejected
the clone as its startup interpreter. The corrected harness retains native
COMMAND.COM and EXECs GPLCMD.COM for native-hosted secondary/batch cases;
primary clone cases use the GPL-DOS image. No primary native-hosted clone
result is claimed. All supplied images remain immutable.


## Wildcard overwrite display correction: candidate-v2

The visible-region comparator `tests/commandcopyprompts.py` found one mismatch
among ten prompting cases in candidate-v1: after answering All, the clone
printed S0.TXT as well as S1.TXT, whereas native suppresses the source name
for the entry that just prompted. Original implementation now records whether
the current match prompted and suppresses that source line. Candidate-v2
retains the same parser and transfer code. The affected All case matches native
on both kernels. All ten prompting cases on GPL-DOS now match the saved visible
regions (including invalid-answer reprompt), excluding startup, absolute screen
rows, cursor state and shell prompts. Sixteen prompt scenarios also retain
matching contents and available status. Initial 24-case COPY comparison passes
again on GPL-DOS. Reports use the command-copy-*-candidate-v2 names in build/.
Raw output byte fidelity, additional input editing, partial I/O cleanup and
critical recovery remain open. No candidate promotion is implied.

## Destination failures and concatenation cleanup: candidate-v3

`research/probes/commandcopyerrors.py` adds 16 native/clone comparisons with
separate stderr, full child status and named disk observations. Native evidence
is `build/command-copy-errors-v1-reference.json`. Source review reused the whole
transient export (including 400D, 3E1D, 4225, 466C and 3DE6); incomplete register
models still limit interpretation, so runtime results determine these changes.

Native rejects readonly, hidden and system existing destinations with
`Access denied - NAME`; empty disk sources produce count zero and no new file,
even in ASCII mode. Candidate-v3 checks existing destination attribute bits
and skips zero-sized regular sources before creating output. This fixes five
recorded scenarios (readonly/hidden/system destinations and two empty-source
modes). Initial 24-case comparison still passes on GPL-DOS.

The new matrix is deliberately still failing: 29 field differences before
these changes, 14 afterward. Full retained differences are in
`build/command-copy-errors-v1-comparison.json` and
`build/command-copy-errors-v3-comparison.json`. Remaining mismatches include
missing-path diagnostics/count suppression, silent missing concatenation
operands, destination-as-later-source truncation/recovery, readonly in-place
concatenation, and invalid trailing directory separators. Timestamp comparison
is excluded from this matrix. No promotion or full COPY completion is claimed.

## Path validation and missing operands: candidates-v4/v5

Candidate-v4 validates the resolved parent directory before searches or target
creation. Missing source/destination parents now produce Path not found with
no copied count. A missing destination ending in a directory separator produces
Invalid directory with no count. Cleanup still restores VERIFY and DTA before
returning. Existing whole-program output for 466C/412E was inspected again;
register/flag ambiguities remain, and these changes use the recorded native
runtime outcomes rather than copying recovered implementation.

Missing operands in explicit multi-source concatenation are silently skipped
by the tested native cases (missing first, second or last). The first v4 change
also silenced a wildcard-only no-match error; comparison caught it. Candidate-v5
restricts this suppression to multiple explicit source operands, restoring the
wildcard error. The 16-case failure matrix now has six field differences,
all belonging to two remaining scenarios: readonly in-place concatenation and
copying the destination as a later concatenation operand. The latter also has
wrong output bytes/size. Full differences are retained in
`build/command-copy-errors-v5-comparison.json`; it remains a failing report.
Candidate-v4 passed the initial 24-case matrix; v5 regression is recorded
separately. No candidate promotion or whole-command completion is claimed.

## Readonly in-place correction and later-source evidence: candidate-v6

Candidate-v6 lists an in-place source before attempting writable output open,
then reports Access denied with the destination name when that open fails.
A per-match flag prevents a duplicate source listing after successful open.
The readonly in-place scenario now matches native; the initial 24-case matrix
passes again. The expanded failure matrix has four remaining field differences,
all in the destination-as-later-source case (stdout, stderr, bytes and size):
`build/command-copy-errors-v6-comparison.json`.

`research/probes/commandcopyself.py` reuses the disposable matrix runner with
ordinary attributes and eight later-source cases. Native results are retained
in `build/command-copy-self-v1-reference.json`. Default ASCII and explicit /A
with the destination last issue the lost-content diagnostic three times and
leave just the preceding ASCII source prefix, without a final EOF byte. /B
issues it twice and leaves the binary first source. With another ordinary
source following the destination operand, the native command issues it once,
then copies that subsequent source and writes the final ASCII EOF. The same
three-warning result occurs with a 2048-byte first source, a 2048-byte old
destination, an empty old destination, and embedded ASCII EOF in the first
source. All tested cases return count one and preserve incoming status seven.

These observations reject a blanket self-copy error or a hardcoded single
warning as a compatible implementation. The current clone remains wrong for
this scope; further recovered control-flow review/runtime tracing is needed.
No full COPY completion or candidate promotion is claimed.

## Native lost-buffer control-flow evidence

Saved whole transient assembly locates the lost-content diagnostic at
4476 (DX92ED, CALL5498), followed by clearing pending byte count9EBB at447C,
setting flagA13D at4482 and RET4486. Entry43B7 clears that flag. The guarded
path at445C calls canonical-path helper47D5 (AH60 then string comparator2908)
and suppresses a flush if source and destination compare equal. Buffer flush
callers at40B6/410B inspect A13D to stop source reading. Finalization412E calls
43AA/43B7 at4141 and416B; between them it adds an ASCII EOF byte at4148..4158.
These findings remain subject to the whole-program recovery limitations.

`build/pcdos-copy-lost-capture-v2/manifest.json` records eight hardware-breakpoint
snapshots (two startup gates and three warning before/after pairs) from an
unmodified native primary shell executing COPY C00.DAT+D00.DAT D00.DAT.
`research/probes/reviewcopylost.py` verifies RAM hashes, CS/DS/IP and instruction
prefixes and writes `build/pcdos-copy-lost-native-review-v2.json`.
All three warning entries have canonical source A:\D00.DAT and destination
D00.DAT, flush count1, in-place flag0, lost flag0. Return addresses identify
first source processing (3F7F), then finalization calls through43B1 with4144
and416E on the stack. Pending lengths are0,0,1 before the three branches and
0 afterward; lost flag becomes1 each time. Thus the third diagnostic suppresses
the newly appended EOF rather than a second copy of the original contents.

The first capture/review v1 stopped immediately after message output at447C,
before clearing pending state; those observations are retained and superseded
for post-branch state by v2 at4486. Only one ASCII profile has been captured;
/B and a following ordinary source still require control-flow corroboration.
No new clone behavior is implemented from these snapshots yet.

## Original later-source handling: candidate-v8

Candidate-v7 introduced explicit state for the current source aliasing an
already-open concatenation destination. It lists that source, reports lost
content, skips its transfer and prevents a final ASCII EOF write while that
alias remains current. Finalization reports the discarded flush and, in ASCII
mode, the discarded EOF flush; a following ordinary source resets the state.
This is an original implementation based on retained native control-flow and
runtime evidence, not recovered vendor source.

Comparison exposed an ordering bug: the open destination can still have a
zero size in its directory entry, so skipping empty entries before checking
aliasing bypassed the new handling. Candidate-v8 identifies aliases first.
All eight later-source variants now match recorded native stdout, stderr,
child status and observed file contents/attributes/sizes on GPL-DOS. All16
error-handling scenarios also pass. Reports:
`build/command-copy-self-v8-validation.json` and
`build/command-copy-errors-v8-validation.json`. Timestamps are retained but
excluded for these probes; physical allocation and unobserved paths remain
outside the comparison. Initial24 regression on v8 is separate. Broader COPY
parser, devices, critical errors and interrupted/partial I/O remain open.
No promotion or milestone completion is claimed.

## Candidate-v8 acceptance and empty-input gaps

Candidate-v8 passes packaged boot, primary/secondary shell return, child
execution and reboot persistence (`build/candidates/command-copy-v8/boot-validation.json`).
Initial24 COPY comparisons pass. Ten visible overwrite prompt cases match
native regions, and all16 overwrite scenarios retain matching observed file
contents/status. The eight later-source variants also pass when the same
clone is EXECed under PC DOS (`build/command-copy-self-v8-native-validation.json`).
Completion inventory/work status now identify COPY as an experimental original
implementation rather than an absent entrypoint; the last promoted candidate
is unchanged.

`research/probes/commandcopyempty.py` adds16 native comparisons covering empty,
ASCII EOF-only, overwrite, concatenation and in-place inputs. Reports are
`build/command-copy-empty-v1-reference.json`, clone-gpldos.json and comparison.json.
The comparator retains18 field differences. Native lists empty operands in
concatenation while the clone skips those lines. Native reports zero and leaves
no destination for ASCII EOF-only standalone copies. Native also removes an
existing ordinary destination after empty/ASCII-empty overwrite (D02,D03,D09
in this fixture); the clone incorrectly preserves those destinations. The
source fixture and images are disposable. These results show that treating
empty entries as an early no-op is insufficient: open/truncate/cleanup order
must be recovered and reproduced. These cases are not fixed yet. Full COPY
and kernel/COMMAND compatibility remain open; no promotion is claimed.

## Empty output cleanup correction: candidate-v9

Recovered finalization412E branches to4204 for no data;4204 closes through41BE,
calls4216 (AH41 at4220, destinationA022 unless preservation flag9EAB is1),
and clears copied count9EC2. The register-imperfect pseudocode and saved
assembly were inspected before this original change; complete recovery is
still not claimed.

Candidate-v9 removes the premature zero-length source skip, so concatenation
lists empty operands and opens/truncates the selected destination. It tracks
actual data bytes kept/written per output, including retained in-place prefix.
Finalizing a regular file with no data closes and removes it without appending
an ASCII EOF or incrementing copied count. Device handles follow the existing
path and require broader native comparison. The new empty16 matrix now passes,
as do initial24, failure16 and later-source8 on GPL-DOS:64 recorded cases total.
Reports are build/command-copy-empty-v9-validation.json,
command-copy-candidate-v9-gpldos-validation.json,
command-copy-errors-v9-validation.json and command-copy-self-v9-validation.json.
Timestamp exclusions remain explicit in each report. Partial I/O, cancellation,
media/driver recovery, broader parser/mode grammar and device behavior remain
open. Candidate-v9 is isolated and has not replaced the promoted floppy.

## Mode-placement/parser matrix: candidate-v10

`research/probes/commandcopymodes.py` adds32 cases for attached/prefix modes,
mixed concatenation modes, punctuation and unusual option forms. Initial v1
observed destinations only through D15; source mutations and streams were
retained for all32, but later destination files were omitted. The shared
observer now includes destination indices through the full case count and
both native/clone matrices were rerun as v2. Use v2 for complete named-path
comparisons; unobserved paths remain outside its scope.

Native leading /A or /B determines destination mode despite a differing mode
attached to the destination in the tested forms. A mode following '+' before
the next source is rejected as Too many parameters in the tested case. '='
is accepted as a source/destination separator. Saved 3B3E and47E9 pseudocode
were reviewed again; full helper/grammar recovery remains open.

Candidate-v10 adds a separate leading-mode field for destination finalization,
rejects the tested mode-between-plus-and-source form, and recognizes '='.
All16 mode-placement cases and '=' now match native streams and observed
bytes/metadata. The initial24 regression still passes. Full v2 matrix remains
failing with23 field differences, confined to plus/punctuation/option grammar
and their resulting file mutations; retained in
`build/command-copy-modes-v2-comparison.json`. Do not compare difference counts
with v1 as proof of progress because v2 additionally observes D16..D31.
Later grammar forms, repeated separators, option token boundaries and complete
parser behavior remain open. Candidate-v10 remains experimental/unpromoted.

## Option boundaries and repeated comma: candidate-v11

Candidate-v11 treats text after a recognized option as the next operand,
rather than declaring the entire recognized-option suffix invalid. Thus the
observed /AB, /BA and /V:ON forms reach Too many parameters as native does.
The unknown doubled switch prefix reports // rather than //B, and repeated
comma is rejected as Too many parameters. The native47E9 whole-program
pseudocode was inspected again before these parser edits. All corresponding
recorded cases match; initial24 regression passes. The32-case matrix now has
15 remaining field differences, all in four plus-sign scenarios and their disk
mutations (`build/command-copy-modes-v3-comparison.json`). Candidate remains
experimental; these boundary rules need expanded grammar verification.

`research/probes/commandcopyplus.py` adds16 native plus/omitted-destination
scenarios, retained as `build/command-copy-plus-v1-reference.json`. Repeated
plus between sources is accepted, as are leading plus variants. Leading plus
can change source/destination selection; a trailing plus-only input has yet
another zero-count result. Joining after a second whitespace-separated name
does not follow the clone's simple source-then-destination parser. These
observations require further tokenizer/control-flow review before a coherent
parser change. No plus-sign fix is claimed from this new evidence alone.

## Deferred operand selection and implicit target: candidate-v13

Whole transient listing3CBB..3CE0 counts names without BH80 (plus-before flag)
at9EAB and retains the most recent name as the destination candidate.3D12..3D3E
checks the count (one implies default destination, two explicit, more error).
Source processing restarts tokenization at3DB7..3DDD. These saved recovered
instructions and the native plus matrix motivated an original deferred operand
selection pass instead of immediate assignment of the second name. It accepts
repeated/leading plus and cuts the source sequence at the next unjoined name;
for explicit destinations, the final token supplies the destination.

Candidate-v12 matched source listings but still had15 plus-matrix differences
in implicit target and final EOF handling. Candidate-v13 selects an implicit
concatenation target from the first found source, retaining it for later
operands. ASCII finalization after a final in-place source reports/discards
its EOF flush (native4158 clears the in-place flag before final43AA call).
This handles missing first/last operands and leading-plus default destinations.
All16 plus cases now pass, along with all32 mode/parser cases and initial24
regression on GPL-DOS. Reports: command-copy-plus-v3-validation.json,
command-copy-modes-v5-validation.json and command-copy-candidate-v13-gpldos-validation.json.
Named-path, timestamp and whole-program coverage limitations still apply.
Other matrices need rerunning on v13 following this parser change; this is not
a complete grammar proof, full COPY completion or a candidate promotion.

## Candidate-v13 integration gates

`build/command-copy-integration-v13.json` retains exact image/COMMAND hashes
and evidence hashes for112 noninteractive cases (initial24, errors16, empty16,
later-source8, modes32, plus16), all rerun on the v13 GPL-DOS image. Sixteen
overwrite scenarios also pass observed contents/status/attributes/size, with
ten visible prompt regions matching native. The prompt comparator now checks
those filesystem/status fields for every scenario, including nonprompting
cases, while keeping cursor/raw-byte/timestamp exclusions explicit.

Packaged boot, secondary shell return, child execution and reboot persistence
pass. An independent isolated rebuild in command-copy-v13-repro is identical
for every packaged payload and the disk image; reproducibility.json records
hashes. Completion inventory/work status point at this experimental candidate
and integration report, while retaining promoted candidate pointers.

These gates cover recorded COPY subsets, not full kernel/COMMAND equivalence.
Earlier subsystem regressions on the changed32KiB shell, critical/partial I/O,
cancellation, broader device/path/parser behavior and full recovery remain
open. Candidate-v13 remains unpromoted.

## NUL device matrix: candidate-v14

`research/probes/commandcopynul.py` records16 native NUL alias/mode/empty/concat
cases in `build/command-copy-nul-v1-reference.json`. Candidate-v13 had six field
differences: empty/EOF-only output to NUL counted1 instead of0; concatenation
omitted NUL source names; standalone NUL overwriting an existing destination
incorrectly preserved the file. Whole recovered400D,3E27 and41BE code was
reviewed again before the change; a lookup for a standalone3E81 function found
no export (it is not separately available in the function inventory).

Candidate-v14 routes NUL sources through ordinary open/read/cleanup and closes
zero-data device outputs without increasing the count. All16 recorded cases
pass on GPL-DOS (`build/command-copy-nul-v2-gpldos-validation.json`). Initial24
regression passes as well. Other matrices remain tied to v13 until rerun.

Native-hosting the same clone reveals a remaining discrepancy for targetNUL:
(trailing colon): count0/File not found versus native count1/no error. The
other15 NUL scenarios match. Full failure is retained in
`build/command-copy-nul-v2-native-comparison.json`. GPL-DOS accepting that form
currently masks a command normalization/API-boundary difference; a passing
GPL-DOS result does not resolve native-hosted equivalence. Further tokenizer/
normalization investigation is required. No promotion or full device claim.

## Filename colon tokenization: candidate-v15

Native capture `build/pcdos-copy-nul-colon-capture-v1/manifest.json` retains ten
hardware-breakpoint checkpoints (startup, three tokenizer call/return pairs,
and target open/return) for COPY C00.DAT NUL:. RAM hashes, CS/DS/IP and prefixes
are verified by `build/pcdos-copy-nul-colon-review-v1.json`. The second token
returns NUL atA0DF (without colon), and target-open43FF passes NUL atA022 to
AX6C00; return is handle5/CF0. Thus the colon disappears before the DOS call.
Saved whole tokenizer listing4925..4939 ends a filename token at colon in
COPY mode, distinct from the initial drive-prefix handling at484B..4852.

Candidate-v15 consumes a filename colon as a token boundary while retaining
the initial one-character drive prefix. All16 NUL cases now match native when
hosted under PC DOS as well as GPL-DOS:
`build/command-copy-nul-v3-native-validation.json` and gpldos-validation.json.
`research/probes/commandcopycolon.py` adds eight boundary cases, including
ordinary source/target names, NUL source/destination aliases, colon-separated
names and combined drive-relative/final colons. All eight pass on GPL-DOS
(`build/command-copy-colon-v1-validation.json`). Other parser regressions are
retained separately. Broader filename grammar, DBCS and device/critical I/O
remain open. No full tokenizer, kernel compatibility or promotion claim.
The existing32 mode/parser cases also pass on candidate-v15 after colon
normalization (`build/command-copy-modes-v6-validation.json`). Critical-error
probe infrastructure was inspected for the next investigation; no critical
COPY results are implied by these grammar/device comparisons.

## First write-protection probe and extended-error formatting: candidate-v16

`research/probes/commandcopyprotected.py` launches COPY against a read-only B:
image with actual QMP keyboard choices, retaining child status, final/prompt
screens, immutable source/protected-image checks and source-file preservation.
The first discovery assumed an Ignore option; native and clone both display
Abort, Retry, Fail? and the harness sent no key. Those v1 failures/images are
retained. The corrected new-destination v2 observations select Fail once.

Native reports Fail on INT 24 - B:NEW.DAT and count0, while clone v15 reported
Access denied - NEW.DAT. Whole recovered1F7A/1F8A and424E show native diagnostic
processing queries AH59. Kernel already records extended83 then maps the
immediate create-call return to5; changing the kernel mapping would have been
unsupported. Candidate-v16 queries AH59 before selecting its COPY runtime
error and formats critical Fail using the destination including its drive.
The one new-destination Fail scenario now matches native visible regions,
status and preservation checks (`build/command-copy-protected-new-validation-v4.json`).
Existing16 noninteractive failure cases still pass on v16.

Native-hosting clone v15 on this protected-B fixture returned File not found
without reaching INT24. An expected-F probe failed because zero choices were
sent; the no-choice discovery retained that result in
`build/command-copy-protected-new-clone-native-v3.json`. This native-hosted
pre-critical discrepancy remains unresolved and is not covered by the
GPL-DOS Fail comparison. Existing-destination, Retry/Fail, Abort, resource
cleanup and partial-output recovery remain separate open investigations.
The existing-destination native probe did not finish after one Fail or after
two Fail responses; both retained failure screens show a subsequent write-
protection prompt. Clone v16 completes after one. These are actual recovery
sequence differences, not passing comparisons; reference discovery continues
with three responses. The comparator was initially invoked before the native
reference was terminal and failed with a missing report; it made no comparison
or compatibility claim. Only the new-destination scenario is currently passed.

The native existing-destination sequence completes after three Fail answers
(reference-v3), whereas clone completes after one (gpldos-v1). Both return
child status0 and preserve the protected image; full visible/cleanup behavior
remains mismatched and no existing-destination pass is claimed.

## Protected overwrite API-entry trace

The protected probe now optionally installs an original parent-resident INT21
entry hook, emitting AX/BX/CX/DX/SI/DS and callerIP/CS toE9 for selected file APIs.
The hook saves flags/registers and tail-chains the original vector; the parent
remains resident in its reserved block. This is entry-only evidence and can
perturb timing; untraced baseline remains the behavior reference.

`build/command-copy-protected-existing-reference-trace-v1.json` reproduces the
three Fail prompts and unchanged protected image. The trace shows native
extended open6C00 at caller9538:4401 (BX0021,DX0112) followed by three default-
handler AH59 entries before native COPY's AH59 caller1F98. There are no separate
shell open/write calls between those callbacks. Thus the repeated prompts
occur within the one extended-open/truncation operation, not a COPY retry loop.
Clone trace (`...existing-gpldos-trace-v1.json`) shows AH3C then AH59 and one Fail.

Kernel does not currently dispatch AH6C; copying native shell API calls alone
would therefore not resolve compatibility. Existing fwrite truncation and
CREATE-CRITICAL research were inspected: allocation/FAT publication and failed
metadata ordering remain relevant open scope. No artificial extra prompt or
retry loop is added. Native-hosted clone's earlier no-prompt/File not found
result also remains under investigation, with pathname sampling added to the
optional entry hook for AH3C/3D/41.

Path sampling found a probe defect: launcher() interpolated a backslash-bearing
command tail into assembler .ascii without escaping. The assembler consumed
that backslash while the declared tail length still included it, so clone
parsed the trailing CR as part of the destination. The sampled bad pathname
was B:\OLD.DAT followed by CR. Launcher now emits numeric bytes, preserving
both the backslash and declared length. Prior no-prompt/File not found results
are invalid as clone-defect evidence and retained as failed fixture discovery.
Corrected clone-on-PC-DOS trace reaches write protection; one Fail now leaves
another prompt, confirming the corrected fixture exercises the intended path.
Corrected native extended-open reference still completes with three Fail keys.

Corrected clone-on-PC-DOS trace-v3 completes with three Fail answers for one
AH3C target B:\OLD.DAT; the same clone's GPL-DOS trace-v2 completes after one
AH3C Fail for that exact pathname. This removes the API6C-versus3C uncertainty:
the differing sequence is reproducible with the same clone and AH3C on both
kernels. `build/command-copy-protected-existing-trace-review-v1.json` retains
source hashes and operation records. Next investigation must resolve kernel
truncation/FAT/directory failure ordering; no recovery fix is claimed yet.

## Protected single-cluster truncation ordering: candidate-v18

INT13 AH03 entry tracing now records CHS/count/drive and caller addresses.
Corrected same-clone/native trace shows five BIOS attempts each to B: sectors
1,10,19 (first FAT, mirror FAT, root directory). Clone v16 attempts only19.
Saved kernel whole exports AB78 (AH3C) and9696 (buffer-copy flushing), plus
CREATE-CRITICAL/FAT-CRITICAL/PCDOS-BUFFER-DISASSEMBLY research, were inspected.
These exports remain register/flag imperfect; runtime evidence establishes
this measured sequence, not full recovered semantics.

Original creation code skipped FAT publication for a single-cluster existing
file because its first entry already contained EOF. Candidate-v17 marks that
first-cluster EOF and publishes both FAT copies before metadata, even if one
copy fails, preserving failure for the final create return. The creation-only
flush retains primary-completion tracking; other FAT callers keep their prior
stop/continue policy. Pre-change source is retained under
research/baselines/pre-copy-protected-truncate/.

The corrected launcher also proved native diagnostics preserve the explicit
root slash: B:\OLD.DAT, not B:OLD.DAT. Candidate-v18 uses the supplied explicit
nonwildcard destination for this diagnostic. The protected existing-file
visible sequence/status/preservation comparison passes, as does the exact15-
request BIOS sequence. Reports: command-copy-protected-existing-v18-validation.json
and command-copy-protected-v18-bios-validation.json. Initial24 and errors16
COPY regressions pass on v18. Broader create fault/cache/Abort behavior and
full kernel compatibility remain open; no promotion is claimed.

## Retry and creation fault follow-up on v18

Corrected-launcher new-file Fail now passes again (reference/gpldos-v5),
including the preserved explicit root slash. Existing-file Retry then three
Fail answers (RFFF) matches native visible regions, status and immutable disk
checks. Exact BIOS write-request sequences also match; reports are
command-copy-protected-retry-validation-v1.json and retry-bios-validation-v1.json.

Focused first-FAT creation Abort on the changed v18 kernel passes the retained
parent checks (one-shot status0200, vector restoration, idle/SFT cleanup and
subsequent exit7), recorded in build/blockabort-write-copy-v18-first.json.
The older createfault wrapper initially failed to compile its generated Python:
its text insertion no longer matched the base probe's nested readback try block.
The wrapper is repaired to preserve that nesting and insert created-file
inspection after readback. This was a host probe failure, not a guest result.
Creation Fail/Retry and second-copy checks continue separately.

## First-copy allocation regression found and corrected: candidate-v19

Targeted eight-cluster creation Fail checks passed API5/extended83 and callback
fields on v18, but retained images exposed wrong allocation after first-copy
Fail: native preserved its entire original chain; clone had freed its tail.
This is a regression in the new attempt-both-copies path, despite matching
protected-media prompts. Snapshots for both copies are retained under
build/copy-v18-{first,second}-create-snapshots. Those API results alone do not
establish a pass.

Candidate-v19 reloads the durable primary FAT after a creation primary-copy
Fail, before attempting the mirror, so speculative released-chain state is
not published or reused by subsequent allocations. A failure during this
reload returns the saved creation failure; broader simultaneous read/write
fault behavior remains unverified. Second-copy Fail retains primary-completed
cache/reclamation handling.

`tests/createfatstate.py` compares selected public/extended/callback fields,
both physical FAT copies normalized to the original chain positions, created
entry size/cluster, mirror agreement and STATUS ownership of original clusters.
Both first/second-copy cases pass on v19, with preserved snapshots and hashes:
copy-v19-first-create-validation.json and copy-v19-second-create-validation.json.
Protected Retry/Fail still matches native visible behavior on v19. Matching
post-call allocation in these two cases is not a full cache/error-recovery
proof. Abort and ordinary-write checks on v18 do not automatically cover v19;
rechecks and broader faults remain open. No promotion is claimed.
Candidate-v19 rechecks now also pass ordinary FAT12/FAT16 writes and immutable
reboot verification via tests/candidatewrites.py, plus first/second-copy FAT
Abort parent cleanup (blockabort-write-copy-v19-first/second.json). The allocation
comparator additionally checks the unaffected control file and created-file
metadata/content, while excluding timestamps and absolute allocation. Replaying
it on v18 preserves a failed report for the discovered first-copy regression.
These focused gates do not establish full kernel or COPY recovery compatibility.

## Successful Retry and current-package checks on v19

Both first/second FAT-copy probes now explicitly select action1 (Retry) and
remove the injected fault after the first callback. API handle7/CF0, retained
extended19 state, callback fields, final created file, control file, original-
chain/FAT state and STATUS ownership match native. Reports and snapshots use
copy-v19-{first,second}-retry-validation.json and corresponding snapshot dirs.
An earlier --recover invocation left default action3 selected, so it exercised
Fail with later fault removal, not successful Retry. That separate raw result
is retained under blockcritical-3-3-1...copy-v19-first-retry.json and must not be
counted as a successful Retry result.

Current v19 package passes boot/secondary shell/child execution and reboot
persistence. New-file Fail also passes again with the corrected exact-byte
launcher. Work status now points to v19 as the newest experimental candidate,
retaining earlier promoted/integration pointers. All earlier COPY and other
subsystem matrices have not yet been rerun on this kernel. A BUFFERS1 fault
profile follows to test cache-sensitive restoration; no broad recovery claim.

## Current-build integration: candidate-v19

`build/command-copy-integration-v19.json` records136 noninteractive COPY cases
(initial24, errors16, empty16, later-source8, modes32, plus16, NUL16, colon8),
all rerun using this exact image/COMMAND hash. Sixteen overwrite scenarios
match content/status/attributes/size, and ten visible prompt regions match.
An independent build is byte-identical for every payload and the image.

This package also passes the three-Fail existing-overwrite visible sequence,
Retry/Fail and new-file Fail, both targeted creation FAT Fail allocation checks,
both successful Retry checks, BUFFERS1 Fail, both FAT Abort parent cleanup
checks, ordinary FAT12/FAT16 writes/reboot, and packaged boot/child execution.
Individual reports retain narrower scopes and exclusions; this aggregation
asserts only their recorded gates. Work/completion inventory now links v19.
The prior promoted image remains unchanged. Other subsystem regressions,
AH6C, complete recovery/partial-I/O/media behavior and full PC DOS compatibility
remain unfinished. Help/README command lists still need a COPY entry in a
subsequent candidate; v19 payloads are retained exactly as tested.

## COPY discovery and packaged use: candidate-v20

Shell HELP and the packaged README now list COPY; README briefly explains its
mode/verification/overwrite switches. Source-hash reversal proves that the
only differences from v19 are this help string and README builder text; kernel
payload is identical. `build/command-copy-documentation-v20.json` retains this
bounded delta, without claiming that v19's136 matrices ran on new COMMAND bytes.

`tests/bootfloppy.py --copy` optionally checks COPY discovery, actual file copy,
exact copied contents and reboot persistence, preserving compatibility with
older package checks. Candidate-v20 passes these tests plus existing boot/
secondary shell/child tests. Independent rebuild matches all payload bytes and
the image. Latest experimental pointers identify v20 and retain v19 integration;
no promotion or full command/kernel compatibility claim is made.

# FOR investigation and original implementation

## Recovery evidence

The supplied COMMAND.COM SHA256 is recorded in build/for-analysis/manifest.json.
The existing whole-program export under build/pcdos-command-copy-registers-v1
was inspected before implementing FOR. The native dispatch at transient104A
parses the variable, IN, parenthesized list and DO. The recovered pseudocode
contains uncertain FLAGS, segment and token-table relationships; it is not
complete recovery. Helpers115C,118C,1172,0EE5,0820,0831 and the saved listing
were reviewed. Additional disassembly0EE5..119B and hashes/tool version are
retained in build/for-analysis. Native0F1F installs an iteration DTA;0F7F and
0F87 issue public AH4E/AH4F with CX0;0FD7..0FED substitute matching percent
variables. Native118C frees the iteration segment and clears resident FOR state.
Whole-program gaps and indirect targets remain in build/pcdos-recovery-audit.json.
Recovered vendor code remains research material only.

## Observed behavior

research/probes/forreference.py records24 initial and12 additional batch
profiles using commandmatrix's disposable FAT12 copies, exact stdout/stderr
and EXEC status captures. Native reports are build/command-for-v1-reference.json
and build/command-for-more-v1-reference.json. Fixture FA.FTX/FB.FTX controls
wildcard order; IFDIR tests directory exclusion. ERR7 precedes each case;
the status-change case resets to0 then executes ERR7 in the body.

The recorded literal list splits at spaces, commas, semicolons and equals.
Quotes remain literal and do not group words. Variable names are case-sensitive;
punctuation, digit and percent variables work in the recorded forms. Wildcards
expand to found filenames, retain drive/path prefixes, skip absent matches and
exclude directories. Environment expansion happens when the batch line is read.
Body SET changes persist; IF and CALL work in the measured cases.

A nested FOR prints one `FOR cannot be nested` error, stops the outer loop,
and permits a later independent FOR. Invalid syntax prints `Syntax error`
on stderr and preserves prior status. Empty parentheses return without requiring
a body; a nonempty list with missing body is an error. The measured adjacent
IN( and )DO forms are invalid. Redirection belongs to each iteration: `>`
leaves only the final result; `>>` appends every result. All36 recorded cases
match in build/for-final-validation-v2.json and
build/for-more-final-validation-v2.json against candidate command-for-v4.
Earlier failing comparisons retain the missing builtin, repeated nesting error,
redirection/spacing differences and empty-list error evidence.

## Original implementation

src/commandfor.inc implements a single active loop, separate list/body/value
storage, case-sensitive substitution, and AH4E/AH4F search with a private DTA.
It preserves the caller's DTA and redirection handles. The body retains original
redirection operators through the shell source map and re-enters normal command
execution for each item. A nested FOR aborts the current loop. Expanded lines
are bounded by the existing127-character input limit. Makefile, dispatch, HELP
and packaged README expose FOR. Baseline files are retained under
research/baselines/pre-command-for. No kernel implementation changed.

tests/forinteractive.py exercises typed single-percent input, literal/wildcard
iteration, redirection and recovery after nesting rejection on GPL-DOS. Its
first run omitted unsupported punctuation in QEMU keyboard injection; the error
showed the actual missing bytes. Local key mappings were corrected before the
rerun. This integration test does not substitute for native primary-shell
comparison. The packaged image and all integration evidence are linked in
build/command-for-integration-v1.json when validation completes.

## Batch control flow and called loop contexts

The --control twelve-case and --contexts three-case profiles compare direct,
conditional and CALL GOTO, SHIFT, direct/conditional batch chaining, called
batch chaining, EXIT, status changes, DIR during wildcard iteration, cwd changes,
three levels of active FOR through called batches, wildcard-parent/child FOR
and a called child's GOTO. Native references for-control-v1 and for-contexts-v1
show that direct batch chaining stops the outer FOR at its first transfer.
An inline nested FOR remains invalid, but a called batch can run its own FOR
and then restore the caller's iteration. The previous clone incorrectly reached
the second chain value and rejected the called child's FOR; these three stream
differences remain in build/for-control-before-validation-v1.json.

The existing whole-program export's0D7C GOTO and0D01 SHIFT, plus the native
FOR iteration listing0F1F..1049, were reviewed before extending the original
controller. Candidate for-control-v1 suspends an active caller's FOR state in
an allocated DOS block while running a called batch, restores it on return,
and frees the block. Inline nesting uses the existing rejection path. A direct
batch replacement marks the active loop aborted; GOTO stops remaining iterations
and lets the batch reader find the label. The memory-allocation failure branch
closes the child reader and lets CALL restore its caller; native equivalence
on that branch remains unverified. Baselines are retained in
research/baselines/pre-for-control. Kernel bytes remain unchanged.

All51 recorded native cases pass the for, for-more, for-control and for-contexts
control-validation-v1 reports. Primary typed integration and boot/COPY/reboot
pass;43 prior batch cases pass. tests/forlifecycle.py additionally checks that
eight FOR/CALL invocations with child loops leave the largest free DOS block
unchanged, rather than claiming complete MCB-state equivalence. The integration
manifest build/for-control-integration-v1.json records final validation status,
evidence hashes and independent rebuild hashes.

## Open scope

FOR is partial. Full grammar, help precedence, quoted/metacharacter combinations,
echo behavior, all variable bytes and percent-expansion interactions, maximum
lengths, DOS memory allocation/recovery, DTA/register/error-state contracts,
Ctrl-C/Break, device input, search errors, removable media, directory mutations,
all remaining batch chaining/GOTO/SHIFT/EXIT interactions, redirectors, network paths, locale
and DBCS behavior remain unverified. No claim of full FOR, COMMAND, kernel or
whole-program recovery follows from these cases.

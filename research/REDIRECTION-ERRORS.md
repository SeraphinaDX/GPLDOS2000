# Redirection setup failures

The shared batch-chain-v1 image reports a generic command error when a builtin
cannot attach redirected input/output, and external/batch invocation can mistake
an input-open failure for a missing command. The user also reports unknown-command
errors for DIR and COPY on this same image in 86Box with a 486 DX100. Plain
uppercase and lowercase DIR/COPY work in QEMU. These observations do not establish
that the redirection bug causes the user's failure.

## Saved decompilation inspected first

The whole transient export in build/pcdos-command-copy-registers-v1 was reused.
Functions 2000:2EE4, 2F08, 2F50, 2FF9 and 5498 were inspected. 2F08 opens redirected
input and branches on failure into 2FF9 and message handling; 2F50 does output
open/create/append work and shares that failure path. 2FF9 queries extended errors
when CF is set. The decompiler's register and segment assumptions leave limitations
on message-call arguments and nonlocal recovery. Runtime observations below,
rather than the pseudocode alone, establish the exact measured messages/status.
No new whole-program recovery or completion is claimed.

## Native comparison

research/probes/redirecterrorsreference.py records 16 cases: ECHO, an authored COM
program and a batch file each with missing input, a missing input parent, readonly
output, a directory as output and a missing output parent; plus missing command
and missing input together. ERR7.COM first establishes ERRORLEVEL 7, and ECHO
after each attempted invocation checks stdout restoration and continued execution.
Separate stderr capture and the launcher's full EXEC status word are retained.
The readonly file's data, attributes and size and both FAT mirrors are compared.

Native stderr is `File not found` for absent input, `Path not found` for an absent
input parent, and `File creation error` for the three output failures. All preserve
status 7 and emit the recovery line on stdout. A nonexistent command still gets
`Bad command or file name`, establishing lookup precedence for that case.

Raw reference: build/command-redirect-errors-v1-reference.json.
Old clone: build/command-redirect-errors-v1-clone-gpldos.json.
Before-fix comparison: build/redirect-errors-before-validation-v1.json (33 field
differences). The previous eight-case input/append/batch profile is retained in
research/BATCH-HANDLES.md.

## Original implementation

src/shellio.inc records whether setup failed during input or output attachment.
Successful attachment clears that state before executing the command. The shell
uses this distinction before treating external errors as lookup failures, writes
the measured diagnostics to handle 2, and restores any saved standard handles
without replacing the preceding ERRORLEVEL. Earlier sources are retained under
research/baselines/pre-redirect-errors/. No recovered vendor source was copied.

Candidate: build/candidates/redirect-errors-v1. Its kernel is byte-identical to
batch-chain-v1; only COMMAND differs. All16 new cases pass in
build/redirect-errors-v2-validation.json, and all8 preceding redirection cases pass
in build/batch-redirect-v2-validation.json. The reused COPY comparator compares
streams, status and logical files; its default COPY limitations text does not
describe these profiles. Timestamps are retained but excluded from comparison.
The package boot/COPY/reboot-persistence check also passes.
The four long-chain profiles and43 earlier batch-reader cases pass in
build/batch-chain-v3-validation.json and build/batch-reader-v5-validation.json.
build/redirect-errors-integration-v1.json binds these checks to the candidate
image and records the unchanged kernel.

Handle exhaustion, critical/media failures during setup, device-specific opens,
append EOF handling and complete error-message coverage remain unresolved.
This candidate does not establish a fix for the reported 86Box failure.

## 86Box diagnostic

research/probes/bootcommanddiagnostic.py packages the unchanged batch-chain-v1
kernel and COMMAND with automatic DIR and COPY commands in AUTOEXEC.BAT.
build/candidates/86box-command-diagnostic-v1/gpldos-boot.img is a separate writable
diagnostic floppy; DIRLOG.TXT and CPYLOG.TXT record the commands' stdout. Its QEMU
validation verifies automatic and interactive commands and both copied files.
The source image remains untouched. The user subsequently reported both automatic
and interactive commands working in 86Box on the configured 486 DX100. The report
is retained in the diagnostic package's 86box-user-validation.json, with image
hash and verified kernel/COMMAND identity. No captured 86Box output, BIOS details
or disk result is available. This confirms the earlier binaries can work in that
setup; it does not explain the initial failure or validate the later candidate.

## Append EOF and directory-open follow-up

The saved whole COMMAND transient function2000:2F50 was inspected again before
extending the clone. It opens append targets read/write, queries device status,
and for disk files inspects the final byte and seeks back over a final Ctrl-Z.
The sixteen cases in research/probes/redirectappendreference.py verify empty,
ordinary, embedded and final Ctrl-Z files (including repeated Ctrl-Z), absent
and readonly targets, NUL input/output/append, directory input/output, and partial
attachment failures. Native overwrites exactly one terminal Ctrl-Z; embedded
Ctrl-Z bytes remain. Append-open access denial uses `Access denied`, whereas a
subsequent create failure uses `File creation error`.

Original shell changes retain an append-open stage separately from create, open
read/write, skip disk-byte inspection for character devices, and inspect/reposition
the final disk byte. Before-fix source is in
research/baselines/pre-redirect-append/. Candidate redirect-append-v1 corrected
the shell behavior but exposed the kernel's directory-open errors.

Saved whole kernel exports0006:AAA6 and A72D were also inspected before changing
AH3D. Register/flag recovery in those exports is incomplete; direct native calls
establish the measured outcomes. research/probes/opendirectoryreference.py tests
eight path forms with modes0/1/2. Ordinary directory names, root and dot return
AX5/CF1; a directory with a terminal backslash returns AX3/CF1; missing file and
missing parent remain AX2 and AX3. The old kernel filtered directories out before
matching and returned AX2. The original implementation now looks up directory
attributes before rejecting the open, preserves the terminal-separator distinction,
and rejects canonical root. Saved source is in
research/baselines/pre-open-directory/.

Candidate build/candidates/redirect-append-v2 passes all16 append/device profiles
(build/redirect-append-v3-validation.json) and all16 prior error profiles
(build/redirect-errors-v4-validation.json). Boot/COPY/reboot acceptance, FAT12/FAT16
writes/reboot (build/append-kernel-write-validation-v1.json), and28 extended-open
cases (build/extended-open-append-kernel-validation-v1.json) pass.

The direct AH3D review build/open-directory-v2-review.json retains all24 raw
results: all21 failure AX/CF pairs match, but the three successful file opens use
native handle5 versus clone7 under this redirected launcher. This is an unresolved
handle inheritance/lifetime difference, not a complete AH3D pass. Extended error
fields, additional path syntax, media/device failures, and append recovery from
seek/read faults remain open. These changes are independent of the user-confirmed
86Box diagnostic image, which retains the earlier binaries.

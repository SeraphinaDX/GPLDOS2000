# Original standalone COMMAND.COM

`src/command.s` builds an original GPL-3.0-only standalone command interpreter.
The supplied IBM executable remains research material. Saved decompilation,
instruction checks and runtime observations guide behavior; recovered vendor
code is not compiled or copied into this implementation.

The decompilation-first record is [PCDOS-COMMAND.md](PCDOS-COMMAND.md), including
the failed REA provider attempt and successful direct Ghidra analysis. ECHO's
handler and option helper informed ON/OFF/query investigation; six `/C` output
examples were measured against the supplied interpreter. VER uses AX=3306h as
observed in the decompiled handler, with an older-DOS AH=30h fallback. This does
not establish complete parsing or resident/transient lifecycle compatibility.

Build with `make command`; `make` also includes `COMMAND.COM` in the development
floppy. Startup loads `COMMAND /P`; EXIT keeps that primary shell running.
Type `COMMAND` for a secondary interpreter and `EXIT` to return to the primary
shell. `make command-test` runs it on disposable PC DOS and GPLDOS images.

Implemented commands are VER, HELP, STATUS, ECHO, CD, TYPE, MD/MKDIR, RD/RMDIR
SET, PATH editing/display/search and EXIT, plus drive
selection, COM/EXE execution, child return status and `/C`. Original shared
lookup/redirection code supports unquoted `<`, `>` and `>>` filenames and restores
standard handles. The shell shrinks its allocation to 20 KiB before executing
children. Counted ECHO output preserves dollar bytes.

`build/command-results.json` records interactive tests on both runtimes: version
query, ECHO state, exact MZ argument tail, COM lookup, child status, nested `/C`,
directory changes, redirected file bytes and return to the parent. The PC DOS
launcher mirrors BIOS display output to the test port; it is test instrumentation.
`build/command-options-clone.json` records the six `/C` examples, compared with
`build/command-options-reference.json`. Packaging and existing search regression
checks are recorded in `build/command-validation.json`.

The shell is now the primary permanent interpreter. Advanced batch commands,
full environment resizing, pipes, full quoting, DIR and other builtins, broader
FCB/localization cases and resident/transient recovery remain unfinished.

Directory commands are original code in `src/commanddirs.inc`, guided by the
broader resident/transient decompilation and assembly at transient27DC (MD),
2821 (argument preparation) and2853 (RD). MD uses DOS39h; RD uses3Ah. The
recovered MD error path distinguishes an existing directory via a directory
query; the clone uses DOS43h attributes for that distinction. The default
messages use handle2, leaving redirected stdout empty, and do not set the
shell errorlevel in the tested cases. `commanddirsreference.py` measures13
native cases; the clone matches their output files, parent-observed status
and full VGA screens on PC DOS. `tests/commanddirs.py` additionally verifies
nested directory creation/removal and file persistence after a GPL-DOS reboot.
Run `make command-directory-test` to reproduce both comparisons and the floppy
test. These cases do not establish arbitrary switches, all parsing/error
messages, localization or complete MD/RD compatibility. Advanced batch commands and
the remaining shell commands are still unfinished.

PATH editing/display is now original code in `src/commandpath.inc`, guided by
the broad transient2127/219D export and native observations in
`build/command-path-reference.json`. It uppercases the tested directory lists,
accepts `PATH=directory`, retains an empty PATH variable for `PATH ;`, prints
`No Path` plus two CRLFs for empty/absent values, and treats bare `PATH=` as a
query. An extra-token form leaves the old value unchanged. The environment
editor has a distinct keep-empty operation so this behavior does not change
SET's deletion rule. The lexer recognizes PATH's attached equals sign.

`tests/commandpath.py` checks11 native cases on PC DOS and GPL-DOS, including
output bytes, stored PATH entries, child inheritance and empty-variable versus
deleted-variable behavior. `make command-path-test` reproduces those checks.
The first interactive attempt dropped semicolon keystrokes; the test keyboard
map now sends QEMU key `semicolon`. Native batch observations were unaffected.
Diagnostic text for rejected extra arguments, arbitrary quoting/switches and
all normalization forms remain unverified. Executable PATH search is now
implemented for COM/EXE lookup as described below; further cases remain open.

`command_path_lookup` now extends external lookup after current-directory
COM/EXE attempts. It scans the inherited PATH entries in order, tries COM then
EXE within each entry, leaves explicit pathname commands alone, handles empty
interior components, and bounds concatenation before writing the filename.
Only not-found/path-not-found errors start or continue this search. The code is
enabled under COMMAND_BUILD in the shared EXEC include; the packaged kernel
remains byte-identical to the integrated environment-sizing kernel.

`tests/pathlookup.py` uses original COM/MZ marker programs in two independently
constructed FAT12 subdirectories.22 native/clone command cases check local EXE
before PATH COM, per-directory ordering, explicit extension, missing/empty
entries, relative/trailing-backslash entries, drive-relative entries, explicit
path bypass, inherited lowercase PATH values, exact MZ argument tails and
cleared PATH behavior. Native and clone marker sequences agree. Reports are
`build/path-lookup-reference.json` and `build/path-lookup-clone.json`.
Standalone shell, permanent-shell and /C option regressions also pass.
Arbitrary quotes/switches, every path length and all error
priority cases remain open. These tests do not establish full command lookup
compatibility or the complete batch lifecycle. Basic BAT search/startup is described below.

SET research and implementation evidence starts with
`build/command-set-contract-v1/validation.json` and
`research/probes/commandsetreference.py`. Eight native parent-shell assignments
and child `/C SET` listings establish uppercase variable matching, preserved
trailing value spaces, empty-value deletion, rejection of the tested two-equals
assignment, significant spaces in the name and literal quotes in the name/value.
Each child listing equals the parent's listing byte for byte. Transient24DD
compares each byte with `=`,24E1 counts matches, and24ED/24EF require exactly
one;24E8 and24FC/24FE distinguish an empty value. The tests assert the observed
strings independently of the exported C, whose FLAGS/segment contracts remain
limited. SET is now original code in `src/commandenv.inc`; COM/EXE PATH search is described above.

The implementation stages edits before changing PSP2Ch, allocates a128-paragraph
DOS-owned environment block on its first successful edit and reuses it for later
edits. Listing uses counted writes, preserving dollar bytes. Selected name/value
rules follow the native observations, and child changes do not alter the parent.
`tests/commandenv.py` checks all eight native cases, exact parent/child listings
and child-only assignment isolation on both PC DOS and GPL-DOS. The original
inherited block is retained; complete allocation/reclamation lifetime checks
remain open. The generated own-environment trailer currently names COMMAND.COM
rather than a canonical full path; EXEC creates each child's pathname trailer.

The integrated kernel now supports the native32768-byte EXEC scan boundary.
SET's current static staging buffer supports2034 string bytes plus metadata
in its2048-byte owned block. This is an explicit unfinished shell capacity
limit, not native DOS capacity equivalence or a kernel inheritance limit. `tests/commandenvcapacity.py` fills the environment and
checks that a rejected edit leaves parent contents unchanged and inheritable.
`make command-environment-test` reproduces the native reference and both tests.
The keyboard helper now sends `=` as QEMU key `equal`; prior failed attempts
had silently dropped it and reached syntax handling without exercising SET.
Diagnostic wording, full own-path metadata, larger EXEC environments, complete
variable parsing and PATH lookup remain open.
The initial shell implementation preceded the primary-shell, lifecycle and
cache integrations documented below; those earlier limitations are not the
current startup state. The latest integrated runtime passes the full85-command
suite, including explicit process/FCB state tests.

`/P` now selects an interactive mode in which EXIT leaves the interpreter active.
This follows the supplied handler's decompiled permanent flag and the measured
original `/P` EXIT behavior. It accepts `/P` alone, case-insensitively; combined
switches remain unsupported. Date/time startup prompts remain unimplemented. Root-parent /P startup now
reads AUTOEXEC.BAT as described below; other startup variants remain open. `tests/commandpermanent.py` checks repeated EXIT, child
execution and a secondary `/C` invocation on both PC DOS and GPLDOS. It does not
establish primary-shell ownership or recovery semantics.

## Basic batch files and AUTOEXEC

`src/commandbatch.inc` is original code for CR-delimited batch reading, `@`
suppression, REM, labels, Ctrl-Z termination, unterminated final lines, direct
batch chaining and echo-on output. The saved broad COMMAND export inventories
CALL/GOTO/SHIFT and the external EXEC gateway; their incomplete FLAGS and
resident/transient contracts remain research limitations. Native batch probes
supply the specific reader/output evidence used here. In particular, lone LF
bytes remain command data, and the measured unterminated/echo-on cases have
extra newline/prompt behavior that differs from simple text-line iteration.

Lookup now tries COM, EXE, BAT in the current directory and then each PATH
entry. BAT dispatch opens the file through DOS3D/3F/3E rather than EXEC. Reader
frames preserve the command's saved standard-handle state while executing
lines, so whole-batch redirection survives nested direct chaining. Directly
invoking another BAT replaces the active input stream and discards remaining
parent lines; CALL/return-to-parent semantics are not implemented yet.

Nine native output cases match on PC DOS and GPL-DOS: CRLF/comment/label input,
lone LF input, final unterminated line, Ctrl-Z, direct chaining, echo-on output,
implicit BAT extension and implicit/explicit BAT names found through PATH.
The GPL-DOS test also runs batches directly with whole-batch redirection and
checks stdout restoration. `build/command-batch-validation.json` records these
checks plus startup environment/file persistence. Reproduce with
`make command-batch-test`.

The permanent root shell runs `\AUTOEXEC.BAT` before its first prompt. Current
root selection checks the caller PSP's parent field for the system-root state;
secondary /P invocations do not repeat startup. The floppy now contains a
minimal CRLF AUTOEXEC that disables batch echo and provides a REM edit point.
Kernel diagnostic-port messages during this startup are excluded only from the
boot helper's readiness comparison; raw logs and visible text are retained.
Standalone, permanent-shell, /C and PATH regressions pass after this addition.

Limits remain explicit:127-byte batch lines, eight active reader invocations,
FOR, pipes and full batch compatibility remain unfinished, and unverified wider
startup/error/break behavior. This is basic startup/batch support, not complete
PC DOS COMMAND compatibility. The kernel's existing boot/process/file services
remain in use; no supplied program or recovered vendor code is packaged.

## Isolated startup candidate

`python3 research/probes/buildprimary.py` copies current implementation sources
into `build/candidates/primary-shell`, builds there and leaves default sources
and image unchanged. Its kernel enters COMMAND.COM with `/P` through public EXEC.
Five saved frames retain one boot-shell context and four user contexts. If the
shell unexpectedly returns, the system caller attempts to load it again; load
failure prints a message and halts. Dedicated runtime fault injection now covers shell reload after unexpected AH=4Ch
termination and the missing-shell message. The embedded loop, shared shell
lookup/redirection includes and process shell buffers are removed from this
candidate. Its kernel is 46,085 bytes, 1,132 bytes smaller than the default
47,217-byte kernel. Cache/raw-I/O integration has not yet been rebuilt against it.

`python3 tests/primaryshell.py` boots this candidate and runs four nested user
programs twice, checks their return statuses, requires a fifth EXEC to fail with
error8, and checks that EXIT leaves the startup shell active. Evidence is in
`build/primary-shell-results.json`; build hashes and scope are in the candidate's
`build/manifest.json`. Passing this narrow experiment is not promotion evidence
for all kernel behavior, root PSP semantics, recovery or distribution readiness.

`python3 tests/primaryrecovery.py` installs a test boot shell on a disposable
candidate copy. It checks AH=62h reports its CS and its PSP parent is0820h,
replaces its disk file with the real clone, and exits with status25h. The kernel
reloads COMMAND /P; two subsequent child executions and EXIT suppression pass.
A separate image with its shell directory entry deleted reports the load error.
The halt instruction is checked statically; this test does not claim long-term
leak freedom or complete root ownership semantics. Evidence:
`build/primary-shell-recovery.json`. All checks were rerun after embedded-shell
removal; the candidate remains unpromoted pending broader kernel validation.

`tests/primaryapis.py` runs the existing SYSQUERY, SYSVARS, DIRQUERY, MEMSTRAT,
DSKQUERY, CONSOLE, JFTTEST, PROBE, PARENT, MEMORY, MZ/alias, FILEIO and INT20-return
fixtures through this candidate's standalone shell. Repeated handle/memory/file
runs and exit-status assertions are retained. Evidence is in
`build/primary-shell-apis.json`.

`research/probes/primaryregression.py` reuses the existing searches, writes,
renames and floppywrites tests against the candidate image. Its adapter changes
only the initial expected shell greeting; API and host disk assertions remain
unchanged. Reference-media tests still use disposable copies. Per-test outcomes
are recorded in `build/primary-disk-regression.json`; candidate-specific detailed
write/rename/floppy reports live under its build directory. These selected checks
do not replace the complete kernel regression target.

The regression adapter also accepts explicit test module names, including modules
whose entry point is an `if __name__ == '__main__'` block. It redirects existing
helper modules' ROOT to the isolated candidate and supplies read-only references
to the original test/tool/media directories. Lifecycle outcomes are checkpointed
per suite in `build/primary-lifecycle-regression.json`. This permits break,
driver and FCB probes to retain their existing behavioral and oracle assertions
while executing the candidate kernel. It does not make their assertions a proof
of every primary-shell lifecycle requirement.

The selected lifecycle run passed all nine suites: breakmode, consolebreakexit,
driverload, driverabort, fcbs, fcbio, fcbdeletes, fcbsearches and fcbrenames.
This includes custom/default Ctrl-C termination, critical Abort returning to the
EXEC parent, FCB cleanup on exit, FAT12/16 FCB persistence and PC DOS comparisons.
The validation manifest records their result hashes. The runner's status-printing
and adapter-description text were improved during that run; behavioral invocation
was unchanged and the transcript retains its original reporting format. The
candidate remains isolated; cache/raw-I/O integration and full root lifecycle
compatibility remain unfinished.

## Consolidated source build

`python3 research/probes/buildintegrated.py NEW_DIRECTORY` reconstructs the latest
combined development image from main original sources plus
`research/probes/integrated-cache-shell-v2.patch`, using native GNU tools. It
builds the standalone COMMAND and all development-image fixtures from source,
keeps E000h unchanged and checks that packaged COMMAND matches its build output.
The directory must be new to preserve earlier evidence. Two fresh builds have
byte-identical kernel, COMMAND and floppy; startup, nesting, shell reload and
core API checks pass. Evidence: `build/integrated-v2-validation.json`.

This script creates an isolated development candidate. It is not yet the complete
diagnostic disk or setup-floppy generator; FDISK/FORMAT and the remaining scope
remain unfinished. The default main kernel is not promoted by this script.

`python3 tests/bufferedprotection.py CANDIDATE_DIRECTORY` is the buffered
write-protection gate. It reuses the measured PC DOS probes and asserts deferred
write/read/close results, five-attempt protection behavior, data/directory INT24
ordering, BIOS04/10/20/80 attempt counts, failed-close handle release, writable
recovery and return to the parent. Host media assertions remain in each probe.
The original synchronous WPROTECT test is retained for its original execution
model; this gate explicitly tests the buffered model instead of assuming AH40
must fail immediately. Reports are saved under the candidate's build directory.

The reconstructed v2 candidate passes twelve selected suites: searches, writes,
renames, breakmode, consolebreakexit, driverload, driverabort, fcbs, fcbio,
fcbdeletes, fcbsearches and fcbrenames. The buffered protection gate also passes.
Evidence/source hashes are recorded in
`build/integrated-v2-regression-validation.json`. This is not the whole `make test`
target: remaining writable-floppy/raw-verify cases, pending dirty metadata and
broader integration requirements still precede promotion. Main kernel unchanged.

`tests/floppywritable.py` invokes the existing floppywrites test's writable-only
mode. It retains all writable A/B/C, directory, raw-write/verify, invalid-BPB,
allocation-count and reboot assertions. The original default `floppywrites.py`
continues to run both synchronous WPROTECT cases as before. The writable-only
report explicitly excludes those two cases; the buffered protection gate supplies
its separately measured existing-file failure/cleanup scenarios. Other protected
metadata operations from WPROTECT are not thereby declared covered.

## Consolidated v3 and unused-data reclamation

`cachekernelreclaim.py` follows the selected kernel `.include` graph and verifies
that nine old embedded-shell definitions have no references outside their own
labels. Removing only those unused data definitions saves256 bytes: kernel57,014,
330 below unchanged E000h. The standalone shell remains separate and retains its
features. Startup/nesting/recovery/core APIs and buffered protection pass.

The default `buildintegrated.py NEW_DIRECTORY` now uses
`integrated-cache-shell-v3.patch`; an optional second argument selects an explicit
older patch. The first v3 build exposed an old candidate shellio.inc replacing
current standalone gap-tracking support. Its differing shell binary and initial
patch are excluded and retained as evidence. The corrected v3 patch preserves the
current original standalone include; fresh kernel, COMMAND and image are
byte-identical to the tested reclamation package, and secondary COMMAND tests pass
on PC DOS and GPLDOS. Evidence: `build/integrated-v3-validation.json`.

This v3 build is not promoted. Accumulated metadata changes still require broad
integrated regression; diagnostic utilities and setup distribution remain open.

## Primary PSP ownership correction experiment

The corrected candidate regression adapter exposed extra standard references
in v3: configfiles observes CON12 and AUX/PRN4 versus PC DOS9 and3. The exact
probe reports equal capacity8, used-entry count3, four available data-file opens,
error4 at exhaustion and reopened handle6; this is not a capacity regression.

Source inspection finds that startup still creates the old internal-command
PSP0820 inheriting from system PSP0800, then EXEC creates actual COMMAND, then
the test program inherits again. The extra synthetic command PSP accounts for
the observed extra three CON and one AUX/PRN references. Existing supplied
COMMAND startup/permanent decompilation was reviewed before this change; its
exports do not prove IBM boot ownership. The independent exact PC DOS probe is
the behavioral target.

research/probes/primaryroot.py builds an isolated source candidate and omits
only the shell_process_initialize call. System PSP0800 remains the bootstrap
parent and actual COMMAND becomes the command process through normal EXEC.
The obsolete initializer body is retained but uncalled; nesting limits and
termination cleanup are unchanged. The resulting kernel is57,010 bytes, SHA256
8fbb3d492ac5e4d88938cd6d67982cc7f579cd52c95351a2136d9ddacb822a9a.
COMMAND is byte-identical. Exact FILES/SFT, close-count, startup/nesting, forced
reload and core API validation are being collected before acceptance. This
candidate and main source remain unpromoted.

The primary-root experiment passes all18 exact configfiles comparisons, SFT
alias/position/exhaustion checks and five close-count profiles. Four user nesting
levels, fifth-level rejection, unexpected shell termination/reload, missing shell
failure and core API fixtures also pass. Recovery initially failed because its
fixture demanded old parent0820; an explicit --parent-psp option retains the old
default and tests this candidate's exact intended parent0800. The initial failure
is retained. No DOS API/disk oracle assertions were relaxed.

The consolidated v4 patch was freshly applied to main source via buildintegrated.py
and reproduces kernel/COMMAND/image byte-for-byte. Evidence is
build/primary-root-validation.json; source is
research/probes/integrated-cache-shell-v4.patch. New focused regressions remain
active and main is unpromoted. The default buildintegrated.py patch is still v3;
pass v4 explicitly while it remains under evaluation.

## Stable v4 integration into the default build

The validated v4 original kernel modules are now in src/. Boot starts
COMMAND.COM /P through public EXEC, preserving four user nesting levels and
the system PSP's bootstrap ownership. The default kernel/COMMAND/development
image are byte-identical to the reviewed v4 candidate. The generic IOCTL getter
experiments remain separate and are not included. The normal full test target
is running after integration; this is a development baseline, not a completed
DOS shell or diagnostic system.

The earlier original source and runtime artifacts are preserved under
research/baselines/pre-v4, with hashes and snapshot scope. Historical cumulative
patch replay defaults to that verified source baseline; --source-root can
select another explicit source tree. buildintegrated.py now defaults to the
v4 patch. A fresh replay after integration reproduces all three default runtime
artifacts exactly. Earlier notes above describe the investigation at that time.

The default test target uses primaryboot, mediabuffered, floppywritable plus
bufferedprotection/protectedmetadata, and the persistent native VERIFY probe.
These retain the reviewed replacement scopes from the83-obligation audit.
The common boot helper accepts the actual standalone greeting where callers
used the older embedded greeting and uses the measured60-second command budget.
API/disk assertions remain separate from those startup/display adaptations.


The promoted default v4 full `make test` run has now completed successfully
(exit 0, all 85 current test commands). Exact commands and log hash are retained
in `build/v4-main-full-test-validation.json`. This verifies the current test
target; diagnostic FDISK/FORMAT and the full distribution remain unfinished.


## Argument FCB reconstruction candidate

A native FORMAT reference exposed that EXEC's default FCBs matter independently
of its command tail. The existing original shell passes inherited PSP5C/6C
contents without parsing each external command's arguments. New
`commandfcbview.py` records child FCBs and entryAX from seven cases: empty,
explicitD:, two filenames, wildcards, paths, invalidZ:, and comma/semicolon
separators. Native and old-clone traces are retained. The first native fixture
ran out of disk space before execution; the corrected fixture frees only unused
FDISK.COM in its disposable floppy copy. Source media stays unchanged.

Saved transient analysis was inspected, then the preparation block03B9 was
exported with direct Ghidra12.2 at
`build/pcdos-command-analysis/fcb-exec-03b9/`. It shows two AX2901 calls at
03CE/03EB with DI5C/6C and independently selected argument pointers. CS/DS2000
are static analyst assumptions;03B9 is a selected block, not a proved function
boundary. The decompiler's generic measured-entry boilerplate must not be
interpreted as fresh execution evidence. Vendor code remains research material.

Original candidate `build/command-fcb-candidate/` uses its own16-byte FCB buffers,
selects whole argument boundaries, and calls public AH29. Selecting boundaries
independently matters for paths: native FCBs retain their drive with a blank
filename when DOS's parser stops at the backslash, but the second argument still
comes from the next complete token. The candidate matches all seven native-PCDOS
FCB and entryAX records exactly. It is not promoted; quoting/broader parsing and
full shell regression remain open.

Running it on frozen kernelBPB-v6 produces matching FCB bytes in every case,
but invalidZ: has childAX0000 instead of native00FF. This isolates an existing
kernel EXEC initialization gap rather than a shell parsing discrepancy.
`build/command-fcb-candidate-gpldos-v6-comparison.json` retains it. The saved
AH4B dispatch maps to0006:974F; new successful decompilation is retained in
`build/pcdos-exec-initial-registers/`. Assembly9BE8..9C30 copies12 bytes of each
unopened FCB, clears4 trailing bytes, validates drives through helperA639, and
forms status in BL/BH. Final9CCB movesBX toAX at child handoff. Current clone
copies16 bytes and zerosAX. First/second invalid-drive and nonzero reserved-word
probes are needed before correcting both behaviors in a separate kernel candidate.
Frozen v6 and its running full regression remain unchanged.


### EXEC initial state, null-pointer behavior and expanded parser cases

`execfcbview.py` bypasses the shell and supplies nonzero unopened-FCB trailing
words. Native COM observations prove12-byte copying plus four cleared bytes,
ALFF for the first invalid drive, AHFF for the second, andFFFF for both. Reserved
E: is invalid in the A/B/C/D fixture; present-but-empty B: remains valid. Null
far pointers are not ignored: native copies the first12 IVT bytes from0000:0000
and clears4. Capturing the IVT independently in each child proves source-pointer
semantics without assuming native/GPL-DOS interrupt addresses are equal.

Original candidate `build/candidates/exec-fcb-v7/` implements those behaviors,
retains status across child initialization, and includes the original shell
argument-FCB implementation. Eleven COM and eleven MZ cases pass native-derived
validation. The MZ probe has distinct CS and initial PSP DS, no relocations,
and a header-specified stack at2000h; it is not a COM alias. Seven shell-FCB cases now match
native on GPL-DOS, including invalidZ: childAX00FF. Twelve frozen process/shell/
FCB/MZ regression commands pass with no changed inputs. Reports and hashes are
linked from the candidate manifest. Main sources/packages remain unchanged.

Expanded shell captures then expose separate parser gaps: quotes on GPL-DOS,
numeric-drive prefixes, and switch operands. `fcbparseview.py` batches27 direct
AH2901 cases, measuring status, consumed SI, FCB bytes and guard preservation.
Actual native/v7 mismatches are retained. The AH29 gateway4BE0 and core8ABD were
decompiled before parser changes; helper exports are retained separately. Native
parsing writes converted invalid drive values (including F1 for1:), treats double
quotes and square brackets as terminators, and stops before them. Existing clone
incorrectly left the previous drive byte and used an unconditional case-bit mask
for digit prefixes. The command's two argument pointers also strip a leading
switch slash before calling AH29. Saved transient28CB confirms LF among shell
separators; the public parser's own prefix skipping remains distinct.

Separate original candidate `build/candidates/fcb-parse-v8/` corrects drive
case conversion/storage, terminator classification, and command switch/LF
handling. All27 direct parser records and13 expanded shell records now equal
native. Existing fcbs.py and command.py smoke checks pass on both runtimes.
One initial comparison command used the wrong working directory and could not
read the reference JSON; it was rerun from the repository root and only the
successful, retained comparison counts. The v8 full85-command regression has
started with frozen sources and runner, no exclusions. No full v8 result or main
integration is claimed yet.


## GOTO label search

The saved whole-program export includes GOTO at transient CS:0D7C. The
assembly at 0D88–0D97 resets the batch position, 0DBC–0DCE finds colons,
and 0E25–0E32 applies a label boundary only below eight characters. The
pseudocode has segment/FLAGS uncertainty and merges unrelated paths; it
remains research material, not implementation source. Broader recovered
function inventories and unresolved indirect/overlay regions remain open.

`research/probes/commandgotoreference.py` observes fourteen native cases:
forward/backward branches, case folding, short-name boundaries, spaces before
and after a label colon, optional argument colon, ignored trailing arguments,
eight-character prefix matching, long arguments, first duplicate selection,
and missing/empty/:EOF targets. In this PC DOS version :EOF is an ordinary
missing label; it prints `Label not found` and ends the batch. All selected
native /C exit statuses are recorded rather than inferred from the messages.

The original clone rewinds with DOS 4200h and reuses its batch reader in label
scan mode. Missing labels print through stderr and close the active batch.
`make command-goto-test` compares native output files, parent-observed status,
and complete VGA screens against the clone under PC DOS, then tests direct
batch flow under GPL-DOS, redirection restoration and reboot persistence.
The evidence is `build/command-goto-validation.json`. Label punctuation/DBCS,
long lines, I/O failures and break recovery still require wider investigation.

COMMAND now reserves 20 KiB including its PSP, allows code/data below offset
4000h, and starts its stack at 5000h. The linker rejects overlap with the
reserved 4 KiB stack. This provides space for unfinished batch commands;
complete resident/transient swapping and low-memory behavior remain open.

The integrated EXEC kernel's full 85-command regression completed with exit
zero; `build/exec-environment-full-regression-validation.json` records frozen
image/kernel hashes and scope. That run predates the batch shell extensions
and is not evidence for their complete compatibility.

The first expanded GOTO oracle run exhausted free clusters on its disposable
PC DOS floppy while saving fourteen 2000-byte VGA screens and status files.
Late captures and a final output file were empty, so comparison failed; no
semantic conclusion was taken from that run. The probe now clears the unused
SETUP2.OVL in the temporary copy, asserts at least 128 free clusters before
boot, and requires every saved VGA/status capture to be complete. Both native
and clone observations were rerun with that same fixture preparation. The
original supplied media remains hash-checked and unchanged.

## CALL, SHIFT and batch expansion

The broad saved COMMAND export includes CALL at transient CS:0D48 and SHIFT at
0D01. CALL's assembly copies the input after its keyword and sets resident flags
0357h/0358h; 0D70–0D77 conditionally calls the redirection cleanup gateway.
The pseudocode retains segment and FLAGS uncertainty and does not by itself
prove complete batch context recovery. SHIFT at 0D11–0D31 advances the ten
argument pointers and replenishes the last one from remaining argument text.
The batch expansion loop at 077Eh–080Ch handles doubled percents, digit arguments,
and environment lookup; its bounds checks at 071Eh/072Ah show the native 128-byte
line buffer. These are research findings; implementation remains original.

`src/commandargs.inc` supplies independent token storage, SHIFT and batch-only
percent expansion. Arguments split at spaces, tabs, commas, semicolons and equals
signs. Native quoted arguments still split at spaces and retain their quote
bytes. SHIFT advances argument zero as well as arguments one through nine.
Missing arguments/environment variables expand empty, a doubled percent yields
one literal percent, and an unpaired percent removes itself. Inserted values are
not recursively expanded. In the observed PC DOS CALL case, `%%CALLCASE%%`
therefore becomes a literal `%CALLCASE%`, rather than a second expansion.

CALL saves the caller's original reader/argument context and executes a rewritten
command. It restores the saved reader when a called batch was opened. For called
builtins such as SHIFT and GOTO, changes to the current reader must survive;
only recursive CALL metadata is restored. This permits a called batch to
chain to another batch without discarding the caller. Echo and environment
changes survive a call within the same interpreter. Native CALL redirection
creates the redirection file but restores the preceding handles before executing
the rewritten command; the clone follows that observed behavior. Invalid command
lookups print `Bad command or file name` through stderr and preserve the shell's
recorded child status. PATH failure handling now retains DOS AX errors across
string parsing, avoiding accidental replacement by a path character in AL.

Line/input/redirection/echo buffers now hold 127 characters plus a terminator.
Argument text and pointers are saved in each CALL context; the clone caps CALL
nesting at eight. Native overlong-line truncation, exact maximum nesting,
interactive expansion, FOR percent syntax, parameter punctuation/DBCS and wider
I/O/break behavior are unfinished. This change does not establish complete
COMMAND compatibility.

`make command-call-test` regenerates eighteen native cases and compares the clone
under PC DOS using output files, parent-observed status and complete VGA screens.
It then compares secondary-shell outputs on GPL-DOS and checks direct nested
calls, restored stdout, child-environment isolation and reboot persistence.
`build/command-call-validation.json` records that scope. The separate native
CALL→missing-GOTO-label investigation is deliberately outside the passing matrix.

That error-path probe printed `Label not found` and did not reach its next marker
within twelve seconds, both in the larger matrix and in isolation. The coherent
paused sample has CS:IP F000:FF53 with a saved return frame 9538:34EE, and INT 6
also points to F000:FF53. The saved instruction bytes at 9538:34EE are FF FF;
this is consistent with an invalid-opcode loop, but the cause of the lost code
and behavior in other configurations remain unresolved. The RAM, registers,
VGA, disposable disk, logs and hashes are retained in
`build/command-call-missing-goto-investigation.json`. The clone currently returns
to its caller on this error, so equivalence on this path is unproven. An earlier
keyboard-recovery experiment blocked in its diagnostic callback's QMP handshake
and was interrupted; it supplies no evidence about keyboard recovery.

The expanded oracle also caught a harness error: a false second IF could truncate
the first status result. The second status write now uses append redirection.
All selected native and final clone statuses are zero. Disposable oracle media
clear unused SETUP1/SETUP2 overlays and check free clusters before boot; source
PC DOS media and binaries remain unchanged.

The CALL matrix also measures `CALL SHIFT` and `CALL GOTO finish` explicitly.
The former advances the caller's arguments; the latter branches in the caller.
The original context implementation was adjusted before promotion so builtins
can modify the active reader while called batch files still get isolated reader
contexts. External CALL child exit-code propagation beyond the selected zero
statuses remains a further coverage requirement.

## IF conditions and reprocessing

`src/commandif.inc` is original code for IF's NOT, ERRORLEVEL, EXIST and string
comparison conditions. Saved decompilation was inspected first, and the missing
condition-table targets were added to a fresh broad COMMAND export; see
`research/PCDOS-COMMAND.md`. Both static findings and native observations remain
separate from implementation source.

`research/probes/commandifreference.py` supplies sixty cases. The grouped
`commandmatrix.py` harness redirects stdout in an authored launcher, EXECs the
interpreter, records the complete AX returned by DOS 4Dh, restores stdout, and
captures all 2,000 VGA text cells. Groups have separate disposable media, so the
root directory cannot fill with accumulated captures. Native /C results include
0000h, 0007h and 00FFh. The count byte and final CR are both supplied in the EXEC
tail; an earlier NUL-tail observation was retained and compared before promotion.
All source installation media and supplied programs are preserved.

Measured semantics include unsigned ERRORLEVEL >= comparisons, byte wrapping
of 256/257, native conversion of nondigits, repeated NOT, literal quote bytes,
case-sensitive comparisons, optional spaces/extra equals, syntax errors, missing
operands/commands, keyword boundaries and comma/semicolon/equals delimiters.
EXIST includes hidden files, excludes directories, finds devices through the
kernel, and supports wildcard file queries. Quoted filenames remain literal in
the observed native IF path. Unsupported modern syntax is not substituted for
these PC DOS behaviors.

IF's output redirection survives command reprocessing, unlike the observed CALL
case. The shell records original source positions during redirection parsing so
an IF-selected suffix retains its exact operators and spacing. Operators before
the suffix are reapplied to the selected command. False conditions still perform
the original redirection setup/cleanup. Tests cover operators before IF, between
its condition and command, and after the command; nested IF, CALL, GOTO and
batch chaining are also exercised. Predicate parsing and syntax errors preserve
the interpreter's recorded child status.

EXIST uses a private DTA and restores the preceding pointer before executing the
selected command. `make command-if-test` compares native output, full status and
VGA screens against the clone on PC DOS, then output/status against GPL-DOS. It
also checks interactive conditions, preserved exit code 7, file redirection and
reboot persistence. Evidence: `build/command-if-validation.json` and the three
`build/command-if-*.json` matrices. This does not establish full COMMAND or kernel
compatibility: FOR, pipes, interactive percent expansion, help/localization,
broader redirection errors and the CALL missing-GOTO error path remain open.

Search regression startup initially failed because kernel diagnostic-port lines
interrupted the new primary COMMAND greeting. The existing boot helper already
normalizes those diagnostic lines for readiness; its legacy-greeting transition
now checks that same normalized console. Raw logs remain unchanged. The standalone
COMMAND test also keeps the native-only BIOS debug hook out of GPL-DOS AUTOEXEC
and explicitly launches the secondary shell, avoiding duplicate startup now
that GPL-DOS executes AUTOEXEC itself.

The full current-kernel suite first reached `driverload.py` after four passing
commands. Its GPL-DOS fixture both autoran DPROBE in AUTOEXEC and launched it
interactively, consuming the driver's input twice. The fixture now retains native
DOS autorun and uses only the explicit prompt launch on GPL-DOS; the complete
standalone driverload comparisons pass after that correction. The first failed
log/report are retained. The unchanged first four passes and repaired driverload
pass are reused by `build/if-full-kernel-regression-runner.py`, which runs the
remaining eighty recipe commands against the same frozen image/kernel hashes.
`build/if-full-kernel-regression-session.json` identifies the current live handle;
the old original-make session is terminal. Full-suite completion is still pending.
The explicit native builtin inventory in `build/command-completion-inventory.json`
remains incomplete; the presence of an entrypoint does not prove its compatibility.


DIR reconstruction is now tracked in `research/DIR.md`. Its serial-number query
prerequisite is implemented separately in `research/MEDIA-ID.md`; native DIR
observations are not counted as an implemented command. The full frozen IF-stage
suite also exposed duplicate AUTOEXEC/prompt launch fixtures in CONFIG BREAK
and physical-EOF tests. Both fixtures now use one launch path per runtime, and
their standalone native comparisons pass. Prior completed recipe commands are
retained, rather than rerun against a changed runtime; current session/report
records identify each resumed log. That run does not validate the new media-ID
kernel until a separate current-runtime suite is completed.

# CD and CHDIR compatibility

## Existing whole-program recovery inspected first

build/pcdos-re/shell-command-table.json maps both names to transient2770, flags3.
The saved whole export in build/pcdos-command-copy-registers-v1 was inspected
before implementation:2770 and helpers2480,2469,20E7,20F8, plus assembly2770..27DB.
The handler uses a common argument parser, separates query/change forms, calls
AH47 for queries and AH3B for changes, and maps measured invalid-directory
conditions to its message machinery. Help uses the common parser path. The
decompiler's register/flag/segment assumptions and the existing whole-program
coverage limitations remain open. No new full recovery is claimed.

## Native profile

research/probes/chdirreference.py records16 forms under each name (32 cases):
query, existing directory, terminal backslash, missing directory, regular file,
drive-only query, invalid drive, help, adjacent parent/root syntax, keyword,
extra operand, quote, invalid switch, help precedence and parent traversal.
An authored ERR7.COM first establishes status7; a final CD query exposes the
resulting cwd. Stdout, stderr and full child status are retained separately.

Native preserves7 on all recorded failures. Missing/file/terminal-backslash and
root-parent forms report `Invalid directory`. Invalid drive queries use
`Invalid drive specification`. Drive-only query displays that drive's cwd without
changing it. Help takes precedence over a recorded invalid switch. Extra operands,
quotes, invalid switches and the recorded equals form have distinct diagnostics.
Both aliases match in these cases.

Reference: build/command-chdir-v1-reference.json. Prior clone:
build/command-chdir-v1-clone-gpldos.json. The before-fix comparison retains50 field
differences in build/chdir-before-validation-v1.json. The previous CD passed raw
tails to AH3B and used the generic command failure path; CHDIR was absent.

## Original implementation

src/commandchdir.inc now implements the shared handler through public DOS calls,
recognizes the recorded query/change/help forms, rejects extra operands and
reports the measured stderr diagnostics without changing the preceding status.
It uses the existing directory scratch buffer and cwd display buffer. The shell
recognizes adjacent CD/CHDIR separators for the recorded parent/root forms.
Makefile dependencies, HELP and the packaged README expose CHDIR.
Earlier source: research/baselines/pre-command-chdir/command.s.
No supplied binary or recovered vendor source was changed or packaged.

Candidate: build/candidates/command-chdir-v2. All32 recorded cases match native
in build/chdir-v2-validation.json. The reused batch comparator compares actual
streams/status; its default batch limitations are not a description of this probe.
The candidate preserves the preceding kernel bytes.
All43 prior batch-reader scripts pass in build/batch-reader-v9-validation.json,
including cwd changes, CALL and GOTO resumption. Packaged boot/COPY/reboot passes,
and an independent isolated rebuild matches every payload. The integration is
recorded in build/command-chdir-integration-v2.json. COMMAND is28248 bytes, leaving
168 bytes before its current reserved-stack guard; future substantial additions
need an explicit interpreter memory-layout review.

## Kernel path follow-up

The saved whole-kernel export was inspected before this extension:
build/pcdos-kernel-whole-v19/analysis/functions/0006_5ec7.c (AH3B target from
the runtime dispatch table at 3E1E), A72D (shared path processing), and 8C47
(character normalization). Register, segment and flag recovery limitations
remain; these exports do not prove full semantic recovery.

Direct native calls distinguish lexical constraints erased by canonicalization.
AH3B rejects empty and bare-drive operands, ordinary terminal backslashes and
traversal above root with error3, retaining cwd. Root/drive-root and a valid
terminal parent component are accepted. A nonexistent component canceled by a
following parent component need not exist. Direct AH3D and AH4300 observations
also reject traversal above root. Sources and raw results are retained in
research/probes/chdirapireference.py and build/command-chdir-api-v2-reference.json,
build/command-parent-open-v1-reference.json, and
build/command-parent-attributes-v1-reference.json.

src/path.inc now rejects a parent component only when already at root; popping
the first component to root remains valid. AH3B calls path_validate_chdir before
canonicalization. COMMAND delegates these constraints to the kernel, retaining
its drive-only query form. Earlier source is retained under
research/baselines/pre-chdir-parent-path. The first candidate incorrectly rejected
valid pops to root; failed comparisons remain in build/chdir-api-v3-validation.json,
build/chdir-path-v2-validation.json and build/chdir-v3-validation.json.

Corrected candidate build/candidates/chdir-parent-path-v2 passes 18 direct AH3B
calls, four open and four attribute calls, and both 32-case shell profiles.
Comparisons check defined carry/error/cwd and shell stdout/stderr/status; raw
success AX is retained but excluded. All43 batch scripts and24 COPY cases match;
packaged boot/COPY and FAT12/FAT16 write/reboot checks pass. All seven payloads
match an independent isolated rebuild. Evidence hashes are recorded in
build/chdir-parent-path-integration-v2.json. This candidate is experimental.
The earlier fixed COMMAND size guard was superseded by the layout work described
in research/COMMAND-LAYOUT.md.

## Remaining scope

General multi-drive/cwd behavior, all parser delimiters and malformed operands,
wildcards, case/locale/DBCS rules, critical/media failures and full error recovery
remain unverified. The recorded direct calls establish specific AH3B/AH3D/AH4300
behavior, not complete native semantics. Path traversal outside these forms still needs direct API and shell
comparison. This adds a partially compatible alias and improves CD; it does not
complete directory commands, COMMAND or the kernel milestone.

# PROMPT assignment and rendering

## Existing whole-program decompilation inspected first

The supplied COMMAND hash is
6bdab428500f5d57d099e63d63f5e4f4f0c1c4708920618aa734e239d1c0f239.
Its dispatch table maps PROMPT to transient24B6, file offset19238, flags6.
Before implementation, saved whole-program exports in
build/pcdos-command-copy-registers-v1/analysis/functions were inspected:
24B6,201B,25B7,2671,2663,2644 and the13 targets in the observed selector table
(20A3,3AF1,2097,209B,208D,209F,20B4,20BE,2093,3338,2003,28B6,20A5),
plus date/time helpers3B0B and05C4/05D3. The saved renderer explicitly queries
the environment, falls back to path/greater-than, and dispatches normalized
selectors. The initial frontend candidate omitted its INT2F4A10 hook loop;
the follow-up below implements the observed protocol.
The earlier native table/DS observations and interrupt/return-model limitations
are retained in research/PROMPT-AND-INTERRUPT-ABI.md. Existing whole-program
coverage, indirect calls, segment/flag and message-formatting gaps remain open;
reading these exports does not establish full semantic recovery.

## Native observations

research/probes/promptreference.py records26 assignment/help forms. Leading
spaces, tabs, equals, commas and semicolons are skipped. Remaining text retains
case, spaces, quotes and multiple equals signs. No text removes the variable.
The recorded standalone /? forms print help without altering the old value;
the recorded larger tails containing /? become literal values. Status7 is
retained. Native/clone original baseline reports differ in52 fields because
PROMPT was missing. The first frontend comparison had one additional difference:
the fixture expanded PATH without controlling its initial native/clone value.
The v4 fixture explicitly clears PATH before both runs; all26 cases match in
build/prompt-v4-validation.json. Earlier reports remain retained.

research/probes/promptconsolereference.py installs an authored resident INT21
probe last in AUTOEXEC. It clears mode3 page0, supplies fixed date/time returns,
then captures all2000 character/attribute cells and the cursor when COMMAND
requests its first buffered line input. Native16-profile reference:
build/command-prompt-console-v2-reference.json. The initial v1 probe did not
link due to architecture selection and an unexported linker symbol; its failure
is retained under build/prompt-console-v1-artifacts. Corrected source, COM,
linker script and raw logs are retained per successful stem.

Native default is `A:\>` with no trailing space. Missing/unknown selectors and
a terminal dollar are discarded. Lowercase selectors are accepted. The13 codes
cover literal pipe/greater-than/less-than/equals/dollar, ESC, erase-backspace,
CRLF, drive, path, date, time and version. The fixed date/time observation gives
`Sun 01-02-2000` and ` 3:04:05.06`; $V gives `PC DOS Version 7.0`.
Subdirectory and mixed-code captures are included. This controlled hook fixture
does not validate live timing, country/locale variations or external prompt hooks.

## Original implementation

src/commandprompt.inc implements the frontend and renderer through DOS APIs.
Environment editing reuses the staged assignment commit after supplying the
already parsed PROMPT name/value boundary; SET's existing parser is unchanged.
The renderer preserves interpreter register state and preceding command status.
HELP, Makefile dependencies and the packaged README expose PROMPT. The default
prompt now follows the cwd, replacing the earlier fixed `A> ` presentation.
tests/bootfloppy.py and tests/primaryshell.py accept an explicit --prompt option
so old packages retain their existing test protocol and new packages can check
`--prompt 'A:\>'`. No vendor source or supplied binaries were modified or packaged.
Earlier sources are retained in research/baselines/pre-command-prompt.

## Version query dependency

The first renderer matched14 profiles; $V and the mixed profile differed because
the kernel reported DOS3.30. research/probes/versionapireference.py records AX,
BX,CX,DX for authored AH3000,AH3001 andAX3306 calls. Native defaults are AX7,
BX0,CX0 for AH30, and unchanged AX3306/CX, BX7,DX1 for the true-version query.
Saved whole-kernel48F1 and3F5D were inspected first. The latter's pseudocode
omits the BX/DX branch: raw supplied bytes3F97..3FA7 confirm that branch, reached
for input subfunction6 after two decrements. The saved dispatch identifies the
fast-path veneer3FAD. Native observations constrain the implemented defaults;
SETVER overrides, alternate OEM/serial fields and HMA variants remain open.

src/system.inc now supplies those default responses. This changes the clone's
previous deliberate3.30/FF compatibility report. It does not establish complete
DOS7 compatibility. build/version-api-v2-validation.json compares the24 captured
register bytes across the three native/clone calls; FLAGS and other registers
were not captured. build/prompt-console-before-version-validation-v1.json retains
the four cursor/video differences before this correction.

## External hook and help-tail follow-up

The saved whole201B export was inspected again before extension. Supplied bytes
201B..2052 confirm the loop: save FLAGS, poll INT2F with AX4A10/BX0; only
AXBABE and nonzero CX cause an AX4A10/BX1 action, then another poll. The FLAGS
word is restored before environment lookup. Disassembly, extracted transient,
artifact hashes, source offsets and objdump version are retained under
build/prompt-hook-analysis. This does not close the whole-program analysis gaps.

The resident snapshot probe now has four authored INT2F handlers. Native absent,
empty and wrong-signature cases each record one poll and render MARK. Two pending
actions record P,A,P,A,P and print ++ before MARK. The original clone recorded
no hook calls; build/prompt-hook-before-validation-v1.json retains the three
event/video/cursor differences. Each native report retains the authored COM hash
and raw event log. The hook variants use BIOS output for the plus signs; this
does not establish arbitrary TSR execution or reentrancy semantics.

src/commandprompt.inc now performs that hook loop before prompt lookup and saves
DS/ES/general registers around rendering. The previous source is retained in
research/baselines/pre-prompt-hook. Four exact sequence/screen/cursor comparisons
pass on build/candidates/prompt-hook-v2 in build/prompt-hook-*-v4-validation.json.

Sixteen additional assignment forms establish that trailing spaces, tabs,
equals, commas and semicolons after /? still select help, while recorded extra
text remains literal. The previous parser differed in five forms; its failure
is retained in build/prompt-more-before-validation-v1.json. The frontend now
checks the whole remaining tail for those delimiters. The26 earlier cases and
the16 extra cases pass in build/prompt-v5-validation.json and
build/prompt-more-v3-validation.json. All16 original screen profiles also pass
in build/prompt-console-v6-validation.json. Interactive editing/cwd/child isolation
and packaged boot/COPY/reboot pass. The kernel bytes are unchanged from
command-prompt-v2, and all seven payloads match an independent isolated rebuild.
Evidence hashes: build/prompt-hook-integration-v2.json.

## Validation and remaining scope

Candidate build/candidates/command-prompt-v2 matches all16 complete screen/cursor
profiles (build/prompt-console-v4-validation.json) and26 assignment cases.
tests/promptinteractive.py exercises typed prompt changes, cwd updates, /C and
interactive child-shell isolation and reset. Primary-shell four-level execution,
packaged boot/COPY/reboot,43 prior batch cases and FAT12/FAT16 persistent writes
pass. All seven payloads match an independent isolated rebuild. Evidence hashes
are retained in build/command-prompt-integration-v2.json.

Full delimiter/help grammar, inherited malformed/lowercase environment names,
environment capacity/failure recovery, all dates/times/locales, long output and
screen wrapping, alternate devices, redirection, Ctrl-C, general INT2F4A10 hooks,
version overrides and all registers/FLAGS remain unverified. The primary snapshot
fixture halts at line input; interactive integration is a separate GPL-DOS check.
The four finite hook cases do not cover callbacks that change segments, arbitrary
register/FLAGS contracts, permanently pending work, or hooked output failures.
PROMPT remains partial. Kernel/COMMAND whole-program recovery and full PC DOS2000
compatibility remain unfinished.

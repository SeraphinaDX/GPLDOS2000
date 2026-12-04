# PC DOS COMMAND.COM: first control-flow map

The current original-file pass is `build/pcdos-command-whole-v11/`, built by
`research/probes/commandwhole.py`. It inventories the entire resident/transient
file spans, seeds decoded command-table handlers and gateway wrappers, follows
direct calls, and exports pseudocode, instruction listings, function inventories,
indirect flows and unresolved byte ranges.38 resident and374 transient bodies
export without engine failures. Function bodies cover3527/10096 resident
candidate bytes and25404/43125 transient candidate bytes; remaining bytes include
data and unresolved regions. These are bodies/fragments, not412 proven independent
routines or evidence of whole-shell recovery. Resident1000/transient2000 are
static mapping assumptions; DS is deliberately unknown globally. Runtime relocation, segment changes,
FLAGS effects and indirect gateways remain under review. In particular, MD/RD
exports still show unmodeled CF/ZF inputs and need assembly-based contracts
before their branches can be treated as faithful pseudocode.

The separate measured runtime pass is `build/pcdos-command-runtime-whole-v8/`:
resident0DD5, transient9538, and a resident MCB allocation of011A paragraphs.
It retains the original-file pass for discarded startup code and separately
exports moved resident code and patched gateway pointers. Its51 resident and374
transient bodies overlap the original-file inventory. They must not be added as
independent coverage. See [RECOVERY-STATUS.md](RECOVERY-STATUS.md) and
`build/pcdos-command-runtime-layout-analysis.json` for the verified 2,110-byte
code correspondence, candidate gateway edges and remaining context limitations.

The first attempt (`-v1`) failed because the prior temporary Ghidra home no
longer existed. Recreating the private temporary extension registration and
using the custom language's `default` compiler specification enabled-v2;
no global Ghidra configuration or supplied executable changed. The reused
exporter's FORMAT-specific summary sentence was corrected for COMMAND's file
split, preserving its original text separately. This broad analysis supports
the active kernel/COMMAND boot-floppy work; it does not declare compatibility
complete or package any recovered vendor code.

This is a bounded static investigation of the supplied shell, using local GNU
`objdump` in 16-bit mode and direct byte parsing. It is **not REA Evidence**, a
complete decompilation, or a runtime trace of every path. No supplied artifact or
implementation source was changed.

## Identity and address conventions

| Artifact | Size | SHA-256 |
| --- | ---: | --- |
| `COMMAND.COM` | 52,965 bytes (`CEE5h`) | `6bdab428500f5d57d099e63d63f5e4f4f0c1c4708920618aa734e239d1c0f239` |

The report uses **file offsets** unless it explicitly says resident or transient
offset. For an ordinary COM load, resident offsets equal file offsets + `0100h`.
That load convention is the interpretation used to connect PSP-relative memory
references; the static analysis itself does not establish the shell's actual
loaded segment or every later relocation.

The first bytes `E9 BD 14` branch from file `0000h` to file `14C0h` (resident
`15C0h`). Bytes between the initial jump and later executable entry points include
pointer tables and data. A linear disassembler prints instructions for these
bytes too; that output is not evidence they execute.

Useful reproduction commands:

```sh
sha256sum COMMAND.COM
objdump -D -b binary -mi8086 -Mintel --adjust-vma=0x100 COMMAND.COM
python3 tools/pcdoscommand.py
```

The last command validates the exact artifact hash and writes a bounded table
ledger to `build/pcdos-re/shell-command-table.json`. The disassembly excerpts and
an extracted transient block are analysis artifacts under `build/pcdos-re/`,
using the `shell-` prefix. They are not original implementation source.

## Initialization and a real resident/transient split

At file `14C0h`, initialization sets `SP=0584h`, issues `AH=50h` with `BX=ES`,
then calls `AX=3000h`. File `14CEh` compares the returned AX with `0007h`.
The nonmatching branch prints through a local routine and either loops or invokes
INT 20h. Thus this shell has an explicit DOS-version check in its entry path;
which compatibility modes bypass or satisfy it requires runtime observation.

The split into a persistent front portion and a relocatable, reloadable later
portion is supported by code and consistent size arithmetic:

| Region | File range | Evidence |
| --- | --- | --- |
| Initial/resident-associated material | `0000h..266Fh` | Entry code, interrupt wrappers, recovery/reload logic and startup data |
| Transient block | `2670h..CEE4h` | Block moves use exactly `A875h` bytes; `2670h + A875h = CEE5h`, the file size |
| Transient prefix | `2670h..276Fh` | 256 zero bytes in this artifact |
| Transient execution/reload content | `2770h..CEE4h` | First executable entry at transient offset `0100h`; reload reads `A775h` bytes into that offset |

“Resident-associated” does not mean every byte of the first region remains
allocated forever: startup relocation and optional high-memory placement are
only partly traced. Its full lifetime cannot be inferred from the file split.

The concrete mechanisms are:

- File `032Ah..0358h` (resident `042Ah..0458h`) prepares source offset `2770h`,
  count `A875h`, allocates memory with AH=48h, calculates a destination segment,
  and copies backwards with STD/REP MOVSB before CLD. File `0348h` stores the
  resulting segment at resident variable `0336h`.
- File `0E73h..0E92h` moves the same `A875h` bytes between two transient segments,
  choosing forward or backward copying according to relative placement.
- File `0EF0h` loads ES from resident `0336h`; file `0F02h` jumps through the
  far pointer at resident `0334h`. That pointer's segment word is `0336h`.
- File `1009h..104Dh` opens the saved shell pathname, seeks to **file offset
  `2770h`** with AX=4200h, then reads `A775h` bytes at DS:0100h where DS is the
  saved transient segment. It checks the returned byte count and closes the
  file. Failures return to prompt/reload handling.
- File `1057h..107Dh` computes a word-sum checksum over a `9906h`-byte transient
  range beginning at offset `0100h`, first normalizing several scratch fields.
  File `107Eh..108Ah` also tests the word at transient `0104h` against `9090h`.
  The bytes at file `2774h` are indeed two NOPs.
- Transient offset `0100h` (file `2770h`) enters a path that restores resident
  DS through a stored far-pointer segment, and transient `012Fh..0137h` changes
  SS to the transient segment and SP to `A802h` with interrupts bracketed.

These observations establish actual movement, integrity checking and reload of
the shell's later code. They do not establish all memory-allocation policies or
all conditions under which DOS overwrites the transient portion.

## Built-in command dispatch, not just a string list

A table begins at file `BD62h`, corresponding to transient offset `96F2h`, and
ends with a zero-length byte at file `BED6h`. Each of its 37 records contains:

1. One-byte name length and that many uppercase name bytes.
2. One byte of flags.
3. One 16-bit handler offset within the transient segment.
4. One additional 16-bit pointer whose full semantics remain unresolved.

The table walker at transient `2AD7h..2B02h` (file `5147h..5172h`) loads DI with
`96F2h`, compares lengths and name bytes, loads the flags into a saved byte,
loads the first word into BX and the second into DX, and advances to the next
record on mismatch. Transient `2B75h` (file `51E5h`) dispatches with **CALL BX**.
This code establishes the record interpretation and its connection to dispatch.
It does not prove each handler's complete command semantics.

Selected handlers and aliases:

| Names | Transient handler | Handler file offset |
| --- | --- | --- |
| DIR | `11B3h` | `3823h` |
| CALL | `0D48h` | `33B8h` |
| RENAME, REN | `1CBAh` | `432Ah` |
| ERASE, DEL | `1C32h` | `42A2h` |
| TYPE | `1D69h` | `43D9h` |
| COPY | `3B3Eh` | `61AEh` |
| CD, CHDIR | `2770h` | `4DE0h` |
| MD, MKDIR | `27DCh` | `4E4Ch` |
| RD, RMDIR | `2853h` | `4EC3h` |
| SET | `24D0h` | `4B40h` |
| ECHO | `39FDh` | `606Dh` |
| IF | `0BB0h` | `3220h` |
| FOR | `104Ah` | `36BAh` |
| LOADHIGH, LH | `64FAh` | `8B6Ah` |

Other table names are CHCP, REM, PAUSE, DATE, TIME, VER, VOL, BREAK, VERIFY,
PROMPT, PATH, EXIT, CTTY, GOTO, SHIFT, CLS and TRUENAME. The complete ledger
retains flags and auxiliary pointers. In particular, flag tests and a separate
message-list path occur before CALL BX; the auxiliary word should not be
unconditionally labeled a second handler or a plain help-string pointer.

An external-execution path at transient `2C81h..2C9Eh` (file `52F1h..530Eh`)
prepares a pathname and parameter-block addresses, loads `AX=4B00h`, switches
back to a resident stack and jumps through another far pointer. The downstream
call, executable search ordering, batch fallback and extension matching still
need full path tracing. Nearby `.COM.EXE.BAT` bytes alone do not establish that
ordering.

## Critical-error handling in the supplied shell

This is especially useful evidence for the pending original INT 24h work.
The resident wrapper at offset `0156h` (file `0056h`) enables interrupts, calls
a common gateway, saves DS/CS and jumps through the far pointer at resident
`0110h`. On disk, that pointer's offset word is `11F5h`; its segment is patched
at initialization. The target begins at file `10F5h`.

That handler provides concrete ABI evidence:

- File `1103h` executes **MOV DS,BP**; file `1105h` reads `[SI+4]`, the device
  attribute word. File `1113h..1117h` copies eight bytes from `[SI+0Ah]` as device
  name data. Thus this shell expects **BP = device-header segment, SI = offset**.
- File `1126h` saves incoming AH. File `1149h` saves original DI before the
  **AH=59h** extended-error call at file `1150h..1152h`.
- File `1238h`, `1245h`, and `1252h` test saved AH bits `10h`, `20h`, and `08h`
  before offering Retry, Ignore and Fail choices respectively. Abort is offered
  independently.
- File `127Ch..12AFh` walks the permitted response keys, constructing action
  values Ignore=0, Retry=1, Abort=2 and Fail=3. File `131Bh` transfers the chosen
  AH into AL; file `1329h` returns with IRET.
- The Abort branch also has shell/batch cleanup, special termination and
  non-returning cases. It must not be reduced to “all responses simply IRET.”

The visible strings at file `0495h` onward correspond to the choices, but the
bit tests and selection code, rather than strings alone, establish their use.
The handler's stack shuffling, gateway high-memory behavior and every abort
case remain partially understood. A compatible kernel needs runtime callback
probes for these details rather than copying this shell code.

## Findings ledger and next boundaries

| Question | Status | Next evidence |
| --- | --- | --- |
| Entry point and version gate | Answered statically for this exact hash | Confirm loaded segments and accepted versions at runtime |
| Is there a relocatable/reloadable transient portion? | Answered statically | Observe memory reclamation and one forced reload |
| Where are built-ins dispatched? | Answered statically; 37 names mapped | Trace individual handlers and their error behavior |
| What INT 24h device-header ABI does the shell consume? | Answered statically | Capture an actual protected-media callback and stack |
| Are all resident/transient lifetimes and HMA paths understood? | Partial | Trace gateways, multiplex calls and high-memory boot variants |
| Are parsing, redirection, pipes and batch semantics complete? | Unresolved | Follow tokenization and saved handles through representative commands |
| Have all utilities, drivers, kernel paths or the full DOS system been reverse engineered? | No | Separate staged kernel/device/application investigations |

No PC DOS bytes were incorporated into the original implementation by this pass.
The output is an address map and behavior hypotheses to guide independent code
and comparison tests.

## REA/Ghidra import and startup cross-check

A connected REA 6.8.0 session with Ghidra 12.1.2 and JDK 27.0.1 imported the
original root `COMMAND.COM` explicitly as `dos-com`. Load-image Evidence
`ev_1574c151a6a075b8dbab92438cdc56f84cda80e1fbcb10ab07017dc8c02699a0`
verifies all 52,965 source/mapped bytes against SHA-256
`6bdab428500f5d57d099e63d63f5e4f4f0c1c4708920618aa734e239d1c0f239`.
The measured language is `x86:LE:16:Real Mode`; file offset zero maps to
linear `10100h`, with imposed CS/DS/ES/SS=1000h. These are analysis coordinates,
not a captured runtime address or evidence of a PSP/stack/DOS environment.

Instruction Evidence
`ev_864879cbdeb6a4dfe31074473c23a916fb56fe6da5a1739b63f335ad0b69c972`
resolves the startup function at linear `115C0h` (source file `14C0h`). Its
first instructions set SP=0584h, call AH=50h with BX=ES, call AX=3000h and
compare AX with 0007h at linear `115CEh`. This independently corroborates the
startup version check above. Ghidra's function-body set is noncontiguous:
`115C0h..11BE0h` and `11BE2h..11D3Eh` inclusive. Function boundaries and decoded
text are provider observations, not recovered original symbols or a proof of
all executable paths. Runtime relocation of the transient region remains
outside this static import's validation.

Complete records and the saved session are in
`build/pcdos-re/command-rea-evidence.json` and
`build/pcdos-re/command-rea-snapshot.json`. The session was closed after export;
no supplied executable bytes were modified.

## Decompilation-first continuation (2026-11-14)

The user requires an attempted decompilation before clone implementation work.
REA `open_binary` for the original COMMAND.COM with `format=dos-com` and provider
Ghidra failed with `provider_unavailable/unsupported_version`: the adapter
accepts12.1.x and the installed Ghidra is12.2. Direct headless Ghidra12.2 succeeded
using `research/ghidra/PcDosCommandInspect.java`; no engine/configuration changes
were made. Outputs and hashes are in `build/pcdos-command-analysis/manifest.json`.
These direct outputs are not REA Evidence.

The original image is imported at1000:0100 for startup. A separate analysis image
extracts source2670h..CEE4h at2000:0000 for transient handler coordinates from
the previously decoded dispatch table. Startup and DIR/TYPE/VER/CD/EXIT/ECHO
each produced pseudocode and assembly. CS and initial DS are analyst-selected
coordinates; ES/SS and actual runtime relocation are not measured by this pass.

Assembly-backed findings from this pass:

- Transient39FDh calls3A9Ch; branches on carry/zero determine whether to update
  resident byte0344h bit0, print an argument through2913h/28B6h, or choose a
  status-message substitution at946Eh/9471h. The helper's parsing semantics
  still need decompilation and runtime ON/OFF/argument probes.
- EXIT at2421h switches DS through9E97h and checks resident0349h and034Ch.
  One branch jumps to transient0104h. The other restores parent/termination
  fields16h/0Ah/0Ch, calls AH49h, then AH4Ch with resident0341h as return code.
  The meaning of the state checks and permanent-shell behavior remain partial.
- VER at1FC7h invokes AX3306h; subsequent instructions consume DL/DH. An
  implementation must investigate true-version queries rather than assume a
  hardcoded banner reproduces this handler.

The decompiler follows shared tails/gateways and prints large expanded bodies
for some handlers. Pseudocode return types, variable names and segment-derived
globals are not trusted without instruction checks. This is seven targeted
entries, not a completed shell decompilation. Next inspect the option helper,
startup switch parser and resident/transient handoff, then add behavioral
comparisons before the original COMMAND.COM implementation.

### Option-helper follow-up and runtime oracle

Direct Ghidra additionally decompiled transient3A9Ch (ECHO option helper),
2480h (argument-parser gateway),2913h (argument output) and28B6h (newline).
Outputs are under `build/pcdos-command-analysis/transient-helpers/`.
The option helper skips spaces/tabs, handles an equals sign, calls shared5485h,
and returns carry/zero state consumed by the ECHO handler. Parser5485h itself
remains unresolved, so this is not a complete grammar reconstruction.

`python3 research/probes/commandoptions.py` boots a disposable writable PC DOS
disk1 copy with the exact researched root COMMAND.COM installed. Six redirected
outputs establish that `/C ECHO Alpha Beta` produces `Alpha Beta` plus CRLF,
lowercase `/c echo Dollar$Text` preserves the dollar byte, exact ON/OFF emit
no bytes, ONLY remains literal, and a fresh `/C ECHO` reports `ECHO is on`.
`/C EXIT` returns to the parent AUTOEXEC, which executes the completion marker.
Original media and loose COMMAND.COM are checked unchanged. Evidence:
`build/command-options-reference.json`. This does not establish permanent `/P`,
all echo grammar, startup command parsing or errorlevel behavior.

### Permanent-shell startup follow-up

Direct Ghidra 12.2 produced five further targeted pseudocode/assembly exports in
`build/pcdos-command-analysis/startup-followup/`; its manifest binds the original
artifact, script and output hashes. The temporary Java home had disappeared;
the initial invocation failed before import. Recreating that temporary directory
allowed the analysis to finish. This is direct analysis, not REA Evidence.

The startup assembly and original bytes connect named switches to their state
changes. All addresses below are resident offsets, equal to file offset +100h:

- At17C1h the parser compares its result pointer with219Bh. Original bytes
  at219Bh spell `/P`. The selected1839h path rejects an already nonzero0349h,
  increments0349h, then stores017Fh and DS in saved termination words02E7h/02E9h.
- At17D4h a result pointer21D8h selects1884h; original bytes at21D8h spell `/C`.
  That path clears0349h, saves SI at034Ch and sets210Eh to1.
- At17DFh pointer21FEh selects187Ch; original bytes spell `/K`. That path clears
  word034Ah before joining1889h to save SI at034Ch. The complete effect of034Ah
  remains unresolved.
- The previously decompiled transient EXIT at2421h loads the resident segment,
  tests0349h and034Ch, and jumps to transient0104h when0349h is nonzero and034Ch
  is not FFFFh. Its other path restores saved PSP parent/termination fields and
  eventually calls AH=4Ch. Thus `/P` participates in EXIT suppression; it is not
  merely an ignored option in the supplied shell.

This is static evidence for these exact branches, not a measured permanent-shell
session. The parser's far-call gateway, all switch combinations, AUTOEXEC policy,
recovery target017Fh and root ownership still need investigation. The clone still
rejects `/P`; promoting it to startup requires independent implementation and
runtime tests. Current kernel EXEC counts the shell as a nested context, so
starting it through EXEC without lifecycle changes would consume one of four
user nesting slots. A boot transition must preserve that existing capacity.

### Permanent-shell runtime probe

`python3 research/probes/commandpermanent.py` now measures a secondary original
`COMMAND.COM /P` in a disposable writable PC DOS disk1 copy. An original test
launcher mirrors BIOS display output, rewrites the temporary AUTOEXEC to avoid
recursive launch, and calls EXEC with the exact ` /P` tail. Source media and the
researched loose COMMAND.COM are checked unchanged.

Observed: the new interpreter prompts for date and time, accepts empty replies,
prints its version and presents `A:\>`; entering `exit` returns to that prompt;
the subsequent MARK.COM runs. The launcher's parent-return marker is absent.
This supports permanent EXIT suppression independently of the static flag map.
The replacement AUTOEXEC's READY marker was absent, so this test does not prove
AUTOEXEC execution policy. It is a secondary invocation, not root boot evidence.
Console, exact shell/media/launcher/probe hashes and scope are retained in
`build/command-permanent-reference.json`.

The initial harness incorrectly awaited a prompt without answering date/time,
then incorrectly required the AUTOEXEC marker. Both assumptions were removed
in favor of the observed sequence; neither failed assertion established a shell
defect. No clone behavior changed in this investigation.

## IF indirect dispatch and the v3 broad pass

The resident/transient COMMAND export was extended in
`build/pcdos-command-whole-v3`. The IF handler at transient CS:0BB0 walks a
length-prefixed condition table at 96D6h (file BD46h): NOT→0C10h,
ERRORLEVEL→0CD3h, EXIST→0C67h. These indirect targets were absent as independent
entries from the preceding broad pass. `research/probes/commandwhole.py` now
inventories the table and adds those seeds before the broad direct-call walk.

The new pass exports 29 resident and 352 transient function bodies with no
reported decompiler failures. The transient inventory still contains 223
indirect-flow sites and 31 unclassified ranges, totaling 18,209 bytes. These
bodies are not independently verified vendor function boundaries; shared tails,
FLAGS, segment assumptions, code/data classification and further indirect
entries remain open. Export success does not establish full COMMAND recovery.
The source hash, copied scripts, seeds, pseudocode, assembly and complete
inventories remain in that directory.

At 0CD3h the ERRORLEVEL accumulator is a byte and subtracts ASCII '0' without a
digit validation branch; 0CF9h compares it unsigned with the stored child status.
At 0C84h EXIST uses FindFirst with attributes 6, including hidden/system files
and excluding directories. At 0C10h repeated NOT toggles the negation state.
The string predicate uses delimiter-terminated, case-sensitive operands; quotes
are literal bytes in the selected tests. Native observations and their limits
are recorded under the IF section in `research/COMMAND.md`.

Resident mapping audit: `build/pcdos-command-resident-map-v2.json` maps the
original copied block to runtime v13 and adds eight preserved low helpers to
original source export v17. It projects1,768 source-gap bytes to already
exported runtime bodies; it does not establish independent source semantics.
Original-file code bounds exclude the synthetic256-byte prefix. See
`RECOVERY-STATUS.md` for byte extents, mutable interval rejection and scope.

The complete copied resident block is2,144 bytes, not the earlier2,110-byte
subrange. Native before/after evidence is in `build/pcdos-command-copy-v1`;
current byte mapping is `build/pcdos-command-resident-map-v3.json`. A separate
491-byte resident message bank is decoded in
`build/pcdos-command-resident-messages.json`. See recovery status for scope.

Extended error-resource accounting and direct resident gateway reads are now
retained in `build/pcdos-command-error-resources.json` and
`build/pcdos-command-message-reads-v3/manifest.json`. Original file-only error
resources overlap later runtime code and must not be classified as runtime
message data. See recovery status for exact scope and the failed TYPE fixture.

A missing-file query now has native caller-return evidence in
`build/pcdos-command-message-failure-v2/manifest.json` and independent review
`build/pcdos-command-message-failure-review.json`. DOS open error2 becomes
CF1 with the original query AX5 restored; ES:DI on failure is not a verified
message pointer. See recovery status for fixture, offsets and remaining scope.

Native message-index boundary evidence is retained in
`build/pcdos-command-message-indices-v1/manifest.json` and
`build/pcdos-command-message-index-review.json`. ID0 underflows the table and
returns source code bytes with CF0 in both measured tables; above-limit IDs
return CF1 with DI unchanged, and general zero slot14 returns CF1/DI0.
The current1101 pseudocode's scalar AX return omits observable outputs and
requires an explicit register/FLAGS contract. See recovery status for scope.

A focused explicit register/FLAGS return export for1101 is retained in
`build/pcdos-command-message-contract-v1/manifest.json`, with intermediate
dataflow review in `build/pcdos-command-message-contract-review.json`. It
restores visible pointer/FLAGS and low-memory-load effects omitted by the
scalar return. Gateway stack adaptation and full semantics remain open.

The1101 memory branch and gateway stack now have native evidence in
`build/pcdos-command-message-memory-v1/manifest.json`, independently checked
by `build/pcdos-command-message-memory-review.json`. Critical-table queries1
and21 return direct resident payload pointers. Worker stack words0/2 are
the gateway-pushed resident segment and caller DS; see recovery status for
full stack sequence and remaining scope.

A warmed message lookup against an empty guest COMMAND.COM returns the
stale message with CF0 after two zero-byte DOS reads. Captures and review:
`build/pcdos-command-message-short-v1/manifest.json` and
`build/pcdos-command-message-short-review.json`. Successful EOF reads must
be distinguished from actual DOS I/O errors; see recovery status for scope.

The partial-file fixture obtains two then one byte, returns CF0 and retains
62 stale buffer bytes. Evidence: `build/pcdos-command-message-partial-v1/manifest.json`
and `build/pcdos-command-message-partial-review.json`. This confirms missing
read-length validation for nonzero short reads; actual I/O errors remain open.

An omitted resident far-pointer slot012C leads to38 bytes at runtime117A
(original159A) that manipulate allocation strategy/UMB linkage. Static
exports and exact gap delta are in
`build/pcdos-command-allocation-helper-v1/manifest.json` and
`build/pcdos-command-allocation-helper-review.json`. The runtime pointer
scan is corrected; native behavior and full contracts remain open.

Six native allocation-helper cases confirm the strategy change persists
when the final UMB-link request fails in the no-provider profile. Evidence:
`build/pcdos-command-allocation-native-v1/manifest.json` and independent
review `build/pcdos-command-allocation-native-review.json`. Native startup
loop evidence in `build/pcdos-command-pointer-init-v1/manifest.json` verifies
all eleven far-pointer slots, including012C. See recovery status for limits.

INT2F AX122E descriptor queries now have native provider/caller evidence in
`build/pcdos-command-message-descriptors-v1/manifest.json` and independent
review `build/pcdos-command-message-descriptor-review.json`. Five descriptors
occupy077F..0792; tested odd selectors preserve ES:DI. The audit classifies
20 bytes in each lifetime view, retaining relocated-segment differences.

Startup diagnostics/help account for1308 original-file bytes in
`build/pcdos-command-startup-messages.json`, independently reviewed by
`build/pcdos-command-startup-message-review.json`. Twenty length-prefixed
messages and15 terminated-table help pointers are bounded by actual
consumers. Main source-resident residual is now940 bytes; native startup
output remains unverified.

Startup parser descriptors now account for176 bytes, with exact field and
name structure retained in `build/pcdos-command-startup-tables.json` and
independent review `build/pcdos-command-startup-table-review.json`. Main
source-resident residual is764 bytes. Numeric constraints and complete
switch/return semantics remain open.

Native copied-table /E parser queries establish inclusive160..32768 bounds
for the four tested positive values. Evidence is retained in
`build/pcdos-command-environment-parse-v1/manifest.json`, validated by
`build/pcdos-command-numeric-constraints.json`. Eleven numeric-resource
bytes are integrated into the audit; natural startup behavior remains open.

The64-byte message scratch buffer and56 startup ASCIIZ bytes are bounded
by consumers in `build/pcdos-command-resident-storage.json`, independently
reviewed in `build/pcdos-command-resident-storage-review.json`. Source and
runtime contents have different lifetimes; adjacent padding/state is open.

The conditional interrupt veneer01C4 and two unreferenced code candidates
are exported in `build/pcdos-command-entry-candidates-v1/manifest.json`.
The original veneer has an uninitialized far segment and bad-target
warning; its runtime form resolves after relocation. Candidate1DEC's C
omits ADD SP6/IRET semantics. Reachability/ABI and audit integration remain open.

Native veneer installation/execution is now retained in
`build/pcdos-command-veneer-native-v1/manifest.json`. The alias0DD6:01B4
far-jumps to0DD5:0135 with observed register/stack/FLAGS preservation.
The audit includes its five bytes; unreferenced candidates remain excluded.

The unreferenced1DEC candidate's copied-fragment behavior is measured in
`build/pcdos-command-iret-candidate-v1/manifest.json` and independently
checked by `build/pcdos-command-iret-candidate-review.json`. It discards
three words before IRET and writes a CR-terminated empty buffer. Original
reachability remains unresolved; bounded reference-search evidence is in
`build/pcdos-command-entry-reference-review.json`.


### COMMAND AUTOEXEC path and parser constants

`build/pcdos-command-autoexec-native-v1` observes original COMMAND at
0383:1BB4,1BC6,1BD5,1BD7 under the configured DOS=HIGH profile.
At the first checkpoint the drive byte20FD is already A, so this case
does not exercise the zero-byte/current-drive fallback. The buffer
20FD..210C contains A:\AUTOEXEC.BAT plus NUL. The copy transfers17
bytes, including the adjacent CR at210D, to ES:DI startup state.
The open AX3D00/DS:DX0383:20FD succeeds with handle5/CF0.

`research/probes/commandstartupdata.py` checks source consumer bytes,
all four snapshot hashes, path bytes, copied destination, register
advancement and returned handle. It also verifies direct consumers of
2149..214F (=,a,z,space,C,K,A). Source drive byte20FD is initiallyzero;
its observed runtime value is A. The16-byte path storage and seven
constants are classified in `build/pcdos-command-startup-data.json`.
CR210D remains outside the classification. The constants have static
consumer evidence, not newly executed character/switch matrices.

Audit option--command-startup-data binds all evidence and exact source
ranges. Source COMMAND residual falls628->605; retained runtime
resident residual997 is unchanged because these are startup-only
objects outside the retained copy. Accounting is retained in
`build/pcdos-command-startup-data-review.json`. Full startup behavior,
parser semantics, transient code and kernel compatibility remain open.


### Zero-FCB-drive AUTOEXEC fallback observed

The original initialization reads PSP:005C at16FB. If nonzero it
builds the drive prefix and stores AX at20FD; if zero it skips that
store, leaving the source-zero drive byte. An explicit configured
SHELL=COMMAND.COM /P still presents a populated initial drive in this
profile, and `build/pcdos-command-autoexec-fallback-v1/capture` times
out at the fallback-only checkpoint. That is retained as incomplete
evidence, not a fallback observation.

`build/pcdos-command-zero-fcb-v1/probe.s` shrinks an authored launcher
and EXECs unchanged original COMMAND /P with explicitly zero FCBs.
Installed-template discoveryv2 identifies child0537 (after primary0383
and launcher0432); first discovery lacked installation gating and
rejected unrelated early bytes. Corrected native capture
`build/pcdos-command-zero-fcb-native-v1` observes PSP:005C=0,
20FD=0, AH19 query returningAX1900, ADD AL,[214F]='A' yielding1941,
20FD=A, and the17-byte copy of A:\AUTOEXEC.BAT/NUL/CR. It stops
at the original AX3D00 open request. Independent checks and hashes
are in `research/probes/commandautoexecfallbackreview.py` and
`build/pcdos-command-autoexec-fallback-review.json`. No count change.

Source comparison identifies a concrete pending clone gap:
`src/commandbatch.inc` command_autoexec skips execution when the
parent PSP has a nonzero parent, whereas this native secondary /P
COMMAND reaches AUTOEXEC startup. Its filename construction should
also be checked against the observed drive-qualified root path.
A differential secondary /P AUTOEXEC scenario is needed before
changing the clone and building an isolated candidate.


### Secondary permanent AUTOEXEC compatibility fix

`tests/commandautoexec.py` reproduces the baseline difference using a
root AUTOEXEC that invokes an authored port-E9 marker: native secondary
COMMAND /P runs it, the previous clone skips it. The recorded baseline
is `build/command-autoexec-baseline-v1/validation.json`. Following the
saved whole-program decompilation and native zero-FCB /P evidence,
`src/commandbatch.inc` removes the parent-PSP ancestry gate. Permanent
mode now controls AUTOEXEC startup in both primary and secondary shells.
ES is explicitly restored to CS before the existing root-path copy.
The clone already uses root-relative \AUTOEXEC.BAT, so this change
does not introduce an unneeded filename rewrite. Implementation is
original assembly, not recovered vendor code.

Isolated package `build/candidates/command-autoexec-v1` passes the native
differential test including secondary /P AUTOEXEC and /C suppression,
then packaged boot acceptance (primary/secondary shells, child execution,
EXIT behavior, redirection, persisted file and reboot). Independent
rebuild-v1-repro produces identical payloads and floppy bytes. Kernel
bytes match the existing bootfloppy package exactly. Reports are bound
in `build/command-autoexec-integration.json`; frozen build/gpldos.img,
build/kernel.bin and existing build/bootfloppy are retained. This is a
verified behavior correction, not completion of kernel/shell recovery.


### BREAK and VERIFY shared ON/OFF parser investigation

Whole-program exportv17 supplies BREAK handler3A37, VERIFY3A7A and
shared parser3A9C. Assembly maps BREAK query/set to INT21 AX3300/3301
and VERIFY query/set to AH54/AH2E. The shared C still carries input
CF/ZF and flattened parser-return state, so flags are interpreted from
original instructions and native results rather than trusted as C ABI.

`research/probes/commandonoffreference.py` installs an authored BIOS
output-forwarding EXEC launcher, runs original COMMAND /C CASES.BAT,
and observes40 cases (20 arguments per builtin) in
`build/pcdos-command-onoff-v2`. Each starts OFF and ends with a query.
Empty arguments query twice. ON/on/=ON/space-equals-space-on/tab-ON-tab
and ON-comma set ON. OFF/off/=OFF set OFF. ON-extra, OFF-extra, ON-OFF,
O,OF,NO,==ON,ON=,ON/OFF,ON-semicolon print exactly
"Must specify ON or OFF" plus CRLF and leave the OFF state unchanged.
Queries print "BREAK is off/on" or "VERIFY is off/on" plus CRLF.
Independent expected-output verification is retained in
`build/pcdos-command-onoff-review.json`. Case batch, launcher source,
object, binary, disposable disk and full console are retained.
The initialv1 used a tail length12 instead of13 and failed case-marker
assertions; it is not evidence for builtin behavior. V2 fixes the tail
length and validates every marker occurs exactly once.

The clone has the required kernel flag services in src/system.inc but
no BREAK/VERIFY builtin entries. Pending work includes native ON-state
error preservation, child exit status, help/switch/cancellation behavior,
original parser table grammar, then original clone implementation and
differential validation. These40 cases do not establish all grammar.


### BREAK/VERIFY initial implementation and native comparison

The extended native matrix `build/pcdos-command-onoff-on-v1` contains66
cases startingON, including invalid arguments and ERRORLEVEL thresholds
after an authored ERR7.COM. Every query/set/error preserves the observed
prior status7 thresholds. Invalid arguments leaveON unchanged. Bare '='
queries, a single trailing comma is accepted, while double commas,
extra words, slash/semicolon/colon/dot suffixes and abbreviations error.
`build/pcdos-command-onoff-on-review.json` independently checks expected
outputs/states and threshold markers. Exact child return codes and help
remain separate open questions.

Original implementation `src/commandonoff.inc` adds BREAK and VERIFY
with a shared parser for query/optional'='/case-insensitive ON/OFF and
tested trailing comma syntax. BREAK uses3300/3301, VERIFY uses54/2E;
errors print the observed message, preserve flag state and shell status.
No recovered vendor C is compiled. The shell dispatch, build dependency,
help list and boot README include the new commands.

Isolated package `build/candidates/command-onoff-v2` matches all106
native cases (40 startingOFF plus66 startingON) in
`tests/commandonoff.py`. The first clone test's40s limit expired after
48/66 ON cases, with no observed mismatch; the terminal run was retained
as incomplete and rerun with120s limit. V2 completes and compares every
case byte-for-byte after stripping kernel diagnostic lines.
Packaged boot/reboot/child/persistence acceptance, secondary/P AUTOEXEC
regression and independent identical-payload rebuild also pass. Kernel
bytes are unchanged. Reports are bound in
`build/command-onoff-integration.json`. Full help, scanner grammar and
PC DOS indistinguishability are not established by these subset cases.


### BREAK/VERIFY help and attached-delimiter correction

`build/pcdos-command-onoff-syntax-v1` observes38 additional cases:
/? help takes precedence in bare, ON /?, OFF /? and attached-command
forms; help leaves the tested OFF state unchanged. ON-space-comma,
ON-comma-space/tab, =OFF-comma, attached=ON/=OFF and attached='query'
are accepted. Attached comma, semicolon, colon and /ON enter the builtin
and produce its ON/OFF error rather than unknown-program behavior.
`build/pcdos-command-onoff-syntax-review.json` checks output/state
consistency. Exact child return values and arbitrary embedded help
patterns remain unverified.

The clone token parser now recognizes the observed BREAK/VERIFY
separators while retaining the separator in the argument string.
The shared original parser skips whitespace before an optional trailing
comma and recognizes help before applying flag changes. Native English
help layout is reproduced for both commands. Isolated candidate
`build/candidates/command-onoff-v3` matches all144 native cases, passes
boot/reboot/persistence and secondary/P AUTOEXEC regression, and has
an identical-payload independent rebuild. The kernel is unchanged.
`build/command-onoff-syntax-integration.json` binds all reports.
This replaces the initial candidate for these tested behaviors; complete
parser grammar and full kernel/shell compatibility remain open.


### BREAK/VERIFY stderr and full child-return correction

`commandmatrix.run` now accepts optional target_path/image_path so an
isolated shell can be tested without overwriting frozen build artifacts;
existing defaults remain unchanged. `commandonoffstatus.py` uses authored
launchers that redirect stdout, EXEC a child batch, capture the entire
AX returned by AH4D, restore stdout and save VGA text. Query, ON, invalid
ON-extra and help cases for both commands after ERR7 return0007 in
original PC DOS and the clone on both DOS runtimes.

The initial comparison exposes an actual output-channel mismatch:
native invalid-case stdout is empty while VGA contains the error; the
v3 clone writes the error into redirected stdout. Original assembly
5498 selects9B6F=2, whereas54A0 selects1;5525 loads that value into
BX before the message worker. The clone invalid path now uses an
original counted AH40 write to handle2, preserving shell status.
Query and help continue to use stdout. Initial failing evidence remains
in build/command-onoff-status-{reference,clone-native,clone-gpldos}.json.

Candidate `build/candidates/command-onoff-v4` passes all eight stdout
and full child-status cases on both runtimes; invalid output is absent
from stdout and present on VGA. Reports are
build/command-onoff-status-v4-{reference,clone-native,clone-gpldos}.json
and the validation report. Boot/reboot acceptance and independent
identical-payload rebuild pass; kernel bytes match v3 exactly. The144
console grammar cases are v3 evidence; the v4 handle correction is
covered by the targeted cross-runtime tests, not relabeled as a fresh
144-case run. `build/command-onoff-stderr-integration.json` binds evidence.
Complete scanner grammar, other initial return statuses, output-failure
recovery and whole kernel/shell compatibility remain open.


### DEL/ERASE decompilation and initial native mutation cases

Original command table maps both names to transient1C32. Existing
whole-program v17 export supplies that parser plus workers38E7
(nonprompt delete),394F (per-file prompt), path/parser/message helpers.
38E7 issues FCB AH13; full11-question-mark FCB triggers buffered
confirmation with AX0C0A.394F uses FCB AH11/12 enumeration and AH13
for confirmed entries, and reads individual responses with AX0C01.
These are observations from saved assembly; C carries unresolved
register/FLAGS contracts and is not compiled into the clone.

`research/probes/commanderasereference.py` observes15 noninteractive
cases with stdout redirection, complete child status and VGA capture.
`build/command-erase-initial-v2-reference.json` also records fixture
metadata/content and post-run FAT state through an optional observation
callback in commandmatrix.run. DEL exact and ERASE alias remove their
files; W?.TXT removes both matching files. Hidden/system/readonly
fixtures remain; readonly reports Access denied, hidden/system File
not found. Quoted name errors with Parameter format not correct,
multiple names with Too many parameters. Missing parent, invalid
switch and no-argument cases report Path not found, Invalid switch
and Required parameter missing respectively. Errors are visible on
VGA while redirected stdout is empty; help goes to stdout. All child
return words are0007 from preset ERR7.

`build/pcdos-command-erase-review.json` independently checks the15
case count/status words, expected removed fixture names, unchanged
metadata/content for all surviving fixtures and matching FAT mirrors.
It hashes17 relevant saved C exports and their warnings plus the whole
manifest. This bounded dependency inventory is not a full call graph
or semantic recovery claim. Grouped launchers create output/status/VGA
files after deletion and can reuse deleted slots and clusters; final
FAT values must not be mistaken for immediate freeing behavior.
The initial run retained its native observations but failed serializing
a lazy chain generator; v2 materializes chain lists and saves the full
fixture baseline. /P, full wildcard confirmation, devices, subdirectory
behavior, cancellation and critical errors remain open. No clone
DEL/ERASE implementation yet.


### DEL/ERASE confirmation response and mutation matrix

`commanderaseprompts.py` records13 cases each with leading and trailing
/P placement in build/command-erase-prompts-reference.json and
build/command-erase-prompts-trailing-reference.json. Authored redirected
input supplies Y,N,lowercase y, invalid-then-Y and mixed Y/N responses.
Targets are unique root files or two-file disposable subdirectories;
full wildcard tests never target the probe root. All26 child return
words are0007 from ERR7. The independent review
`build/pcdos-command-erase-prompts-review.json` checks exact prompt
bytes, expected removed names, unchanged metadata/content for surviving
fixtures and matching FAT mirrors.

Trailing/P prompts before deleting FYES, preserves FNO after N, accepts
lowercase y, repeats after X then deletes after Y, and prompts for RO
but leaves it unchanged after the failed delete. WP?.TXT with Y/N
removes only WP0. Directory-wide Y removes both files, N removes none,
and X repeats the warning before Y removes both. A directory operand
alone expands to its files and follows the full-directory confirmation.
/P on a directory prompts per file and the Y/N sequence keeps the
second file. Device NUL produces Access denied; trailing/P prompts
first but cannot delete it.

Exact full-directory stdout is warning+question then Y/CR/CRLF for
yes; no returns N/CR without LF. Per-file text begins CRLF then the
drive-qualified name and ",    Delete (Y/N)?"; character echo and line
ending are retained byte-for-byte. Native AH0C0A versus AH0C01 paths
in the saved workers explain separate buffered/character input modes.

The tested leading/P forms unexpectedly leave their targets unchanged
and have File-not-found output on VGA, whereas equivalent trailing/P
forms prompt and perform the expected mutation. This is retained as
a bounded position-dependent observation; grammar/FCB cause must be
traced before clone implementation. Real keyboard timing, EOF, Ctrl-C,
mixed attributes, output failures and critical errors remain open.
The clone still has no DEL/ERASE builtin.


### Native ERASE leading-switch stale-FCB mechanism

Saved path helper2966 reads the existing FCB drive at005C. Its
no-directory path can return through2A39..2A3F without reparsing the
FCB; the directory-path branch2A50..2A69 conditionally calls INT21
AX2902 into005C. The directory-only branch2998..29A7 instead fills
the eleven name/extension bytes with question marks. This static
distinction is now corroborated with native worker snapshots.

`build/command-erase-prompt-positions-reference.json` compares four
leading/P forms. Bare FYES.TXT and drive-relative A:FX.TXT do not
delete their existing files; dot-relative .\FNO.TXT and absolute
A:\FLOW.TXT prompt and delete. All return0007 and subsequent CD
prints A:\, confirming this profile's directory is restored.

`build/pcdos-erase-fcb-position-v2` gates on primary transient readiness
and captures both394F entries at CS=DS=ES9538. The bare path buffer
contains FYES.TXT while FCB005C is 00/P/spaces (the switch P).
The dot-relative case's FCB is00/FNO/spaces/TXT, with the path buffer
showing the temporary directory split. In both,9FFD=0 permits the
conditional reparse, but only the directory-path branch executes it.
Independent byte/snapshot/path-result checks are retained in
`research/probes/erasefcbpositionreview.py` and
`build/pcdos-erase-fcb-position-review.json`. This establishes stale
FCB state for the tested bare leading-switch case; it is not a universal
ban on leading/P. The clone must preserve this observed distinction.

First capturev1 encountered different startup instructions at the same
physical address despite a GDB CS/IP condition. V2 adds a transient-ready
gate and independently verifies captured segment context. The capture
builder now explicitly asserts requested CS/IP after each trap because
GDB does not reliably associate some real-mode SIGTRAPs with conditioned
logical breakpoints. The failed capture remains retained; no unrelated
bytes are counted as worker execution.

No clone deletion builtin yet. Native keyboard/EOF/cancellation, mixed
attributes and critical recovery remain open along with implementation.


### Original DEL/ERASE implementation and cross-runtime validation

`src/commanderase.inc` implements the observed single-operand parser,
/P mode, help, FCB mutation/search APIs, private DTA, directory save/restore,
standard-error messages and exact confirmation text. It intentionally
preserves the native leading-switch stale-first-FCB distinction, reparsing
on directory paths. It uses FCB13 for mutation,11/12 for prompted
enumeration,0C01 for individual responses and0C0A for directory-wide
confirmation. Code is original assembly; recovered vendor C remains research.
The dispatch includes DEL and ERASE.

The first shell build hit the previous4000h code/5000h stack-top guard.
`command.ld` now defines stack top6000h and allocation600 paragraphs,
with the same1000h reserved stack. Assembly uses linker-defined values
so its reservation and stack cannot drift apart. Candidate command-erase-v2
passes all45 native output/status/VGA/file-outcome cases on original
PC DOS. Independent validation is build/command-erase-native-validation-v2.json.
The existing startup/reboot/persistence acceptance also passes. This does
not establish memory-footprint equivalence with PC DOS or full ERASE scope.

GPL-DOS testing reveals kernel issues rather than a shell-only completion:
repeated buffered confirmations echo an extra CRLF, read-only deletion
reports File not found instead of Access denied, and the initial NUL
prompt case loses its O11.TXT observation file. commandmatrix now retains
the complete disk/log/partial results when extraction fails; the preserved
recapture is build/command-erase-candidate-v2-trailing-recapture-failure-8-742c26c12e7c.
No failure is relabeled as passing.

### Kernel FCB character-device result correction

The existing whole kernel exports include5C23 (FCB find) and5499
(FCB delete). Direct authored API probe fcbdeviceprobe.py finds NUL,
copies its33-byte FCB DTA result, deletes through that returned name and
queries extended error. Original PC DOS returns a NUL/attribute40 device
entry, deleteALFF/error5. The old clone copies unrelated fs_sector bytes
into the result because its device find has no on-disk directory entry.
This is recorded in build/pcdos-fcb-device-v1.

FCB search now synthesizes the device result from canonical identity,
stamped time/date and the actual driver header pointer. NUL search sets
its header offset coherently. FCB delete denies NUL and matched character
devices with error5 before disk mutation. Native/current API observations
in build/pcdos-fcb-device-v3 and independent
build/pcdos-fcb-device-review.json check identity, untouched DTA tail,
header-name coherence, AL status, extended error and probe preservation.
Other device aliases and complete error tuples remain open.

The added kernel code initially hits the unchanged E000h stack guard.
Optional filename tracing on E9 was removed from the regular kernel
(preserved in research/baselines/pre-erase-fcb-device/path-trace.s),
retaining unsupported/error diagnostics and their referenced caller
prefix. The intermediate link with the missing caller prefix is a build
failure, then corrected; kernel code/stack bounds are not relaxed.
Candidate command-erase-v5 builds and passes boot acceptance plus the
existing FCB FAT12/FAT16 reclamation, attributes, DTA and reboot suite
(build/command-erase-fcb-regression-v5.json). Its COMMAND bytes equal
the native45-case-validated v2 shell.

All13 trailing-prompt cases now extract correctly on GPL-DOS, including
NUL, with matching file outcomes and child status. The remaining
read-only error and repeated-buffered-input CRLF differences are explicit
in build/command-erase-gpldos-gaps-v5.json. Candidate is experimental
and not promoted. Last validated deliverable stays command-onoff-v4.
Next work: measure/fix FCB13 extended-error selection for read-only-only
matches and redirected buffered CRLF handling, then rerun all45 fixtures
and regressions. Keyboard, EOF, cancellation, mixed attributes and
critical recovery remain open beyond these fixtures.


### DEL/ERASE supporting kernel contracts corrected and validated

Direct probe build/pcdos-fcb-readonly-v1 confirms native read-only FCB
find/delete returnsAL0/ALFF then extended error5; old GPL-DOS returns18.
FCB delete now tracks denied read-only matches while continuing the
search. A read-only-only selection returns5; a successful writable unlink
still yields success even alongside read-only matches. Directory/label
skipping is retained. The corrected direct probe is
build/pcdos-fcb-readonly-v2. Broader error selection remains open.

Eight direct buffered-input profiles in
build/consoleline-crlf-observations-v1 distinguish initial and embedded
LF, including two initial LFs, for AH0A and AH0C0A. Original kernel
export50C2 also explicitly reads and discards one initial LF before the
ordinary edit loop. GPL-DOS now does the same; later LFs still echo
CRLF. tests/consolelinecandidate.py matches the24 existing native
carry/buffer/echo cases plus8 new LF cases (32 total) on candidatev8.
It compares complete returned buffers, guards, AL/carry, input position,
probe bytes and echo against the retained native records.

A strengthened error-message check catches an additional context bug
in the initial device fix: the early FCB delete check reads stale fs_name.
Direct NUL-after-find passed, but DEL NUL after other path calls still
reported File not found. Device denial now uses the actual search-result
attribute40 alongside read-only tracking, after restoring caller DTA.
The context-clearing probe deliberately queries FDEV.COM between NUL
find/delete; PC DOS and candidatev8 both returnALFF/error5 and preserve
the probe. Evidence is build/pcdos-fcb-device-context-v1.
Unsupported-call caller-address E9 tracing was removed (retained in
research/baselines/pre-erase-fcb-device/unsupported-caller-trace.s) to
keep the existing E000h kernel code/stack bound unchanged. Core
unsupported-function and error diagnostics remain.

Candidate build/candidates/command-erase-v8 now passes all45 recorded
ERASE cases on GPL-DOS: stdout, child return words, visible error-message
counts, file existence/content/metadata and FAT mirrors. Its COMMAND
bytes equal v7, whose identical45 cases on original PC DOS also match
full VGA screens. Public buffered-input32-case regression, FCB deletion
FAT12/FAT16 reclamation/attributes/DTA/reboot tests, packaged boot/reboot
acceptance and independent identical-payload rebuild all pass. HELP and
README list DEL/ERASE. Reports are bound in build/command-erase-integration.json.
This replaces the experimentalv5 candidate as the latest validated
development floppy, without claiming complete ERASE or DOS compatibility.
Remaining scope includes real keyboard/EOF/cancellation, mixed attributes
and failure recovery, broader parser grammar, other builtins and whole
program recovery. Kernel/COMMAND memory-footprint equivalence remains open.

REN/RENAME investigation: shared native handler 1CBA uses FCB AH17. The initial
24-case native matrix, metadata and limitations are retained in
`build/command-rename-initial-v1-reference.json` and `research/REN-RENAME.md`.
No rename shell implementation or complete compatibility claim yet.

Original REN/RENAME dispatch now exists in src/commandrename.inc. Candidate
v1 matches all32 retained native PC DOS cases on PC DOS. GPL-DOS comparison
found file-to-NUL rename acceptance; candidatev3 adds destination-device
rejection. Latest validated release remains ERASEv8 until rename integration
and regression gates pass. See research/REN-RENAME.md.

Rename candidate v4 integration: all32 retained native cases match both
runtimes with exact stdout/stderr/status and logical disk outcomes. Packaged
boot, interactive rename metadata/content identity and reboot persistence,
FCB rename FAT12/FAT16 regression and independent identical-payload rebuild
pass. The FCB harness was repaired to avoid running twice under AUTOEXEC
and interactive launch; the old ERASEv8 baseline reproduced that harness
failure. See `build/command-rename-integration-v4.json`. Latest validated
development package: `build/candidates/command-rename-v4`. This does not
establish complete rename/device/error recovery or full kernel compatibility.

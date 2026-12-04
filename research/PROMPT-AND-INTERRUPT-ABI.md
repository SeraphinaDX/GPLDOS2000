# PROMPT entry points and interrupt stack modeling

Full kernel/COMMAND recovery remains open. These changes affect analysis tools,
saved pseudocode and evidence; no vendor code is compiled into implementation
source.

## Native PROMPT dispatch

The table at transient 96AE..96D4 contains thirteen three-byte records: selector
byte and handler word, followed by a zero byte at 96D5. The routine at 201B
loads DS from CS. Its loop advances BX by three and calls [BX+1] at 2083.
Selectors are B,D,E,G,H,L,N,P,Q,T,V,_, and dollar sign. The source bytes and
terminator are checked before supplying candidate targets to the decompiler.

`build/pcdos-prompt-dispatch-v1` boots a disposable fixture whose AUTOEXEC sets
a prompt containing all thirteen selectors. Hardware breakpoints capture every
call at 2083, verify its selector, table record and target, and establish DS=CS
at every call. The observed transient segment is 9538 in this fixture. This
verifies dispatch and segment context, not every output byte, locale or hook.

The older global resident-DS assumption put this table at DAT_1000_96AB in the
original-file pseudocode despite the explicit DS=CS prologue. The new passes
leave DS unknown globally and map the resident memory image separately. This
removes that false base assumption; it does not solve all dynamic segment
changes. Individual captured DS values remain checkpoint facts.

The prompt targets add seven previously unexported function candidates. Further
source-backed entries include:

- 1BF7: installed as INT23 through AH2523 at 13C9..13CF on the DIR path.
- 3201: the initial resident startup constructs a transient segment at resident
  CS+0277, stores offset3201 in slot210F, and calls that far pointer.
- 5489: referenced by initial slot215C and passed in DI to INT2F AXAE01.
- 548D: an adjacent CALL/RETF veneer. Its code shape is verified, while its
  external reachability remains a candidate requiring review.

Together these additions increase transient function-body bytes from25,243 to
25,404. Source-file and runtime exports overlap and cannot be added as separate
coverage. Startup callbacks are retained even when not live in a later resident
allocation.

## A demonstrated interrupt/decompiler mismatch

`build/pcdos-swi-stack-v1` retains an authored COM probe that saves DS/ES and
FLAGS, invokes returning INT2F AX4A10, restores FLAGS and selects a return value
from the saved carry bit. Native execution returns1234h with unchanged caller
SP=FFFEh. The default decompiler instead emits an unconditional returnDEADh.
This is a concrete mismatch, not merely an unreviewed warning.

The current x86 INT constructor models an opaque call without explicitly pushing
a near-call return word. Applying the default near-call stack convention to
that opaque call incorrectly consumes a caller stack word. Saved ES/DS words
can consequently be interpreted as FLAGS. Ordinary INT/IRET internal frames
must leave the caller stack balanced on the returning path.

An additional analysis compiler choice, `dos-interrupt`, provides the explicit
`__dos_interrupt` prototype with stackshift=0 and extrapop=0. It accepts nine
general/segment register inputs and conservatively invalidates possible register
and flag outputs. The original default compiler file and compiled SLA are
unchanged; their hashes are verified and the extended language-definition
provenance is retained in `build/dos-interrupt-compiler`.

The single-case corrected export at `build/pcdos-swi-stack-override-v1` returns
1234h. The broader authored matrix at `build/pcdos-swi-stack-matrix-v1` covers
saved carry clear/set around DOS version, INT2F multiplex, BIOS video query and
BIOS keyboard-shift query calls. Native results and unchanged SP are recorded
for all eight cases. The default model matches four; the zero-stack-shift
override matches all eight literal return values.

These checks establish the tested caller-stack/saved-CF invariant. They do not
establish service-specific register/FLAGS inputs or outputs, nonreturning API
paths, custom handlers, exceptions, HMA or full architecture equivalence.

## Application and remaining semantic work

`DosWholeProgram.java` optionally applies this proof-bound stack model to
INT10/16/21/2F instructions with a function owner and returning flow. Every
assignment and every skipped unsupported/unowned/nonreturning site is retained
in `interrupt-prototypes.csv`. Original helper calling conventions and function
bodies are not replaced by an assertion of full recovery.

Current proof-bound passes are kernel resident v19, kernel startup v18,
COMMAND original-file v16, and COMMAND runtime v13. COMMAND now uses explicit
register returns for nine environment helpers (25DB, 25E0, 25E3, 25EB, 2630,
2687, 268B, 2693, 26BD). The 21-byte research tuple retains AX, BX, CX, DX,
SI, DI, BP, DS, ES and CF/ZF/DF. In particular, wrapper25E0 sets SI=959F;
omitting SI from its return would incorrectly preserve the caller's old SI.
The recovered PROMPT caller201B now consumes returned carry and register values.

Authored probes `build/pcdos-register-state-computed-v1` (four cases) and
`build/pcdos-register-state-preserved-v1` (all eight CF/ZF/DF combinations)
matched native execution and host-compiled authored recovered callee pseudocode.
Only authored probe C was compiled. Native vendor observations in
`build/pcdos-environment-return-v1` cover PROMPT present/absent: helper25E0
returns CF=0/1 respectively, with stable caller SP. These narrow observations
are not proof of all environment behavior or whole caller equivalence.
Proof catalog: `build/pcdos-register-contract-proof-v2.json`.

The original processor profile's unconditional DF=0 preset caused the preserved
DF probe to fail; that failed experiment is retained in
`build/pcdos-register-return-preserve-v1`. Separate language variant
`x86:LE:16:CapturedDOSFlags` removes that preset for the new COMMAND passes.
The original profile remains unchanged. The interrupt stack matrix was repeated
under this variant (`build/pcdos-swi-stack-matrix-v2`): override eight cases,
baseline four. Kernel resident v8 and startup-layout v7 also use the new profile, without COMMAND helper annotations.

SF/OF/PF/AF, far-memory representation, indirect comparator interfaces, other
call boundaries and complete helper semantics remain open. Successful register
exports do not resolve these gaps or expand measured code coverage.

The generic interrupt prototype is an analysis stack contract, not a complete
DOS or BIOS ABI. Its conservative register invalidation deliberately leaves
unknown values where service-specific evidence is still missing. Successful
exports and passing eight-case diagnostics do not make the generated C a
faithful executable translation of the whole kernel or shell.

## Native DIR comparator return observations

`research/probes/comparatorreturn.py` captures the first indirect comparator
call and its return for /ON, /OE, /OD, /OS, /OG and each reverse form, using
unmodified COMMAND.COM on disposable copies of the original boot disk.
`build/pcdos-comparator-return-v1/manifest.json` retains ten cases, before/after
registers, directory record bytes, capture hashes and byte-derived CF/ZF oracles.
All ten matched; caller SS:SP was unchanged. No clone behavior is inferred
from these results. The fixtures cover only the first invocation per mode.

At transient1454..147B, CALL AX at146E or1474 is followed by POP SI and JZ1457.
The JZ therefore consumes comparator ZF: equal keys advance to the next key.
Reverse mode exchanges BP/BX around CALL AX without changing flags. The
existing v13/v10 pseudocode incorrectly retains a pre-call zero condition at
this indirect boundary. A shared register-return call-site model is still
required; annotating only the five direct target functions will not suffice.
The recovered target inventory is N1486, E1495, D14D4, S14E7, G14FA.
N/E use ES string comparisons, with a separate collation-mode6 branch; D/S
compare four bytes backwards and clear DF before returning; G compares the
right directory bit against the left. Collation-mode6 and incoming DF1 remain
unverified by this fixture.

## Comparator call-interface correction

COMMAND original-file v14 and runtime v11 now annotate the five comparator
entries and dispatcher1454 with a 13-byte selected result: DI, CX, AX, DX, SI,
CF, ZF, DF. BX/BP/DS/ES are preserved by the inspected comparator assembly;
the ten native before/after pairs also preserve these registers and SS:SP.
Both CALL AX sites146E/1474 have explicit call-site prototypes. Per-site and
per-function assignments are retained in `comparator-contracts.csv`.
The recovered dispatcher now tests the returned `.zero` field in its loop.

A separate compiler ID `dos-register-state` retains the existing interrupt
model and adds `__dos_register_state`. The first attempt failed because the
compiler schema allows only nine join pieces; a twelve-piece whole-register
result is unsuitable here. A second attempt exposed the requirement for a
joined output to overlap an earlier output entry. Logs and failed manifests
remain under `build/pcdos-register-indirect-v1` and v2. No global Ghidra files
or default compiler profile were changed.

Authored indirect probes v4 (four computed cases) and v5 (all eight input
CF/ZF/DF combinations) passed native record checks and host compilation of
only the authored recovered callee. Caller exports show all selected output
fields propagating through the annotated call. The authored callee deliberately
clobbers additional registers, so these caller exports do not establish whole
caller equivalence or prove the comparator preservation contract. That contract
comes from the separately inspected vendor assembly and native observations.
Proof binding: `build/pcdos-comparator-contract-proof-v1.json` (v4 mechanism
and ten native vendor cases); v5 is additional retained flag-input evidence.

This correction does not increase recovered byte coverage. SF/OF/PF/AF,
collation-mode6 behavior, incoming DF1 in vendor comparators, complete caller
interfaces and far-memory semantics remain open.

## Directory enumeration carry-return evidence

`build/pcdos-enumeration-return-v1/manifest.json` retains three native fixtures:
DIR /-O, a missing filename with /-O, and DIR /ON. At1726/1729 the first wrapper
15FA returns CF=0 for existing entries and CF=1 for the missing match. At1731/1734
the next wrapper15FF returns CF=0 for the first next entry in both successful
fixtures. SS:SP remains unchanged across all five observed calls. The current
v14/v11 pseudocode for15FA/15FF still uses a pre-call carry placeholder after
its enumeration helper, so these native observations identify the next concrete
register-return correction. Complete enumeration and end-of-list are not covered.

## Enumeration return-interface correction and limitations

The enumeration annotation option adds explicit 21-byte register/CF/ZF/DF
returns for15FA,15FF,1628,16A2,16AF,16D5,16EC,1788,1F8A. It retains the
previous environment and comparator interfaces. The wrapper pseudocode now
branches on returned `.carry` rather than an unchanged pre-call placeholder.
Native proof binding remains the original three fixtures; supplemental
`build/pcdos-enumeration-end-v1` observes a single COMMAND.COM match followed
by carry-set end-of-list in both sorted and unsorted modes, with SS:SP stable.

The generated sorted scanner1628 reuses tuple fields suspiciously: its text
assigns the BX field from BP and later uses it for candidate state. Register
annotations and successful exports alone do not validate that generated C.
A retained review (`build/pcdos-enumeration-contract-review.json`) identifies
this for high-p-code inspection and an authored multi-call reproduction.
Segmented memory representation, other FLAGS and service-specific interrupt
results remain unresolved. Vendor pseudocode is not compiled into the clone.

The first enumeration exports (source v15/runtime v12) completed analysis,
but the builder accidentally shadowed its pass-record list while checking
native captures. Their manifests omit the transient pass and are unsuitable
as authoritative audit inputs. The variable collision was fixed and both
passes repeated as source v16/runtime v13; an explicit two-region manifest
invariant was added for subsequent runs. Earlier artifacts remain retained.

## Scanner intermediate-code review

`DosHighPcodeInspect.java` exported scanner1628 from the saved source v16
project in read-only mode. `build/pcdos-scanner-high-pcode-v2` retains
intermediate operations with unique SSA node IDs and JSON, alongside printed
C. `research/probes/scannerflowreview.py` verifies that the comparator call at
163B receives BX from offset8 and BP from offset14 of the same16AF return
tuple, and that branch1639 consumes carry at offset18. These selected SSA
paths preserve the distinct candidate/best values despite the suspicious
printed assignments. Whole scanner semantics are still unverified.

The independent authored register-only multi-call loop in
`research/probes/tupleloop.py` produces AX0158 under native PC DOS execution
and host-compiled authored recovered C. Its initial host compile failed on
Ghidra int3/uint3/CONCAT11 names; the failure remains retained. A separately
named portable host adapter supplies these for bounded boolean flag
expressions, and its checked result is in
`build/pcdos-scanner-flow-review.json`. The adapter is not general 24-bit
arithmetic support. This loop did not reproduce the vendor scanner's printed
field reuse, so it does not establish that printed vendor C is faithful.
No vendor recovered C was compiled. Investigate the rendering separately;
do not discard the distinct SSA values because of the C field names.

## Native AH12 return-stack dispatch and user return

`research/probes/multiplexstack.py` authors a small COM caller that pushes
0061, requests INT2F AX1213, and retains the original handler code unchanged.
Six checkpoints in `build/pcdos-multiplex-stack-v4` establish the actual path:
45DC call site,4F17 dispatcher entry,4F3C dispatch RET,8BF4 selected handler,
43A1 continuation, and the caller's instruction after INT2F. Selector13 maps
to table word8BF4; the dispatcher loads AX0061 from the caller's stack argument.
The handler returns AX0041 (ASCII uppercase A). SS remains the caller's0F0A.

For this call, SP is FFF0 before CALL4F17, FFEE at dispatcher entry, FFF2 at
its RET, FFF4 at handler entry, FFF6 at43A1, and FFFC upon returning to the
caller. The dispatch RET pops handler8BF4, leaving43A1 as its continuation.
RETF2 at43A1 returns to the saved user CS:IP and discards the saved FLAGS word;
it preserves the current handler flags. The saved original word is0246 and
user-return FLAGS is0202, matching the continuation. The argument0061 remains
at the top of the user stack for the caller's POP. These checks explicitly
exclude interpreting this path as ordinary CALL/RET followed by IRET.

`build/pcdos-multiplex-stack-review.json` independently rechecks all six RAM
hashes, registers and stack words. The initial VER-only capture v1 timed out
without reaching AH12; its terminal failure remains in the capture manifest.
The authored stimulus v2 reached dispatch; v3 added handler/continuation and
v4 added the user return using the measured CS:IP from v3. These observations
cover one selector/ASCII value only. Out-of-range, non-ASCII, other services,
alternate hooks and a faithful decompiler model remain open. Vendor recovered
C was not compiled or inserted into implementation source.

## Multiplex out-of-range recovery

Authored probes requesting AX1230 and12FF take the upper-bound failure path
because the AH12 table count is30h. The dispatcher reaches4F3F RET6 with the
original return45DF, selector, table3EFC and continuation43A1 still on its
stack. RET6 consumes the ordinary return plus those three argument words and
resumes45DF. That continuation jumps to the default handler437D via439E,
setting AX0001 and CF1 before43A1 returns to the user.

Each selector has six native checkpoints through the user return, retained in
`build/pcdos-multiplex-invalid30-v2` and `build/pcdos-multiplex-invalidff-v2`.
Relative to SP at45DC, the observed sequence is0,-2,-2,+6,+6,+12, contrasting
with the valid dispatch path's0,-2,+2,+4,+6,+12. The original argument0061
remains at the returned user SP, and AX0001/CF1 are checked. An independent
RAM/register/stack hash review is saved in
`build/pcdos-multiplex-invalid-review.json`. These observations constrain both
sides of the dispatch mechanism but do not supply a whole-program decompiler
model or cover other valid services, extended characters or alternate hooks.

Selector13 native byte-domain evidence now spans512 cases (256 inputs, DF0/1),
with CF/PF/ZF/SF/OF/DF and stack balance checked against captured DOS tables.
The decompiler annotations still expose only CF/ZF/DF alongside register
results. Resident DS/SS are now unknown globally, because the native caller
segment cannot be replaced by the DOS data segment for this service. See
`RECOVERY-STATUS.md` for the resulting reachability drop and retained gaps.

# COMMAND startup inherited handles

The direct AH3D path probe initially matched all failure AX/CF pairs after the
directory-open correction, but three successful opens returned native handle5
and clone7. The difference is preserved in build/open-directory-v2-review.json.

## Whole-program analysis reused

The existing source and runtime whole COMMAND exports were inspected before
extending the original implementation. Relevant saved material includes source
resident1000:15C0 startup, transient2000:3201, 05C4/05D3 DOS gateway and5589/5595,
and runtime resident0DD5:0DA2. The latter saves ES/BX, accesses the INT21 vector
through segment0, and invokes it through CALLF at0DAB; traced returnIP0DB0
therefore identifies that wrapper rather than the cleanup call site. Source
resident startup selects the PSP through AH50 at15C3..15C7. The native cleanup
loop's complete high-level recovery remains open; no claim that a particular
source close loop was fully recovered is made. These exports retain their
previous register/segment, indirect-flow and coverage limitations.

## Runtime isolation

research/probes/inheritedhandletrace.py creates a parent that redirects stdout
and stderr, retaining saved console handles5 and6. It emits the parent's embedded
twenty-slot JFT, installs an entry-only INT21 hook, and either launches COMMAND
with an authored batch or directly launches an authored child. The child emits
its JFT, opens NUL, records the returned handle and closes it. The hook is restored
before the parent returns. Raw traces and artifact hashes are retained.

Both native and clone parents have slots0..6 occupied. Directly launching the
child preserves all seven slots on both kernels, with NUL returning7. Launching
through native COMMAND instead closes inherited5/6 during startup; the child has
only0..4 and obtains5. The prior clone passes5/6 onward and the child obtains7.
Native cleanup appears before batch-open calls. The all-call trace records the
startup AH50 and two AH3E calls through the resident wrapper. This rules out a
general kernel EXEC inheritance defect for the tested parent.

Evidence:

- build/command-inherited-handles-v2-reference.json and clone-gpldos.json
- build/command-inherited-handles-v3-reference.json and clone-gpldos.json
- build/command-inherited-handles-v4-reference.json (all INT21 entries)
- build/command-inherited-handles-direct-v1-reference.json and clone-gpldos.json
- Corresponding build/*-trace.bin files retain raw binary markers.

The first tracer fixture triggered the shared harness's `MATRIX LAUNCH FAILED`
sentinel because sampled path data included that adjacent literal. The corrected
fixture renames its failure literal so trace samples cannot cause that false
failure. It also restores INT21 explicitly before parent exit. Later recorded
profiles use the corrected fixture; the first exception is not a runtime failure.

## Original implementation and current bounds

COMMAND now closes occupied nonstandard entries5..19 in its embedded JFT at
startup, preserving standard handles0..4. Kernel EXEC inheritance is unchanged.
Baseline: research/baselines/pre-command-inherited-close/command.s.
Candidate: build/candidates/command-inherited-close-v1.

build/inherited-handles-v5-validation.json compares parent occupancy, child
occupancy, returned NUL handle5 and successful execution against native.
build/open-directory-v3-validation.json compares the complete direct-open stream
with all24 AX/CF pairs, including successful handle values. The reused batch
comparator reports one script case; that script contains24 direct service calls.
Boot, secondary shell return, COPY and reboot persistence also pass.
All8 prior batch-redirection cases,16 append/device cases and43 batch-reader
scripts pass in build/batch-redirect-v3-validation.json,
build/redirect-append-v4-validation.json and build/batch-reader-v6-validation.json.
build/command-inherited-close-integration-v1.json ties these reports to the
candidate image. Its kernel is unchanged from redirect-append-v2.

At this checkpoint, expanded JFT startup, arbitrary inherited handles, holes and
aliases, close failures and other startup modes were untested. This established only the
observed twenty-slot cleanup contract, not full startup or handle compatibility.

## Sparse aliases, expanded parents and full-table EXEC

The tracer now uses the PSP's JFT pointer/count rather than assuming an embedded
twenty-byte table. A sparse profile duplicates one disk handle into17 and18 and
closes its original slot. An expanded profile grows the parent table to40 and
adds another alias at25. Native and clone both pass the first20 entries to the
child interpreter; COMMAND closes5/6/17/18, and the authored child has0..4 with
NUL returning5. Native/clone observations match in
build/inherited-sparse-validation-v2.json and
build/inherited-expanded-validation-v2.json. These validate expanded *parent*
inheritance and specific holes/aliases, not an expanded COMMAND-owned JFT.

A dense profile fills all20 parent slots with open files. Native EXEC fails
AX4/CF1 before COMMAND startup, while the old clone executes successfully.
Directly launching the authored COM and naming a nonexistent executable also
fail AX4/CF1 natively with this full table. The first dense fixture assumed a
successful child and failed extracting S0.BIN; its raw trace and disposable disk
remain under build/command-inherited-dense-v1-failure-0-0155714df58a. The corrected
fixture records EXEC AX/CF, restores its hook and standard streams even on error,
and records a synthetic FFFF child status when no child ran. That sentinel is a
harness value, not DOS's returned child status.

Before the kernel change, saved whole kernel0006:974F (EXEC), AAA4 (internal open),
A2A2 (SFT selection) and A28F (JFT selection) were inspected. EXEC enters the open
path; the latter helpers return4 when capacity is exhausted. Flag/stack recovery
limitations in the pseudocode remain. The direct native results establish error
precedence over a nonexistent target in the recorded full-table case.

src/process.inc now checks caller JFT/SFT capacity before resolving an EXEC path,
using the existing read-only free-handle search. It does not allocate a temporary
loader handle or reproduce native internal I/O. Baseline is retained in
research/baselines/pre-exec-handle-capacity/. Candidate
build/candidates/exec-handle-capacity-v1 retains the preceding COMMAND bytes and
changes only the kernel.

build/inherited-dense-validation-v4.json and
build/inherited-dense-missing-validation-v2.json compare the corrected AX4/CF1,
absence of child execution and restored launcher output against native.
The earlier failing clone and extraction failure are retained. The sparse and
expanded parent profiles also pass on this candidate, and its boot/COPY/reboot
acceptance passes. tests/inheritedhandles.py provides repeatable comparison of
the recorded table counts, occupancy, NUL handle, EXEC failure code and streams;
raw SFT IDs and internal call timing are excluded.

Full SFT exhaustion, one-free-slot boundary, MZ/overlay loads, extended-error
fields, failure precedence against malformed parameters/memory exhaustion,
device close faults and native loader temporary-handle lifetime remain open.
The43 batch-reader and24 COPY profiles also pass on this changed kernel in
build/batch-reader-v7-validation.json and build/copy-exec-capacity-validation-v1.json.
build/exec-handle-capacity-integration-v1.json binds the checks to the candidate.

The one-free-slot boundary also matches native for direct COM execution and
COMMAND execution. With slots0..18 occupied, the directly launched child retains
those entries and opens NUL as19. Through COMMAND, inherited5..18 are closed and
the authored grandchild opens NUL as5. Comparisons are
build/inherited-one-free-direct-validation-v1.json and
build/inherited-one-free-shell-validation-v1.json. This verifies the JFT boundary
for these COM paths; SFT exhaustion and MZ/overlay variants remain open.

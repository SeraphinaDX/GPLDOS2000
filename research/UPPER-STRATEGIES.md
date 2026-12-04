# AH58 policy bits without an upper-memory provider

## Recovery and native evidence

The saved whole-kernel export build/pcdos-kernel-whole-v19 was reviewed before
extending memory.inc. Function A025 validates a set-policy request using
BX AND FF3F <=2, stores the policy byte, and rejects UMB-link changes when
its upper arena pointer isFFFF. Function9E71 examines policy bitsC0, scans
allocation candidates, falls back between arenas and selects first/best/last
fit using the low policy bits. Pseudocode and saved listing have segment/FLAGS
and export-view address limitations; full recovery remains open in
build/pcdos-recovery-audit.json. The analysis manifest records reviewed hashes.
Recovered vendor code remains research material only.

Earlier native COMMAND allocation-helper evidence also showed accepted0080
with no provider, followed by failed UMB-link requests. See
build/pcdos-command-allocation-native-v1/manifest.json. This investigation uses
an independent original direct API probe instead of assuming that one helper
establishes the whole policy contract.

research/probes/strategiesreference.py sets19 policy values, queries the policy,
requests one paragraph, frees successful allocations and queries again. It
shrinks its own allocation first. E9 records full AX, BX and carry for all76
snapshots. Native accepts0/1/2 with each combination of bits40 and80, and rejects
the recorded3,3F,43,83,C3,100,FFFF values with AX1/CF1, preserving the baseline0.
All12 accepted policies allocate conventional memory in the no-provider fixture;
the complete requested byte survives allocation. Policy low bits select first,
best and last fit. No inference that40 must fail without a provider was used.

Four separate link-setting requests, BX0/1/2/FFFF with AX5803, all return
AX1/CF1 in the native no-provider fixture. AX5802 then returns raw AX5800,
preserving AH58 and reporting AL0. Native reports are command-strategies-v1
and command-strategies-links-v1-reference.json under build. Source/COM and raw
logs are retained in the corresponding artifacts directories.

tests/strategies.py compares exact policy/link AX/BX/carry snapshots. Successful
allocation segment addresses differ with kernel/process footprints, so those
addresses are retained but compared as conventional/other regions. It does not
claim equal MCB layouts or physical addresses. The previous kernel's27 policy
differences are retained in strategies-before-validation-v1.json; after and
links validations pass without changing recorded policy/link register values.

research/probes/strategyholesreference.py derives four original MEMSTRAT
fixtures with bit pairs00/40/80/C0. Each reserves the remaining arena and uses
three separated holes to distinguish first/best/last placement, checks an exact
last-fit match and invalid-policy rollback, and restores the starting policy.
All four pass natively and on the candidate, with identical fixture bytes.
This independently checks placement within each runtime instead of treating
the region-normalized allocation addresses as sufficient evidence.

## Original implementation and integration

memory_strategy now validates the full policy mask and retains the requested
byte. mem_alloc uses a separate low-bit fit value while the current kernel has
only its conventional arena. UMB-link set requests fail with error1 when no
provider exists, including unlink requests. Public queries retain the measured
AX behavior. Earlier memory.inc is under research/baselines/pre-upper-strategies.
No COMMAND source or payload changed from command-loadhigh-v2.

Candidate upper-strategies-v1 passes these policy/link/hole profiles, five
LOADHIGH default-policy state profiles, FAT12/FAT16 writes and reboot checks,
and packaged boot/COPY/reboot. Independent isolated payloads match. The final
integration manifest records the batch regression and all evidence hashes.

## Remaining scope

This implements policy semantics in the absence of a UMB provider, not an upper
arena. Provider discovery/reservation, real high-memory allocation, MCB linkage,
high-first/high-only behavior when upper memory exists, LOADHIGH region selection
and shrinking, arbitrary caller state, all allocation sizes/errors, media/device
interactions, full register contracts and full MCB-layout equivalence remain
unfinished. The complete kernel/COMMAND goal remains active.

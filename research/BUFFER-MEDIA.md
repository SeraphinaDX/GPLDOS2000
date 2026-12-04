# Dirty-data close after media swap

`probes/buffermedia.py` boots a disposable A: and writable B:, opens B:TEST.DAT
(old cluster2,1024 O bytes), caches a CC byte, pauses for a QMP swap, then closes
and halts before process cleanup. Replacement TEST.DAT starts at cluster8 with
N bytes. Custom INT24 chooses Fail; neither system invokes it in the tested
no-query sequence. Host preserves logs/replacement images, hashes supplied
sources and verifies old media remains unchanged.

`build/buffermedia-findings.json` links three profiles: identical serials,
intervening AH32 DPB query, and distinct serials. No-query reference closes
successfully and writes sectors19(root) and33(old data). It republishes old
cluster2/size1024 into the replacement directory while FAT2 remains free, so the
host reader rejects that resulting chain. Native also writes19/33 but preserves
the replacement cluster8 entry and readable N data. With AH32 before close,
native instead returns34/CF1 and only writes33; reference result is unchanged.
Distinct serials do not remove the mismatch. The initial assumption that this
sequence leaves replacement media unchanged was disproven by the reference.

The first host inspector asserted file readability and stopped; its log is
preserved as buffermedia-first-inspection-failure.log. Corrected reports capture
raw directory/FAT state and the read error explicitly. These are specific
runtime observations, not a claim about all DOS media-change behavior. Explicit
block-device media-check requests and intervening file operations still need
measurement before changing cache publication/invalidation. No source/setup
promotion follows these probes. Main's existing stale-handle policy also needs
to be considered when integrating any eventual buffering change.

Explicit device command1 probe: immediate reference result is status0102/media1
(unchanged); after3 host seconds it is0101/media0 (unknown). Native returns
0100/mediaFF (changed) in both. Neither reference result invokes INT24. A
settled normal reopen also succeeds in both, but reference old-handle close
still publishes cluster2 while native returns34 and preserves cluster8. These
profiles are in `build/buffermedia-driver-findings.json`.

Thus elapsed motor timing changes the driver observation but does not explain
away the tested directory-publication mismatch. A direct device request does
not establish that DOS invalidated its directory cache. Next isolate that cache
behavior with a raw directory-sector edit on unchanged media. No kernel change
was inferred solely from these swap profiles; all replacement images remain
disposable. Host reports distinguish DPB query, direct device query and normal
reopen rather than treating them as interchangeable checks.

No-swap isolation: `probes/bufferdirectory.py` changes an open file's directory
cluster through the block driver to another allocated file's chain. A clean
close retains that edit in both runtimes. Dirty data or explicit-time close
restores the reference's cached original entry; native previously retained the
raw edit. The directorycache candidate preserves cached private cluster/size
across close-time refresh and republishes them with pending metadata. Three
cluster profiles now match. Additional512-byte raw-size edits confirm dirty
close restores cached4096, while clean close retains512 in both systems.
Normal writes/fileclock/aliasclock/fcbclock pass.

The no-query swap profile also now matches its tested directory/FAT side
effects. This does not fix explicit media detection/stale-handle policy, prove
that all volume-cache cases match, or resolve successful close AX differences.
Evidence: `build/directorycache-candidate-validation.json`; patch relative to
bufferraw: `probes/directorycache-candidate.patch`. Latest persistent candidate
is `build/candidates/directorycache`; main source/setup remain unchanged.

# Raw floppy DMA-window behavior

This continues [ABSOLUTE-IO.md](ABSOLUTE-IO.md). The original implementation
candidate now reproduces the measured PC DOS buffer effects at physical64KiB
boundaries, including odd offsets. Main kernel and setup remain unchanged.

## Decompilation and vector chain

The captured PC DOS IVT points INT13 to0070:0688, not directly to ROM.
That wrapper calls the far pointer at0070:05A6, which resolves to0226:1651.
Its eventual BIOS gateway at0070:06A6 calls the saved ROM vector at0070:00B4
(F000:E3FE in this capture). GPLDOS's vector still points directly to ROM.
The probe now records the original vector, distinguishing those call chains.

Direct Ghidra12.2 decompiled all three targeted entries: floppy run0226:0AD9,
outer INT13 wrapper0070:0688 and driver shim0226:1651. Outputs/manifests live
under `build/pcdos-absolute-analysis/{floppy-transfer-run,bios-wrapper-entry,dma-bios-shim}`.
The two0226 entries use the previously identity-mapped extracted driver segment;
the0070 entry is extracted from the frozen kernel RAM capture. Initial DS0070
is an analysis assumption until the instructions establish it. This is direct
Ghidra/local evidence, not REA Evidence or a whole-driver decompilation.

Assembly corroborates the important path: the shim detects BIOS AH09h at1697h,
enters its fallback at1718h, and uses a resident512-byte buffer for the crossing
sector. Its copy helper1537h uses16-bit SI/DI. It selects byte copies near the
segment limit and advances BH without carrying into ES. Thus BIOS rejection
can be hidden by a successful DOS wrapper return while data wraps in the
caller's offset window.

## Full memory-window oracle

`absolutedma.py --odd` tests classic/packet, read/write, offsetsFE00h/FF00h/FF01h
with counts2/1/1:12 profiles per runtime. Both the linear1024-byte window and
the segment-base1024-byte window are independently seeded and captured in full.
Raw debug bytes, authored assembly, hashes, original INT13 pointer and BIOS
input registers are retained. Only the final two disposable B: sectors may
change; A: and all other B: bytes are checked unchanged.

The transfer base is4000h. Linear contents start as512 P bytes followed by512 Q;
the wrapped base starts as512 W followed by512 X. Disk data starts as512 R
followed by512 S. Representative PC DOS outcomes:

| Operation | Linear read window after call | Wrapped window after call / first written disk sector |
| --- | --- | --- |
| Read2 atFE00 |R512,Q512|S512,X512|
| Read1 atFF00 |R256,P256,Q512|R256,W256,X512|
| Read1 atFF01 |R255,P257,Q512|R257,W255,X512|
| Write2 atFE00 |unchanged|disk P512,W512 across both sectors|
| Write1 atFF00 |unchanged|disk P256,W256; second sector unchanged|
| Write1 atFF01 |unchanged|disk P255,W257; second sector unchanged|

These are successful raw DOS calls with the tested machine/driver chain, not a
recommendation that applications pass crossing buffers. The evidence proves
these byte-level effects without assuming the ROM BIOS itself accepts a DMA
crossing.

An early probe used segment3000h. Its second wrapped512-byte window overlapped
the active GPLDOS child stack, contaminating unseeded data comparisons. Those
captures are retained as exploratory evidence. The current4000h tests seed
both windows away from that stack. `absoluteedges.py --dma` was corrected too;
its new outputs have the suffix `-dma-base4000-seeded`, preserving old reports.

## Original candidate and validation

V12 preserves the raw caller offset window, splits transfers safely for ROM
BIOS, and uses wrapping byte copies for crossing sectors. Non-crossing runs
remain batched. It also enables interrupts after publishing InDOS, matching
the decompiled common entry. EDD and verified-write policy remain separate
paths requiring further boundary coverage. No general INT13 replacement is
installed; reproducing the raw INT25/26 data effects does not establish that
arbitrary programs calling INT13 see a PC DOS BIOS wrapper.

Intermediate V8/V9/V10 attempts bypassing DMA splitting still failed against
the ROM vector, despite matching some call parameters. The saved failed debug
records helped identify the missing DOS wrapper. They are not passing kernels.
V11 matched the eight even-offset complete-window profiles; V12 uses byte
copies and additionally matches the odd-offset profiles.

V12 SHA-256:
`c348d7c81588a44b776124f5e3953491932694f7425f174bfd2184b8b2a288bd`.
Reproduction with a fresh candidate output directory:

```sh
python3 research/probes/replayabsolute.py build/candidates/absoluteio-v12-new research/probes/absoluteio-v12-candidate.patch
python3 research/probes/absolutedma.py --odd
python3 research/probes/absolutedma.py build/candidates/absoluteio-v12-new --odd
python3 research/probes/absoluteedges.py --dma
python3 research/probes/absoluteedges.py build/candidates/absoluteio-v12-new --dma
```

All12 complete-window records match after excluding underlying BIOS traces and
the deliberately different original INT13 vector. All13 seeded physical-DMA
edge records and13 ordinary edge records compare exactly. The18 seeded failure
records,16 partial-transfer outcomes, initial6 profiles, normal FAT12/FAT16
write/verify regressions and a traced FAT16 read also pass. Underlying mount/
BIOS request counts and pointers remain implementation-specific and recorded.
Patch replay is byte-identical. Authoritative hashes and precise verification
scope: `build/absoluteio-v12-validation.json`.

Raw/open-file/cache coherence and integration with the earlier FAT-cache stack
are still incomplete. Larger transfers spanning tracks/windows, other media,
verified raw DMA writes and a general BIOS-wrapper contract need more evidence.
The diagnostic disk, COMMAND.COM, utility clones and setup distribution remain
unfinished.

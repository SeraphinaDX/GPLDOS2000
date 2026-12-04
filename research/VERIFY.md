# Write verification control

The original kernel implements INT 21h AH=2Eh and AH=54h in `src/system.inc`.
The setter masks AL to its low bit, stores the global flag and returns the
normalized AL. The getter returns the flag in AL. Both retain AH and restore
the caller's flags. The flag starts at zero on boot and is system-wide.

With verification enabled, `src/fs.inc` writes each sector normally, reads it
back into a separate 512-byte kernel buffer and compares it with the source.
Read failures propagate carry and BIOS status through the existing filesystem
error paths. Mismatches mark the disk cache invalid and set CRC-error status
10h. This read-back algorithm is original implementation policy, not a claim
about PC DOS's internal verification method. The common wrapper covers existing
filesystem sector writes on FAT12 and FAT16; explicit block-driver write/verify
requests retain their separate verification path.

`python3 tests/verifyflag.py` runs an original COM probe on disposable PC DOS
and GPLDOS floppy images. Setter inputs 0, 1, 2, FFh, 0 produce flags 0, 1, 0,
1, 0. Returned setter/getter AX and the getter's preservation of set carry
match. The probe creates, writes and closes a file at each setting, and host
inspection verifies contents and FAT mirrors. Original images stay unchanged.
`build/verifyflag-results.json` records runtime results and source hashes.

`python3 tests/verifyfaults.py` separately exercises GPLDOS's implementation
policy. Its original COM probe hooks BIOS INT 13h after opening an existing
512-byte file. It records the first written sector's CHS address and injects
faults only on subsequent reads of that sector. One case returns BIOS CRC error
10h for three read attempts; another performs the BIOS read successfully and
flips one byte in the read-back buffer. Both return DOS write error 29 with
carry set. The verification flag remains enabled after failure. The probe
restores the BIOS vector, disables verification and successfully rewrites the
file; host inspection checks all 512 recovered bytes and FAT mirrors.

A verification-disabled control completes the same initial write with no
injected reads. These three cases pass and record hashes and return values in
`build/verifyfault-results.json`. They are GPLDOS fault-injection evidence, not
a PC DOS comparison of internal I/O. They do not assert rollback: the original
sector write can succeed before verification reports failure.

This is initial coverage. FAT16 verified writes, clear incoming carry, process
inheritance, protected media and critical-error callback behavior remain open.
Faults during metadata publication, repeated independent failures and full DOS
VERIFY semantics remain open.

## Buffered close and persistent verification faults

The old synchronous test is not evidence for the buffered implementation's
error timing. The older bufferverify.py probe also caps injected read errors
at three. On v4 the fourth retry can succeed, giving a successful close; the
failed legacy assertion is retained in build/integrated-v4-buffer-gates.log.
This does not demonstrate a missed failure while a fault remains present.

bufferverifycontinuous.py instead keeps read errors or data corruption active
through close. It stages a cached one-byte write before enabling VERIFY, then
records close AX/FLAGS, fault count, INT24 AX/DI/count and AH59 extended state.
Both failure cases return AX6 with carry, release the handle (a second close
returns6), and permit reopening and a complete successful512-byte rewrite
after hooks are restored and VERIFY disabled. The read-error case injects five
failures; mismatch injects once. Each records one INT24 with AX3F00/DI4 and
AH59 error83/class13/action4/locus1. The disabled control has no injected read
or critical callback and closes successfully; its unspecified success AX is
recorded rather than equated to a byte count.

Host checks verify all recovered bytes and mirrored FATs. Report:
build/candidates/integrated-v4-replay/build/bufferverify-continuous-results.json.
These are native readback-policy assertions, not a PC DOS comparison of BIOS
verification algorithms. The ordinary verifyflag oracle and buffered protection
gate separately pass on this kernel. Persistent metadata verification faults,
FAT16 and BIOS AH4 equivalence remain separate obligations.

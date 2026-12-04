# Disk AH4400 information lifecycle

## Recovery and observations

The saved whole-kernel export build/pcdos-kernel-whole-v19 was inspected before
changing the kernel. Its5FA4 IOCTL dispatcher,4BF4/4BF9 helpers,7796 write
function and saved listing were reviewed. The decompiler has unresolved segment,
FLAGS and indirect-flow limitations; whole-program recovery remains open in
build/pcdos-recovery-audit.json. The7796 pseudocode clears SFT flags withBFBF
after a preliminary validation helper. The listing also shows an SFT flag clear
and AH4400 retrieval from the SFT flags. Saved listing and pseudocode addresses
must be interpreted within their respective export views; this is not a claim
that every byte boundary or helper has been fully recovered. Hashes are retained
in build/disk-info-analysis/manifest.json. Vendor code remains research only.

research/probes/diskinforeference.py runs an original direct API program on
disposable native and clone media. E9 records capture index, full AX, DX and
carry for each AH4400 query. The eighteen initial snapshots cover create,
zero/nonzero write, seek, zero/nonzero read, EOF, read-only/read-write reopen,
and empty-file reads/seeks/writes. A twenty-snapshot profile adds a read-only
write rejected with AX5/CF1, checked by the fixture before the final query.
Probe assembly/COM and raw logs are retained per stem.

Native new and reopened local disk handles return AX=DX=0040 in the recorded
A: forms. Read, EOF and seek preserve that word. A write clears bit6, including
a successful zero-byte write; later reads/seeks preserve0000. Reopening resets
0040. The recorded rejected write on a read-only open preserves0040. These
measurements establish the lifecycle for these forms without proving all disk
flags, metadata fields or failure transitions.

Native reports: build/command-disk-info-v1-reference.json and
build/command-disk-info-readonly-v1-reference.json. The previous clone returned
AX4400/DX0000 throughout, with18 differences retained in
build/disk-info-before-validation-v1.json. tests/diskinfo.py now matches every
AX/DX/carry snapshot in disk-info-after-validation-v1 and
disk-info-readonly-validation-v1. Native and clone probe bytes are identical.

## Original implementation and integration

The disk handle's private byte30 tracks bit6. New disk opens initialize40;
the validated disk write path clears it. Public SFT import/export synchronizes
that flag. AH4400 combines it with the disk drive byte and returns the disk
word in both AX and DX. Existing character-device flags are unchanged. Earlier
sources are in research/baselines/pre-disk-ioctl-info.

Candidate disk-ioctl-info-v1 preserves COMMAND.COM bytes from command-ctty-v1.
The strict six-profile CTTY handle comparison now matches full device words,
carry and alias relationships, without masking the earlier sixteen disk-word
differences. The sixteen CTTY stream/status cases, primary NUL/CON recovery,
boot/COPY/reboot and FAT12/FAT16 write/reboot integration pass. Independent
isolated builds match. The integration manifest records the batch regression
result and exact evidence/payload hashes when validation completes.

## Remaining scope

This does not complete IOCTL, SFT or disk write compatibility. Other drive
numbers, network/redirector flags, extended-open sharing, all public SFT edits,
alias/EXEC transitions, failed or partial writes, invalid buffers/positions,
critical errors, media changes and all remaining register/error-state contracts
remain unverified. Whole kernel and COMMAND recovery/compatibility are unfinished.

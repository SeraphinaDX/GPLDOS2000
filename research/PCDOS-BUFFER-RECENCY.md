# Verifying buffer behavior found through disassembly

This follows PCDOS-BUFFER-DISASSEMBLY.md. The original implementation changes
below use behavioral findings, not copied IBM assembly or generated C.

## Partial FAT-copy failure: preserve the API failure

`probes/truncatecopyfault.py` targets only the sector containing the truncated
file's FAT entry, once in the primary and once in the secondary copy. Truncation
occurs before close; the fault remains active through close. The harness permits
unequal FAT mirrors specifically for this intentional one-copy-failure case and
records both raw FAT hashes, while retaining source/driver/config invariants.

Both verified profiles produce one AX1B00/DI0 critical callback. PC DOS still
returns close6/ext83/class13/action4/locus1 and releases the handle, despite the
other copy succeeding. The current clone matches those selected fields. Do not
change its API result based only on carry returned by the inner9696 routine:
the complete path retains a failure elsewhere. That state propagation still
needs tracing if the lower-level helper is reconstructed separately.

Reports with suffix `copy-primary-baseline` and `copy-secondary-baseline` are
excluded: a first harness revision captured the old boot function in a copied
globals dictionary, bypassing fault injection. Their empty target maps/zero
callbacks do not establish a fault result. Corrected `*-verified` reports use
the same live module globals as the standard harness and confirm actual faults.

## Read-hit promotion: frozen original buffer lists

`probes/buffertouchcapture.py` wraps the authored reference capture probe,
supplies a three-sector READS.DAT and BUFFERS=4, and snapshots four20-byte buffer
headers after each read: A, B, A, C. Snapshots are kept in the probe's own memory,
not written through DOS, so collecting a trace does not itself access the disk.
Afterward the VM is halted and captured through QMP.

The extraction uses the measured probe segment plus the COM origin0100 and the
object symbol offset. A first extraction omitted0100; its console output is
retained but excluded. Correcting the host extraction from the same immutable
RAM image yields the trace in capture-recency/recency-findings.json.

Filtering the actual circular list from its head to the fixture's data sectors:

| Last read | Retained data order from head |
| --- | --- |
| A | A |
| B | A, B |
| A again | B, A |
| C | B, A, C |

This verifies read-hit promotion for this regular-file path and configuration.
It corroborates list reordering at0006:94C3, rather than proving every cache
caller/eviction path follows identical rules.

## Original data-cache recency implementation

The isolated poolrecency candidate promotes serial-based recency on cached read
hits and existing-entry writes. It retains its original internal representation;
it does not copy the reference's linked-list layout. The oldest access serial
selects the data victim. FAT/directory metadata still do not share this capacity.

`poolcapacity.py --recency` fills A/B/C, reads A, then writes D. With three data
slots, B is physically evicted, as confirmed by the captured BIOS CHS request.
The previous FIFO candidate fails this assertion by evicting A (LBA145 versus
expected146). Counts1/2/3/15 preserve correct readback and final four-byte disk
changes; standard writes, timestamps and actual candidate size checks pass.
These are native data-cache checks, not a claim that DOS metadata pressure or
all BUFFERS settings now match. Evidence: build/poolrecency-candidate-validation.json.

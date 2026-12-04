# Exclusive file creation

INT 21h AH=5Bh now shares the original create implementation, with a separate
existing-name path before truncation. On supported disks, an existing ordinary,
hidden or read-only file returns carry set and AX=80. A directory returns AX=5;
a missing parent returns AX=3. New files use the existing handle/SFT and
attribute creation paths. NUL retains device-open behavior.

`python3 tests/exclusive.py` builds an original COM probe and runs the same
seven calls on disposable PC DOS and GPLDOS FAT12 images in QEMU. Both return
(0, 80, 80, 80, 5, 3, 0), where zero denotes a returned handle that the probe
writes and closes. Host assertions verify new hidden-file content and attributes,
existing-file content and metadata, directory identity, FAT mirrors and unchanged
source images. `build/exclusive-results.json` records source hashes and errors.
The directory fixture contains an allocated cluster and valid dot entries.

The probe now fills the process handle table by repeatedly opening NUL until
DOS returns error 4. With that table full, exclusive-create calls for an existing
file, a new file and a missing-parent path all return error 4 on PC DOS. GPLDOS
now checks handle capacity before resolving the exclusive-create path, matching
that error priority. The test closes every opened handle, writes its ten-call
result record and checks that the failed new-file request left no directory
entry. This exercises JFT exhaustion; independent SFT exhaustion remains open.

This is initial coverage. FAT16, SFT exhaustion and further error priority, sharing,
cross-process races, devices beyond NUL, malformed paths/attributes, disk-full,
protected media, extended-error details and reboot persistence remain open.
The existing synchronous filesystem implementation is not evidence of complete
DOS sharing or atomicity semantics.

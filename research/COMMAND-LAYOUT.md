# COMMAND image and stack layout

The preceding command-chdir-v2 image ends at offset6F58h, leaving only168 bytes
before the fixed7000h image guard and8000h stack top. That prevents substantial
remaining builtins from fitting under the existing fixed32KiB allocation.

## Saved native analysis reviewed

Before altering the clone, saved whole source resident functions1000:15C0 and
036B were inspected with the resident assembly listing. Native startup initially
uses SP0584 and an AH4A resize based on its resident/transient geometry;036B
contains allocation/relocation work. The whole export retains stack/register,
indirect-flow and segment-model limitations. These are not proof of full native
memory use, relocation/reload behavior or maximum reentrant stack depth.
The original clone remains a flat COM image; no recovered vendor code is copied.

## Original derived layout

src/command.ld now places a paragraph-aligned stack immediately after the linked
image, reserves exactly4096 bytes, and derives the startup SP and AH4A paragraph
count from that end. It rejects an image plus stack above FFF0h, keeping both
inside the COM segment. The old layout is retained under
research/baselines/pre-command-stack-layout/command.ld.

For build/candidates/command-layout-v1:

- Image end:28504 bytes (PSP-relative; includes the100h load offset).
- Stack bottom:28512; stack top:32608; allocation:2038 paragraphs.
- The preceding allocation was32768 bytes. The derived layout saves160 bytes
  while retaining a full4096-byte stack reserve.
- COMMAND payload remains28248 bytes. Compared with command-chdir-v2, only
  offsets10/11 and34/35 change: the two startup stack/allocation operands.
- Kernel and other packaged payloads are unchanged.

This layout grows with future linked code rather than using a larger fixed
reservation. It does not establish native COMMAND footprint or loader equivalence.
All current COMMAND code/state is in the linked text section; introducing other
sections requires reviewing their placement and the same bounds.

## Verification

tests/commandlayout.py verifies source manifests differ only in the linker script,
checks linked symbols and the exact four changed payload bytes, and boots both
the current image and a derived image enlarged by512 bytes. An authored child
reads its parent's MCB to confirm the allocated paragraph count. Both images run
eight nested CALLs, return through every frame and EXEC a secondary COMMAND.

The larger image fails the old linker guard and passes the new derived layout.
Its stack top grows by512 bytes, preserving the4096-byte reserve. A deliberately
oversized image fails the new COM-segment guard; the actual linker errors are
retained. These negative checks do not execute an invalid image.

build/command-layout-validation-v2.json records symbols, changed-byte offsets,
runtime consoles, QEMU version/configuration and artifact hashes. Its artifacts
directory retains the grown image/source/map, current map, allocation probe and
actual linker failures. The supplied/reference media and candidate image remain
unchanged; runtime tests use disposable copies.

All43 paired batch-reader scripts pass in build/batch-reader-v10-validation.json.
The package boot/COPY/reboot check passes. Existing primary-shell tests were
extended to accept an isolated package without changing legacy defaults; four
user process levels run twice and a fifth is rejected with error8 in
build/command-layout-primary-validation-v1.json. That verifies the clone's current
limit, not native maximum process nesting.

Full interrupt/reentrancy stack-depth proof, native resident/transient memory
usage, low-memory failure behavior, expanded command images near the segment
limit and full kernel/COMMAND compatibility remain open.
An independent isolated rebuild matches all packaged payloads.
build/command-layout-integration-v1.json binds the checks to this image.

# Kernel relocation: measured DOS-only boot

This records native PC DOS observations and original analysis tooling. Vendor
pseudocode remains research material. The implementation source is unchanged.

The authoritative checkpoint capture is `build/pcdos-kernel-relocation-v1`;
`build/pcdos-kernel-relocation-analysis.json` verifies its RAM hashes, register
states, exact byte copy and INT21 pointer transition. The input is a disposable
copy of the existing BUFFERS=15/KCAP reference fixture. No supplied image or
executable was edited. Checkpoint addresses come from the retained executed-block
trace and are verified against instruction prefixes in each capture.

| Checkpoint | Measured state or consequence |
| --- | --- |
| Physical 9B919 | Kernel startup at 9033:B5E9; complete original file at 9033:3D60 |
| Physical 8F1F1, before REP MOVSB | DS:SI=9033:3D60, ES:DI=0226:1B60, CX=7529, DF=0 |
| Physical 8F1F3, after copy | CX=0, SI=B289, DI=9089; destination exactly equals the saved source bytes |
| Physical 9BC59 | Relocation callback at 9033:B929; ES=0006, AX=0001 |
| Physical 9BCBD | Callback return at 9033:B98D; selected interrupt-vector segments now 0006 |
| Physical 0405E | Next observed INT21 dispatch at 0006:3FFE |

The copy destination is physical 3DC0. Subtracting the linked source offset
3D60 gives paragraph base 0060, establishing segment 0006. The copied kernel
ownership interval is 0006:3D60..B288 inclusive (29,993 bytes). This interval
contains code and data; it is not an executable-code coverage claim.

INT21 changes from 9033:3FFE at callback entry to 0006:3FFE at exit. The following
dispatch capture independently confirms that vector and its executed CS:IP.
The callback is supplied to the kernel through its initialization return state,
so a direct-call-only discovery pass missed B929. Seeding the measured external
entry recovers its body and additional called functions.

The callback also contains unselected paths. Its source bytes at B966, B96C and
B979 write B3D9 to slot 1209, B57F to slot 0061 and B506 to slot 120B. The last
write is guarded by CPU-class return value 1; the preceding path tests the
relocation destination against F000 and calls further helpers. These writes are
static facts; the captured low-memory relocation does not execute that path.
Its target code remains in the original-file/startup export, including bytes
outside the ordinary resident copy. Other modes, high-memory placement, later
pointer writes and their complete semantics remain open.

`build/pcdos-kernel-whole-v3` applies the measured ownership bound to the
post-boot analysis: 400 exported bodies, 26,334 function-body bytes and 3,659
unclassified bytes inside that interval. The earlier broad export's apparently
executable directory-entry bytes beyond the copied range are excluded from this
resident inventory. They remain available in the original unedited snapshot;
the original vendor code is recovered separately from its file/startup copy.

`build/pcdos-kernel-startup-whole-v4` includes B929 and the conditional pointer
targets: 414 exported bodies, 28,001 function-body bytes and 9,065 unclassified
bytes across the complete original file. These totals overlap the resident
inventory and cannot be added together. Successful exports do not settle
function boundaries, FLAGS, segment changes or the remaining indirect flows.

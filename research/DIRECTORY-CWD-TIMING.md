# Ancestor rename and reference CWD timing

The full default-handler regression run completed 81 scripts, then its final
`dirrenames.py` reference run failed at stage J: after renaming RA/OLD to RA/REN,
AH=47h returned RA/OLD/SUB rather than an empty root string. The native FAT12/16
cases had already passed. A standalone recheck passed with the same PC DOS disk
hash and identical original probe source. The full invocation remains recorded
as failed; a recheck is not substituted for it.

`research/probes/dirrenamerepeat.py` adds only a completion marker and, in one
profile, a 40-BIOS-tick delay before entering the descendant and renaming its
ancestor. It repeats each profile six times on disposable source-image copies.
Observed outcomes in `build/dirrename-repeat.json`:

| Profile | Root outcome | Old CWD string retained |
| --- | --- | --- |
| Host RTC, immediate | 6 | 0 |
| Fixed RTC, immediate | 5 | 1 |
| Fixed RTC, delay 40 ticks | 0 | 6 |

The delay makes the stale-string result reproducible in this experiment.
It does not identify the internal cache/timestamp algorithm. The old universal
root-reset assertion was too strong. No supplied binary or disk image changed.

The normal probe now has explicit L/T reference profiles. L runs immediately;
T waits 40 ticks. Both accept only the observed root string or exact original
RA/OLD/SUB string, emit DRENCWD ROOT/STALE markers, then continue checking directory identity, payload, timestamp and
attributes. Native default G/M/V profiles still require root reset. The Python
test rebuilds the disposable reference disk for each timing profile and verifies
its final hierarchy independently. It records each outcome rather than requiring
a particular timing phase to make the suite green.

This corrects the reference assertion's scope. It does not claim the native
kernel reproduces the reference's timing-dependent CWD cache behavior: native
ancestor renames still reset the affected drive to root unconditionally. A full
cache/state compatibility gate would need additional operations after the stale
string result, process interactions and a measured invalidation model.

A follow-up probe (`research/probes/dirrelative.s`) opens KEEP.DAT relative to the
retained descendant after the delayed ancestor rename. All three captured runs
retain RA/OLD/SUB, return a successful handle (5/carry clear), read the expected
payload, and finish the remaining rename/verification checks. The old pathname
string therefore coexists with a working relative-directory context in this
case. It is not merely a failed AH=47h leaving the caller's buffer untouched.
`build/dirrelative-observations.json` records output and probe/reference hashes.
The native unconditional root reset does not reproduce this relative lookup
behavior; a measured CWD cache/invalidation implementation remains kernel work.

## Timestamp correlation and clock intervention

`research/probes/cwdstamp.py` measures the ancestor directory's FAT modification
time through Find First and packs the current DOS time into the same two-second
format immediately before renaming. Five immediate runs have matching stamps
and root outcomes; five delayed runs have different stamps and stale outcomes.
This suggested a timestamp-equality rule but did not prove one.

The clock intervention contradicts that rule. After the delay, the probe sets
DOS time to the middle of the ancestor's FAT two-second interval. All five runs
then report matching directory/current stamps but retain the stale CWD. A control
that sets DOS time back to its current value retains different stamps and stale
outcomes in all five runs. An initial exact-even-second restoration rounded to
the preceding FAT interval and is retained separately as restore-floor evidence;
it is not counted as a matching-stamp intervention.

`build/cwdstamp-findings.json` records these report hashes and the rejected model.
The mechanism therefore needs a cache/lifetime investigation; a comparison of
current FAT time with the ancestor entry is insufficient. No kernel timing rule
was added from that correlation. The repeat probe now uses an archived, hash-
checked `research/probes/dirren-baseline.s`, so later edits to the ordinary test
cannot silently change the experiment's source or suppress its delay injection.

## CDS snapshots locate deferred validation

`research/probes/cwdsnapshot.py` captures the first 88 bytes of the A: CDS before
rename (B), immediately afterward (A), and after AH=47h (C). Three immediate and
three delayed trials show all 88 bytes unchanged by the rename itself: the old
A:\RA\OLD\SUB path and cluster word at offset 49h remain present. In immediate
trials, AH=47h then changes the path to A:\ and the cluster word to zero. Delayed
trials retain the earlier path and cluster. The native rename-time reset is an
earlier state transition than the reference performs.

With `--relative-first`, the first relative KEEP.DAT open after rename returns
error 2/carry set and resets the CDS in all three immediate trials. It returns
handle 5/carry clear and reads the expected payload while preserving the old CDS
in all three delayed trials. Thus get-CWD is one trigger, rather than the only
operation that can discover invalid state.

With `--delay-after`, another 40 BIOS ticks elapse between rename and get-CWD.
All six immediate/delayed profiles then return root. The delayed profile's stale
context is therefore temporary in these observations. With `--flush-before`,
AH=0Dh before rename does not change the original immediate/delayed distinction;
a simple disk-buffer flush is insufficient to explain it.

`build/cwdsnapshot-findings.json` verifies these 24 phase observations and hashes
the reports. They support a deferred validation/cache model but do not establish
its private representation, exact expiry policy or all invalidation events.
Implementation needs to separate the textual path and physical relative-directory
context and preserve the CDS until validation occurs. The current resolver
concatenates the saved path and walks it from root; it cannot support the stale
text/working-cluster case merely by removing the rename-time reset. No speculative
cache/timer rule was added to the running regression kernel.

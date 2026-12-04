# Pre-v4 original implementation baseline

This snapshot preserves the project's original GPL implementation before stable
v4 kernel integration. It contains no vendor decompiled code. manifest.json
binds source, build inputs and runtime artifacts. Tests/tools reflect the
pre-promotion worktree snapshot, not necessarily their earliest historical form.

research/probes/replayabsolute.py defaults to this source tree and validates
its source hashes before applying historical patches. buildintegrated.py uses
the same path with the v4 cumulative patch by default. Supply --source-root
to replayabsolute.py for an explicit alternative.

These archives preserve reproducibility; the active implementation is src/.

# one-writer-per-artifact

Trigger: two actors could write one file, branch, key, stack or workdir.

First ask whether the actors need the same mutable object. Usually they
do not: give each its own worktree, branch, scratch folder and output file,
and merge only where the results are read.

- When one shared target is a real invariant (main, a release train, a live
  namespace), serialize it structurally: one release owner, the merge gate,
  a lock that the next run can judge stale.
- Instructions and conventions are not concurrency control.
- Only the owner of a stack of dependent branches rebases or lands it.

Violated when: two workers write the same scratch path, or two sessions push the same branch and settle it by force-push.

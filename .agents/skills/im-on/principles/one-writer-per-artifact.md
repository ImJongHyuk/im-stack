# one-writer-per-artifact

Trigger: two actors could write one file, branch, key, stack or workdir.
Enforced by: the `delegate` skill (disjoint owned paths, one worktree per worker) and the `orchestrate` playbook.

First ask whether the actors need the same mutable object. Usually they
do not: give each its own worktree, branch, agent workdir and output file,
and merge only where the results are read.

- When one shared target is a real invariant (main, a release train, a live
  namespace), serialize it structurally: one release owner, the merge gate,
  a lock that the next run can judge stale.
- Instructions and conventions are not concurrency control.
- Stack topology changes and train landing belong to their owner only.

Violated when: two workers write the same scratch path, or two sessions push the same branch and settle it by force-push.

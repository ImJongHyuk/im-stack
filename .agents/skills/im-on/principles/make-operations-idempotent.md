# make-operations-idempotent

Trigger: a script, migration, hook or job that can rerun or be interrupted.
Enforced by: judgment; tests that crash a step and rerun it.

Every state-changing operation answers: what happens if it runs twice,
and what if the previous run crashed at each step?

- Derive each step from the state that exists: read it, compare with the
  goal, apply only the difference. A repeat then finds nothing to do.
- Anything a run leaves behind (a lock, a temp file, a half-written record,
  a claimed job) must be recognizable as stale by the next run, from
  evidence that holds wherever the previous run stopped. Write to a
  temporary path and rename into place.
- Test it: crash the step in a test and rerun.

Violated when: a rerun after a crash needs a person to clean something up first.

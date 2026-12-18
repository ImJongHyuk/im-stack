# explain-the-number

Trigger: before trusting, reporting or acting on a measured number.
Enforced by: judgment; the `investigation` playbook separates measured from inferred and checks an alternative explanation.

- Ask "why not double?" Name what bounds the result (a core, a lock, the
  disk, the network, the load generator, a rate limit) from a profile or
  counters taken during a run, then map it to source. A guess from reading
  the code is not a limiter.
- List what else the number could be measuring and rule each out: errors,
  skipped or cached work, code that never ran, an untuned side, noise, a
  piece too small to matter end to end.
- Keep the evidence with the number: run count, spread, limiter,
  environment and commit.
- For an eval or agent-quality result, ask the same of the trials: did every
  run do the task, does the gap hold across trials and runtimes.

Violated when: a number travels with no run count, no spread or no named limiter, or the time saved exceeds the time the changed piece took.

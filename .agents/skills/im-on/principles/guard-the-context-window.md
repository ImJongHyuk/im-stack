# guard-the-context-window

Trigger: bulk reading, long output, a long run, a fan-out plan.
Enforced by: judgment; the `delegate` skill (bounded workers, structured readback).

Context is the scarcest resource a long run has.

- Send bulk reading to a worker or a file and keep the summary; never paste
  raw dumps, full logs or whole diffs into the main thread.
- Size phases and cap scope: files per phase, turns per worker.
- After a second compaction or a multi-hour milestone, persist branch,
  exact head, checks, blockers and next gate, then continue from that
  record, not from memory.

Violated when: the main thread carries a 2,000-line log or a full transcript to answer a one-line question.

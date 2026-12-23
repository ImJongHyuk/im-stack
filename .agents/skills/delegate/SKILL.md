---
name: delegate
description: >
  Dispatch one bounded task to a worker agent (Orca supervised worker or native
  subagent) with disjoint path ownership, a crisp task packet, structured
  transcript readback, and mandatory cleanup.
license: MIT
metadata:
  author: im-stack
  version: "2.2.2"
  tier: core
---

# Delegate — Bounded Workers, Disjoint Ownership, Evidence Back

If this repository has its own `delegate` skill (`.agents/skills/delegate/` or `.claude/skills/delegate/`), read that first and
follow it where the two differ: a personal copy like this one hides it.

## Hard Constraints
- **One writer per artifact**: never assign overlapping files, branches, or worktrees to two concurrent workers.
- **Bounded fan-out**: default <= 3 concurrent workers; parallelism is bounded by your review capacity.
- **Sequential single-seat rule**: if rotating subscription seats on one provider, run one active seat at a time; parallelize across distinct providers (e.g., active Claude seat + Codex + OpenCode) when needed.
- **Always clean up**: remove completed worktrees (Orca closes a finished worker by itself unless it was started with `--keep-open`). Mark each worktree or scratch directory you create with `im-stack own <dir> --purpose "<task>"` so it is not mistaken for leftovers; `im-stack tidy` reports what was left behind.

## Required Brief Preamble (first section of every worker brief)
Briefs are written by hand: paste this block verbatim as the first section, before the task packet.

<!-- Adapted from pstack /in-your-own-words (Lauren Tan, MIT) and obra/superpowers brainstorming + implementer-prompt (Jesse Vincent, MIT). -->

```text
Before you change anything, read the code the task touches. Then write, in at most five lines:
- the goal, in your own words
- what you found that bears on it
- "I think this is for ..." with the purpose behind the task

Then carry on. Ask only when a wrong guess would change what you build, reach other people, or be hard to undo; otherwise take the reasonable default and say which.

Start your final report with exactly one status word on its own first line, then repeat the five lines above. The status words:
- DONE: finished and verified.
- DONE_WITH_CONCERNS: finished, but name what worries you.
- BLOCKED: cannot finish; name what is missing and what you tried.
- NEEDS_CONTEXT: the brief is missing something only the requester knows; ask it in one line.
It is always fine to stop and report BLOCKED instead of guessing.
```

## Required Task Packet (6 fields)
1. **Outcome**: exact deliverable and acceptance predicate.
2. **Repo & Base**: target repo path, branch/base SHA, and push policy (`im-stack resolve`).
3. **Owned paths**: explicit files/dirs this worker may modify (and forbidden boundaries).
4. **Context**: minimal relevant file paths and constraints (no unrelated chat history).
5. **Verification**: exact command(s) the worker must run and report verbatim.
6. **Report shape**: status word (per preamble), head SHA, changed files, verification numbers, remaining risks.

## Execution Backends
### A. Orca Headless Orchestration (preferred for long builds/cross-agent workers)
```bash
orca account list
orca orchestration worker-start \
  --agent <claude|codex|opencode> \
  --worktree new-child --repo <repo-selector> \
  --task-title "<short title>" --spec-file <brief.md>   # a file: quotes and backticks in a brief break --spec "..."
orca orchestration worker-read --dispatch <id> --source transcript
orca orchestration worker-release --dispatch <id>
```
### B. Native Subagent (preferred for fast read-only research or small bounded edits)
Pass the same preamble + 6-field packet without unrelated conversation history, then verify the returned diff and run the integrated gate yourself before reporting done.

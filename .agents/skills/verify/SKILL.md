---
name: verify
description: >
  Run a repository's real local verification gate resolved via `im-stack resolve`
  (or its documented entry point) and report honest, SHA-bound numbers before
  claiming anything passes or is ready to merge.
license: MIT
metadata:
  author: im-stack
  version: "2.1.0"
  tier: core
---

<!-- "Before you call it verified" adapted from obra/superpowers verification-before-completion (MIT), pstack principle-prove-it-works (Lauren Tan, MIT) and pbakaus/impeccable critique (Apache-2.0). -->

# Verify — Run the Real Gate, Report Honest Numbers

## Rules
- Never claim pass/green without running the real gate on the exact candidate head SHA in this run.
  A pass you did not see in this run is not a pass: not a worker's report, not an earlier run, not "it compiles".
- Never silently treat skipped tests or stale CI runs from an earlier SHA as proof.
- Separate pre-existing baseline failures (proved against clean base) from regressions.

## Before you call it verified
1. Judge first. Before reading any gate output, write in your own words what changed and what could break.
2. Check the diff yourself. A worker saying it succeeded is a claim; the diff and the command output are the evidence.
3. If any gate was skipped, missing, or could not run, open the report with `DEGRADED: <which gate> (<reason>)`.
   A silent skip counts as a failed verify.

## Workflow
1. Resolve the active gate:
   ```bash
   im-stack resolve
   ```
   If no adapter defines `verify`, inspect the repository's `AGENTS.md`, `README.md`,
   `Makefile`, `package.json`, or `pyproject.toml` to find its canonical test/lint/type commands.
2. Execute the declared commands on the current checkout and capture exit codes,
   pass/fail/skip counts, and `git rev-parse HEAD` + `git status --short`.
3. Report in one concise block (first line `DEGRADED: ...` when rule 3 above applies):
   - `head`: `<sha8>` (`clean` or `dirty: N files`)
   - `commands`: exact commands executed
   - `results`: pass / fail / skip counts and exit codes
   - `limitations`: anything skipped or unverified (e.g., live cluster/network gates)

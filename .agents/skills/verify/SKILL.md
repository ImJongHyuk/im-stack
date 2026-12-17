---
name: verify
description: >
  Run a repository's real local verification gate resolved via `im-stack resolve`
  (or its documented entry point) and report honest, SHA-bound numbers before
  claiming anything passes or is ready to merge.
license: MIT
metadata:
  author: im-stack
  version: "2.0.0"
  tier: core
---

# Verify — Run the Real Gate, Report Honest Numbers

## Rules
- Never claim pass/green without running the real gate on the exact candidate head SHA.
- Never silently treat skipped tests or stale CI runs from an earlier SHA as proof.
- Separate pre-existing baseline failures (proved against clean base) from regressions.

## Workflow
1. Resolve the active gate:
   ```bash
   im-stack resolve
   ```
   If no adapter defines `verify`, inspect the repository's `AGENTS.md`, `README.md`,
   `Makefile`, `package.json`, or `pyproject.toml` to find its canonical test/lint/type commands.
2. Execute the declared commands on the current checkout and capture exit codes,
   pass/fail/skip counts, and `git rev-parse HEAD` + `git status --short`.
3. Report in one concise block:
   - `head`: `<sha8>` (`clean` or `dirty: N files`)
   - `commands`: exact commands executed
   - `results`: pass / fail / skip counts and exit codes
   - `limitations`: anything skipped or unverified (e.g., live cluster/network gates)

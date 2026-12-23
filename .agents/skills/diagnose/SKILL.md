---
name: diagnose
description: >
  Structured root-cause diagnosis for crashes, flaky tests, latency spikes,
  deployment failures, or environment drift. Strictly evidence-first before
  proposing any fix.
license: MIT
metadata:
  author: im-stack
  version: "2.0.1"
  tier: critical-rare
---

# Diagnose — Evidence-First Root Cause Analysis

`tier: critical-rare` (exempt from frequency-based pruning).

If this repository has its own `diagnose` skill (`.agents/skills/diagnose/` or `.claude/skills/diagnose/`), read that first and
follow it where the two differ: a personal copy like this one hides it.

## Workflow
1. **Freeze the symptom**: capture exact error text, exit code, timestamps, host, commit/image SHA, and reproduction command.
2. **Check the obvious boundaries first**: disk/memory/OOM, auth/token expiry, version/SHA mismatch between source vs deployed artifact, and config drift.
3. **Form 2-3 competing hypotheses** ranked by falsifiability (fastest disconfirming test first).
4. **Run read-only probes** to eliminate hypotheses one by one; record every probe's exact output.
5. **Identify the first causal fault** (not just the downstream symptom) and check whether sibling components share the same fault.
6. **Hand off to `/im-on bug-fix`** only once the root cause is backed by direct observation (or state explicitly what remains unconfirmed).

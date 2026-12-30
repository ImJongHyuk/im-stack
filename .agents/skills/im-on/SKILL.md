---
name: im-on
description: >
  Rigorous entry mode for non-trivial engineering tasks across any coding agent
  (Claude Code, Codex, OpenCode, Gemini CLI, Orca). Picks one of 8 core
  playbooks, loads the repo adapter via `im-stack resolve`, applies triggered
  principles, and closes every claim with verifiable evidence.
license: MIT
metadata:
  author: im-stack
  version: "2.0.3"
  tier: core
---

# /im-on — Portable Engineering Entry Mode

The repository's `AGENTS.md` decides facts, prohibitions and approvals, `always.md` decides how to work,
and this skill comes after both.

If this repository has its own `im-on` skill (`.agents/skills/im-on/` or `.claude/skills/im-on/`), read that first and
follow it where the two differ: a personal copy like this one hides it.

<!-- principles/ and the playbook idea are adapted from pstack (Lauren Tan, MIT). -->

## 1. Start
1. Run `im-stack resolve` (if available) to load the repo's verification gate,
   target branch, and push policy.
2. State the outcome in one sentence (artifact, owning repo, branch).
3. Pick **one** playbook below and track its steps in the runtime's plan or task
   list; without one, account for them in your report. Fit the wording to the
   task, but keep every step; one that does not apply stays as `skip: <reason>`.
4. Read only the principle leaves under `principles/` whose trigger fires; cite
   only leaves actually read and the concrete decision each changed.

## 2. Core Playbooks (8)

| Playbook | Use when |
|---|---|
| [bug-fix](playbooks/bug-fix.md) | Reproducing, root-causing, fixing, and proving a defect |
| [feature](playbooks/feature.md) | Designing, implementing, verifying, and reviewing new behavior |
| [investigation](playbooks/investigation.md) | Read-only diagnosis, architecture audit, or state verification |
| [review](playbooks/review.md) | Adversarial diff/PR review bound to a `review-receipt` |
| [ship](playbooks/ship.md) | Verifying gates, push policy, and landing a PR/merge cleanly |
| [orchestrate](playbooks/orchestrate.md) | Coordinating parallel workers (Orca or subagents) with disjoint ownership |
| [reflect](playbooks/reflect.md) | Turning real failures/telemetry into deterministic gates or skill fixes |
| [figure-it-out](playbooks/figure-it-out.md) | Open-ended design or work that does not fit the seven above |

Unsure which playbook or gate applies? Use `/im-lost`.

## 3. Principles Index (lazy-loaded from `principles/`)

| Principle | Trigger | One-line rule |
|---|---|---|
| [prove-it-works](principles/prove-it-works.md) | Before claiming done | Verify the real artifact at this head SHA, never a proxy. |
| [evidence-in-the-sentence](principles/evidence-in-the-sentence.md) | Any factual claim | Include exact output/numbers or label measured/inferred/not-checked. |
| [never-hand-the-human-a-check](principles/never-hand-the-human-a-check.md) | About to ask user to verify | If a safe command answers it, run it yourself. |
| [candor](principles/candor.md) | Asked for judgment | "No" is valid; give honest trade-offs, not validation. |
| [fix-root-causes](principles/fix-root-causes.md) | Fixing a symptom | Fix the first wrong decision and its sibling sites. |
| [attack-the-premise](principles/attack-the-premise.md) | Two fixes failed the same gate | Test the underlying premise before a third attempt. |
| [sequence-verifiable-units](principles/sequence-verifiable-units.md) | Multi-step delivery | Ship small units, each ending in a verified state. |
| [test-behavior-not-implementation](principles/test-behavior-not-implementation.md) | Writing tests | Break on behavior regression, survive internal refactors. |
| [prove-a-guard-by-mutation](principles/prove-a-guard-by-mutation.md) | Writing a guard/lint/check | Confirm the smallest violation turns the guard red. |
| [encode-lessons-in-structure](principles/encode-lessons-in-structure.md) | Same mistake twice | Prefer code/lint/hook/test over adding prose rules. |
| [explain-the-number](principles/explain-the-number.md) | Interpreting a metric | Identify the bottleneck and rule out confounders. |
| [build-the-lever](principles/build-the-lever.md) | Repeated or checkable work | Write a reusable script a reviewer can rerun. |
| [subtract-before-you-add](principles/subtract-before-you-add.md) | Adding layers/rules | Remove dead weight first; keep one source of truth. |
| [model-the-domain](principles/model-the-domain.md) | Stateful/branchy code | Define explicit data shapes or tables before branching. |
| [redesign-from-first-principles](principles/redesign-from-first-principles.md) | Integrating new requirements | Design cleanly as if it existed from day one. |
| [exhaust-the-design-space](principles/exhaust-the-design-space.md) | Ambiguous UX/design choice | Compare 2-3 cheap prototypes on evidence. |
| [minimize-reader-load](principles/minimize-reader-load.md) | Hard-to-trace code | Reduce indirection and mutable state. |
| [boundary-discipline](principles/boundary-discipline.md) | Data/authority crosses edge | Validate and fail closed at the boundary. |
| [one-writer-per-artifact](principles/one-writer-per-artifact.md) | Parallel edits possible | Disjoint paths/worktrees structurally; never by hope. |
| [make-operations-idempotent](principles/make-operations-idempotent.md) | Retriable/crashable steps | Converge cleanly from current state on rerun. |
| [guard-the-context-window](principles/guard-the-context-window.md) | Large logs or bulk reads | Offload bulk to scripts/workers; keep summaries tight. |
| [keep-the-workbench-out-of-subrepos](principles/keep-the-workbench-out-of-subrepos.md) | Editing shared repos | Never commit personal tooling/plans into team repos. |

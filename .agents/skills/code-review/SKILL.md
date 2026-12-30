---
name: code-review
description: >
  Host-model multi-lens adversarial code review of a diff, branch, commit, or PR.
  Produces evidence-backed High/Medium/Low findings with file:line citations and
  binds the verdict to the exact patch via `review-receipt.py`.
license: MIT
metadata:
  author: im-stack
  version: "2.1.2"
  tier: core
---

# Code Review — Multi-Lens Adversarial Review

Runs on the host agent's own model (no external review CLI required).

If this repository has its own `code-review` skill (`.agents/skills/code-review/` or `.claude/skills/code-review/`), read that first and
follow it where the two differ: a personal copy like this one hides it.

## Workflow
1. **Acquire exact scope**: inspect `git diff <base>...<head>` (or working tree)
   and read surrounding context in every modified file.
2. **Audit five lenses**:
   - **Security & boundaries**: auth, injection, path traversal, secret exposure, fail-closed checks.
   - **Correctness & edge cases**: invariants, concurrency, error paths, partial failure, idempotency.
   - **Contracts & compatibility**: API/schema/config drift, backward compatibility, unintended repo boundary leaks.
   - **Silent failures**: swallowed exceptions, fallback masks, skipped gates reported as green.
   - **Test adequacy**: do tests actually fail if the behavior regresses?
3. **Classify findings strictly**:
   - **High**: exploitable security defect, data loss, silent corruption, or broken invariant (blocks merge).
   - **Medium**: correctness gap, missing boundary test, or significant maintainability hazard.
   - **Low**: minor clarity or hygiene improvement.
   Each finding cites `file:line`, the input or state that triggers it, and a concrete fix. Report one you
   could not confirm too, marked as unconfirmed with what would settle it, instead of dropping it.
4. **Verdict & patch binding**:
   - Issue `PASS`, `PASS+NOTES`, or `FAIL`. Settle an unconfirmed High before a passing verdict; if you
     cannot, the verdict is `FAIL` and says what would settle it.
   - When reviewing a git branch/PR for merge, write a patch-bound receipt:
     ```bash
     review-receipt.py write --repo . --base <base> --head <head> \
       --verdict <PASS|PASS+NOTES|FAIL> --reviewer "<runtime, model>" \
       --independence <other-runtime|single-family> --out <workdir/receipt.json>
     ```
     The receipt survives a rebase that touches only other files; anyone can
     re-judge it with `review-receipt.py check <receipt.json> --head <head> --base <base>`.
     Another session has to write it: a subagent carries its parent's session id, so the merging session's
     `--as-merger` check refuses it as the author's own. Where both sessions find it without dirtying the tree:
     `$(git rev-parse --path-format=absolute --git-common-dir)/review-receipts/<head>.json`.
5. Do not edit code unless the caller explicitly asked to fix findings.

# Playbook: ship

1. Resolve repo adapter (`im-stack resolve`) and enforce `push_policy` (hard stop if remote push is forbidden).
2. Confirm working tree is clean, branch is rebased/current on the declared target base, and no unintended files are staged.
3. Confirm the real verification gate passed on this exact head SHA (no stale receipts).
4. Confirm an independent `review-receipt` matches this exact head/patch-id (or record explicit owner waiver).
5. Push branch / open or update PR with concise evidence, then read back the landed state to confirm byte/SHA integrity.

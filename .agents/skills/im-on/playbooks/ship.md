# Playbook: ship

1. Resolve repo adapter (`im-stack resolve`) and enforce `push_policy` (hard stop if remote push is forbidden).
2. Confirm working tree is clean, branch is rebased/current on the declared target base, and no unintended files are staged.
3. Confirm the real verification gate passed on this exact head SHA (no stale receipts).
4. Confirm an independent review still covers this exact change: `review-receipt.py check <receipt.json> --head HEAD --base <target> --as-merger` exits 0 (or record an explicit owner waiver).
5. Push branch / open or update PR with concise evidence (`review-receipt.py summary <receipt.json>` gives the review line), then read back the landed state to confirm byte/SHA integrity.

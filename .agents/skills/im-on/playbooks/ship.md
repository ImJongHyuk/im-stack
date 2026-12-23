# Playbook: ship

1. Resolve repo adapter (`im-stack resolve`) and enforce `push_policy` (hard stop if remote push is forbidden).
2. Confirm working tree is clean, branch is rebased/current on the declared target base, and no unintended files are staged.
3. Confirm the real verification gate passed on this change. After a rebase, run again the checks that the new commits touch and name the SHA of the last full run.
4. Confirm an independent review still covers this exact change. With a receipt, `review-receipt.py check <receipt.json> --head HEAD --base <target> --as-merger` exits 0; without one, name who reviewed which commit and what changed since. No review at all needs the owner's word.
5. Push branch / open or update PR with concise evidence (`review-receipt.py summary <receipt.json>` gives the review line, if there is a receipt), then read back the landed state to confirm byte/SHA integrity.

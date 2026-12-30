# Playbook: review

1. Resolve repo adapter (`im-stack resolve`) and read the exact diff (`git diff base...head`) plus touched files in full.
2. Check security, correctness, contract/boundary discipline, silent failures, and test adequacy.
3. Verify whether claimed checks actually ran at this exact head SHA and inspect any skipped gates.
4. Classify and report findings as the `code-review` skill says, unconfirmed ones included.
5. Issue a verdict (`PASS`, `PASS+NOTES`, or `FAIL`) and write a patch-bound receipt via `review-receipt.py`.

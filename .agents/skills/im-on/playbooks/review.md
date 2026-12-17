# Playbook: review

1. Resolve repo adapter (`im-stack resolve`) and read the exact diff (`git diff base...head`) plus touched files in full.
2. Check security, correctness, contract/boundary discipline, silent failures, and test adequacy.
3. Verify whether claimed checks actually ran at this exact head SHA and inspect any skipped gates.
4. Classify findings strictly as High / Medium / Low with exact `file:line` and concrete reproduction or failure mode.
5. Issue a verdict (`PASS`, `PASS+NOTES`, or `FAIL`) and write a patch-bound receipt via `review-receipt.py`.

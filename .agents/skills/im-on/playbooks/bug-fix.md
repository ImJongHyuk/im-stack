# Playbook: bug-fix

1. Resolve repo adapter (`im-stack resolve`) and confirm target repo, base branch, and push policy.
2. Reproduce the defect with a minimal command or failing test and record the observed failure.
3. Trace the first wrong decision (root cause) and check sibling call sites for the same bug class.
4. Implement the minimal structural fix in an isolated worktree (never edit a dirty shared main checkout).
5. Run the adapter's real verification gate (`verify` skill) and confirm the new regression test passes.
6. Get an independent `code-review` of the diff: a reviewer that did not write it, bound with a receipt when another session reviews.
7. Land it (`ship`), see it work where it really runs, then report the fix with exact file:line, head SHA, verification output, and remaining limitations.

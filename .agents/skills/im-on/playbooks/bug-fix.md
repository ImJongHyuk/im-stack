# Playbook: bug-fix

1. Resolve repo adapter (`im-stack resolve`) and confirm target repo, base branch, and push policy.
2. Reproduce the defect with a minimal command or failing test and record the observed failure.
3. Trace the first wrong decision (root cause) and check sibling call sites for the same bug class.
4. Implement the minimal structural fix in an isolated worktree (never edit a dirty shared main checkout).
5. Run the adapter's real verification gate (`verify` skill) and confirm the new regression test passes.
6. Run an independent `code-review` on the diff and bind a `review-receipt` to the verified head SHA.
7. Report the fix with exact file:line, head SHA, verification output, and remaining limitations.

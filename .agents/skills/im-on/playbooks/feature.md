# Playbook: feature

1. Resolve repo adapter (`im-stack resolve`) and state the user-visible outcome, owning repo, and branch.
2. Check existing contracts, tests, and sibling patterns before designing the data model and boundaries.
3. Break work into small verifiable units; create an isolated worktree for edits.
4. Implement changes with behavior-focused tests (and mutation checks for any new guard or policy).
5. Run the adapter's real verification gate (`verify` skill) at the candidate head SHA.
6. Get an independent `code-review` (security, correctness, test adequacy, silent failures): a reviewer that did not write it, bound with a receipt when another session reviews.
7. Land it (`ship`), see it work where it really runs, then report delivered behavior, verification evidence, and any follow-up boundary.

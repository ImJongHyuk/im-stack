# sequence-verifiable-units

Trigger: multi-step work, a sweep or migration, a stack of PRs.
Enforced by: judgment; root § Races (small fast-merging PRs when others are active).

Order the work as small units that each end in a state you can check, and
do not start the next until the current one is green.

- Each unit is a bracket: known-good state, one change, the check, then on.
  Rebase onto a fresh base first so the check measures the real baseline.
- Deliver in the order that proves the work: the failing test first, then
  the fix; the removal before the reshape; the baseline before the
  treatment; the scaffold before the feature.
- Each commit and PR lands on its own. When another session is active on
  the same repo, prefer several small PRs to one large one.

Violated when: checks run once at the end of a long batch, or a PR mixes a refactor, a fix and a feature so no single change can be judged.

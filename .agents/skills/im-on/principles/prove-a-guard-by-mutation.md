# prove-a-guard-by-mutation

Trigger: writing a check, hook, guard or gate.
Enforced by: judgment; im-stack applies it to itself (AGENTS.md rule, mutation cases in `tests/`).

Make the smallest change the check exists to catch, watch it fail, then
restore. A check that passes its own mutation is not a check.

- Mutate the mechanism, not the test: turn the comparison off, widen the
  pattern, drop the required argument.
- Keep the mutation as a test when it is cheap; name the test after the
  mistake it stops.
- Zero work is red: a lane that collected, ran or matched nothing checked
  nothing, whatever its exit code.
- Report the mutations you ran and which test went red for each.

Violated when: a new gate ships with tests that all pass whether or not the gate's core comparison runs.

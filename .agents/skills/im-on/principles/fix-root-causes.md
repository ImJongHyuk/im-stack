# fix-root-causes

Trigger: a symptom to fix, a red gate, a failing live lane.
Enforced by: judgment; the `bug-fix` playbook's reproduce-first and siblings steps.

Fix the fault, not the place where it surfaced. The symptom is where a
wrong state became visible; the root cause is the first place the system did
something it should not, or failed to handle a state it should handle.

- Reproduce first, then ask "why" until the answer is a wrong decision in
  the code, not a consequence of an earlier one. Instrument instead of
  guessing: read the actual error and the actual state.
- Is the triggering state legitimate? If yes, the code that broke on it is
  the cause. If it should never exist, a guard where it broke hides the bug;
  find what produced the state. Retries, swallowed errors, clamped values and
  broad fallbacks are how bugs get hidden.
- A failure only after a restart points at persisted state first.
- Fix the pattern, not the instance: grep for siblings in this repo and its
  copies, and fix or list them.

Violated when: the fix is a retry, a default, a `|| true` or a widened allowlist, and nobody can name the state that made it necessary.

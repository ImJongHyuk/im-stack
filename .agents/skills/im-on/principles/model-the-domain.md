# model-the-domain

Trigger: writing stateful or branchy logic; any new code, before the first function.
Enforced by: judgment; the `feature` playbook starts from the data shape.

Name the data shape first, then encode the domain in a structure instead
of scattering it across conditionals.

- A table, registry or map instead of branching spread across files (the
  verify.sh rows and the token routing table are the house examples).
- A state machine instead of booleans that must stay in sync.
- A parser into a typed record at the boundary instead of repeated shape
  assumptions.
- Scaffold first: what helps every later step (the test harness, the shared
  type, the gate) comes before the feature.
- Do not force an abstraction onto code that is clear, local and unlikely to
  grow.

Violated when: a new case grows an if/elif chain by one more branch, or a second flag must mirror the first.

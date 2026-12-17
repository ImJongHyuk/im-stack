# redesign-from-first-principles

Trigger: integrating a new requirement or an owner decision into an existing design.
Enforced by: judgment.

Do not bolt the change on. Ask what you would build if the requirement had
been there from the start, then deliver that incrementally.

- Read every affected file first.
- Propagate the change through every reference: code, tests, docs,
  examples, plans and the rationale sections that justify the old shape.
- A decision that changes a plan updates that plan in the same PR.

Violated when: the new requirement lives in a special case beside the old design, and the docs still describe the old one.

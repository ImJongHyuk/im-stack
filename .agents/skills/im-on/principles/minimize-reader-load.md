# minimize-reader-load

Trigger: reviewing or shaping code that is hard to trace.
Enforced by: judgment; the code-review skill's architecture lens.

Maintainability is the work a reader must do. Track layers to trace and
state to hold.

- Collapse wrappers with one caller, adapters with one implementation and
  pass-through layers.
- Shrink state scope: returns over mutation, locals over globals; derive
  instead of sync.
- Name an invariant once, at the boundary, not in every consumer.
- The test: can a new reader answer "where does X come from?" and "what can
  change X?" in under 30 seconds?

Violated when: answering where a value comes from takes opening five files.

# test-behavior-not-implementation

Trigger: writing, changing or keeping a test.
Enforced by: judgment; the code-review skill's test-adequacy lens.

A test is a claim about what the code does for its users: a caller, a
person at a terminal, another service. Judge each test against two edits.

- Break the behavior (a wrong value, a skipped or doubled effect). A test
  that still passes proves nothing; usual causes are a loose assertion, an
  expected value computed by the code under test, and asserting on data the
  test built itself.
- Change only the internals. A test that now fails is pinned to the
  implementation and will be rewritten on every refactor.
- Drive the code through its real interface with a concrete input, derive
  the expected value from the requirement, and assert what the contract
  promises. The exit code and the stderr line a gate's caller reads are its
  contract; the name of an internal helper is not.

Violated when: a test patches internals to pass, or keeps passing when the behavior it names is deleted.

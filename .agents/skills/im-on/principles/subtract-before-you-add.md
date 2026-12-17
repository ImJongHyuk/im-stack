# subtract-before-you-add

Trigger: before adding a layer, flag, wrapper, option or rule.
Enforced by: judgment; `harness/AGENTS.md` lifecycle (finished arcs move to an archive, no compatibility stubs).

Remove dead weight first, then build on the simpler base; the smallest
change that solves the problem wins.

- Consolidate a decision behind one source of truth and pass the result;
  do not repeat the same choice in several places.
- Design for observed use, not speculative edge cases: no validators,
  parsers or guards beyond what the contract demands.
- Cut instructions too: a skill or AGENTS.md line that changes no decision
  is a cost every session pays.
- Leave the design slightly simpler and more capable behind the same or a
  smaller surface than you found it.

Violated when: the diff adds a flag that defaults to the old behavior forever, or a second copy of a rule that already lives elsewhere.

# encode-lessons-in-structure

Trigger: the same mistake twice, or writing the same instruction a second time.
Enforced by: `harness/workflow-incidents.tsv` and `harness/check-workflow-incidents.py` (quick tier).

One occurrence is a note; two is a class. Fix a class at the highest rung
that works:

1. Structure: make the mistake impossible (one owner, one way, one table).
2. Types or a parser that refuses the bad shape.
3. A gate or lint whose error names the fix.
4. A test of the behavior.
5. Prose last, only for a judgment call: nothing fails when it is skipped.

Register it: a tier in `scripts/check-workbench.sh`, a git hook, or a guard
rule, and a register row naming the mechanism and its test. When the lesson
needs judgment and cannot be encoded, make the instruction prominent and add
an example of the failure. If the fix is structural, the instruction is the
symptom: delete the duplicate prose.

Violated when: a rule is written down a second time in a skill or AGENTS.md and nothing fails when it is broken.

# evidence-in-the-sentence

Trigger: any claim in a report, PR body, plan or reply.
Enforced by: judgment; the `verify` skill's report shape and the `code-review` skill's file:line rule.

Each claim carries its evidence or its label in the same sentence:
measured (the command and exit code, the receipt, the file and line),
inferred (from what), or not checked. A prediction or an unseen cause is a
guess and says so.

- Numbers, not adjectives, with the environment they came from: host,
  interpreter or image, commit, sample size.
- Link only what you produced or read in this session. Never fabricate a
  link, a citation, a PR number or a transcript reference.
- Frame impact for the reader first: who the work is for and what changes
  for them, then what the next owner of the code inherits.

Violated when: a sentence says "should work", "all green" or "fixed" with nothing that shows it, or links something nobody opened.

# build-the-lever

Trigger: any non-trivial work, and any work that must be checkable.
Enforced by: judgment; a lever shows up as a script, generator or check in the diff.

Build the tool that does or proves the work instead of doing it by hand.
A script does the work the same way every time, reruns for free, and is one
artifact a reviewer can read and rerun.

- Do the first unit by hand to learn the recipe, then build the tool; prove
  it by rerunning it on that unit and diffing against your hand version.
- A deterministic lever beats a fan-out: if one pass can process every
  unit, run it yourself.
- Build the smallest script that does the job, never a framework; commit it
  when the work outlives the session.
- If you cite this principle and no script, generator or check is in the
  diff, you did not apply it.

Violated when: forty hand edits that one sed or codemod would have made, with no way to rerun or check them.

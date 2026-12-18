# prove-it-works

Trigger: before saying anything is done, passes or works.
Enforced by: the `verify` skill (the real gate at this head, `DEGRADED:` for anything skipped) and `review-receipt.py check`.

Check the real artifact, not a proxy. The real artifact is the gate's
receipt at this exact head, the live value read back (compared by key and
hash, never printed), the landed diff (`git show --stat <merge>`), the row
in the store. Proxies are a CI badge, a worker's summary, a file's mtime,
"it compiles", and a screenshot from an earlier run.

- Script the check when you can. A command a reviewer reruns beats an
  eyeball; keep its output in the agent workdir and cite the path.
- When a check fails, suspect the observation before the system: a wrong
  path, SHA, namespace or account explains more reds than the code does.
- A check you did not run is reported as not run, never as a pass.

Violated when: a report says "passes" or "done" with no receipt path, command or read-back; a worker's "done" is relayed without opening its receipt.

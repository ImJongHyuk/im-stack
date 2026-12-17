# keep-the-workbench-out-of-subrepos

Trigger: writing to a subrepo's instructions, docs, comments or PR text.
Enforced by: `harness/check-subrepo-agent-boundary.py` (quick tier) and `repos/AGENTS.md`.

A subrepo is used by teammates who never see this workbench. Write there
only what someone with that repository alone can act on.

- No workbench paths, plans, reports, account or token names, owner
  identity, model pins, or this mode.
- Rewrite private reasoning as self-contained prose; public repos also pass
  `scripts/gh-publish.sh`.

Violated when: a subrepo AGENTS.md or code comment cites a workbench plan, path or person.

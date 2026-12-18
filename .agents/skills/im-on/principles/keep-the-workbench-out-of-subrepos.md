# keep-the-workbench-out-of-subrepos

Trigger: writing to a shared repository's instructions, docs, comments or PR text.
Enforced by: structure (im-stack installs skills into agent directories, never into target repositories) and, for im-stack itself, `im-stack check --public-guard`.

The workbench is your own coordination space: personal skills, plans,
reports, overlays and credentials. A shared repository is used by people
who never see it. Write there only what someone with that repository alone
can act on.

- No workbench paths, plans, reports, account or token names, owner
  identity, model pins, or this mode.
- Rewrite private reasoning as self-contained prose. A public repository
  also keeps a forbidden-term guard in its own gate.

Violated when: a shared repository's AGENTS.md or code comment cites a workbench plan, path or person.

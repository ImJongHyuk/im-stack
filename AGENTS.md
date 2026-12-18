# AGENTS.md — im-stack

Portable personal engineering harness kernel. Keep this repository 100% public-safe.

## Rules
- Zero company names, internal repo URLs, private hostnames, or secrets anywhere in this repository.
- Every skill under `.agents/skills/<name>/SKILL.md` must follow the Agent Skills spec (`name`, `description`, <= 500 lines, valid relative links). `metadata.tier` is an im-stack extension read only by `im-stack audit`: optional (missing = `domain`, eligible for prune review), but if present it must be `core|domain|critical-rare` (`check` fails, `sync` warns).
- Any new guard or check must be verified by mutation (a minimal violation must turn it red).
- `bin/im-stack` and `gates/*.py` stay standard-library-only Python >= 3.13, run through uv via their PEP 723 header; never add third-party dependencies, a venv, or a pip step.
- A clone must work on its own: never reference a script, file, playbook, skill or `§` section this repository does not contain, and never assume a machine, account or personal path (`check --self-contained` and `tests/test_fresh_clone.py` enforce it).
- Run `uv run --no-project --python 3.13 python -m unittest discover -s tests -v && bin/im-stack check --root . --public-guard --self-contained` before committing.

# AGENTS.md — im-stack

Portable personal engineering harness kernel. Keep this repository 100% public-safe.

## Rules
- Zero company names, internal repo URLs, private hostnames, or secrets anywhere in this repository.
- Every skill under `.agents/skills/<name>/SKILL.md` must follow the Agent Skills spec (`name`, `description`, <= 500 lines, valid relative links). `metadata.tier` is an im-stack extension read only by `im-stack audit`: optional (missing = `domain`, eligible for prune review), but if present it must be `core|domain|critical-rare` (`check` fails, `sync` warns).
- Any new guard or check must be verified by mutation (a minimal violation must turn it red).
- Run `python3 -m unittest discover -s tests -v && bin/im-stack check --root . --public-guard` before committing.

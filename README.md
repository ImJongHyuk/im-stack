# im-stack

Portable, agent-agnostic engineering harness kernel for Claude Code, Codex, OpenCode, Gemini CLI, and Orca.

## Design
- **Kernel-only**: generic engineering workflows (`im-on`, `im-lost`, `verify`, `code-review`, `delegate`, `diagnose`) and deterministic gates (`review-receipt.py`, `decision-log.sh`). Zero company or private repository identifiers belong here.
- **Layered composition (`layers.toml`)**: stack team domain packs and private overlays on top of `im-stack` without polluting target repositories.
- **Repo adapters (`adapters/*.toml`)**: resolve each repository's real verification gate, target branch, and push policy dynamically via `im-stack resolve`.
- **Guarded self-improvement (`im-stack audit`)**: anonymized passive telemetry, environment-noise filtering, `critical-rare` pruning exemption, and a strict cap of at most 2 weekly recommendations.

## Install
Needs only [uv](https://docs.astral.sh/uv/) and git. `bin/im-stack` and `gates/review-receipt.py`
are standard-library Python scripts with a PEP 723 header (`requires-python >= 3.13`, no
dependencies) and the shebang `#!/usr/bin/env -S uv run --script`: uv downloads Python 3.13 on
first run if the machine has none. No pip, no venv.
```bash
git clone <im-stack repo url> ~/dev/work/im-stack
~/dev/work/im-stack/bin/im-stack sync   # links skills, plus im-stack and the gates into ~/.local/bin
```
Where `env -S` is unavailable, call `uv run --script bin/im-stack <command>` instead.

Tests: `uv run --no-project --python 3.13 python -m unittest discover -s tests -v`

## Commands
```bash
im-stack sync                  # validate and symlink layered skills into ~/.claude/skills and ~/.agents/skills
im-stack resolve [--cwd DIR]   # resolve active repo adapter (verify gate, branch, push policy)
im-stack check [--public-guard] [--self-contained]
                               # validate skills, adapters and gate scripts; --public-guard: forbidden terms;
                               # --self-contained: every file/script/playbook/skill/§ the docs name exists here
im-stack audit [--days 60]     # generate anonymized telemetry digest (max 2 proposals)
```

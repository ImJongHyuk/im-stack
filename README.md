# im-stack

Portable, agent-agnostic engineering harness kernel for Claude Code, Codex, OpenCode, Gemini CLI, and Orca.

## Design
- **Kernel-only**: generic engineering workflows (`im-on`, `im-lost`, `verify`, `code-review`, `delegate`, `diagnose`) and deterministic gates (`review-receipt.py`, `decision-log.sh`). Zero company or private repository identifiers belong here.
- **Layered composition (`layers.toml`)**: stack team domain packs and private overlays on top of `im-stack` without polluting target repositories.
- **Repo adapters (each layer's `adapters/*.toml`)**: resolve each repository's real verification gate, target branch, and push policy dynamically via `im-stack resolve`.
- **Guarded self-improvement (`im-stack audit`)**: anonymized passive telemetry, environment-noise filtering, `critical-rare` pruning exemption, and a strict cap of at most 2 weekly recommendations.

## Install
Needs [uv](https://docs.astral.sh/uv/), git >= 2.31 and bash; nothing else. `bin/im-stack` and
`gates/review-receipt.py` are standard-library Python scripts with a PEP 723 header
(`requires-python >= 3.13`, no dependencies) and the shebang `#!/usr/bin/env -S uv run --script`:
uv downloads Python 3.13 on first run if the machine has none. No pip, no venv.
```bash
git clone <im-stack repo url> <dir>
<dir>/bin/im-stack sync   # links the skills, plus im-stack and the gates into ~/.local/bin
```
Skills call the gates by name, so keep `~/.local/bin` on `PATH`. Where `env -S` is unavailable,
call `uv run --script bin/im-stack <command>` instead.

Tests: `uv run --no-project --python 3.13 python -m unittest discover -s tests -v`

## Configuration
With no config, `sync` installs this repository's skills alone. To stack layers, write
`$XDG_CONFIG_HOME/im-stack/layers.toml` (default `~/.config/im-stack/layers.toml`). Layers are read
in order; on a skill name clash the later layer wins.
```toml
[sync]
targets = ["~/.claude/skills", "~/.agents/skills"]  # optional; these are the defaults

[[layer]]
name = "im-stack"
path = "~/src/im-stack"

[[layer]]
name = "team"
path = "~/src/team-skills"        # its own .agents/skills/ and adapters/
exclude_skills = ["not-for-me"]   # optional; `skills = [...]` keeps only the ones listed

[tidy]                            # optional; what `tidy` looks at (it has no default paths)
scan = ["~/worktrees", "~/scratch"]  # each entry is a candidate; a folder of checkouts is a group
repos = ["~/src/*"]               # linked worktrees of these repositories are candidates too
min_age_days = 1                  # anything active more recently is left alone
artifact_days = 14                # build output (target, node_modules, ...) idle this long is reclaimable
backup_dir = "~/backup"           # where unpushed or uncommitted work should be copied first
```
Each layer's `adapters/*.toml` tells `resolve` how a repository is verified and landed. An adapter
matches on the origin URL or the repository root path; when several match, the last one wins.
```toml
[adapter]
name = "my-service"
default_branch = "main"
push_policy = "pr-only"
verify = ["make lint", "make test"]
worktree_root = "~/worktrees"           # optional
domain_skills = ["deploy-notes"]        # optional; listed by resolve
notes = "integration tests need docker" # optional

[match]
remote_regex = "github[.]com[:/]you/my-service"  # origin URL, or
path_regex = "/my-service$"                      # repository root path
```

## Commands
```bash
im-stack sync                  # validate and symlink layered skills into ~/.claude/skills and ~/.agents/skills
im-stack resolve [--cwd DIR]   # resolve active repo adapter (verify gate, branch, push policy)
im-stack check [--public-guard] [--self-contained]
                               # validate skills, adapters and gate scripts; --public-guard: forbidden terms;
                               # --self-contained: every file/script/playbook/skill/§ the docs name exists here
im-stack audit [--days 60]     # generate anonymized telemetry digest (max 2 proposals)
im-stack own DIR --purpose TEXT [--days 7]
                               # mark a worktree or scratch dir as in use by this agent session
im-stack tidy [--scan DIR] [--repos GLOB] [--json]
                               # report what sessions left behind and what one rule table would do
                               # with it: keep, backup, remove, remove-worktree, reclaim, review,
                               # stale-record. It changes nothing.
```

## License
MIT (`LICENSE`). Credits and licenses for the parts that come from other projects: `THIRD_PARTY_NOTICES.md`.

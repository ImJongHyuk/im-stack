# im-stack

Portable, agent-agnostic engineering harness kernel for Claude Code, Codex, OpenCode, Gemini CLI, and Orca.

## Design
- **Kernel-only**: generic engineering workflows (`im-on`, `im-lost`, `verify`, `code-review`, `delegate`, `diagnose`) and deterministic gates (`review-receipt.py`, `decision-log.sh`). Zero company or private repository identifiers belong here.
- **Layered composition (`layers.toml`)**: stack team domain packs and private overlays on top of `im-stack` without polluting target repositories.
- **One short always-on text (each layer's `always.md`)**: how to judge, when to ask, how to report. `sync` joins the layers and links the result to the instruction file Claude Code, Codex, OpenCode and Gemini CLI already read in every session, so a correction made once reaches all of them. Everything else loads on demand.
- **Repo adapters (each layer's `adapters/*.toml`)**: resolve each repository's real verification gate, target branch, and push policy dynamically via `im-stack resolve`.
- **Skill counts (`im-stack audit`)**: how often each skill was opened, from Claude Code's and OpenCode's logs on this machine, and since when it could have been counted. Claude Code deletes its logs after 30 days by default, and a new skill has had no time to be used, so read a 0 together with that date.

## Install
**Claude Code only, one step** (the skills, the always-on text and the commands; the commands need [uv](https://docs.astral.sh/uv/)):
```bash
claude plugin marketplace add ImJongHyuk/im-stack
claude plugin install im-stack@im-stack
```
Update: `claude plugin marketplace update im-stack && claude plugin update im-stack@im-stack`, or turn on
auto-update for this marketplace on the /plugin screen. Use either this or `sync` below, not both, or every
session reads the text twice.

**Every tool, with your own layers.** Needs [uv](https://docs.astral.sh/uv/), git >= 2.31 and bash; nothing else. `bin/im-stack` and
`gates/review-receipt.py` are standard-library Python scripts with a PEP 723 header
(`requires-python >= 3.13`, no dependencies) and the shebang `#!/usr/bin/env -S uv run --script`:
uv downloads a Python on first run if the machine has none that is new enough. No pip, no venv.
```bash
git clone https://github.com/ImJongHyuk/im-stack ~/src/im-stack   # any folder will do
~/src/im-stack/bin/im-stack sync   # links the skills and the always-on text, plus the commands into ~/.local/bin
```
Skills call the gates by name, so keep `~/.local/bin` on `PATH`. Where `env -S` is unavailable,
call `uv run --script bin/im-stack <command>` instead.
Update: `git -C ~/src/im-stack pull && im-stack sync`. Remove: `im-stack sync --remove` takes out the links it made
and nothing else.

In Claude Code a personal skill hides the built-in one, and a repository's own one, of the same name. A repository's
own one still counts: the skill that hides it says to read it first and to follow it where the two differ. The built-in
`/verify` and `/code-review` are replaced; to keep those, set `exclude_skills = ["verify", "code-review"]` on the
im-stack layer (see Configuration). The plugin hides nothing.

Tests: `uv run --no-project --python 3.13 python -m unittest discover -s tests -v` (every pull request runs them on Linux and macOS)

## First use
Open a new session. The always-on text is read by itself (in Claude Code the /context command lists it). For anything beyond a
small edit start with the `im-on` skill: `/im-on <task>` in Claude Code (`/im-stack:im-on <task>` as a plugin),
`$im-on <task>` in Codex; in other tools ask for it by name.

## Configuration
With no config, `sync` installs this repository's skills alone. To stack layers, write
`$XDG_CONFIG_HOME/im-stack/layers.toml` (default `~/.config/im-stack/layers.toml`). Layers are read
in order; on a skill name clash the later layer wins.
```toml
[sync]
targets = ["~/.claude/skills", "~/.agents/skills"]  # optional; these are the defaults
always_targets = [                                  # optional; the default is these, for the tools you have
  "~/.claude/rules/im-stack.md", "~/.codex/AGENTS.md", "~/.config/opencode/AGENTS.md", "~/.gemini/GEMINI.md",
]

[[layer]]
name = "im-stack"
path = "~/src/im-stack"           # where you cloned this; if a layer's folder is missing or empty, sync stops and changes nothing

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
A layer is a folder with any of `.agents/skills/`, `adapters/*.toml`, `always.md` and `private-terms.txt` (names
`check --public-guard` must not find, one per line). Keep your own outside this clone, for example in
`~/.config/im-stack/mine`, as the last layer. `sync` never replaces a file or link you made: if you already have a
`~/.codex/AGENTS.md`, it says so and leaves it; move its text into your layer's `always.md`, delete the file, sync again.

Each layer's `adapters/*.toml` tells `resolve` how a repository is verified and landed. An adapter
matches on the origin URL or the repository root path; when several match, the last one wins and `resolve` names them all.
```toml
[adapter]
name = "my-service"
default_branch = "main"
push_policy = "pr-only"                 # free text; the agent reads it
verify = ["make lint", "make test"]
worktree_root = "~/worktrees"           # optional
domain_skills = ["deploy-notes"]        # optional; listed by resolve
notes = "integration tests need docker" # optional

[match]
remote_regex = "github[.]com[:/]you/my-service([.]git)?$"  # origin URL; without the end it also matches my-service-web
path_regex = "/my-service$"                                # or the repository root path
```

## Commands
```bash
im-stack sync [--dry-run] [--remove]
                               # link every layer's skills into ~/.claude/skills and ~/.agents/skills, and the joined
                               # always.md for every tool; names mistakes in a skill, keeps files and links you made
im-stack resolve [--cwd DIR]   # resolve active repo adapter (verify gate, branch, push policy)
im-stack check [--public-guard] [--self-contained]
                               # validate skills, adapters and gate scripts; --public-guard: no private network
                               # address and none of the names in a layer's private-terms.txt;
                               # --self-contained: every file/script/playbook/skill/§ the docs name exists here
im-stack audit [--days 60]     # how often each skill was opened, from the local logs
im-stack own DIR --purpose TEXT [--days 7]
                               # mark a worktree, a scratch dir or a folder of them as in use by this agent session
im-stack tidy [--scan DIR] [--repos GLOB] [--json]
                               # report what sessions left behind and what one rule table would do
                               # with it: keep, backup, remove, remove-worktree, reclaim, review,
                               # stale-record. It changes nothing.
```

## License
MIT (`LICENSE`). Credits and licenses for the parts that come from other projects: `THIRD_PARTY_NOTICES.md`.

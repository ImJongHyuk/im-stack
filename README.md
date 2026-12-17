# im-stack

Portable, agent-agnostic engineering harness kernel for Claude Code, Codex, OpenCode, Gemini CLI, and Orca.

## Design
- **Kernel-only**: generic engineering workflows (`im-on`, `im-lost`, `verify`, `code-review`, `delegate`, `diagnose`) and deterministic gates (`review-receipt.py`, `decision-log.sh`). Zero company or private repository identifiers belong here.
- **Layered composition (`layers.toml`)**: stack team domain packs and private overlays on top of `im-stack` without polluting target repositories.
- **Repo adapters (`adapters/*.toml`)**: resolve each repository's real verification gate, target branch, and push policy dynamically via `im-stack resolve`.
- **Guarded self-improvement (`im-stack audit`)**: anonymized passive telemetry, environment-noise filtering, `critical-rare` pruning exemption, and a strict cap of at most 2 weekly recommendations.

## Commands
```bash
im-stack sync                  # validate and symlink layered skills into ~/.claude/skills and ~/.agents/skills
im-stack resolve [--cwd DIR]   # resolve active repo adapter (verify gate, branch, push policy)
im-stack check [--public-guard] # validate agentskills.io compliance and public-safety boundary
im-stack audit [--days 60]     # generate anonymized telemetry digest (max 2 proposals)
```

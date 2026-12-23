---
name: im-lost
description: >
  Quickly route an unclear task to the right `im-on` playbook, repo adapter,
  or verification gate without starting edits.
license: MIT
metadata:
  author: im-stack
  version: "2.0.1"
  tier: core
---

# /im-lost — Fast Task Router

If this repository has its own `im-lost` skill (`.agents/skills/im-lost/` or `.claude/skills/im-lost/`), read that first and
follow it where the two differ: a personal copy like this one hides it.

1. Do not edit files or start implementation.
2. Run `im-stack resolve` if inside a repository to identify its active adapter,
   verification gate, and push policy.
3. Map the request in at most 5 lines:
   - defect -> `/im-on bug-fix`
   - new behavior -> `/im-on feature`
   - read-only diagnosis -> `/im-on investigation` or `diagnose`
   - diff/PR review -> `/im-on review` + `code-review`
   - merge/land -> `/im-on ship` + `verify`
   - parallel workers -> `/im-on orchestrate` + `delegate`
   - recurring friction/failures -> `/im-on reflect`
   - open-ended -> `/im-on figure-it-out`
4. Hand back one concrete next prompt ready to run.

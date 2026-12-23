# Playbook: orchestrate

1. Decompose the goal into independent units with strictly disjoint writable paths (one writer per artifact).
2. Prepare a brief per worker: the `delegate` preamble first, then a concise task packet (outcome, owned paths, base SHA, verification command, report shape).
3. Launch bounded workers (`delegate` skill — Orca `orchestration worker-start` or subagents; default cap <= 3 concurrent).
4. Read structured worker transcripts (`worker-read --source transcript`) and verify each worker's evidence at its head SHA.
5. Integrate once, run the unified verification gate on the integrated tree, and remove the worktrees that are done.

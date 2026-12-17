# Playbook: reflect

1. Gather objective session evidence (failed commands, retries, review findings, or `im-stack audit` output).
2. Filter out environment/network/quota noise so only reproducible workflow or code defects remain.
3. Pick the highest-leverage structural fix: deterministic linter/gate first, executable test second, skill/doc edit last.
4. Verify any proposed guard by mutation (smallest violation turns it red) and check regression against clean cases.
5. Append one immutable row to the decision log (`decision-log.sh`) and keep prose budgets bounded.

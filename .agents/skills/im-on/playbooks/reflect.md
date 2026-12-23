# Playbook: reflect

1. Gather objective session evidence (failed commands, retries, review findings, or `im-stack audit` output).
2. Filter out environment/network/quota noise so only reproducible workflow or code defects remain.
3. Pick the highest rung that works: make the mistake impossible, a type or parser that refuses it, a gate, a test, and prose last.
4. Verify any proposed guard by mutation (smallest violation turns it red) and check regression against clean cases.
5. If the repository keeps a decision log, append one row to it (`decision-log.sh`); otherwise the commit message is the record.

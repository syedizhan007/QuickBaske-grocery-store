# Tasks: Support chat agent and logs

- Plan: specs/02-agent-logs/plan.md

> Write failing tests before feature code. Budget 30 minutes or less per task.

- [x] 1. **Write logs acceptance tests** (L1–L4, L7–L8, 25 min). Files: `tests/test_logs.py`. Done when all matching criteria have offline tests with temporary files.
- [x] 2. **Write agent and terminal acceptance tests and record red run** (R24–R29, L5–L6, 30 min). Files: `tests/test_agent.py`. Done when all criteria are named in tests and the failing run is recorded before feature code.
- [x] 3. **Implement the log contract** (L1–L4, L7, 25 min). Files: `copilot/logs.py`. Done when event shape, recursive masking and counters pass.
- [x] 4. **Build agent, policy and tool wiring** (R24–R29, L5–L6, 30 min). Files: `copilot/agent.py`. Done when tool, history, exception, logging and refund-interrupt checks pass.
- [ ] 5. **Build terminal commands** (R26–R29, L6–L8, 30 min). Files: `copilot/cli.py`. Done when streaming progress, fresh threads, approval decisions and log commands pass offline.
- [ ] 6. **Run the Part 7 terminal demo** (R24–R27, L1–L8, 25 min). Files: terminal and local log. Done when five required messages, log summary, five log lines and the synthetic phone check are recorded.
- [ ] 7. **Verify and prepare PR** (R24–R29, L1–L8, 20 min). Files: spec, plan, tasks and tests. Done when the full suite is green, the spec is marked Done for review and the PR includes evidence and any demo gaps.

After the feature PR is merged, pull main and rerun the full suite.

The offline red run stopped at collection because the new agent and log modules
had not been implemented. The Feature 1 baseline passed 73 cases.

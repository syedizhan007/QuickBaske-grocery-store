# Tasks: Help center knowledge base

- Plan: specs/04-knowledge-base/plan.md

- [ ] 1 (K1–K8): Write offline acceptance tests. | Files: tests/test_knowledge.py | Done when tests fail before implementation.
- [ ] 2 (K1–K2): Load pages and split sections with metadata. | Files: copilot/knowledge.py | Done when page and splitting tests pass.
- [ ] 3 (K3–K5): Build and replace the collection. | Files: copilot/knowledge.py | Done when repeat rebuild and point count tests pass.
- [ ] 4 (K6–K8): Implement ranked search and failures. | Files: copilot/knowledge.py | Done when search tests pass.
- [ ] 5 (K5): Add rebuild-index command. | Files: copilot/cli.py | Done when command prints counts and closes client.
- [ ] 6 (K1–K8): Run full offline tests and live local Qdrant checks, record results. | Files: this checklist | Done when checks and limits are documented.

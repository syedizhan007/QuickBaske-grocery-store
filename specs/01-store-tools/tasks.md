# Tasks: Store tools and privacy

- Plan: specs/01-store-tools/plan.md

> Each task is 30 minutes or less. Complete and commit the test tasks before writing feature code. Tick a task only when its check passes.

- [x] 1. **Add order and privacy tests** (R1–R5, 25 min). Files: `tests/test_store.py`. Done when: R1-a through R5-c are represented, including note masking, all documented formats and unaffected text.
- [x] 2. **Add catalog and initial refund tests** (R6–R10, 25 min). Files: `tests/test_store.py`. Done when: R6-a through R10-a are represented, including the five-result boundary and matrix cases.
- [x] 3. **Add date, amount and refund record tests** (R11–R14, 25 min). Files: `tests/test_store.py`. Done when: R11-a through R14-b are represented, including direct issue refusals and next-ID checks.
- [x] 4. **Add ticket and store isolation tests, run the red suite** (R15–R18, 25 min). Files: `tests/test_store.py`. Done when: All criteria are mapped, the new tests fail because Feature 1 is missing, and the red tests are committed.
- [x] 5. **Build free-text redaction** (R4–R5, 25 min). Files: `copilot/safety.py`. Done when: Direct masking cases in R5 pass, including unchanged IDs and prices.
- [x] 6. **Build normalization and order lookup** (R1–R5, R18, 30 min). Files: `copilot/store.py`. Done when: Orders are read from fixtures, complete lookups are returned, and R1–R4 order cases pass.
- [x] 7. **Build product search** (R6, 15 min). Files: `copilot/store.py`. Done when: Name and SKU searches return the contract fields, respect the cap, and pass R6.
- [x] 8. **Build read-only refund eligibility** (R7–R13, 30 min). Files: `copilot/store.py`. Done when: Eligibility, reasons, dates and amount checks pass. Checking alone adds no record.
- [x] 9. **Build refund issue and listing** (R12–R14, R18, 25 min). Files: `copilot/store.py`. Done when: Issue reuses the validation, duplicate and refused requests leave records intact, and successful IDs are sequential.
- [x] 10. **Build ticket creation and listing** (R15–R18, 25 min). Files: `copilot/store.py`. Done when: Ticket checks, ID sequence and independent-store tests pass.
- [x] 11. **Run six manual checks** (R1–R5, R7–R12, 15 min). Files: Terminal and answer sheet. Done when: `qb1001` shows delivered, Rs 3,020 and masked phone. `QB-1018` has a redacted note. Kettle day 7 is eligible for Rs 6,500. Washing powder day 8 and tomatoes day 2 are refused. The sample phone text is redacted. Record actual outputs.
- [ ] 12. **Verify and prepare for review** (R1–R18, 25 min). Files: Spec, plan, tasks, tests and PR. Done when: All tests are green, docs agree with the code, spec is marked Done for the feature PR, and the PR records test and manual evidence.

Run the relevant tests after each implementation task, then commit its tick and code together. After merging, pull `main` and run the full suite again.

The red run of `uv run --offline --locked pytest` stopped during collection of
`tests/test_store.py` because `copilot.safety` has not been implemented yet.
All five existing setup tests pass when run on their own.

Manual checks on the store date, December 21, 2026:

1. `qb1001` returned `QB-1001`, delivered, Rs 3,020 and `0300-*****67`.
2. `QB-1018` returned the delivery note with `[PHONE]` in place of the full number.
3. `QB-1003` / `E-401` was eligible for Rs 6,500.
4. `QB-1004` / `H-301` was refused as outside the refund window, amount Rs 0.
5. `QB-1002` / `F-104` was refused as outside the refund window, amount Rs 0.
6. The sample phone text returned `Call [PHONE]`.

The full offline run passed 73 cases, including 68 store cases and 5 setup
cases. A separate concurrent check recorded one refund across eight requests
for the same item line.

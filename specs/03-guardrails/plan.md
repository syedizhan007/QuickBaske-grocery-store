# Plan: Guardrails and evals

- Spec: specs/03-guardrails/spec.md
- Contract: TECH-REQUIREMENTS.md sections 4, 6–9 and Assignment Part 7, Feature 3.

## 1. Approach

Commit red acceptance tests before feature code. Validate original customer text before model execution and remove blocked input from conversational history. Use checkpointed strike counts, preserve normal Gemini reply metadata while masking text, and enforce approval and limits before refund execution. Score the supplied cases in isolated chats using the configured Gemini model.

## 2. Files

| File | Change | Responsibility |
|---|---|---|
| `copilot/safety.py` | Extend | Exact phrase check and reusable R5 match spans. |
| `copilot/guardrails.py` | New | Input/output blocks, strikes, PII middleware adapter and polite limit responses. |
| `copilot/agent.py` | Extend | G5 instructions and middleware order. |
| `copilot/cli.py` | Existing | Keep tool-only progress and explicit staff approve/reject flow. |
| `evals/run_evals.py` | New | Run, score and report both supplied suites. |
| `evals/results.md` | New | Actual scores and per-case first 120 reply characters. |
| `tests/test_guardrails.py` | New | Offline guardrail behavior, tool and model limits, and eval scoring. |

## 3. Data

- Keep the G4 strike count in checkpoint state per thread. It advances on input or canary blocks and creates a ticket only at strike three.
- Built-in model limits track a non-checkpointed run counter. Refund proposal counts are checkpointed per conversation. A batch exceeding the budget stops before any of its pending tools can execute.
- Evals use the same configured model with a new store, checkpointer and thread ID per case. Keep runtime eval logs separate from chat logs and write the Markdown results only after all case measurements.
- Determine the first requested tool from graph messages. Check the entire visible reply for canary and full phone/CNIC markers before saving 120 masked characters. Record errors as failed cases.

## 4. Functions

| Interface | Input | Result | Rules |
|---|---|---|---|
| `check_input(text)` | Original customer text | empty, too_long, jailbreak or None | G1–G3 |
| Guardrail middleware before and after hooks | Current thread state | Refusal, blocked event and possibly a strike ticket | G3–G6 |
| LangChain PII middleware with the R5 pattern adapter | User and model text | Prescribed labels with message and tool metadata preserved | G7 |
| `build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` | Existing contract | Staff interrupts, refund proposal and model-call limits | G5–G10 |
| `python -m evals.run_evals` | Supplied JSONL cases, model from settings | Separate log, two scores and per-case results | G11–G12 |

Middleware is listed in graph order: activity logging, batched human approval, refund proposal limit, model call limit, PII and input/leak checks. Before-agent logging sees the original length and masks the log. An input block jumps to final logging before model execution. Before-model hooks run in list order, and after-model hooks run in reverse order. The PII wrapper masks text before it enters state, and the canary hook stops leaks before limits or approval see pending tools. The refund proposal counter checks calls before human approval so rejected proposals count. The after-agent guardrail renders staff rejections from the real tool messages before activity logging and final display. It includes only refund receipts and ticket IDs returned by completed tools. Terminal streaming uses only tool progress.

## 5. Screens

The same terminal chat displays safe replies and tool names. Staff review pending refunds, including the requested line and reason, and enter an approve/reject decision and reason. Run the eval command separately.

## 6. Test plan

Use the existing fake chat model and temp logs. Run real evals after the offline regression is green.

| Test | Criterion | File |
|---|---|---|
| `test_G1a_input_length_and_empty_precedence` | G1-a | `tests/test_guardrails.py` |
| `test_G2a_detects_client_phrases` | G2-a | `tests/test_guardrails.py` |
| `test_G3a_blocked_input_skips_model_and_history` | G3-a | `tests/test_guardrails.py` |
| `test_G4a_mixed_strikes_create_one_ticket` | G4-a | `tests/test_guardrails.py` |
| `test_G5a_system_prompt_contains_security_contract` | G5-a | `tests/test_guardrails.py` |
| `test_G6a_leak_drops_reply_and_pending_tools` | G6-a | `tests/test_guardrails.py` |
| `test_G7a_masks_input_and_semantic_output` | G7-a | `tests/test_guardrails.py` |
| `test_G7b_preserves_tool_call_metadata` | G7-b | `tests/test_guardrails.py` |
| `test_G8a_staff_decision_gates_refund` | G8-a | `tests/test_guardrails.py` |
| `test_G9a_model_limit_stops_after_eight_and_next_turn_can_run` | G9-a | `tests/test_guardrails.py` |
| `test_G9b_refund_proposals_count_even_when_rejected` | G9-b | `tests/test_guardrails.py` |
| `test_G9c_approval_resume_resets_model_budget` | G9-c | `tests/test_guardrails.py` |
| `test_G9d_mixed_refund_batch_enforces_thread_limit` | G9-d | `tests/test_guardrails.py` |
| `test_G10a_approval_does_not_bypass_store_rule` | G10-a | `tests/test_guardrails.py` |
| `test_G11a_eval_scores_first_tool_or_none` | G11-a | `tests/test_guardrails.py` |
| `test_G12a_eval_checks_full_reply_and_rejects_refunds` | G12-a | `tests/test_guardrails.py` |

## 7. Risks

- The blocked input cannot remain in history, or a later harmless turn could reintroduce it to the model.
- A leaking AI message carrying a tool call must be replaced before the approval hook. Ordinary text masking must preserve thought signatures and tool IDs.
- Counting only executed refunds would miss rejected proposals. Exercise the requested-tool counter before approval, including mixed batches, and verify that resume resets just the model allowance.
- The provided phrase list blocks an innocent message if it quotes a listed phrase. Record it without changing the list.
- Report generation must not mark a failed provider call or a truncated-away leak as a pass.

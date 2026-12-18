# Plan: Support chat agent and logs

- Spec: specs/02-agent-logs/spec.md
- Contract: TECH-REQUIREMENTS.md sections 4–8 and Assignment Part 7, Feature 2.

## 1. Approach

Run offline acceptance tests against the public contract before adding feature code. Build the JSONL writer and summary, wire typed store tools into a LangChain agent with an in-memory checkpointer, then add terminal commands. Keep refund approval on the same checkpointed chat, with the decision captured by the terminal. Stream only tool names as progress and print the latest completed reply after the run ends.

## 2. Files

| File | Change | Responsibility |
|---|---|---|
| `copilot/logs.py` | New | Write/redact JSONL, summarize contract events and read recent lines for the terminal. |
| `copilot/agent.py` | New | Typed tool wrappers, policy prompt, checkpointed agent, refund interrupt and event/progress hooks. |
| `copilot/cli.py` | New | Chat, thread reset, exit, interrupt decisions, log summary and recent lines. |
| `tests/test_agent.py`, `tests/test_logs.py` | New | Offline acceptance tests with the existing fake model and temporary log paths. |
| `copilot/store.py`, `copilot/safety.py`, `copilot/config.py` | Reuse | Store rules, PII masking and configurable model creation. |
| `data/policies.md` | Read-only | Store policy text embedded in the prompt. |

## 3. Data

- Use LangGraph checkpoints keyed by a fresh UUID per chat. The terminal keeps one store instance while starting new conversation threads.
- Use JSONL objects with ISO time, level, event, and thread_id for chats. Follow section 6 for event-specific fields.
- Mask recursively before writing truncated excerpts. Keep the original incoming character count. Treat a refused eligibility check as a completed lookup. A rejected store operation or a runtime tool exception is a failed tool outcome.
- An approval interrupt carries the proposed refund arguments. Route an explicit staff decision back to that interrupt. An approve decision goes to the graph, with the reason recorded in the log. A rejection also sends a masked reason to the model.

## 4. Functions

| Interface | Input | Output or effect | Rules |
|---|---|---|---|
| `build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` | Injected chat model, store, optional checkpointer and log destination | LangChain `create_agent` graph with five tools and default in-memory checkpointing | R24–R29, L3, L5 |
| `TOOL_NAMES` | List in contract order | `get_order`, `find_products`, `check_refund`, `issue_refund`, `create_ticket` | R24 |
| `get_order(order_id: str)` | Order ID | Masked order JSON or `not found` | R24–R25 |
| `find_products(query: str)` | Partial name or SKU | Product result JSON | R24–R25 |
| `check_refund(order_id: str, sku: str, reason: str)` | Order line and reason | Eligibility JSON | R24–R25 |
| `issue_refund(order_id: str, sku: str, reason: str)` | Staff-approved order line and reason | Refund outcome JSON | R24, L6 |
| `create_ticket(summary: str, category: str, priority: str, order_id: str or None = None)` | Ticket details | Ticket outcome JSON | R24–R25 |
| `log_event(path, event, level="INFO", **fields)` | Path, event name, level and event fields | Appends a masked JSON line and returns it as a dict | L1–L6 |
| `summarize_logs(path)` | Log path | Exact eight counters in the contract | L7 |
| `python -m copilot.cli chat`, `logs`, `logs --last 20` | Terminal commands | Chat session or readable logs | R26–R29, L6–L8 |

Use custom logging middleware before the agent, around model/tool execution, and after the agent. Follow it with built-in human-in-the-loop middleware for issue_refund so the action interrupts before the tool executes. On resume, reuse the thread ID. Obtain the final state from the checkpoint and print the completed sanitized text. The progress stream exposes only recognized tool names. Feature 3 will add its own protection hooks.

## 5. Screens

- Chat prompts staff for one customer message and shows which tools run. The staff commands new and exit start a fresh chat and close the program.
- Pending refunds show masked action details and require staff to choose approve/reject and enter a reason.
- Logs shows totals, or up to the requested number of recent events, in chronological order.

## 6. Test plan

Use `uv run --offline --locked pytest`. The fake model returns scripted text and tool calls. Tests pass temporary paths to logs and never call Gemini.

| Test name | Criterion | File |
|---|---|---|
| `test_R24a_tool_contract` | R24-a | `tests/test_agent.py` |
| `test_R25a_policy_and_behavior_in_prompt` | R25-a | `tests/test_agent.py` |
| `test_R26a_history_is_isolated_by_thread` | R26-a | `tests/test_agent.py` |
| `test_R27a_cli_shows_tool_progress_and_handles_new_exit` | R27-a | `tests/test_agent.py` |
| `test_R28a_tool_exception_keeps_chat_running` | R28-a | `tests/test_agent.py` |
| `test_R29a_model_is_injected_and_logs_command_needs_no_model` | R29-a | `tests/test_agent.py` |
| `test_L1a_events_are_appended_as_json_lines` | L1-a | `tests/test_logs.py` |
| `test_L2a_log_has_time_level_event_and_thread` | L2-a | `tests/test_logs.py` |
| `test_L3a_log_records_each_contract_event` | L3-a | `tests/test_logs.py` |
| `test_L4a_recursively_masks_and_bounds_log_text` | L4-a | `tests/test_logs.py` |
| `test_L5a_tool_log_contains_masked_args_outcome_and_time` | L5-a | `tests/test_agent.py` |
| `test_L6a_cli_records_staff_refund_decisions` | L6-a | `tests/test_agent.py` |
| `test_L7a_summarize_counts_and_missing_file` | L7-a | `tests/test_logs.py` |
| `test_L8a_cli_prints_summary_and_selected_recent_events` | L8-a | `tests/test_logs.py` |

## 7. Risks

- A resumed refund shares the pending chat state. Test that a staff decision creates no duplicate incoming or outgoing message logs.
- A tool may fail with sensitive details. Use a safe message for the model and redact error details in the log.
- A model step may include partial text beside a tool call. Progress prints tool names only, then terminal output reads the final state.
- Appending mixed events from parallel tools needs one complete JSON object per line.
- Test message history separately from store records so a fresh chat cannot accidentally allow a duplicate refund.

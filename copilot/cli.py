"""Terminal chat and log commands for QuickBasket support staff."""

import argparse
import json
import os
from collections import deque
from pathlib import Path
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from copilot.agent import TOOL_NAMES, build_agent
from copilot.config import get_embeddings, get_model, get_vector_client
from copilot.knowledge import build_index
from copilot.logs import log_event, read_log_events, redact_text, summarize_logs
from copilot.store import Store
from copilot.tickets import TicketDesk, approve_refund_ticket, reject_refund_ticket


LOG_PATH = Path("logs/copilot.jsonl")


def _refund_decisions(actions: list[dict], thread_id: str) -> list[dict[str, str]]:
    decisions = []
    for action in actions:
        tool = action["name"]
        details = redact_text(json.dumps(action["args"], ensure_ascii=False))
        print(f"Staff review for {tool}: {details}")

        decision = input("Staff decision [approve/reject]: ").strip().lower()
        while decision not in ("approve", "reject"):
            decision = input("Enter approve or reject: ").strip().lower()

        reason = input("Reason: ").strip()
        while not reason:
            reason = input("Enter a reason: ").strip()

        log_event(LOG_PATH, "approval", thread_id=thread_id, tool=tool, decision=decision, reason=reason)
        if decision == "reject":
            decisions.append({"type": "reject", "message": redact_text(reason)})
        else:
            decisions.append({"type": "approve"})
    return decisions


def _run_turn(agent: CompiledStateGraph, text: str, thread_id: str) -> None:
    config: RunnableConfig = {"configurable": {"thread_id": thread_id}}
    payload: dict | Command = {"messages": [HumanMessage(content=text)]}
    while True:
        for event in agent.stream(payload, config=config, stream_mode="custom", version="v2"):
            name = event["data"].get("tool")
            if name in TOOL_NAMES:
                print(f"...using {name}", flush=True)

        state = agent.get_state(config)
        if not state.interrupts:
            break
        reviews = state.interrupts[0].value["action_requests"]
        payload = Command(resume={"decisions": _refund_decisions(reviews, thread_id)})

    message = state.values["messages"][-1]
    if isinstance(message, AIMessage):
        print(f"Copilot: {redact_text(message.text)}")


def _chat() -> None:
    model = get_model()
    db_path = os.getenv('DB_PATH', '').strip()
    store = Store(db_path=db_path) if db_path else Store()
    agent = build_agent(model, store, log_path=LOG_PATH)
    thread_id = str(uuid4())
    print("QuickBasket support chat. Type new for a fresh chat or exit to stop.")
    try:
        while True:
            text = input("Customer: ")
            command = text.strip().casefold()
            if command == "exit":
                return
            if command == "new":
                thread_id = str(uuid4())
                print("Started a new chat.")
                continue

            try:
                _run_turn(agent, text, thread_id)
            except (EOFError, KeyboardInterrupt):
                raise
            except Exception:
                print("Copilot: Sorry, the chat could not complete. Starting a fresh chat.")
                thread_id = str(uuid4())
    except (EOFError, KeyboardInterrupt):
        print()


def _show_logs(last: int | None) -> None:
    if last is None:
        for name, count in summarize_logs(LOG_PATH).items():
            print(f"{name}: {count}")
        return

    recent = deque(read_log_events(LOG_PATH), maxlen=last)
    if not recent:
        print("No log events.")
    for record in recent:
        time = record.pop("time", "")
        level = record.pop("level", "")
        event = record.pop("event", "")
        thread = record.pop("thread_id", None)
        thread_label = f" [{thread}]" if thread else ""
        fields = json.dumps(record, ensure_ascii=False)
        print(f"{time} {level} {event}{thread_label} {fields}")


def _staff(options) -> None:
    """Perform a staff desk action against the configured persistent database."""
    from dotenv import load_dotenv
    load_dotenv()
    path = os.getenv('DB_PATH', 'db/quickbasket.db')
    desk = TicketDesk(path)
    try:
        action = options.staff_command
        if action == 'tickets':
            result = desk.open_tickets()
        elif action == 'ticket':
            result = desk.get(options.ticket_id) or {'ok': False, 'error': 'Ticket not found.'}
        else:
            row = desk.get(options.ticket_id)
            if action == 'reply': result = desk.reply(options.ticket_id, options.text)
            elif action == 'status': result = desk.set_status(options.ticket_id, options.status)
            elif action == 'approve': result = approve_refund_ticket(desk, Store(db_path=path), options.ticket_id)
            else: result = reject_refund_ticket(desk, options.ticket_id, options.reason)
            if result.get('ok') and row:
                log_event(LOG_PATH, 'ticket_updated', customer_id=row['customer_id'], ticket_id=options.ticket_id, status=desk.get(options.ticket_id)['status'])
                if action == 'approve':
                    log_event(LOG_PATH, 'refund_paid', customer_id=row['customer_id'], refund_id=result['refund_id'], amount=result['amount'])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        desk.close()


def main(argv: list[str] | None = None) -> None:
    """Dispatch the command chosen by the staff member."""
    parser = argparse.ArgumentParser(description="QuickBasket Support Copilot")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("chat", help="Start a staff chat")
    commands.add_parser("rebuild-index", help="Rebuild the help center index")
    staff = commands.add_parser('staff', help='Manage customer tickets')
    staff_commands = staff.add_subparsers(dest='staff_command', required=True)
    staff_commands.add_parser('tickets', help='List open tickets')
    for action in ('ticket', 'reply', 'status', 'approve', 'reject'):
        command = staff_commands.add_parser(action)
        command.add_argument('ticket_id')
        if action == 'reply': command.add_argument('text')
        if action == 'status': command.add_argument('status')
        if action == 'reject': command.add_argument('reason')
    logs = commands.add_parser("logs", help="Show activity counts or recent events")
    logs.add_argument("--last", type=int, metavar="N", help="Show the last N events")
    options = parser.parse_args(argv)

    if options.command == "chat":
        _chat()
    elif options.command == "rebuild-index":
        client = get_vector_client()
        try:
            counts = build_index(client, get_embeddings(), collection=os.getenv("QDRANT_COLLECTION", "quickbasket_help"))
            print(f"Pages: {counts['pages']}; chunks: {counts['chunks']}")
        finally:
            client.close()
    elif options.command == 'staff':
        _staff(options)
    else:
        if options.last is not None and options.last < 1:
            logs.error("--last must be a positive integer")
        _show_logs(options.last)


if __name__ == "__main__":
    main()

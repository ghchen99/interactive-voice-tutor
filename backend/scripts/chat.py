"""Chat with the local LangGraph dev server from the terminal.

Start the server first with `langgraph dev`, then run:
    python scripts/chat.py
"""

from __future__ import annotations

import argparse

from langgraph_sdk import get_sync_client


def message_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    return str(content)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:2024")
    parser.add_argument("--assistant", default="agent")
    args = parser.parse_args()

    client = get_sync_client(url=args.url)
    thread_id = client.threads.create()["thread_id"]
    print(f"Thread {thread_id}. Type 'exit' to quit.\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if user_input.lower() in {"exit", "quit"}:
            break
        if not user_input:
            continue

        state = client.runs.wait(
            thread_id,
            args.assistant,
            input={"messages": [{"role": "user", "content": user_input}]},
        )
        print(f"Tutor: {message_text(state['messages'][-1]['content'])}\n")


if __name__ == "__main__":
    main()

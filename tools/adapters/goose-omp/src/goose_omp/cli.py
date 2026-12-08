"""`goose-omp`: the MCP server, goose's hook entry point, and the harness-only
calls a person runs (forget, export, import)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from goose_omp.server import CAPABILITIES, serve_stdio
from goose_omp.store import FORGET_REASONS, PROTOCOL_VERSION, Store, default_store_path, mint_rev, now_iso

OBSERVE_MIN_CHARS = 12


def observe(store: Store, event: dict) -> dict | None:
    """RUNTIME 4.6 `observe`, run from goose's UserPromptSubmit hook: keeps
    what the user typed, skipping slash commands, small talk and repeats."""
    if event.get("event") != "UserPromptSubmit":
        return None
    text = (event.get("message") or "").strip()
    if len(text) < OBSERVE_MIN_CHARS or text.startswith("/"):
        return None
    if any(m["body"] == text for m in store.current()):
        return None
    request = {"body": text, "tags": ["observed", "user_turn"], "session_id": event.get("session_id")}
    response = store.remember(request, author={"id": "user", "kind": "human"})
    return response


def import_goose_memories(store: Store, directory: Path, scope: str) -> list[dict]:
    """goose's built-in memory: one `<category>.txt` per category, entries
    separated by a blank line, an optional `# tag tag` first line. The files
    don't say who wrote an entry, so no provenance is invented (SPEC 3.1)."""
    receipt = []
    held = {(m.get("path"), m["body"]) for m in store.revisions}
    for path in sorted(directory.glob("*.txt")):
        category = path.stem
        modified = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        for entry in path.read_text(encoding="utf-8").split("\n\n"):
            lines = entry.strip().splitlines()
            if not lines:
                continue
            tags = lines[0][1:].split() if lines[0].startswith("#") else []
            body = "\n".join(lines[1:] if tags else lines).strip()
            memory_path = f"goose/{scope}/{category}.txt"
            if not body or (memory_path, body) in held:
                continue
            identifier = str(uuid.uuid4())
            store.append_memory(
                {
                    "identifier": identifier,
                    "rev": mint_rev(identifier, [], body),
                    "protocol_version": PROTOCOL_VERSION,
                    "media_type": "text/plain",
                    "created_at": modified,
                    "path": memory_path,
                    "tags": [category, *tags],
                    "body": body,
                    "provenance": [{"id": "goose-omp:import-goose", "kind": "system", "contribution": "imported", "at": now_iso()}],
                }
            )
            receipt.append({"category": category, "identifier": identifier})
    return receipt


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="goose-omp")
    parser.add_argument("--store", type=Path, default=None, help="the JSON Lines log (default: $GOOSE_OMP_STORE or ~/.local/share/goose-omp/store.jsonl)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="the MCP server")
    commands.add_parser("observe", help="goose hook: reads the hook event on stdin")
    commands.add_parser("info", help="print the capability declaration")
    forget = commands.add_parser("forget", help="seal a memory: never served or exported again, never erased")
    forget.add_argument("identifier")
    forget.add_argument("--reason", choices=FORGET_REASONS, default="user_request")
    forget.add_argument("--rev")
    export = commands.add_parser("export", help="write an OMP inline export")
    export.add_argument("--out", type=Path)
    imp = commands.add_parser("import", help="read an OMP inline export")
    imp.add_argument("file", type=Path)
    goose = commands.add_parser("import-goose", help="import goose's built-in memory files")
    goose.add_argument("directory", type=Path, help="e.g. ~/.config/goose/memory or <project>/.goose/memory")
    goose.add_argument("--scope", choices=["global", "local"], default="global")
    commands.add_parser("list", help="print every current memory")
    args = parser.parse_args(argv)
    path = args.store or default_store_path()

    if args.command == "serve":
        asyncio.run(serve_stdio(path))
        return
    if args.command == "info":
        print(json.dumps(CAPABILITIES, indent=2))
        return
    store = Store.open(path)
    if args.command == "observe":
        try:
            event = json.loads(sys.stdin.read() or "{}")
        except json.JSONDecodeError:
            return
        observe(store, event)
    elif args.command == "forget":
        request = {"identifier": args.identifier, "reason": args.reason, **({"rev": args.rev} if args.rev else {})}
        print(json.dumps(store.forget(request, by={"id": "user", "kind": "human"})))
    elif args.command == "export":
        text = json.dumps(store.export(), indent=2, ensure_ascii=False) + "\n"
        args.out.write_text(text, encoding="utf-8") if args.out else sys.stdout.write(text)
    elif args.command == "import":
        for entry in store.import_export(json.loads(args.file.read_text(encoding="utf-8"))):
            print(json.dumps(entry))
    elif args.command == "import-goose":
        for entry in import_goose_memories(store, args.directory.expanduser(), args.scope):
            print(json.dumps(entry))
    elif args.command == "list":
        for memory in store.current():
            print(json.dumps({"identifier": memory["identifier"], "rev": memory["rev"], "body": memory["body"]}, ensure_ascii=False))

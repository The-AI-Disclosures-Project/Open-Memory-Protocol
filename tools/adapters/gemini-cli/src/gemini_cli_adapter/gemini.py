# SPDX-License-Identifier: Apache-2.0
"""Gemini CLI GEMINI.md <-> OMP export bundle.

Gemini CLI's `save_memory` tool appends each fact as `- <fact>` under the heading
`## Gemini Added Memories` in ~/.gemini/GEMINI.md (see README.md, "Source format").
Each such bullet is one OMP memory. Every other line of the file (project context, other
headings, blank lines) rides verbatim, with its position, on the first record, so import
rebuilds the file byte for byte.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
import uuid
from pathlib import Path
from typing import Any

from . import bundle

HEADER = "## Gemini Added Memories"  # MEMORY_SECTION_HEADER in gemini-cli memoryTool.ts
X = "gemini."  # extension prefix (SPEC 1.2)
NS = uuid.UUID("3f0c2a6e-9b1d-5e47-8c3a-2d6b9e1f4a70")
ORIGIN_FILE = ".omp-origin-gemini"


def normalize(fact: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", fact)).strip()


def identifier_for(fact: str, occurrence: int = 1) -> str:
    key = normalize(fact) if occurrence == 1 else f"{normalize(fact)}#{occurrence}"
    return str(uuid.uuid5(NS, key))


def parse(text: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(memories, other_lines). A memory is a `- ` line inside the section, scoped as upstream
    does: from the first HEADER to the next `\\n## `. Lines keep their own line ending."""
    lines = text.splitlines(keepends=True)
    start = text.find(HEADER)
    if start == -1:
        return [], [{"line": i, "text": line} for i, line in enumerate(lines)]
    end = text.find("\n## ", start + len(HEADER))
    end = len(text) if end == -1 else end + 1
    mems, other, pos = [], [], 0
    for i, line in enumerate(lines):
        body = line.rstrip("\r\n")
        if start < pos < end and body.startswith("- "):
            mems.append({"line": i, "fact": body[2:], "eol": line[len(body) :]})
        else:
            other.append({"line": i, "text": line})
        pos += len(line)
    return mems, other


def render(mems: list[dict[str, Any]], other: list[dict[str, Any]]) -> str:
    lines = {o["line"]: o["text"] for o in other}
    for m in mems:
        lines[m["line"]] = f"- {m['fact']}{m['eol']}"
    return "".join(lines[k] for k in sorted(lines))


def to_records(path: Path) -> list[dict[str, Any]]:
    mems, other = parse(path.read_bytes().decode("utf-8"))
    created = bundle.timestamp(path.stat().st_mtime)
    seen: dict[str, int] = {}
    recs = []
    for n, m in enumerate(mems):
        title = normalize(m["fact"])
        seen[title] = seen.get(title, 0) + 1
        ident = identifier_for(m["fact"], seen[title])
        rec: dict[str, Any] = {
            "identifier": ident,
            "protocol_version": bundle.PROTOCOL_VERSION,
            "path": f"gemini-{ident[:8]}.md",
            "title": title if len(title) <= 80 else title[:77] + "...",
            "media_type": bundle.MEDIA_TYPE,
            "created_at": created,
            "body": m["fact"],
            X + "line": m["line"],
            X + "file": path.name,
        }
        if m["eol"] != "\n":
            rec[X + "eol"] = m["eol"]
        if n == 0:  # the rest of the file rides on the first memory
            rec[X + "other_lines"] = other
        rec["checksum"] = bundle.checksum(ident, created, bundle.MEDIA_TYPE, m["fact"])
        digest = hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()
        rec["rev"] = "sha256:" + digest[:32]  # content hash: GEMINI.md keeps only the head
        recs.append(rec)
    return recs


def export(path: Path, out: Path) -> int:
    recs = to_records(path)
    origin = bundle.origin(path.parent, ORIGIN_FILE)
    bundle.write(recs, out, origin, "Gemini CLI memory")
    return len(recs)


def import_(export_path: Path, path: Path) -> int:
    recs = bundle.load_records(export_path)
    other = [o for r in recs for o in r.get(X + "other_lines", [])]
    used = {o["line"] for o in other}
    lines = [r.get(X + "line", -1) for r in recs] + [o["line"] for o in other]
    nxt = max(lines + [-1]) + 1
    if recs and HEADER not in "".join(o["text"] for o in other):
        # records from another store carry no Gemini frame: start the section as save_memory would
        other.append({"line": nxt, "text": HEADER + "\n"})
        nxt += 1
    mems = []
    for r in recs:
        line = r.get(X + "line")
        if line is None or line in used:
            line, nxt = nxt, nxt + 1
        used.add(line)
        # facts are single-line upstream (sanitizeFact); collapse anything longer
        body = r["body"].strip("\n")
        fact = normalize(body) if "\n" in body else body
        mems.append({"line": line, "fact": fact, "eol": r.get(X + "eol", "\n")})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(render(mems, other).encode("utf-8"))
    if recs:
        t = bundle.epoch(recs[0]["created_at"])
        os.utime(path, (t, t))  # created_at came from the file's mtime, so restore it
    return len(recs)

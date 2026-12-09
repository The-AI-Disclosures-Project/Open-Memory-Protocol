# SPDX-License-Identifier: Apache-2.0
import json
from pathlib import Path

from gemini_cli_adapter import gemini

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "GEMINI.md"


def facts(text: str) -> list[str]:
    return [m["fact"] for m in gemini.parse(text)[0]]


def test_parse_render_example_is_identity():
    text = EXAMPLE.read_text(encoding="utf-8")
    mems, other = gemini.parse(text)
    assert len(mems) == 6
    assert gemini.render(mems, other) == text


def test_export_import_is_byte_identical(tmp_path):
    src = tmp_path / "src" / "GEMINI.md"
    src.parent.mkdir()
    src.write_bytes(EXAMPLE.read_bytes())
    assert gemini.export(src, tmp_path / "a") == 6
    assert gemini.import_(tmp_path / "a", tmp_path / "b" / "GEMINI.md") == 6
    assert (tmp_path / "b" / "GEMINI.md").read_bytes() == src.read_bytes()
    gemini.export(tmp_path / "b" / "GEMINI.md", tmp_path / "c")
    a, c = (tmp_path / d / "memories.jsonl" for d in ("a", "c"))
    assert a.read_bytes() == c.read_bytes()


def test_bundle_is_manifest_plus_jsonl_only(tmp_path):
    src = tmp_path / "GEMINI.md"
    src.write_text(f"{gemini.HEADER}\n- one\n", encoding="utf-8")
    gemini.export(src, tmp_path / "out")
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [
        "manifest.json",
        "memories.jsonl",
    ]
    manifest = json.loads((tmp_path / "out" / "manifest.json").read_text())
    assert manifest["files"][0]["count"] == 1


def test_bullets_outside_section_are_not_memories():
    text = f"## Conventions\n- not a memory\n\n{gemini.HEADER}\n- a memory\n"
    assert facts(text) == ["a memory"]


def test_section_ends_at_next_heading():
    text = f"{gemini.HEADER}\n- in\n## Later\n- out\n"
    assert facts(text) == ["in"]


def test_no_header_means_no_memories_and_text_kept():
    text = "# Notes\n- just a list\n"
    mems, other = gemini.parse(text)
    assert mems == []
    assert gemini.render(mems, other) == text


def test_crlf_and_missing_final_newline_round_trip():
    text = f"{gemini.HEADER}\r\n- one\r\n- two"
    mems, other = gemini.parse(text)
    assert [m["eol"] for m in mems] == ["\r\n", ""]
    assert gemini.render(mems, other) == text


def test_duplicate_facts_get_distinct_identifiers(tmp_path):
    src = tmp_path / "GEMINI.md"
    src.write_text(f"{gemini.HEADER}\n- same\n- same\n", encoding="utf-8")
    ids = [r["identifier"] for r in gemini.to_records(src)]
    assert len(set(ids)) == 2


def test_import_foreign_records_starts_section_and_collapses_lines(tmp_path):
    rec = {
        "identifier": "6f1c2a9e-4b7d-4e2a-9c1f-3d8e5a7b0c42",
        "created_at": "2026-12-01T00:00:00+00:00",
        "body": "first line\nsecond line\n",
    }
    inline = tmp_path / "export.json"
    inline.write_text(json.dumps({"memories": [rec]}), encoding="utf-8")
    out = tmp_path / "GEMINI.md"
    gemini.import_(inline, out)
    assert out.read_text(encoding="utf-8") == f"{gemini.HEADER}\n- first line second line\n"

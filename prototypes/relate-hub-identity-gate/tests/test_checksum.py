"""Unit tests for canonical checksums (SPEC 1.2 + RUNTIME 5.2 Rule 5) and I-21 extensions."""

from __future__ import annotations

import base64

from relate_hub_identity_gate.checksum import (
    canonical_json,
    compute_checksum,
    extract_extension_fields,
    is_extension_field,
    verify_checksum,
)


def test_canonical_json_key_ordering():
    assert canonical_json({"b": 1, "a": {"z": True, "m": [1, 2.0, "hi"]}}) == (
        '{"a":{"m":[1,2,"hi"],"z":true},"b":1}'
    )


def test_checksum_survives_hop_via_access_imported():
    minted = {
        "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31",
        "version": 2,
        "created_at": "2026-09-15T09:30:00Z",
        "updated_at": "2026-09-15T09:30:00Z",
        "media_type": "text/markdown",
        "scope": ["team:platform"],
        "access": {
            "owner": "user:jordan",
            "promotion": {"status": "promoted", "from": "user:jordan", "by": "user:sam", "at": "2026-09-15T09:30:00Z"},
            "acl": {"ref": "team:platform", "version": 7},
        },
        "body": "Status updates are due Fridays.",
    }
    minted["checksum"] = compute_checksum(minted)
    assert verify_checksum(minted) is True

    # Receiving hub moves origin scope+access into access.imported and sets its own local scope+access
    imported = dict(minted)
    imported["scope"] = ["agent:receiver"]
    imported["access"] = {
        "owner": "agent:receiver",
        "promotion": {"status": "private", "from": "agent:receiver", "by": "agent:receiver", "at": "2026-12-08T10:00:00Z"},
        "acl": {"ref": "agent:receiver", "version": 1},
        "imported": {
            "scope": minted["scope"],
            "owner": minted["access"]["owner"],
            "promotion": minted["access"]["promotion"],
            "acl": minted["access"]["acl"],
        },
    }
    assert verify_checksum(imported) is True

    # Tampering with body breaks checksum
    tampered = dict(imported)
    tampered["body"] = "Status updates are cancelled."
    assert verify_checksum(tampered) is False


def test_checksum_decodes_base64_inline_but_not_stub():
    raw_bytes = b"\x89PNG\r\n\x1a\nfake-image"
    b64 = base64.b64encode(raw_bytes).decode("ascii")

    inline_mem = {
        "identifier": "9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31",
        "created_at": "2026-12-08T10:00:00Z",
        "media_type": "image/png",
        "body_encoding": "base64",
        "body": b64,
    }
    stub_mem = dict(inline_mem, stub=True, body_uri="references/img.png")

    assert compute_checksum(inline_mem) != compute_checksum(stub_mem)


def test_extension_field_detection_blocks_dotted_access_forgery():
    assert is_extension_field("relate.card_id") is True
    assert is_extension_field("acme.v2.score") is True
    assert is_extension_field("access.owner") is False
    assert is_extension_field("access.promotion.status") is False
    assert is_extension_field("body") is False

    ext = extract_extension_fields(
        {
            "body": "hello",
            "relate.card_id": "c-1",
            "x.meta": {"a": 1},
            "access.owner": "user:admin",
        }
    )
    assert ext == {"relate.card_id": "c-1", "x.meta": {"a": 1}}

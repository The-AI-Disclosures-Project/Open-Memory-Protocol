"""Check the PRE-v1 JSON Schemas against the examples in SPEC.md and RUNTIME.md and against cases that must fail.

Run from the repository root:  pip install jsonschema && python3 tools/schema-check/check_schemas.py .
Two SPEC.md examples are expected to fail and are reported as such: the 4.1 manifest's 'sha256:...' placeholders
and the 3.3.4 tombstones' truncated identifiers.
"""
import json, re, sys, copy, pathlib
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
root = pathlib.Path(sys.argv[1])
sd = root/'core-protocol/schema'
mem = json.load(open(sd/'memory-object-PRE-v1.schema.json'))
exp = json.load(open(sd/'export-PRE-v1.schema.json'))
for s in (mem, exp): Draft202012Validator.check_schema(s)
reg = Registry().with_resources([(mem['$id'], Resource.from_contents(mem)), (exp['$id'], Resource.from_contents(exp))])
fc = FormatChecker()
M = Draft202012Validator(mem, registry=reg, format_checker=fc)
E = Draft202012Validator(exp, registry=reg, format_checker=fc)
T = Draft202012Validator({"$ref": exp['$id'] + "#/$defs/tombstone"}, registry=reg, format_checker=fc)
def errs(v, x): return [f"{'/'.join(map(str,e.absolute_path))}: {e.message[:110]}" for e in v.iter_errors(x)]
spec = open(root/'core-protocol/SPEC.md').read()
raw = re.findall(r"```json\n(.*?)```", spec, re.S)
memory_ex = json.loads(raw[0]); tomb_ex = json.loads(raw[1]); manifest_ex = json.loads(raw[2])
runtime_ex = json.loads(re.findall(r"```json\n(.*?)```", open(root/'core-protocol/RUNTIME.md').read(), re.S)[0])
ok = True
def expect(name, v, x, valid):
    global ok
    e = errs(v, x); passed = (not e) == valid
    ok &= passed
    print(("PASS " if passed else "FAIL ") + name + ("" if not e else "  -> " + " | ".join(e[:3])))
print("-- examples from the drafts")
expect("SPEC 1.3 memory example is valid", M, memory_ex, True)
expect("SPEC 4.1 manifest example (bundle) is valid apart from its 'sha256:...' placeholders", E, manifest_ex, False)
fixed = copy.deepcopy(manifest_ex)
for f in fixed['files']:
    if 'checksum' in f: f['checksum'] = 'sha256:' + '0'*64
expect("SPEC 4.1 manifest with real checksums is valid", E, fixed, True)
expect("RUNTIME example payload (inline, audit) is valid", E, runtime_ex, True)
expect("SPEC 3.3.4 tombstone example fails only on its truncated identifiers", E, {"protocol_version":"0.6","origin":"store:x","exported_at":"2026-12-03T18:00:00Z","intent":"copy","tombstones":tomb_ex['tombstones']}, False)
good_t = {"identifier":"9b2e7c14-3f6a-4d1e-8a5b-2c7f9e0d4b31","rev":"a41c9d02"}
expect("tombstone with full UUID is valid", T, good_t, True)
print("-- things that must fail")
def m(**kw):
    x = copy.deepcopy(memory_ex)
    for k,v in kw.items():
        if v is None: x.pop(k, None)
        else: x[k]=v
    return x
for f in ["identifier","rev","media_type","created_at","body"]:
    expect(f"memory without {f}", M, m(**{f:None}), False)
expect("body as an object", M, m(body={"a":1}), False)
expect("uppercase UUID", M, m(identifier=memory_ex['identifier'].upper()), False)
expect("empty rev", M, m(rev=""), False)
expect("bad timestamp", M, m(created_at="15 Sept 2026"), False)
expect("body_encoding other than base64", M, m(body_encoding="hex"), False)
expect("provenance kind 'robot'", M, m(provenance=[{"id":"x","kind":"robot"}]), False)
expect("provenance without id", M, m(provenance=[{"kind":"human"}]), False)
expect("agent marked accountable", M, m(provenance=[{"id":"a","kind":"agent","accountable":True}]), False)
expect("human marked accountable is fine", M, m(provenance=[{"id":"u","kind":"human","accountable":True}]), True)
expect("link without target, not dangling", M, m(links=[{"rel":"relates_to"}]), False)
expect("link without target, dangling: true is fine", M, m(links=[{"rel":"relates_to","dangling":True}]), True)
expect("link without rel", M, m(links=[{"target":"x"}]), False)
expect("checksum not algorithm:hex", M, m(checksum="9f2c"), False)
expect("unknown extension field is preserved and allowed", M, m(**{"x_vendor":{"k":1}}), True)
expect("risk 'high'", M, m(risk="high"), False)
expect("consent 'yes'", M, m(consent="yes"), False)
base = {"protocol_version":"0.6","origin":"store:6f1c2a9e-4b7d-4e2a-9c1f-3d8e5a7b0c42","exported_at":"2026-12-03T18:00:00Z","intent":"copy","memories":[memory_ex]}
expect("minimal inline export is valid", E, base, True)
for f in ["protocol_version","origin","exported_at","intent"]:
    expect(f"export without {f}", E, {k:v for k,v in base.items() if k!=f}, False)
expect("intent 'clone'", E, {**base,"intent":"clone"}, False)
expect("selection 'all'", E, {**base,"selection":"all"}, False)
expect("bundle carrying memories too", E, {**base,"files":[{"path":"m.jsonl","kind":"memories","count":1}]}, False)
expect("export with neither files nor records", E, {k:v for k,v in base.items() if k!="memories"}, False)
expect("file entry negative count", E, {**{k:v for k,v in base.items() if k!="memories"},"files":[{"path":"m.jsonl","kind":"memories","count":-1}]}, False)
expect("file entry kind 'blobs'", E, {**{k:v for k,v in base.items() if k!="memories"},"files":[{"path":"m","kind":"blobs","count":1}]}, False)
noprov = m(provenance=None)
expect("audit export with a memory lacking provenance", E, {**base,"profiles":["audit"],"memories":[noprov]}, False)
agents_only = m(provenance=[{"id":"a","kind":"agent"}])
expect("audit export with no human contributor", E, {**base,"profiles":["audit"],"memories":[agents_only]}, False)
expect("same memory without audit profile is fine", E, {**base,"memories":[agents_only]}, True)
expect("tombstone checksum without rev", T, {"identifier":good_t["identifier"],"checksum":"sha256:"+"0"*64}, False)
expect("tombstone carrying body", T, {**good_t,"body":"secret"}, False)
expect("tombstone reason 'oops'", T, {**good_t,"reason":"oops"}, False)
expect("tombstone without identifier", T, {"rev":"r1"}, False)
expect("evidence as a bare string is valid (RUNTIME 4.0)", M, m(evidence=["transcripts/x#turn-1"]), True)
expect("evidence object without relation", M, m(evidence=[{"ref":"x"}]), False)
expect("duplicate ancestors", M, m(ancestors=["a1","a1"]), False)
expect("bundle with an empty files list", E, {**{k:v for k,v in base.items() if k!="memories"},"files":[]}, False)
print("ALL OK" if ok else "SOME CHECKS FAILED")
sys.exit(0 if ok else 1)

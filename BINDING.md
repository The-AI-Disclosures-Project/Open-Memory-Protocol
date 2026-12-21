# Open Memory Protocol: Binding Administration (v0.1 draft)

**Draft v0.1, 2026-12-10.** Prepared for the exchange-and-runtime working group. Not an adopted OMP standard. Companions: [SPEC.md](SPEC.md), [RUNTIME.md](RUNTIME.md), [agreed decisions](working-group/exchange-and-runtime/2026-11-09-working-spec-v0.6-decisions.md), [open questions](working-group/exchange-and-runtime/2026-11-09-working-spec-v0.6-notes.md), [threat model](working-group/exchange-and-runtime/2026-10-14-threat-model.md).

---

This document defines how an Agent Harness binds to a Memory System. The binding establishes values for all trust-sensitive fields (RUNTIME.md 1.2) that the model MUST NOT control. Model output is data; values for these fields MUST come from the binding or the memory system, never from the model.

The binding is expressed as **client-side configuration** held by the harness. In deployments requiring server-side authorization (revocation, space grants, import mappings), a **token** authenticates the accountable user and carries their authorized scopes. The memory system enforces authorization against a per-subject index.

Profiles (SPEC.md Part 6) determine which binding capabilities are required.

## Example

**One binding, three writes.** A team memory system serves a coding harness. The administrator creates a client binding configuration; every turn carries a session assertion built from that config and a token.

```json
// Client binding configuration (Part 1.2)
{
  "subjects": ["user:jordan", "user:sam"],
  "spaces": {
    "user:jordan": { "permissions": ["read", "write", "forget"], "default": true },
    "team:platform": { "permissions": ["read", "write"], "model_selectable": true }
  },
  "actors": ["agent:acme-code"],
  "accountable": "user:jordan",
  "consent_default": "implicit"
}
```

```json
// Token (Part 1.3) — issued by IdP after per-session proof
{
  "sub": "user:jordan",
  "scope": "session provenance_hint consent",
  "exp": 1709856000,
  "iss": "idp:acme"
}
```

```json
// Session assertion sent with each call (Part 1.4)
{ "subject": "user:jordan", "space": "team:platform" }
```

**The three writes.** The first is accepted. The second attempts an ungranted space and a spoofed provenance hint — both dropped. The third tries to set `provenance` directly — rejected.

```json
// 1. Accepted
{ "body": "Status updates due Fridays.", "provenance_hint": [{ "id": "user:jordan", "contribution": "instructed" }] }

// 2. Model chooses ungranted space + spoofed hint
{ "body": "...", "space": "org:everyone", "provenance_hint": [{ "id": "user:ron", "contribution": "approved" }] }
// → receipt: { "outcome": "created", "ignored": ["space", "provenance_hint"] }
// → memory lands in team:platform (default), provenance: user:jordan (instructed), agent:acme-code (authored)

// 3. Model sets provenance directly
{ "body": "...", "provenance": [{ "id": "user:jordan", "kind": "human", "accountable": true }] }
// → rejected: invalid (provenance is never a request field, RUNTIME.md 1.2)
```

---

## Part 1. The Binding

### 1.1 Terms

| Term | Meaning |
|---|---|
| **Subject** | The human a session is for. The only human a harness may hint into `provenance`. Distinct from the actor. |
| **Actor** | The principal performing a write: the authenticated caller (`kind: agent`, `human`, or `system` per RUNTIME.md 3.3). |
| **Accountable** | The human responsible for memories written through this binding. Must be one of `subjects`. Required by Audit profile. |
| **Space** | The unit access is granted on: `agent:…`, `user:…`, `team:…`, `org:…` (RUNTIME.md 5.1). |
| **Permission** | One of `read`, `write`, `forget`, `share` (RUNTIME.md 3.4). `write` includes `read`. |
| **Model-selectable space** | A granted space the model may choose among. The harness validates the choice; the memory system enforces it in secure mode. |
| **Token** | A signed credential (JWT recommended) authenticating the accountable subject. Carries `sub`, `scope`, `exp`, `iss`. |
| **Scope (token)** | The assertion fields the token holder may set: `session` (subject), `provenance_hint`, `consent`. |
| **Client configuration** | The harness-local config file describing subjects, spaces, actors, accountable, consent_default. |
| **Subject index** | Server-side per-subject authorization state (revocation, grants, mappings). Required only in secure mode. |
| **Secure mode** | Memory system verifies token, checks subject index, enforces token scope. Required by Access-Controlled profile. |
| **Insecure mode** | Memory system accepts assertions without token verification or subject index. Compatible with Minimal, Audit, Shared-Memory (endpoint form). |

### 1.2 Client Configuration

The harness holds a local configuration file (eg. JSON, environment, or CLI flags). It is never sent to the memory system; the harness uses it to construct session assertions.

```json
{
  "subjects": ["user:jordan", "user:sam"],
  "spaces": {
    "user:jordan": { "permissions": ["read", "write", "forget"], "default": true },
    "team:platform": { "permissions": ["read", "write"], "model_selectable": true }
  },
  "actors": ["agent:acme-code"],
  "accountable": "user:jordan",
  "consent_default": "implicit"
}
```

| Field | Required | Description |
|---|---|---|
| `subjects` | Yes* | Array of human principals the harness may assert. At least one required for Audit/Access-Controlled. |
| `spaces` | Yes* | Map of space ID → `{ permissions: [], default?: boolean, model_selectable?: boolean }`. At least one with `default: true` required for Access-Controlled. |
| `actors` | No | Principals that may appear as `authored` in provenance. Default: the authenticated principal. |
| `accountable` | Audit only | Human responsible for memories. Must be in `subjects`. |
| `consent_default` | No | `explicit`, `implicit`, `terms`, or `none`. Applied when no user action or assertion sets consent. |

\* Required by profiles as specified in Part 2.

**Derivation at runtime:** The harness builds the session assertion from this config:
- `subject` → from `subjects` (user selection or active session)
- `space` → from `spaces` (model choice among `model_selectable`, or default)
- `actor` → from `actors` (defaults to authenticated principal)
- `consent` → from `consent_default` unless overridden by user action

### 1.3 Token Authentication

In secure mode, the harness presents a token with each request (or obtains a session handle per Part 1.4). The token is a JWT (or equivalent) with these claims:

| Claim | Required | Description |
|---|---|---|
| `sub` | Yes | The accountable subject (e.g., `user:jordan`). |
| `scope` | Yes | Space-separated: `session` (assert subject), `provenance_hint`, `consent`. |
| `exp` | Yes | Expiry timestamp (UTC seconds). |
| `iss` | Yes | Issuer identifier (e.g., `idp:acme`, `local` for self-signed dev tokens). |
| `harness` | No | Harness identifier for logging (e.g., `harness:acme-code`). |

**Token acquisition:**
- **Insecure mode / local:** Self-signed token with `iss: local`, `scope: session`, long expiry. No IdP.
- **Declared:** Admin issues token for a subject without per-session proof. `scope` per admin policy.
- **Attested:** IdP performs token exchange (RFC 8693) — human's token as subject token, harness credential as actor token. Resulting `act` claim becomes the actor. `scope` includes `provenance_hint` and `consent`.

The memory system trusts tokens from configured issuers. It does not derive or store `assurance`; the token `scope` expresses what the issuer verified.

### 1.4 Memory System Responsibilities

The memory system operates in one of two modes:

#### Insecure Mode
- Accepts `remember`/`recall`/`forget` per RUNTIME.md Part 4.
- No token verification. No subject index.
- Session assertion fields (if present) are trusted.
- `provenance` written from assertion `subject` + `provenance_hint` per RUNTIME.md 3.3.
- `scope` derived from asserted space per RUNTIME.md 1.2 (U-11).
- Compatible with Minimal, Audit, Shared-Memory (endpoint-per-space).

#### Secure Mode
Required by Access-Controlled profile and Shared-Memory functions form.

For each request:
1. **Verify token** — signature, `exp`, trusted `iss`. Extract `sub`, `scope`.
2. **Check subject index** — if `sub` has `revoked_at`, reject (`forbidden`).
3. **Check space grant** — `sub` must have grant for asserted space with required permission (`write` for `remember`, `read` for `recall`, `forget` for `forget`). If no space asserted, use default space from client config (harness sends it). Reject if missing or insufficient (`forbidden`).
4. **Enforce token scope** — assertion may only contain fields permitted by `scope`:
   - `session` → `subject` allowed
   - `provenance_hint` → `provenance_hint` allowed
   - `consent` → `consent` allowed
   Fields not in scope are dropped and named in `receipt.ignored`.
5. **Enforce model-selectable** — if assertion `space` is model-chosen, it must be in the space's `model_selectable: true` set (from client config, harness enforces; memory system re-validates in secure mode).
6. **Process per RUNTIME.md Part 4** — write memory, build `provenance` from assertion, derive `scope`.

#### Subject Index (Secure Mode Only)

Per-subject record held by the memory system:

```json
{
  "revoked_at": null,
  "grants": {
    "user:jordan": ["read", "write", "forget"],
    "team:platform": ["read", "write"]
  },
  "model_selectable_spaces": ["team:platform"],
  "mappings": { "ext:user123": "user:jordan" }
}
```

| Field | Description |
|---|---|
| `revoked_at` | Timestamp if revoked. Null = active. |
| `grants` | Space → permissions. Versioned per RUNTIME.md 5.2 (version incremented on grant/revoke). |
| `model_selectable_spaces` | Subset of granted spaces the model may choose. |
| `mappings` | External principal → local principal for imports (Part 2.4). |

#### Administration Functions (Secure Mode)

These mutate the subject index. They are **not** agent tools (RUNTIME.md 1.4, ADMIN.md 1.1). Identity is the authenticated administrator.

| Function | Permission | Description |
|---|---|---|
| `grant({ subject, space, permissions })` | `share` on space | Add/widen grant. Raises grant list version. |
| `revoke({ subject, space, permissions })` | `share` on space | Remove permissions. Raises version. |
| `map_principal({ external: { origin, id }, local })` | `admin` | Record import mapping. |
| `set_consent({ subject \| space, consent })` | Subject themselves, or `share` on space | Record user action consent (Part 6 of ADMIN.md v0.1). |
| `list_admin_events({ subject?, since?, kind? })` | `admin` | Audit log: grant changes, revocations, assertion rejections, field drops, consent conflicts. |

**Separation of duties:**
- `admin` (store-level) ≠ `share` (space-level). `admin` cannot read memories.
- `admin` MUST NOT be granted to `kind: agent`.
- A person always holds `forget` on their own `user:` space; `revoke` removing it is rejected.

---

## Part 2. Profiles

Each profile declares binding requirements. A memory system declares supported profiles in its capability declaration (RUNTIME.md 4.7).

### 2.1 Minimal Profile

**No binding requirements.** The memory system accepts writes per RUNTIME.md Part 4 with whatever attribution it can support. `provenance` may be absent (SPEC.md 3.1). Client config, token, and secure mode are all optional.

### 2.2 Audit Profile

**Requires:**
- Client config with `accountable` (must be in `subjects`).
- Token with `sub` = accountable human.
- Server rejects unattributable writes (writes with no human in `provenance`).
- Administration events recorded per Part 1.4 (subject index not required; events keyed by `sub`).
- `provenance_hint` accepted when token `scope` includes it.

**Mode:** Works in insecure or secure mode. In insecure mode, the local user is the accountable human; the harness enforces `accountable` locally.

### 2.3 Access-Controlled Profile

**Requires:**
- Client config with `spaces` (at least one `default: true`).
- Token with `scope` including `session`.
- **Secure mode** — server enforces space grants from subject index.
- `scope` on every memory derived from token `sub` + asserted space (RUNTIME.md 1.2, U-11).
- `model_selectable` spaces enforced by harness and re-validated by server.

**Mode:** Incompatible with insecure mode. Requires token verification and subject index.

### 2.4 Shared-Memory Profile

**Requires:**
- Access-Controlled requirements (for functions form).
- Subject index with versioned `grants` and `mappings` (Part 1.4).
- Admin functions: `grant`, `revoke`, `map_principal` (Part 1.4).
- `provenance_hint` and `consent` optional per token `scope`.

**Two forms:**
- **Functions form** (RUNTIME.md 5.3): Requires secure mode, subject index, admin functions.
- **Endpoint-per-space** (RUNTIME.md 5.1): No binding required. One endpoint per space, connection-level auth. This document adds nothing.

---

## Part 3. Implementation Patterns

### 3.1 In-Process Harness

The harness holds the token, builds the session assertion from client config, strips model-supplied `space`/`session_id`/`provenance_hint`/`idempotency_key`, sends the request. Duties (ADMIN.md 4.1):
1. Keep token and assertion away from the model.
2. Strip and report harness-owned fields (`receipt.ignored` logged).
3. Do not launder derived memories (attribution = actor + session subject).

### 3.2 Wrapper / Sidecar

A process between harness and memory system (eg. local MCP server). Harness configured with wrapper address + session descriptor. Wrapper:
- Holds token, presents it downstream.
- Builds assertion from session descriptor + its own client config.
- Strips harness-owned fields from model-originated calls.
- Attaches assertion to `observe`/`decorate` calls.
- Compares capabilities at startup (RUNTIME.md 4.7).
- Handles `suspended`/`revoked` → session teardown.

Harness duties: pass session subject, never expose envelope to model, do not launder.

### 3.3 Gateway / Federation Layer

One endpoint fronting N memory systems, each with its own token and subject index. Gateway:
- Holds one token per downstream store.
- Presents per-store assertion (cannot assert subject not in that store's token).
- Enforces `model_selectable` per downstream binding.
- Does not widen access (RUNTIME.md 6.4, U-11).

### 3.4 CLI Skill

Stateless single-request client. Reads client config + token from file/env. Sends assertion + token with each call. No session handle. Suitable for automation, scripts, and debug.

---

## Appendix: Conformance Checklist

| Requirement | Minimal | Audit | Access-Controlled | Shared-Memory (functions) |
|---|---|---|---|---|
| Client config with `accountable` | — | Required | — | — |
| Client config with `spaces` + `default` | — | — | Required | Required |
| Token with `sub` = accountable | — | Required | Required | Required |
| Token `scope` includes `session` | — | — | Required | Required |
| Secure mode (token verify + subject index) | — | — | Required | Required |
| Subject index `grants` enforced | — | — | Required | Required |
| Subject index `mappings` | — | — | — | Required |
| Admin functions `grant`/`revoke`/`map_principal` | — | — | — | Required |
| Unattributable writes rejected | — | Required | Required | Required |
| `provenance_hint` accepted per token scope | — | Required | Optional | Optional |
| Administration events recorded | — | Required | Required | Required |
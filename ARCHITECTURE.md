# Architecture and technical walkthrough

## One service and two views

```mermaid
flowchart LR
    Web[Customer chat] --> API[FastAPI]
    Ops[Operations desk] --> API
    Judges[Evaluation HTTP contract] --> API
    Clock[Scheduled POST] --> API
    API --> Service[Rescue service]
    Service --> Rules[Local interpretation and policy]
    Rules --> Hint[Optional allowlisted Gemini hints]
    Service --> DB[Supabase REST]
    DB --> PG[(PostgreSQL)]
    Service --> TMS[Fixed sandbox client]
    TMS --> PGQ[Postgres quota RPC]
    TMS --> Sandbox[Dellivery sandbox]
```

Read app/main.py for request validation and authorization. app/service.py owns state changes and all action execution. app/agent.py proposes a typed action shape through local extraction and asks for clarification or a new summary. app/copybook.py provides controlled wording. app/brands.json contains defaults. Add a named override only on verified business instructions. app/interpret.py has no HTTP tools beyond the fixed model call and cannot confirm an action.

## Data and concurrency

The initial design proposed an ORM with separate tables for every event. This build uses a versioned PostgreSQL migration and Supabase's REST interface because production must use the backend service key. A small pilot case is one encrypted document. Messages, confirmation, action ledger and reminder changes commit atomically together. This simplifies recovery. Large histories would warrant separate append-only event rows and summary projections to reduce bandwidth.

| Table | Responsibility |
|---|---|
| ndr_cases | Indexed case ID, tenant and shipment fingerprints, NDR identity, revision, ownership, phase, due time and encrypted case. Unique tenant + NDR prevents duplicate ingest. Partial unique tenant + shipment blocks overlapping active cases. |
| ndr_suppression | Unique tenant + contact fingerprint. Checked before outreach. STOP records suppression first. |
| ndr_quotas | Rolling minute of reservations and Retry-After cooldown per key fingerprint. |
| ndr_scans | Tenant cursor, first scan time, next run and short lease. |
| rescue_private.migrations | SQL filenames applied transactionally under a migration lock. |

A conditional PATCH of case 42 with rev=7 can succeed once. The first request writes rev=8. A competing confirmation can no longer match rev=7. It receives no authorization to send a second booking. A different non-confirmation turn may re-read the new state and retry. The UI can send X-Message-ID for recent deduplication. The official text-only endpoint cannot distinguish every stale identical turn.

The database stores encrypted customer text and the TMS key. Tenant, contact and AWB lookup values are keyed fingerprints. Database RLS and grants restrict table access to the backend. The service role bypasses RLS so application checks still matter. Browser login uses the publishable key. Local development allows operator access only on loopback. All sandbox web chats are private links. A capability holder can read that chat, so treat it as sensitive.

## State and external actions

```text
waiting → collecting → confirm → executing → scheduled / updated / prepaid / returned
              ↑           │          └→ uncertain or review → desk
              └ correction┘
silence → one reminder → desk
STOP → local suppression → TMS opt-out
```

1. Fetch the open NDR by AWB and validate shipment status. Separate the conversation's owner from dialogue phase.
2. Collect fields locally. Validate a calendar day in IST and one of three slots. Verify the pincode before proposing and again before writing an address. A corrected draft needs confirmation again.
3. Persist a UUID operation key and a copy of the confirmed request body with the executing state. Arm a recovery deadline before any TMS POST.
4. Read the current shipment. Check case version, owner and suppression before dispatch. A request already sent cannot be recalled. Inspect the returned fields. An error or timeout triggers read-back. Never report success based on a local plan alone.
5. For a lost booking reply compare the remote AWB, scheduled status, date and slot. One matching state satisfies the requested effect. It cannot by itself establish which system made that booking. Do not blindly resend unresolved business actions. Hand off and perform bounded later reads. Compliance opt-outs may retry with their original key.
6. The quota function locks the key row, removes old timestamps, checks the limit and reserves one request. It covers retries and reconciliation. A 429 suspends the key for Retry-After. Reads have bounded backoff with jitter. New scans use a lower ceiling to leave headroom.

The authenticated jobs endpoint and the opt-in local runner call the same job cycle. Each tick checks due work, then scans up to six 50-record pages during a scheduled pass. Periodic rescans cover moving pagination. Old seed records are not treated as fresh contacts. The two deadlines default to a first reminder at 30 minutes and a desk handoff approximately 30 minutes later, subject to scheduler latency. Messages and job state share a revision guard. After takeover only the desk replies, with STOP enforcement still active.

## What to show in a walkthrough

Trace one failed booking from the customer's words to the stored action and remote timeline. Explain that a confirmed schedule is a recovery proxy. Address updates and pending payment links do not prove delivery. The console reports all-time pilot case metrics, including sandbox tests, using one row per case to avoid multiplying events and actions. A production rollout needs an AWB cohort and final outcome feed. Review duplicate effects, contact delay, opt-out breaches, unresolved age, cost and mature delivery outcomes with operations.

If a courier reports a wrong booking, pause automatic dispatch, confirm the active run with the desk, compare the customer's latest instruction and stored action with the TMS timeline and arrange manual correction. No undo endpoint has been verified. Record and replay the incident before enabling that path again.

## Access, polling and telemetry

Pilot invites use a separate HMAC domain, the case ID and an issuance timestamp rounded down to five minutes. Validation rejects future timestamps, mismatched cases and links aged 24 hours or more. Revoking a single link before expiry would require additional state. The evaluator protocol retains its existing opaque conversation ID. Disable the evaluation endpoints outside the judging window.

The server verifies operator email, confirmation, authenticated role and non-anonymous status on every protected request outside loopback development. Each queue page uses a tenant-specific ETag derived from the ordered case IDs and revisions. A matching refresh reads only IDs and revisions. The client keeps summary pages in tab memory. Detail requests still check suppression. Signed links, transcripts and private keys stay out of diagnostics.

Rolling local admission limits are 120 evaluation starts per source address and 60 messages per case per minute. STOP bypasses the message limit. The shared TMS reservation still applies. Application counters use bounded timing samples and fixed categories. They reset at process restart. A separate local runner writes aggregate status to its own terminal. A production scheduler calling the protected endpoint updates the web process counters.

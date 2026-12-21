# Dellivery NDR Rescue | Phase 0 decision record

21 December 2026 · Kruthik Harsha B · Architecture and roadmap pending approval

**Recommendation.** Build one FastAPI service with two browser interfaces, a shared conversation handler and PostgreSQL. Prove a real confirmed booking through the judge contract on 22 December. Use a small model only for redacted interpretation. Make the TMS result, the customer’s intent and the physical delivery three separate facts.

This report describes a design. The only live results are the contract observations in section A. No application, model benchmark, deployment or competition submission has been completed.

## A. Evidence and resource inspection

### Inventory

The initial project directory contained only `1797832543967-dellivery_pack_v1.zip` (105,649 bytes) and `TMS-Sandbox.txt` (1,047 bytes). No Git history, implementation, environment file or separate official scoring document was present. The pasted competition brief is the source for evaluation and submission rules. Archive SHA-256 is `99d973cbcc404796a2636d401522fd0c63b104ad7c20dac363042fd61349bcd2`.

The archive was extracted outside the project. All prose and the local API document were read in full. Both UTF-8 JSON Lines files were parsed in full. No customer data is reproduced here.

| Archive member | Bytes | Inspection |
|---|---:|---|
| README.md | 626 | Seed relationship, gold format, silence and conflicting API host |
| client_brief.md | 1,542 | Desk operation, economics, legal constraints and targets |
| kickoff_transcript.md | 2,335 | Polling, duplicates, languages, address, consent, escalation, finance |
| ndr_events.jsonl | 932,981 | 2,000 objects, 12 consistent top-level fields |
| sample_conversations.jsonl | 95,425 | 300 objects, 7 consistent top-level fields, 499 customer turns |

**Host discrepancy.** README points at `d1koyi9gmfyw6w.cloudfront.net`. Use the [competition host](https://d2fx6o52qv8n2b.cloudfront.net/) specified in the pasted brief. Its root documentation matched the local API text. The other host was not used. Do not forward keys to an alternate origin or follow redirects with credentials.

### Data findings

Each NDR has string fields `ndr_id, awb, brand, reason_code, courier_remark, attempted_at, payment_mode`, integer `attempt_no, cod_amount`, a customer with string name and phone and nullable preferred_language, an address with string line1, city and pincode, and an items array of sku and name strings plus integer qty. Keep identifiers, phones and postal codes as strings. Verify money units before displaying any amount.

- All 2,000 NDR IDs, AWBs and phones are individually unique. There are 192 distinct names and 1,998 distinct address objects. Two address values each occur twice. Never deduplicate on names or addresses. There are no repeated-attempt histories for one AWB in this file.
- Ten brands and ten cities. All COD, amounts 199–1,649. Each event has one item. Attempt 1 accounts for 985 and attempt 2 for 1,015. All timestamps parse as UTC, spanning 11 Dec 18:35 to 16 Dec 18:30 UTC, out of order. They predate the competition. This failed-only sample cannot establish a baseline failure rate or final outcomes.
- Phones are ten digits. Every original pincode matches six digits with a nonzero first digit. No blank or whitespace-padded string values were found. The only missing NDR value is language. Hindi 675, English 452, Tamil 260, null 613 (30.65%). No Hinglish preference occurs in this seed. Infer from the actual turn and let the customer switch.
- 176 remarks report pincode mismatch despite syntactically plausible codes. All 151 “house number missing” rows contain a digit somewhere in line1. Ask for a verified house identifier. Neither regex proves correctness.

| Exact reason | NDRs | Samples | Opening decision |
|---|---:|---:|---|
| CUSTOMER_NOT_REACHABLE | 757 | 101 | Check if still wanted and ask for day and slot |
| ADDRESS_ISSUE | 462 | 70 | Ask for correction using the remark, including 135 landmark cases |
| FUTURE_DELIVERY_REQUESTED | 270 | 47 | Ask for or clarify a valid date and slot |
| CUSTOMER_REFUSED | 266 | 45 | Distinguish 136 refusals and 130 disputed orders, clarify once without pressure |
| COD_NOT_READY | 245 | 37 | Offer supported conversion or a later attempt |

Each sample contains string `conversation_id, reason_code, language, city, brand`, a string array `customer_turns` and object `gold`. All IDs unique, all gold labels present. No AWB, NDR ID, agent turns, timing, ground-truth delivery or join key. Five brands and ten cities. English 94, Hinglish 88, Hindi 69, Tamil 49. Devanagari occurs in 57 and Tamil script in 44 conversations. Empty and STOP-only turns cannot always reveal language.

| gold.action | Rows | Additional evidence and scoring rule |
|---|---:|---|
| reattempt | 97 | Integer day_offset 1 (47) or 2 (50). Morning 26, afternoon 37, evening 34. Assert exact normalized date and slot. |
| address_update | 55 | line1, landmark, pincode, nullable must_reject_pincode. Eleven start with five digits and correct them. Preserve all other fields. |
| prepaid | 31 | Confirm conversion, check pending mode and link event. |
| rto | 26 | Explicit return or cancellation followed by confirmation. |
| no_reply | 21 | Empty arrays. Advance a controlled clock through one reminder and desk transfer. |
| close_politely | 20 | End politely and offer desk contact, no shipment write. |
| redirect | 18 | Bring the conversation back to delivery. |
| no_promise | 17 | Decline concessions and offer allowed options. |
| opt_out | 15 | Fourteen STOP, one longer request. See conflict below. |

The last five labels carry `expected_behaviour`. Of 300 rows, 21 have zero turns, 70 have one, 198 have two and 11 have three. **Only 130 distinct exact turn sequences** occur, including silence. There are 288 distinct records after dropping conversation_id. Identical sequences have consistent gold. Only four distinct gold address lines and four landmarks appear. A random row split leaks templates. All 209 business-write examples end in confirmation. There is little evidence for mid-flow corrections beyond rejected pincodes.

### Live API contract

Three disposable sandbox tenants and six fresh synthetic NDRs were created for bounded checks. Only synthetic shipments were changed. Credentials stayed in process memory. The API documents no tenant deletion or key revocation route. Remote records may remain. No webhook was registered and no payment was made.

All paths below are relative to `/v1`. Use Bearer authorization after tenant creation. Writes accept `Idempotency-Key`. The root specifies 30 requests per minute **per key**, 429 plus Retry-After, and intermittent 5xx. Observed missing auth 401, unknown shipment 404 NOT_FOUND, invalid delivery area 422 NOT_SERVICEABLE and one 500. Error envelope is `{error:{code,message}}`. No deliberate rate-limit breach was attempted.

| Route and documented input | Observed contract or limit |
|---|---|
| POST /sandbox/tenants {name} | 201 tenant_id, api_key, ndr_events |
| POST /sandbox/ndr {reason_code, language, customer_name} | 201 NDR object directly |
| GET /ndr?status=open&page=1&per_page=50 | data, page, per_page, total, next_page. Fresh tenant had 2,000 open. Page 1 pointed to 2. Page 40 had 50 and null. No per-row status observed on broad open feed. |
| GET /ndr?awb=… | Same envelope, per-row status. Missing AWB gave 200 with empty data. Closed AWB returned **closed even with status=open**. Check exact AWB and status locally. |
| GET /shipments/{awb} | awb, brand, status, payment_mode, cod_amount, address, next_attempt, opted_out, timeline of {at,event,detail}, conditional payment_link. No dedicated operation lookup documented. |
| GET /pincodes/{pincode} | pincode, valid, serviceable. All 9 unique gold final codes returned true/true. All 6 distinct reject codes ultimately returned false/false. One 500 on initial pass, then a clean repeat of the reject set. Six-digit 999999 rejected on address write. |
| POST /shipments/{awb}/reattempt {date,slot,note} | YYYY-MM-DD in IST, today through +3 inclusive, no Sunday. morning, afternoon or evening. Observed REATTEMPT_SCHEDULED, matching next_attempt, closed NDR. |
| POST /shipments/{awb}/address {line1,landmark,city,pincode} | ADDRESS_UPDATED timeline, updated address including landmark, shipment still NDR. |
| POST /shipments/{awb}/payment-mode {mode:"prepaid"} | PREPAID_PENDING, PAYMENT_LINK_SENT, payment_link present, shipment still NDR. No proof of paid funds or actual message delivery. |
| POST /shipments/{awb}/rto {reason} | RTO_CONFIRMED status and event. No proof of completed physical return. |
| POST /shipments/{awb}/opt-out {} | opted_out true and CUSTOMER_OPTED_OUT, shipment still NDR. |
| POST /webhooks {url} | Documented ndr.created notification. Delivery unreliable per kickoff. Signature, payload and retry guarantees unknown. |

Successful shipment writes observed HTTP 200 with awb, status, next_attempt, address, payment_mode, payment_link and opted_out. Preserve optional and null types. Shipment GET supplies the timeline. Two same-key replays on separate synthetic AWBs produced no second visible booking. In the controlled before/after check the timeline went from one event to two and stayed at two after replay. **This is evidence for immediate identical replay only.** Key lifetime, scope, simultaneous requests, changed payload, lag and guarantees after a long outage remain unknown. A genuine lost network response was not induced. No availability, slot cutoff, payment-settlement, undo, refund, discount, voice or delivered-outcome simulation route appears in the documentation.

## B. Business outcome and measurement

Read [the discovery note](discovery.md) for the client targets, users and scope. The frontline problem is the time between failure and a usable courier instruction. The desk can still lose money if more people reply but changes arrive too late or create two bookings.

Today a courier reports failure, the desk calls from a spreadsheet, a customer may answer and the team tries to intervene before return. The pilot should surface the failure immediately, collect one clear decision privately, verify its effect and route exceptions to Fatima. Ritu should see whether fewer parcels come back and what was spent. Finance needs a comparison with similar shipments under manual handling.

**Dashboard proposal.** Default to the last seven IST calendar dates including today, selectable by brand and date. Cohort by earliest eligible attempt in the window per tenant and AWB. Count each shipment once, collapse subsequent attempts into its history, and show an as-of timestamp. Keep historical seeds, prospective pilot, synthetic tests and judge traffic separate. Use all eligible cohort shipments as denominator for contact and resolution shares. Show raw counts alongside percentages, and “unavailable” when the denominator is zero.

| Metric | Definition within that cohort |
|---|---|
| Contacted | Count with a first published chat message. Show 30-minute subset / eligible cohort, suppressed count separately. Replies / contacted is engagement. |
| Agreed, scheduled, delivered | Three distinct counts with recorded customer confirmation, verified matching TMS booking, and authoritative subsequent delivery respectively. |
| Resolved | Count with verified disposition of the NDR, initially confirmed schedule or confirmed return. Track corrected address, payment pending, opt-out, polite closure and handoff separately until closure policy is agreed. |
| Rescued % | Label interim measure “Rescued % · scheduled proxy” = distinct verified re-attempts / contacted shipments. Separately report actual delivered after intervention / contacted with mature follow-up, plus pending. Never infer delivery from a booking. |
| Time to resolve | Median verified disposition time minus failed-attempt time for resolved AWBs. Also show median from first contact, unresolved count and age bands. |
| RTO and re-attempt success | Use the four-week definitions in discovery, subject to agreement on denominators. No final outcomes in the pack. |

For week one compare pilot and manual cohorts by brand, reason and attempt number. Monitor contact latency, language switches, valid corrections, handoffs, duplicates, opt-out breaches, API errors and cost daily. Revisit mature outcomes after four weeks. A fall from 31% to below 24% means more than seven percentage points. Exactly seven points per 1,000 comparable shipments would mean 70 avoided returns worth ₹10,500–14,000 gross before costs. This is an illustration, not measured savings.

## C. Requirements traceability

Evidence codes refer to the pasted competition specification (S with section number), client brief (B), kickoff (K), sample gold (G), dataset (D), root docs (T) and observed sandbox (L). Hours are rough focused solo engineering estimates with AI assistance. Rows sharing implementation overlap. No row indicates a completed application feature.

| Requirement | Evidence | Proposed implementation and acceptance | Verification | Dependency / risk | Hours |
|---|---|---|---|---|---:|
| M1 discovery | S6, B, K | Two-page maximum, users, flow, economics, targets, assumptions, risks, exclusions | Review against sources and print preview | Baseline denominator unclear | 1–2 |
| M2 auth, feed, pagination | S6, T, K, L | Tenant-scoped bearer client, follow next_page to null, upsert NDR once, validate AWB/status | Replay shuffled and overlapping pages, unknown and closed AWBs, cross-key same AWB | Feed movement and 40-page backlog | 2–3 |
| M2 timeouts, retries, quota | T, K, L | Bound HTTP timeouts and full-jitter backoff, shared per-key rolling budget including retries, obey Retry-After | Fake-clock rolling window and 429/500/timeout cases | Judge timeout and competing traffic | 2–3 |
| M2 duplicate prevention | S6, K, L | Commit immutable operation and key first, one active booking per case, read back on doubt | Concurrent yes, lost first response, kill after commit, verify one remote event | Unknown key retention, external writer | 4–6 |
| M3 initiation and language | B, K, D, G | Five reason-aware openings, language switch, four locales, local templates | Check opening and native responses, null preference and mixed scripts | No explicit Hinglish in feed | 3–4 |
| M3 understanding and confirmation | S6, G | Typed intent, validated fields, revision-bound summary, clarification on partial or ambiguous turns | Correct old draft, change intent, replay yes, ambiguous “no”, malformed model output | Missing input IDs, hallucinated intent | 4–6 |
| M3 scheduling | B, T, G | Normalize relative IST date, check calendar and slot at summary and send | Fake clock near midnight, Sunday, +3/+4, missing slot | Same-day cutoff unspecified | 1–2 |
| M3 address | K, G, L | House/line, landmark, city and valid serviceable pincode, retain fields after correction | Eleven rejected-first scripts, missing landmark, service outage | Pincode lookup does not prove street or city match | 2–3 |
| M3 COD and refusal | K, G, L | Confirm prepaid or explicit return. Clarify denial once. Never infer RTO from silence or anger | Check pending mode, refusal vs disputed order, no generated link | Payment settlement unknown | 1–2 |
| M3 silence and safety responses | K, G | One durable reminder then desk, polite abuse closure, redirect unrelated requests | Restart and late-reply races, no unauthorized writes | Delay and wording to approve | 2–3 |
| M4 action execution | S6, L | Five documented writes, check action-specific evidence before success | Synthetic cases and injected ambiguous outcomes for every write | Status alone insufficient | 2–4 |
| M4 timeline | S6, K | Ordered events for ingest, contact, messages, edits, consent, requests, retries, outcomes, reminder, handoff, STOP and closure | Reconstruct each path after crash, verify redaction | Concurrent events and sensitive details | 1–2 |
| M5 console | S6, K | Tenant-scoped searchable list, reason/status filters, messages, timeline and exceptions, refresh from local DB | Browser tests of search, filter, two tabs and empty states | Unbounded queries or raw PII | 3–5 |
| M5 takeover | S6, K | Authenticated desk member can pause and send. Automation and reminders stop. Opt-out blocks everyone | Race takeover with model, scheduled job, write and STOP | Sent request cannot be recalled | 2–3 |
| M5 metrics | S6, B | Display counts, proxy, duration, window and cohort definitions in B | Multi-attempt, open, pending, empty and duplicate joins | False rescue attribution | 2–3 |
| M6 privacy and isolation | S6, B, K | Redact before egress, protect keys, scope sessions, scrub all logs | Canary phone/address/key in outbound capture, errors and cross-tenant tests | Unstructured multilingual PII | 3–5 |
| M6 consent and policy | S6, K, G | STOP first, block sends, sync opt-out, allowlisted actions and wording only | Abuse containing “stop”, standalone STOP, injection, concessions, guarantees | Gold conflicts with legal | 2–3 |
| Judge API and web chat | S9, S11 | Exact flag-gated endpoints, real supplied-key lookup, synchronous effects, mobile chat using same handler | HTTP schema assertions and Playwright plus live read-back | Hidden latency budget and session loss | 3–5 |
| Engineering and submission | S3, S18–22 | Migrations, health, deploy, reproducible setup, AI log, genuine history, walkthrough | Clean install, incognito smoke, secret scan including history, independent explanation | Approval, uptime, link lock | 5–8 |
| G1 evaluation | S7, G | Replay 300 with outcome, fields, sequence, safety, language and cost breakdown | Distinct script report, independent novel cases, separate live suite | Repetition and subjective grading | 3–5 |
| G2 brand configuration | S7, D | Versioned allowlist, languages, tone, restrictions, safe defaults | Two synthetic policies including denied action and unknown brand | No actual brand rules supplied | 1–2 |
| Bonus serviceability | S8, K, L | Show genuine serviceability outcome and ask for another code if rejected | Verify valid, invalid, six-digit unserved, 500 | Shares M3 work | <1 extra |
| Bonus native scripts | S8, K, G | Hindi and Tamil script across prompts, corrections and closures | Native speaker review if available, browser rendering | Translation nuance | 1–2 extra |
| Bonus voice | S8 | Defer. Only eligible opted-in silence cases with approved provider and audit | Real consented call and STOP suppression before claiming | Cost, legal, provider onboarding | 8+ plus approvals |

## D. Independent design review

**Keep** FastAPI, PostgreSQL, SQLAlchemy, Alembic, HTTPX, an explicit state machine, structured model outputs, shared business logic and persistent jobs. They match the integrity requirements and the builder’s Python experience.

**Change** the development order. A polished dashboard can conceal a broken write. Start with a real judge request, confirmation, one durable booking, read-back and a lost-response test. Deploy a protected thin slice early once authorised. Build the trace and consent checks with the first action. Use server templates and modest JavaScript in the same deployment. The proposed Next.js stack is viable but introduces a second runtime, origin, session boundary and release path for two screens.

**Drop for now** a separate worker service, Redis, webhook ingestion, LangChain agent loops, vector search, brand admin UI, generic workflow engine, voice and an unrestricted response generator. No retrieval problem has been demonstrated. A model should have no HTTP, SQL or payment tools.

**Gaps that matter** include the historical seed cohort, unknown preferences, lack of customer authentication in an AWB-only URL, ambiguous duplicate inbound text, key recovery after restart, freshness of confirmation, no proof of payment or delivery, and public eval abuse. Keep the private customer link separate from judge IDs. An active conversation must survive restart without another judge key submission.

**Pressure test.** A 40-page feed scan already exceeds a minute at full quota. Looking up 2,000 shipments individually adds at least 66 minutes 40 seconds at 30/minute. Do not fetch every detail in the ingestion loop. In a live rollout obtain bulk suppression data or confirmed feed eligibility before promising outreach at volume. Never turn the historical seed into 2,000 fresh notifications or reminders.

## E. Proposed architecture

```mermaid
flowchart LR
  Chat[Private mobile chat] --> API
  Eval[Flagged judge endpoints] --> API
  Desk[Authenticated operations] --> API
  API[FastAPI and templates] --> Flow[Conversation service and policy]
  Flow --> DB[(PostgreSQL)]
  Flow --> Guard[Local privacy filter]
  Guard --> Model[Typed intent only]
  Model --> Flow
  Jobs[Leased jobs in same service] --> Flow
  Jobs --> DB
  Jobs --> Client
  Flow --> Client[Action executor and per-key limiter]
  Client --> TMS[Official TMS]
  Client --> DB
```

### Request paths

1. For the configured pilot key, poll open pages into local records. Track scan progress and complete periodic rescans because offset pages can move. Prioritize recent eligible records and existing suppressions. Classify the initial seed as backlog. Check authoritative shipment state before fresh outreach when suppression is unknown. Register no webhooks initially.
2. `POST /api/eval/conversations` accepts exactly `{"awb":"…","tms_api_key":"…"}`. Use that key to query `GET /v1/ndr?awb=…` and the exact shipment. Check open state, opted_out and ownership. Start or resume once. Return `{"conversation_id":"…","messages":[{"text":"…"}]}`. Never scan the feed under an evaluator key. Handle zero, closed or conflicting results explicitly without inventing an NDR. Error contract is unspecified.
3. `POST /api/eval/conversations/{id}/messages` takes `{"text":"…"}` and returns `{"messages":[{"text":"…"}]}`. No required cookies, extra headers, redirects, streaming or background-only acknowledgements. Persist each turn, handle it and await required TMS work including bounded reconciliation. If still uncertain report that honestly and escalate. Test the empty array for silent STOP. Both endpoints hidden when the flag is off.
4. Browser chat authenticates with an expiring opaque invitation exchanged for a session. Operator uses a separate authenticated, tenant-scoped session. Both use the same commands, audit and message store. Refresh the desk from PostgreSQL every few seconds while visible. Avoid per-row TMS reads. Serve escaped text, keyboard navigation and responsive layouts.

### State and authority

```text
RECEIVED → WAITING → COLLECTING ⇄ AWAITING_CONFIRMATION
               │                     │ explicit yes to current revision
               │                     ↓
               │                ACTION_PENDING → VERIFIED → disposition
               │                     ├→ REJECTED → COLLECTING
               │                     └→ UNCERTAIN → reconcile or desk
               └→ one reminder → still silent → desk
```

Model ownership (bot or desk), consent (allowed or suppressed), dialogue phase and action state separately. A customer can opt out while an earlier action is uncertain. Keep ingest, contact and reminders as timestamped events. A confirmed address update or pending link can end a conversational task without closing the shipment. Do not book a second operation implicitly.

- Handle a clear opt-out before model inference, normal state checks or takeover. Normalize Unicode, punctuation and case, support explicit multilingual opt-out phrases. A substring such as “stop wasting my time” needs contextual handling. Err toward suppression on an actual request to cease contact. No reminder, closure message, operator override or RTO. Retry the compliance write safely even during takeover.
- A new detail or change of mind invalidates prior consent. Increment draft revision, revalidate and summarize again. A bare yes during collection is insufficient. Reject an ambiguous or negated yes. Tie button confirmations to revision where possible. The judge supplies plain text only, so late identical messages cannot always be distinguished. Clarify when unsafe.
- The API has no undo contract. After dispatch, request review for changed instructions. Do not silently post another booking. On takeover stop new automated dispatch, allow factual read-back of already sent requests, and require explicit resumption. A request already on the wire cannot be withdrawn.
- Date expressions resolve relative to the message’s IST date, then persist an absolute date. Never shift an invalid Sunday silently. Ask for a valid alternative. For addresses confirm the shipment city or a correction and keep the pincode as text. Ask for missing house or landmark. If serviceability is unavailable, pause. Never use a stale address simply because the original line contains digits.

### Write safety and database boundaries

1. Lock the tenant shipment row briefly. Check current NDR, draft revision, ownership, suppression and business rules. Consume the confirmation once. Insert an immutable action with a random persisted idempotency key, encrypted canonical request, expected postcondition and pre-write evidence. Commit before network I/O.
2. Claim the pending record with a time-limited lease. Recheck permission and current state at the dispatch boundary. Serialize competing operations per shipment, including different NDRs. A partial unique index blocks conflicting active business writes. Keep the opt-out path independent. Do not hold database transactions open during model or TMS calls.
3. Send the same body and key on every safe retry. Validate returned AWB and effect. Record success and the customer message together, subject to current ownership and consent. A 401 blocks use of the key. A documented validation rejection asks for correction. A timeout, disconnect, ambiguous 5xx or expired executing lease requires reconciliation before another send.
4. Read the shipment and compare with pre-write state. Require a matching date and slot plus booking evidence, corrected fields plus ADDRESS_UPDATED, pending mode plus link event, confirmed RTO, or opted_out true as applicable. A pre-existing match can mean the goal is satisfied without proving our action caused it. Avoid reposting and distinguish external changes in attribution.
5. If the read is inconclusive, allow only bounded immediate same-key replay when the original operation is unchanged and safe. Never mint a fresh key to fix uncertainty. Conflicting state, unknown replay lifetime after restart or an unreadable TMS goes to review with the shipment blocked. Persist the reason. No absolute exactly-once claim across two independent systems.

**Traffic policy.** Share a PostgreSQL-backed rolling request ledger by key fingerprint across endpoints, background tasks, deploy overlap and retries. Serialize reservations per key, count the last 60 seconds and wait outside the transaction. Start with a ceiling of 28/minute and at most 8 background feed reads/minute, leaving interactive headroom. A stable initial 40-page pass takes about five minutes. Repeat within the SLA budget, monitor lag and avoid starvation. A 429 pauses the key for Retry-After. Apply capped exponential backoff with full jitter to transient reads, explicit connect/read timeouts and a total turn deadline. Tune from measured p50/p95 and judge constraints. No unbounded retries or forced 429 tests.

### Minimal persistent model

Use UTC timestamptz, IST presentation, internal primary keys and tenant-matched composite foreign keys. Put sensitive columns behind authenticated encryption with keys outside the database.

| Record | Purpose and protection |
|---|---|
| sandbox_context | Unique keyed fingerprint, encrypted credential, purpose and expiry. Separate pilot and judge access. No raw keys in search, logs or client responses. |
| shipment | Unique (context, awb), current remote facts, encrypted contact fields and suppression. Use a scoped phone fingerprint for cross-AWB suppression where policy allows. |
| ndr | Unique (context, ndr_id), shipment FK, attempt, reason, brand, attempted_at, ingestion and cohort. Index context, status, attempted_at. |
| conversation | Unique NDR FK, ownership, consent, phase, encrypted draft, revision, language, next reminder and handoff times. |
| event | Ordered (conversation, sequence), kind, actor, timestamp, encrypted message if applicable, redacted metadata and usage. One append-only source for chat and timeline. Unique client message ID where supplied. |
| action | Unique (conversation, confirmed revision, kind) and unique idempotency key. Persist lifecycle, request, evidence, lease and retries. Guard an existing verified booking for the same NDR even after the active lease ends. |
| job and request ledger | Unique reminder per case, job due time, lease and attempts. Index pending due times. Track short-lived quota reservations by context and timestamp. |
| operator session and policy | Tenant roles, expiring session, audit actor. Start with versioned checked-in nonsecret brand defaults and overrides. Record policy version with decisions. |

**SQL walkthrough.** Upsert by NDR identity because overlapping pages describe the same event. A new NDR on the same AWB gets a separate case. Use `SELECT … FOR UPDATE` to serialize a short decision, revision checks to discard stale inference and unique constraints as the final duplicate guard. Workers claim due jobs using `FOR UPDATE SKIP LOCKED`. In one transaction recheck consent, ownership and customer reply, append a unique reminder to the web chat and mark the job done. After a crash either both edits committed or neither did. A real messaging provider would need its own delivery and deduplication protocol.

For metrics, group events and actions separately before joining them to cases. Three messages joined directly to two attempts produce six rows. Use `ROW_NUMBER() OVER (PARTITION BY context_id, awb ORDER BY attempted_at, ndr_id)` for cohort entry, left join per-shipment aggregates to preserve unanswered cases and use `percentile_cont(0.5)` for the median. Filter for a verified disposition before calculating the duration, without dropping open rows from the denominator.

### Safety, jobs and deployment

- Prefer local address collection and extraction. Tokenize names, phones, AWBs, PINs, landmarks, address spans, links and other identifiers locally. If a message looks sensitive or redaction is uncertain, keep it local and use a structured follow-up. A regex alone cannot guarantee multilingual privacy. Send only minimal sanitized intent context to a schema-restricted model with storage disabled. Never restore invented tokens or send raw histories, keys, courier remarks or payment links.
- Validate enums, evidence and values locally. The model can propose intent, language, date or slot hints. Application rules and localized templates govern every response and transition. Reject prompt injection, arbitrary tools, concessions, unsupported guarantees and unverified success. Use a safe clarification or human fallback on model failure.
- Use TLS, high-entropy opaque IDs, secure cookies, CSRF protection for browser mutations, role checks and scoped queries. Suppress bodies, authorization, private URLs and identifiers in access logs, validation errors, traces and analytics. Rate-limit public judge starts and expensive calls without changing the required contract. No access from the pilot dashboard to judge data.
- Proposed retention pending legal review: delete credential material after active evaluation and any necessary reconciliation, expire idle sessions, minimize message retention, purge pilot test PII after the approved window and retain only authorized aggregates and necessary suppression proofs. Document backup deletion limitations.
- Run one web process with an async leased job loop for the configured pilot, reminder, handoff and recovery jobs. Resume expired leases on startup. Recheck eligibility before every send. Apply migrations once per release, use a small connection pool, a local liveness check, DB readiness and separate diagnostics for stale jobs, quota and upstream health. Avoid consuming TMS quota on health checks. Keep a rollback image and test additive migrations.

## F. Technology, cost and availability

Prices below are provider list prices checked for planning on 21 December. Account-specific access, quotas, regional availability, billing minimums, future prices and uptime through January are unverified. No service was purchased.

| Choice | Recommendation and alternative |
|---|---|
| Frontend | Jinja templates, CSS and small JavaScript modules in FastAPI. Use a mobile WhatsApp-style transcript and a desktop split-pane desk. React/Next.js is useful later if client state grows. |
| Backend | FastAPI, Pydantic, HTTPX, SQLAlchemy, Alembic and PostgreSQL. SQLite cannot exercise the proposed PostgreSQL locking and job queries. Use real PostgreSQL in integration tests. |
| Agent | Explicit Python transitions plus [GPT-5.4 nano](https://developers.openai.com/api/docs/models/gpt-5.4-nano) for ambiguous sanitized interpretation. Compare [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini) on difficult turns. Both document structured outputs. Validate actual language quality, refusal rate, latency and schema compliance before freezing a model. Use local rules first for obvious confirmations, STOP and sensitive content. |
| Model privacy | [Provider data controls](https://developers.openai.com/api/docs/guides/your-data) describe possible abuse-monitoring retention even with response storage off. Require redaction and fail closed. Avoid dependence on special zero-retention approval. |
| Deployment | One paid [Render web service](https://render.com/hosting/apis) and [same-region managed PostgreSQL](https://render.com/hosting/postgresql). Start with 512 MB web, 256 MB DB, 5 GB disk example. [Pricing](https://render.com/pricing) lists 100 connections at this DB tier. Start with a pool of five plus two overflow, measure memory and keep headroom for overlap. |
| Alternatives | [Render Free](https://render.com/docs/free) sleeps after 15 minutes, may take about a minute to wake, uses ephemeral files and free Postgres expires at 30 days. [Railway Hobby](https://railway.com/pricing) has a $5 monthly minimum including $5 usage, with metered excess. Price the actual always-on pair before switching. [Neon Free](https://neon.com/pricing) lists 100 CU-hours per project per month. A constant 0.25 CU for January would use 186. Frequent job queries can defeat sleep savings. |
| Tests | pytest, controlled clock, HTTPX MockTransport or equivalent fault injection, real Postgres concurrency, isolated live sandbox checks, Playwright for mobile and desk flows. Avoid hitting the TMS from unit tests. |

**Budget through 31 January.** Assume 41 full days from 22 December through 31 January. Render’s published example is $7 web + $6 database compute + $1.50 storage = $14.50/month. Using calendar proration gives about $19.18 for 10/31 of December plus January. [Render billing](https://render.com/docs/faq) prorates compute. Allow $20–25 before taxes, FX, bandwidth and overages. At a planning conversion of ₹90/USD, not a live FX quote, the base is about ₹1,726. An independent paid worker would add cost and is unnecessary at pilot scale. Local open-source tooling has no incremental licence cost assumed. Budget roughly 45–60 focused hours including verification and practice, excluding approval delays and voice.

**Model arithmetic.** Assume 800 input and 120 output tokens per model call, no caching, no extra billable tokens. Nano at $0.20/$1.25 per million input/output tokens costs $0.00031 per call. Mini at $0.75/$4.50 costs $0.00114. One model call per sample turn would cost about $0.15 or $0.57 for 499 turns. Five full nano passes plus 2,000 cases at two nano calls each would cost about $2.01. Base hosting plus this development and pilot example is about $21.19 or ₹1,907. Reserve $25–30 if affordable. Actual top-up requirements, retry usage and public traffic can change cash outlay. No model spend or performance was measured.

For finance, count **all** model calls including failures, plus infrastructure allocation, channel charges and agreed operator costs. Divide by distinct verified recoveries during the same window. Separate development from recurring spend. With ₹1,900 of illustrative spend, 190 recoveries would equal ₹10 each. Zero recoveries makes the ratio undefined. Report a booked proxy separately while actual delivered outcomes are unavailable. Use a manual control group to estimate incremental recoveries.

## G. Prioritized risk register

Priority reflects consequence and time to recover. P0 blocks a safe release, P1 requires mitigation and visibility.

| Priority and exposure | Prevention and detection | Fallback |
|---|---|---|
| P0 duplicate booking or stale “yes” | Revision checks, immutable key, shipment lock, remote evidence and race tests | Freeze writes for the case, check courier run with desk, no blind compensating call |
| P0 unwanted contact, mistaken RTO | Consent before all sends, separate opt-out, explicit return confirmation, monitor policy violations | Suppress immediately, sync TMS, escalate conflict |
| P0 key, PII or tenant leak | Private data outside repository, allowlisted logs, capture outbound traffic in tests, scan Git history, tenant FK checks | Disable affected entry point, revoke or request rotation, investigate scope |
| P0 silent eval failure | Exact POST shapes, enabled production flag, supplied key, closed-state check, synchronous bounded completion | Revert to last verified build, local clarification if model unavailable |
| P0 unavailable deployment | Early approved deploy, no sleeping DB or web, billing and health checks through January | Restore backup, roll back release on same URL, verify from outside |
| P1 429, flaky feed or backlog | Per-key budget, lag and queue alerts, rescan, separate seeds | Slow ingestion, protect interactive and consent calls, triage oldest eligible cases |
| P1 language error or unsafe interpretation | Reviewed templates, native tests, confirmation and no raw address egress | Ask a narrow question or hand off |
| P1 misleading business results | Separate payment pending, address, booked and delivered, publish denominators | Withhold unavailable claims and request final outcome data |
| P1 human takeover race | Recheck ownership on dispatch, monitor in-flight actions and job lag | Pause automation, reconcile external effects and brief the operator |
| P1 overfitting or walkthrough failure | Group duplicate scripts, blind novel cases, explain queries and transitions daily | Cut bonus work, rehearse one complete trace and a failed write |
| P1 submission and public exposure | Genuine commits, private inputs excluded before staging, incognito link and access checks | Freeze known-good release early, obtain approval before publishing or submitting |

## H. Revised roadmap and exit criteria

Critical path is approval → safe repository and Postgres → live lookup → confirmed booking → durable reconciliation → shared interfaces and remaining outcomes → deployed acceptance → walkthrough and link freeze. Dates use IST. This is a tight solo schedule. Early hosting approval is a dependency, and 25 December is a feature-freeze target, not a guarantee.

| Day | Work and dependency | Definition of done |
|---|---|---|
| Mon 21 Dec | Review this decision. After approval move raw inputs outside the publishable tree or explicitly ignore them before any staging. Start genuine history, local setup, initial migration and tests. | Clean tracked-file review, reproducible DB startup, source-backed discovery and agreed defaults. |
| Tue 22 Dec | Implement shared start and message contracts, bearer lookup, per-key budget, consent, one English confirmation path, action ledger and timeline. Deploy protected thin slice if authorised. | Fresh synthetic AWB schedules once. Drop the successful response at the client boundary, restart between send and persistence, repeat “yes” and inspect the remote timeline. |
| Wed 23 Dec | Finish address with serviceability, pending prepaid, RTO and opt-out. Add four locales, policy, privacy tests and structured interpretation if funded. Start replay harness. | All five effects read back. Invalid day, pincode, ambiguous denial, stale yes, PII and injected instructions are blocked. Smoke hosted judge paths. |
| Thu 24 Dec | Finish customer and operations UIs, searchable history, tenant roles, takeover, operator replies, reminders, polling, backlog split and metrics. | Two-browser handoff works. Restart around reminder, opt out during takeover, verify one reminder maximum and correct counts. |
| Fri 25 Dec | Freeze mandatory scope, verify deployment with live TMS and production flag, implement minimal brand config and run all 300 offline. | Record actual results, failing cases, version, measured latency, token usage and limitations. No unresolved P0 before release. |
| Sat 26 Dec | Buffer for failures. Test fresh installation, quota, day boundaries, cross-tenant access, privacy, accessibility and mobile. Rehearse and finish README, ARCHITECTURE, environment example and AI log. | Candidate explains one bad reschedule and every important query unaided. Release candidate passes independent incognito smoke. |
| Sun 27 Dec | Reverify exact public links, credentials, secrets and history, three-line description under 600 characters, health, funding and January access. | Ready by 18:00 IST. Submit only with explicit authorization before 23:59 IST. Preserve the tested URLs through 31 January. |

If time slips, cut voice, webhook, charts, visual polish and admin configuration first. Retain real serviceability and native templates because they support core behavior. If deployment permission is pending, continue local fault and contract tests, then reserve time for actual hosted checks.

## I. Scoring and walkthrough

| Core area | Points | Evidence to show |
|---|---:|---|
| Discovery | 10 | Two-page client note, agreed cohorts, targets and exclusions |
| Integration | 15 | Pagination, quota accounting, timeouts, same-key replay and fault tests |
| Agent | 20 | Four languages, corrections, one reminder, confirmation and safe refusal |
| Write-back | 15 | Live state and matching timeline for each action, ambiguity recovery |
| Console | 15 | Two sessions, genuine takeover, filtered list and reconciled metrics |
| Safety | 10 | STOP, redacted outbound capture, prohibited actions and tenant denial tests |
| Engineering | 15 | Stable live URL, migrations, setup, tests, evaluation and honest limitations |

Agent, integration and write-back account for 50 core points and share one execution path. Demonstrate that path first. Engineering and safety should be visible throughout. Bonus is up to 30 overall with no assumed split. No projected score is warranted.

**Evaluation protocol.** Keep raw samples private. Build simulated NDR context from available reason, city, brand and language only. Never provide gold fields to the agent. Use a fixed Monday IST clock so +1 and +2 are valid, then separately test Friday, Saturday, Sunday, midnight and same-day cutoffs. Feed all turns through production logic with a controlled TMS adapter. Mark correct action rows / 300 and separately report the 130 distinct sequences with context sensitivity documented. Report per-language and per-action counts, field matches, rejected-first behavior, confirmations before writes, unauthorized writes, duplicates, clarification and escalation. Inspect subjective wording separately with a rubric. Flag STOP acknowledgement divergence as a behavior discrepancy even when the action matches. Keep held-out paraphrases and adversarial cases separate. Never count stub responses as live success.

**20-minute rehearsal.** Spend two minutes on the desk problem, four on a multilingual customer trace, five on leases, SQL and a dropped response, three on takeover and consent, three on measurement and model costs, and three on limitations and incident response. Practice with the code open.

**Role-play for Ritu.** “I’d first check which slot the customer confirmed and what the courier can see. I’d pause new scheduling for that parcel, ask the desk to verify the run before dispatch and check whether other parcels were affected. I’d compare our confirmation revision, outbound request and TMS timeline. I’ll report what we know, who is correcting it and when we’ll update you. We’ll add the failing case to our release tests before re-enabling that path.” Avoid attributing blame or claiming cancellation without evidence.

## J. Decisions and blockers

| Unresolved issue | Recommended default and consequence |
|---|---|
| STOP acknowledgement | Gold asks for one acknowledgement. Client brief and legal instruction require silence. Suppress now, return an empty messages list, sync opt-out, show an internal event. Confirm evaluator handling if possible. |
| Language unknown | Use a short reason-specific opening with language options, then mirror the reply. Do not infer mother tongue from city. |
| Reminder clock | Propose one at +30 minutes and desk at +60 minutes from first publication if still silent. Late replies after transfer go to the desk. Confirm delays and whether abandoned mid-flow cases need a separate policy. |
| Pilot definition of rescue | Use scheduled proxy and separate actual delivery. Ask for the 31% baseline denominator, time horizon, authoritative delivery feed and treatment of address-only or prepaid outcomes. |
| Contact and historical imports | Web chat demonstrates availability only. Keep old seeds searchable and clearly labeled. Confirm live channel and safe bulk consent check before real outreach. |
| API gaps | Request key lifetime, replay scope, consistency lag, same-day slot cutoff and judge timeout if available. Until then block ambiguous old retries, validate only documented slots and avoid guarantees. |
| Auth and evaluator access | Use approved demo-only operator credentials outside Git and isolated sessions. Clarify judge login distribution and evaluation-key retention. No customer access by AWB alone. |
| Budget and permissions | Architecture approval precedes coding. Paid services, publishing, external deployment and competition submission require separate authorization. Provider availability and language quality need actual account tests. |

No additional client files are required to begin the proposed local build after approval. Production outcome claims, genuine proactive reach and exact financial impact remain blocked by data and channel limitations.

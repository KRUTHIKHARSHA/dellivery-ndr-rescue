# Round 2 technical walkthrough prep

Use this as a study guide, not a script to memorize. The evaluators expect you to understand and explain the code yourself. Rehearse in your own words and be honest about the boundaries below.

## The 20-minute plan

| Time | Topic | What to show or explain |
| --- | --- | --- |
| 0:00-2:00 | Business problem | Failed COD deliveries, manual calling, avoidable RTO cost, customer and operations goals. Define what the pilot can prove. |
| 2:00-4:00 | Architecture | Vercel frontend, Railway FastAPI API, Supabase Postgres, fixed TMS sandbox, optional Gemini classification, scheduled jobs. |
| 4:00-8:00 | Live product | Demo sign-in, open a sample case, inspect reason and language, show conversation and timeline, then demonstrate desk takeover. |
| 8:00-12:00 | Reliable TMS actions | Show confirmation, action ledger, idempotency key, quota control, read-back after a lost response, and why uncertain writes are not blindly retried. |
| 12:00-15:00 | Agent and safety | Explain deterministic state transitions, when Gemini is used, PII filtering, brand policy, STOP and operator access. |
| 15:00-18:00 | Evidence and metrics | Report tests and live sandbox checks, define every dashboard metric, distinguish a booked re-attempt from delivery. |
| 18:00-20:00 | Trade-offs and next steps | Answer the wrong-reschedule role-play, state limitations, and describe the first-week measurement plan. |

Keep the product demo short. The evaluator may interrupt with questions. If so, answer directly and return to the relevant part of the flow.

## Submission checks to complete before the walkthrough

- Use [Railway](https://rescue-api-production.up.railway.app/) for the app and both evaluation routes. The Vercel site serves the frontend only. On 26 December the evaluator started a chat, collected a slot and accepted confirmation. The TMS failed to verify that booking. Show the resulting handoff and check the latest [release notes](preflight.md) before claiming a successful booking.
- The [public repository](https://github.com/KRUTHIKHARSHA/dellivery-ndr-rescue) includes the source and tests. Rehearse tracing a confirmation through `Rescue.execute` and `Rescue.finish`.
- Keep the Vercel and Railway URLs reachable and observe scheduler failures and credit use through the required availability period.

## A clear opening

Adapt this to your own voice:

> About 18% of COD orders fail on the first attempt, and operations currently calls customers manually. The cost of an RTO is about ₹150 to ₹200 per parcel. I built a pilot that discovers recent NDRs, starts a private WhatsApp-style web conversation, collects and confirms a resolution, writes validated actions to the TMS sandbox, and gives operators a timeline and takeover control. I treat a verified booking as a rescue proxy, not proof that the parcel was delivered.

The problem statement permits a WhatsApp-style web chat. Do not claim that this pilot sends real WhatsApp messages.

## Architecture to explain

1. **Frontend:** Static HTML, CSS, and JavaScript on Vercel. It contains the sign-in page, customer chat, and operations desk. It calls the API and does not use the Supabase service role key.
2. **API:** One FastAPI service on Railway. `app/main.py` validates requests and protects operator routes. Customer links are scoped capabilities. The exact evaluator endpoints are behind a deployment flag.
3. **Application logic:** `app/service.py` owns the conversation state, confirmation, action preparation, TMS execution, recovery, and operator handoff. The UI does not make business decisions.
4. **Storage:** Supabase Postgres is accessed through the server-side Data API. A case is an encrypted Fernet document with indexed revision, tenant, shipment fingerprint, owner, phase, and due time. HMAC fingerprints support lookup without storing raw phone or AWB values in those index fields.
5. **TMS:** `app/tms.py` calls only the fixed sandbox host. Shipment actions are allowlisted. The customer or model cannot supply an arbitrary host or tool call.
6. **Model:** Gemini is optional and only classifies a small allowlisted set of privacy-filtered terms into a structured intent. Local rules control state, validation, wording, confirmation, and actions. The model has no TMS tool access and no paid fallback.
7. **Background work:** Supabase Cron calls the protected Railway job endpoint every minute. The endpoint checks a timestamped HMAC signature. Feed scans and due reminders use persistent state and leases, so running the caller more than once does not itself grant permission to duplicate an action.

Know the source locations: `app/main.py`, `app/service.py`, `app/agent.py`, `app/interpret.py`, `app/tms.py`, `app/store.py`, `app/feed.py`, `app/jobs.py`, and `migrations/001_rescue.sql` plus `migrations/002_background_cron.sql`.

## Explain one conversation from start to finish

1. The feed scanner pages through open NDRs. It tracks its cursor and next run in `ndr_scans`, takes a short lease, and limits each pass to six pages of 50. Old seed records are not treated as fresh outreach.
2. The service validates the unique open NDR and shipment state. It checks suppression, resolves the allowed language and brand rules, then stores the case and opening message.
3. The agent collects a structured intent. For a re-attempt it needs a valid day within three days, not Sunday, and a supported time slot. For an address it validates the fields and checks pincode serviceability. It repeats the summary and asks for confirmation.
4. Only an explicit confirmation creates a persisted action record with a new operation key and the exact confirmed request body. A changed date or address requires confirmation again.
5. Before dispatch, the service rechecks case revision, ownership, suppression, brand policy, and remote shipment state. The TMS response is checked against the intended effect. Only a verified result is described as scheduled or returned.
6. Every turn and action is recorded in the per-shipment timeline. An uncertain result is handed to the desk and reconciled later.

The conversation phase and the owner are separate. A case may be in a collecting phase while the desk owns it, for example.

## The hard reliability question: lost TMS response

**Question:** The TMS schedules the re-attempt but the response is lost. What happens?

**Answer:** The action key and confirmed body were persisted before the POST. The write is not blindly retried. The service reads the shipment back and compares AWB, status, date, and slot. If they match, it records the effect as verified. If they do not match or the read is inconclusive, it records uncertainty, hands the case to the desk, and performs bounded later reconciliation. The sandbox does not provide a verified receipt that proves which actor created an already-matching state, so I cannot claim strict exactly-once causality. The approach prevents a second booking POST in the tested lost-response path.

Do not say the `Idempotency-Key` alone guarantees exactly once. The key helps the TMS deduplicate where supported; persistent intent and read-back are still necessary.

## Wrong-reschedule role-play

**Prompt:** An operator reports that the system scheduled the wrong time. What do you do?

1. Pause further automated handling by taking over the case. Do not send another booking immediately.
2. Read the customer’s latest confirmed choice, the stored action body, the action status, and the TMS shipment timeline.
3. If a POST is still in flight, treat the result as uncertain. Reconcile against the TMS before any new action.
4. If the TMS confirms the wrong booking, tell the operator what is verified. There is no verified undo endpoint in this sandbox. Use the approved manual correction path or ask operations to correct it. Do not promise the correction succeeded until the TMS confirms it.
5. Record the incident and identify the cause: stale confirmation, timezone or slot parsing, a conflicting writer, or TMS behavior. Add a regression case before enabling the affected path again.

The code checks owner and revision immediately before dispatch. That can cancel a write that has not yet been sent. It cannot recall a request already accepted by the external TMS.

## Engineering trade-offs worth explaining

- **Rules plus a constrained model:** obvious dates, yes/no, address fields, and STOP are handled locally. A small model hint is used for ambiguous intent only. That reduces privacy exposure and keeps the TMS action path deterministic.
- **One encrypted case document:** it makes a message, confirmation, action ledger, and revision update atomic in this small pilot. It is simpler than joining many event tables. The trade-off is that large histories require rewriting and transferring a larger document. At higher volume, I would move events to append-only rows and keep a compact case projection.
- **Optimistic concurrency:** every case has a revision. A conditional update succeeds only if the stored revision still matches. Unique tenant plus NDR and active shipment constraints protect ingestion from duplicates.
- **Conservative external writes:** GETs can retry with bounded exponential backoff and jitter. A POST is issued once per saved action. A timeout leads to reconciliation, not a blind retry.
- **Quota headroom:** the client caps below the sandbox limit and reserves database-backed quota slots. Background scans use a lower ceiling so recovery and customer actions retain capacity.
- **Private customer link:** the web chat uses an expiring signed capability, not a customer password. Anyone holding the link can read that conversation until it expires, so it must be treated as sensitive.

## Safety and access details

- STOP is checked before normal conversation logic. Suppression is saved before the TMS opt-out call; customer and operator messages are then blocked even if the remote opt-out needs reconciliation.
- Customer text is not sent raw to Gemini. The interpreter sends at most 24 tokens from an allowlist of delivery-related terms and expects one of four intent labels.
- The service role key stays on the backend. Operator routes check a confirmed, non-anonymous authenticated user and the configured operator email. Because the service role bypasses RLS, application tenant and scope checks remain essential.
- Fernet protects case documents at the application layer. Keep `ENCRYPTION_KEY` stable. Losing it makes stored cases unreadable.
- Brand rules restrict tone, languages, and allowed actions. Unknown or disallowed cases go to the desk.
- The agent does not offer refunds or discounts and does not claim that a scheduled parcel was delivered.

## Metrics and what they actually mean

The desk shows all-time pilot cases since launch, including sandbox tests. Queue filters do not change metric totals.

| Metric | Current definition | Important limit |
| --- | --- | --- |
| Contacted | A case with a published first message. | Published does not mean read or delivered. |
| Resolved | Verified re-attempt bookings plus confirmed returns. | Address updates and pending prepaid payments are tracked separately. |
| Rescue rate | Verified scheduled re-attempts divided by contacted cases. | This is a booking proxy, not a completed-delivery rate. |
| Median resolution | Median time from failed attempt to verified booking or return among resolved cases. | Open cases are not included in that median. |

For a real week-one report, separate eligible new NDRs from historical and suppressed records. Report contact within 30 minutes, reply rate, verified scheduled re-attempts, actual next-attempt delivery, RTO, open-case age, STOP rate, handoffs, duplicate actions, and cost per verified recovery. Count a shipment once in its cohort and show pending outcomes separately. Confirm denominators and maturation windows with operations before comparing to targets.

## Evidence you can quote accurately

- The 26 December check passed 39 unit tests, the offline browser flow and 300 replay rows covering 130 distinct sequences. Hidden conversations remain unmeasured.

**How would you explain the failed live booking?**

“The customer confirmed a morning slot. The transport service did not verify the change. I checked the shipment again and found no next attempt, so the app reported uncertainty and handed off for review. I would check the shipment timeline with operations before authorizing another attempt. I would measure how many confirmed requests remain unverified and how long they wait.”

Use a pilot case to demonstrate the desk. Evaluation conversations are isolated from the operator queue. For a verified booking example, label the earlier lost-response test with its date.

**Earlier evidence**

- Earlier synthetic TMS checks verified scheduling, address updates, pending prepaid links, returns and opt-out. No physical delivery was measured.
- Four live Gemini checks returned HTTP 200 and used 275 total tokens. The estimated model charge was ₹0 under the owner-confirmed unbilled free tier. That does not include hosting, database, or messaging costs and is not a billing statement.
- The recurring job caller is active. Its first three observed runs returned HTTP 200. Long-term uptime and credit use are not established yet.
- Railway serves the web app and API together. Vercel also hosts the frontend. Confirm hosting coverage through 31 January.

Always distinguish local replay, developer-authored regression tests, live synthetic sandbox checks, and real customer outcomes.

## Likely questions and short answers

**Why not let Gemini write the TMS action?**
The model is probabilistic and does not own confirmation or authorization. It only supplies a constrained intent hint. Local validation and the state machine decide whether an action is allowed.

**What if Gemini is down or throttled?**
There is no paid fallback. Deterministic rules still handle common cases. An ambiguous turn gets clarification or desk handoff.

**What prevents duplicate cases?**
The database has a unique tenant and NDR constraint, an active-shipment constraint, and a revision check. Feed scanning has a lease and cursor.

**Why Supabase if the backend uses the service role?**
Postgres provides durable state and atomic uniqueness and quota functions. The browser uses only the publishable key for Auth. Privileged case access stays on the server, where scope checks are enforced.

**Does the app prove RTO reduction or successful delivery?**
No. It demonstrates validated recovery actions in the sandbox. The current rescue rate is scheduled re-attempt bookings per contacted case. A measured business result needs a mature downstream delivery outcome feed and a defined comparison cohort.

**What would you do next?**
I would measure the share of confirmed requests that reach a verified TMS state, the age of unresolved cases and how often a human needs to intervene. For a real rollout I would add an approved messaging provider and follow each shipment through delivery or return.

## How to practice

1. Explain the architecture without reading this document.
2. Demo a single case and narrate the state before each action.
3. Draw the lost-response sequence from memory.
4. Answer the wrong-reschedule prompt without claiming an undo API.
5. Explain the four metrics and one limitation for each.
6. Pick two code paths and walk through them yourself: `Rescue.message` and `Rescue.execute` in `app/service.py`, then `TMS.call` in `app/tms.py`.
7. Be ready to open the relevant file and explain the code line by line. If you do not know an answer, say what you would inspect or test rather than guessing.

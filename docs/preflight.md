# Release checks

## Submission check on 26 December 2026

Use [the Railway application](https://rescue-api-production.up.railway.app/) as the single entry point. It serves the web app, operator sign-in and both evaluation paths. The Vercel frontend makes cross-origin requests and returned 404 for a direct evaluation POST.

| Check | Evidence |
| --- | --- |
| Application | The hosted operator signed in, opened a seeded sandbox AWB, received a mobile customer reply, inspected the timeline and took over. The customer saw the desk reply and automation stayed paused. The tracking drawer opened at 390 px. |
| Public demo | On Railway, the sign-in illustration rendered, the demo listed eight cases and its first timeline had four events. Database readiness returned 200. |
| Evaluation | Both required POST routes accepted valid test input. A proposed morning slot reached confirmation. Two confirmed test cases recorded `sandbox_unavailable` and entered desk review. Read-back found no next attempt. Test tenant and NDR creation also returned server errors. A successful hosted booking remains unverified in this run. |
| Follow-up | Both earlier cases exhausted three verification checks without a booking. The isolated hosted test received HTTP 500 from the TMS tenant endpoint on all three setup attempts. An offline simulation verified that the test detects an unconfirmed write and checks for exactly one booking after repeated confirmation on success. |
| Background jobs | All 60 schedule executions in the sampled hour succeeded at the database level. The HTTP response table contained 56 successes, one rate limit and three entries without a status. A scheduled invocation alone does not prove processing succeeded. |
| Local tests | 39 unit tests and the offline Edge smoke test passed. The development replay passed the checked fields and outcomes on 300 rows covering 130 distinct sequences with model calls disabled. |
| Repository | The GitHub repository is public. A targeted scan of 157 historical file versions found no matches for the configured credentials, selected secret patterns or excluded private input filenames. This is a limited check. |

## Historical release check on 22 December 2026

**Decision** — Production web and API are deployed on Vercel and Railway. The public demo, authenticated operator flow and synthetic customer view passed hosted tests. Supabase Cron now invokes the protected job endpoint once per minute. No GitHub repository has been published.

## Hosted deployment · 22 December 2026

- Vercel project `dellivery-ndr-rescue` runs on the connected Hobby plan. Production frontend URL is [dellivery-ndr-rescue-tan.vercel.app](https://dellivery-ndr-rescue-tan.vercel.app/).
- Railway project `dellivery-ndr-rescue` runs one `rescue-api` service at [rescue-api-production.up.railway.app](https://rescue-api-production.up.railway.app/). Health and database readiness returned HTTP 200.
- Railway's own recurring Cron is not available on the current plan, so Supabase Cron is the caller. The Railway service had idle sleep enabled to conserve credits; the minute schedule may keep it awake, so monitor usage and cold-start behavior.
- Update, 23 December 2026: Supabase Cron job `rescue-background-jobs` is active on a one-minute schedule. Its first run succeeded and the `pg_net` request returned HTTP 200. The job signs a timestamp with the Railway `CRON_SECRET`, stored in Supabase Vault, so the secret itself is not placed in queued request headers. This recurring request may keep the Railway service awake and increase credit use.
- Railway CLI reported Hobby trial, 30 days remaining, $5 unused credits and no paid subscription. After deployment, measured current usage was $0.00015197, estimated usage $0.00028306 and remaining trial credit $4.999848. These are workspace usage amounts, not a promise of zero billing after trial. The user should verify plan conversion and card settings before the trial ends.
- Production has `ENABLE_EVAL_API=false`. Production case creation from the synthetic-sandbox generator is off. Existing TMS AWBs can be opened by the authenticated operator.
- A single verified Supabase operator account was created from the connected Railway identity. Its generated password is in the Windows-user-restricted, Git-ignored [private operator login file](<../private/operator-login.txt>). The account signed in successfully and loaded the real queue. Reset that password privately if the file is lost or the account is shared.
- Runtime configuration was transferred through Railway's authenticated CLI. `DATABASE_URL`, customer data and the generated operator password were not uploaded in the release source.
- Three local commits record the change. Frontend source is commit `f11a5fd`; API source is commit `2fa3acf`. The static production frontend was uploaded from `f11a5fd` and the current API deployment completed successfully.

### Hosted tests

The 10 deployed frontend assets matched the reviewed Git commit. Headless Edge passed production operator sign-in, authenticated queue, existing-AWB dialog, timeline, signed synthetic customer chat on mobile, sign-out and isolated demo. The public demo showed all eight sample shipments at desktop and mobile widths.

The hosted API passed HTTPS health and readiness checks. Invalid operator access returned 401. An unsigned chat link returned 403. Evaluation routes stayed unavailable. Only the exact Vercel origin was permitted by CORS. The operator could access diagnostics and the queue. A real customer-view invite loaded without returning its own invite token.

A Railway proxy weakened strong ETags after adding gzip. The client still fetched and decrypted the unchanged queue repeatedly. The API now accepts the weak validator for GET requests. The previous release with the strict comparison returned 200 and identical queue data. The corrected source and local regression test were deployed. The hosted authenticated check confirmed queue access, but an automated post-fix 304 result was not captured in the deployment check run.

## Verification record

| Check | Result | Boundary |
| --- | --- | --- |
| Clean installation | Installed requirements-dev.txt in a fresh environment. pip check passed. 34 tests passed. | The clean installation emitted a Starlette TestClient deprecation warning for httpx. Revisit before the next dependency upgrade. |
| Original development replay | 300 of 300 checked rows passed, covering 130 distinct turn sequences. English 94, Hindi 69, Hinglish 88 and Tamil 49. | Fixed Monday clock, local model disabled and simulated serviceability. STOP is scored by immediate silence and suppression. |
| New synthetic regression matrix | 104 unique sequences passed, 26 scenarios per locale. | Included in the 34 tests as parameterized subtests. The same intent families run in four locales. This is developer-authored regression coverage. Hidden accuracy and native-language fluency remain unknown. |
| Web evaluation | Start and message response shapes, wrong scope, hidden credentials, throttling, concurrent confirmation and STOP at quota passed. | Local HTTP tests with test dependencies plus a real sandbox lost-response check. |
| TMS action checks | Verified remote scheduling, address correction, pending prepaid link, return and opt-out. | Synthetic sandbox records only. Address and opt-out initially reported a transient error. Supabase read-back found no saved cases for those attempts. Both passed on fresh synthetic retries. |
| Lost acknowledgement | Discarded a successful booking response and submitted confirmation twice. One POST, one booking event. Read-back and application restart showed the scheduled state. | The server cannot prove which writer caused an identical pre-existing remote state. |
| Background jobs | 31 simulated one-minute cycles, restart and four overlapping job calls produced one opening, one reminder and one handoff. A failed feed scan resumed after its lease. Delayed reconciliation completed without a second booking POST. The live Supabase Cron caller is now active and its first three runs returned HTTP 200. | Simulation uses a frozen clock and local storage fixture. Live long-term reliability and credit use are not yet measured. |
| Access and privacy | Anonymous read attempts returned 401 and permission denied on all four private tables. Verified expired and cross-case links, simulated wrong roles, unconfirmed emails and diagnostic redaction. | Live anonymous checks requested zero rows. Positive production login still requires a verified operator account. |
| Browser | Edge passed desktop sign-in separation, isolated demo, shipment queue, filters, activity view, mobile customer confirmation, takeover and operator response. | Local server and synthetic cases. |
| Refresh | Health, readiness, assets, operator diagnostics and the connected queue returned 200. Conditional queue refresh returned 304. | Each unchanged page still needs a small database read for IDs and revisions. |
| Loopback load | 12 threads, 120 health requests, 40 repeated confirmations, one action, 109 ms median and 156 ms p95 across the mixed requests. | One Uvicorn process with in-memory dependencies. Hosted latency and sustained throughput are unmeasured. |
| Static checks | Ruff E9, F and I, JavaScript syntax in module mode and Git whitespace checks passed. | No third-party penetration test or independent compliance review. |

### Four live Gemini requests

The owner confirmed an unbilled Free tier project. Each scenario used a single privacy-filtered model hint. Rules handled fields, corrections, consent and the final TMS action. Times cover the model request only.

| Language | Seconds | Input | Output | Confirmed result |
| --- | ---: | ---: | ---: | --- |
| English | 1.08 | 56 | 11 | Corrected time, verified evening booking |
| Hindi | 0.75 | 60 | 11 | Invalid PIN rejected, corrected address verified |
| Hinglish | 1.39 | 56 | 11 | Corrected time, verified evening booking |
| Tamil | 1.17 | 58 | 12 | Desk takeover with no shipment action |

The four HTTP 200 responses reported 230 input and 45 output tokens, 275 total. At the confirmed free-tier rate the estimated Gemini charge for these four tests is ₹0, or ₹0 per verified booking across the two bookings. This excludes hosting, database, messaging and support costs. No billing statement was inspected. Booking, payment-link creation and physical delivery are different outcomes.

### Issues found during verification

- An early ambiguity check misread house numbers and a Tamil phrase for the day after tomorrow. That version passed 251 of 300 replay rows. After tightening the checks the same suite passed all 300. The replay has informed development.
- An incomplete PIN correction could leave a previous PIN available. The draft now drops it and keeps the other fields. An early yes asks for missing details.
- Scope filtering can hide rows in a full page. The API now reports whether the underlying page is full, so the desk continues past hidden evaluation rows.
- Chat links previously lasted indefinitely. Older links must be replaced from Customer view. A new link lasts between 23 hours 55 minutes and 24 hours. Anyone with that link can use it during its lifetime.

## Before public launch

1. Set a dedicated verified Supabase operator and matching ADMIN_EMAIL privately. Confirm the operator can sign in and an unrelated account is denied on the intended origins. Demo credentials stay isolated.
2. Check current free allowances, billing controls, sleep behavior and required availability. Configure production secrets, HTTPS origins and the frontend API address privately. Never copy the local development bypass or migration database URL to a public client.
3. After deployment approval, use one web process and one authenticated schedule. Verify repeated job execution with synthetic cases. Test hosted readiness, CORS, mobile links, both evaluation routes, TMS quotas and access logs. Disable evaluation access after judging.
4. Agree data retention and incident handling, review wording with native speakers and rehearse the walkthrough. Measure actual delivery outcomes separately. Revisit encrypted queue projections and shared admission counters before scaling beyond a single worker.

## Walkthrough rehearsal

Open the isolated demo to show the queue, date range, reason and timeline. Switch to a synthetic connected case. Show a corrected proposal, explicit confirmation and the single remote booking. Explain lost-response read-back, then demonstrate human takeover and STOP on a separate case. Show the four live language results, explain the limitations of the replay and distinguish a scheduled attempt from a successful delivery.

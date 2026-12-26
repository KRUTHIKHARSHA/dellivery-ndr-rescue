# Pilot verification | 21 December 2026

See the [22 December local release check](preflight.md) for the current results and release blockers. The notes below describe the earlier build.

## What ran

| Check | Observed result |
|---|---|
| python -m unittest discover | 18 passed. Covers state, denial, policy restrictions, corrections, STOP, concurrent confirmations, crash recovery, takeover, quota and safety. |
| python -m evals.replay | 300 rows, 130 distinct exact turn sequences. All matched the checked outcome and field rules on the final run. |
| python -m tests.live_booking | A real 200 booking response was discarded by the HTTP transport. Read-back found the requested booking. Repeated confirmation produced one total booking POST, one schedule event, and a persisted scheduled state after reconstructing the app. |
| python -m tests.live_actions | Real sandbox read-back passed for reschedule, address correction, pending prepaid link, confirmed return and opt-out on synthetic cases. |
| python -m tests.browser_smoke | Local Edge desktop and 390px customer view. Opened a case, collected a time, took over, sent customer confirmation without triggering the bot and received a desk reply. Multiple-case retest passed. |
| Local service | HTTP 200 from health, DB readiness, desk, HTML and static assets. The evaluation route accepted validation traffic with the flag enabled. One authenticated jobs invocation succeeded and reported one new case. |
| Static checks | Node syntax and Ruff E9, F and I checks passed. A broader Ruff pass flagged broad exception boundaries used to avoid exposing sensitive errors. |
| Repository | Configured secret values checked against staged diff and local patch history. Pilot ZIP, JSONL, .env and browser test images excluded. This is a targeted check, not a full third-party secret audit. |

## Recurring caller check | 23 December 2026

The Railway API accepts timestamped HMAC-SHA256 signatures for `POST /api/jobs` and rejects signatures older than five minutes. Supabase Cron job `rescue-background-jobs` runs every minute. Its first scheduled run succeeded and the `pg_net` response returned HTTP 200. The signing secret is stored in Supabase Vault and is not copied into the queued request headers. Thirteen preflight tests passed, including valid and expired signatures. Long-term uptime, Railway credit use and repeated failure recovery remain to be observed.

## Failures and adjustments

- The first replay gave 283/300 action matches and 228/300 including fields. The code split addresses at the first comma. Some off-topic requests contained a date, and Tamil payment inflection was missed. Corrected landmark segmentation and interpretation, then removed a leading sentence from eight more address lines. Replayed the same data after these changes.
- Five generated sandbox shipments had one shared phone fingerprint. After one STOP the address run was suppressed. For new synthetic cases created by the operator tool, the server binds a test identity to the AWB after matching the just-created NDR. Ordinary NDR and evaluator routes keep tenant + phone suppression. Historic suppressed test records remain blocked. A new address test passed. The generator's shared number could affect unrelated evaluator cases if they share both key and phone.
- An initial browser test passed with one case. With existing cases a background refresh could leave the old conversation selected and the test timed out. The desk now fetches the new case explicitly and queues overlapping refreshes. The stricter test checks the selected state before typing and passed.

## How to interpret these results

Offline action score is the number of matching outcomes divided by 300. Field checks compare the requested calendar day and slot, corrected address line, landmark and pincode and the intermediate collection phase for rejected codes. Language checks compare selected locale, not translation quality. The fixed Monday clock avoids a Sunday conflict in offset examples. Fixture serviceability is syntactic. A separate live check uses real serviceability. Non-write labels use template matches or observed reminder and ownership transitions. STOP is scored by suppression and TMS action. Gold requests an acknowledgement, which we intentionally omit to follow the client's silence rule.

The sample was used during development. These numbers do not estimate hidden-set accuracy, multilingual fluency, model quality or actual deliveries. Model calls were disabled. A stub exercised the typed hint contract. There is no measured cost per recovery. No delivery or payment settlement was inferred.

## Remaining work before public release

- Expand the initial Gemini checks below to measure language quality, token usage, response times and failures. Extend natural-language coverage for ambiguous dates, more address variants and customer corrections.
- Configure production operator access, Vercel and Railway origins, scheduled job invocations, quotas, monitoring and rotating or expiring invitation and evaluation credentials. Current private chat capabilities have no expiry. No live scheduler or deployment is configured.
- Load-test the encrypted document approach. Large-case polling can be expensive. Move aggregate metrics to dedicated database projections before a larger pilot. Current counts cover all pilot cases including synthetic ones and can count repeat AWBs.
- Test actual concurrent HTTP workers, active feed churn, long outages, anonymous role denial and production sign-in. Verify access independently after deployment. Review PII retention, stage an incident drill and complete human language review. No operational uptime or actual RTO reduction has been measured.

## 21 December 2026 | Gemini follow-up

The project owner confirmed Free tier with no billing account linked. Enabled gemini-3.1-flash-lite locally and verified the four persisted synthetic conversations against live TMS state. Each began with an ambiguous turn that local rules alone would redirect. The model saw a filtered keyword list. The agent selected a localized question and handled subsequent corrections and actions locally. No actual customer was contacted.

| Language | Observed initial routing | Verified outcome |
|---|---|---|
| English | Asked for a new time | Changed morning to evening before confirmation. One verified scheduling action. |
| Hindi | Requested corrected address | Rejected a five-digit pincode. Confirmed a corrected address and matched remote fields. |
| Hinglish | Asked for a new time | Changed morning to evening before confirmation. One verified scheduling action. |
| Tamil | Routed to the desk | One handoff reply. No automated follow-up or shipment action. TMS still reported NDR. |

English and Hinglish incorporated sample customer turns from the private archive. Lead-ins and other details were constructed for these checks. The English model request returned HTTP 200 in 1.75 seconds with 56 input and 11 output tokens. The original test process output became unavailable during the run. The other cases were verified from encrypted persisted events, selected responses, action records and fresh TMS reads. Complete token totals and a billing statement were not available. The expected Gemini charge under the confirmed free tier is zero. Four examples cannot establish accuracy on future conversations.

The offline suite was expanded to 21 tests. On the same 300-row development replay the checked outcomes, fields and policy checks passed for 94/94 English, 69/69 Hindi, 88/88 Hinglish and 49/49 Tamil. That replay used no model calls.

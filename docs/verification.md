# Pilot verification | 21 December 2026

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

## Failures and adjustments

- The first replay gave 283/300 action matches and 228/300 including fields. The code split addresses at the first comma. Some off-topic requests contained a date, and Tamil payment inflection was missed. Corrected landmark segmentation and interpretation, then removed a leading sentence from eight more address lines. Replayed the same data after these changes.
- Five generated sandbox shipments had one shared phone fingerprint. After one STOP the address run was suppressed. For new synthetic cases created by the operator tool, the server binds a test identity to the AWB after matching the just-created NDR. Ordinary NDR and evaluator routes keep tenant + phone suppression. Historic suppressed test records remain blocked. A new address test passed. The generator's shared number could affect unrelated evaluator cases if they share both key and phone.
- An initial browser test passed with one case. With existing cases a background refresh could leave the old conversation selected and the test timed out. The desk now fetches the new case explicitly and queues overlapping refreshes. The stricter test checks the selected state before typing and passed.

## How to interpret these results

Offline action score is the number of matching outcomes divided by 300. Field checks compare the requested calendar day and slot, corrected address line, landmark and pincode and the intermediate collection phase for rejected codes. Language checks compare selected locale, not translation quality. The fixed Monday clock avoids a Sunday conflict in offset examples. Fixture serviceability is syntactic. A separate live check uses real serviceability. Non-write labels use template matches or observed reminder and ownership transitions. STOP is scored by suppression and TMS action. Gold requests an acknowledgement, which we intentionally omit to follow the client's silence rule.

The sample was used during development. These numbers do not estimate hidden-set accuracy, multilingual fluency, model quality or actual deliveries. Model calls were disabled. A stub exercised the typed hint contract. There is no measured cost per recovery. No delivery or payment settlement was inferred.

## Remaining work before public release

- Confirm free-tier access before enabling live Gemini interpretation and measure language quality, token usage, response times and failures. Extend natural-language coverage for ambiguous dates, more address variants and customer corrections.
- Configure production operator access, Vercel and Railway origins, scheduled job invocations, quotas, monitoring and rotating or expiring invitation and evaluation credentials. Current private chat capabilities have no expiry. No live scheduler or deployment is configured.
- Load-test the encrypted document approach. Large-case polling can be expensive. Move aggregate metrics to dedicated database projections before a larger pilot. Current counts cover all pilot cases including synthetic ones and can count repeat AWBs.
- Test actual concurrent HTTP workers, active feed churn, long outages, anonymous role denial and production sign-in. Verify access independently after deployment. Review PII retention, stage an incident drill and complete human language review. No operational uptime or actual RTO reduction has been measured.

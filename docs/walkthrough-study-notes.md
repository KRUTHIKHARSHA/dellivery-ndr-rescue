# Dellivery NDR Rescue walkthrough study notes

## How to use these notes

Practice explaining each section aloud in your own words. The walkthrough lasts about 20 minutes. Follow one shipment through the system and be ready to open the relevant code when asked.

## 1. The business problem

An NDR is a non-delivery report. A COD order can fail because the customer is unavailable, the address is wrong, or the customer refuses the parcel. The assignment estimates that about 18% of COD orders fail on the first attempt. An RTO, or return to origin, costs the brand about ₹150 to ₹200.

The pilot finds recent failed deliveries, offers a WhatsApp-style web conversation, collects and confirms a resolution, updates the Dellivery TMS sandbox, and gives operators a shared view of the case. The web chat is permitted by the assignment. It does not send actual WhatsApp messages.

### Opening to practice

I built a pilot for recovering failed deliveries. It reads recent NDRs, starts a conversation in the customer’s language, collects a proposed resolution, and asks for confirmation. The backend validates the request and checks the TMS result. The operations desk shows the conversation and timeline and lets a person take over. A booked re-attempt is a useful recovery measure, but delivery still needs to be verified later.

## 2. Architecture

| Component | Responsibility |
| --- | --- |
| Vercel | Serves the HTML, CSS and JavaScript for the desk and customer experience. |
| Railway | Runs the FastAPI backend. |
| Supabase Postgres | Persists cases, revisions, scan progress, due work and request quotas. |
| Dellivery TMS sandbox | Supplies NDRs and shipment state and accepts supported actions. |
| Gemini | Supplies a limited intent hint for ambiguous language when enabled. |
| Supabase Cron | Calls the background job endpoint every minute. |

The frontend sends requests to FastAPI. The service applies the conversation rules, reads and saves case state, and calls the TMS when an action is ready. The same service handles the evaluator conversation endpoints and the customer web chat.

## 3. Follow one shipment

1. The background scanner reads pages of open NDRs. It keeps a cursor and checks for existing cases. Old seed records are not treated as fresh outreach.
2. The service checks the open NDR and current shipment state, then records the opening message in the customer’s language.
3. The customer requests another delivery time. The agent collects a date and slot, or gathers address details for an address correction. It checks pincode serviceability where needed.
4. The agent summarizes the choice. If the customer changes the choice, the new draft needs confirmation.
5. After confirmation, the service saves the action and its operation identifier before sending the request to the TMS.
6. The service checks the TMS response or reads the shipment back. The timeline records the outcome. An uncertain case goes to the desk for review and later reconciliation.
7. The operator can inspect the conversation and take over. A reminder is due after the configured silence period, followed by handoff if the customer remains silent.

## 4. How the agent works

The case stores its phase, owner, draft, messages and actions. Phases include waiting, collecting, confirm, executing and a final outcome or review. Ownership can belong to the bot or the desk.

Local rules interpret common dates, slots, languages and confirmations. Gemini can classify a small set of allowed delivery terms when the intent is ambiguous. The application controls the actual action and requires confirmation. If the model is unavailable, common requests still work through local rules and unclear cases can go to the desk.

Practice explaining why a constrained model is useful when a wrong delivery booking has real consequences.

## 5. Data and concurrency

| Table | Purpose |
| --- | --- |
| ndr_cases | Case state, conversation, action history, revision and due time. |
| ndr_suppression | Records contacts who opted out. |
| ndr_quotas | Tracks the TMS request allowance. |
| ndr_scans | Stores the scan cursor and next run time. |

Each case has a revision. If two requests read revision 7, the first can update it to 8. The second update no longer matches 7, so it cannot commit the same decision. Database uniqueness constraints also prevent duplicate NDR cases and overlapping active shipment cases.

This pilot stores a case and its history together. At larger scale, separate event rows and a compact case summary could reduce the size of each update.

## 6. TMS reliability

The sandbox allows 30 requests per minute. The client reserves request capacity in Postgres and uses a lower ceiling to leave room for important work. Reads can retry with increasing delays and jitter. A write is recorded before dispatch and carries an operation identifier.

### Practice answer for a lost response

If the TMS accepts a booking and the response is lost, I read the shipment back and compare the requested date, slot and status. If the state matches, I record the effect as verified. If it remains uncertain, I hand the case to the desk and schedule bounded reconciliation. I avoid sending another booking blindly. A matching remote state cannot prove which actor created it, so the external system does not provide a strict exactly-once guarantee.

### Practice answer for a wrong booking

I would pause automated handling, compare the customer’s latest confirmed choice with the stored action and the actual TMS state, then coordinate correction with operations. A request already sent cannot be recalled. I would record the incident, identify the cause and add a regression case before restoring the affected flow. The sandbox has no verified undo operation.

## 7. Operational rules

STOP records an opt-out and prevents further contact. The agent asks for confirmation before a shipment action, follows the configured brand rules, and avoids promises about refunds, discounts or guaranteed delivery. Human takeover pauses automated handling. The dashboard records what happened so the operator can follow the case.

## 8. Dashboard metrics

| Metric | Meaning |
| --- | --- |
| Contacted | Cases with a published first message. The customer may not have read it. |
| Resolved | Verified re-attempt bookings and confirmed returns. |
| Rescue rate | Verified scheduled re-attempts divided by contacted cases. |
| Median resolution | Median time from failed attempt to verified booking or return among resolved cases. |

The dashboard includes all-time pilot cases, including sandbox tests. Address corrections and pending payments are tracked separately. A scheduled attempt does not establish that a parcel was delivered.

For a real first-week report, agree on the eligible cohort and observation window with operations. Track time to first message, replies, bookings, actual next-attempt deliveries, RTOs, open-case age, handoffs, opt-outs, duplicate actions and cost per verified recovery. Show pending outcomes separately.

## 9. Evidence and limits

- The documented local release check passed 34 tests. A replay passed the checked outcomes and fields on 300 rows covering 130 distinct sequences. A separate synthetic matrix covered 104 sequences across four languages.
- Synthetic live TMS checks verified scheduling, address correction, pending prepaid links, returns and opt-out. A lost-response test observed one booking POST and a verified remote booking.
- Hosted evaluator checks passed scheduling conversations in English, Hindi, Hinglish and Tamil. Both endpoint types returned HTTP 200 and the sandbox booking was verified. These checks cover scheduling and cannot establish accuracy on every hidden conversation.
- Supabase Cron is active. Three observed scheduled HTTP calls returned 200. Long-term uptime and hosting usage still need monitoring.
- Four earlier live Gemini requests used 275 tokens in total. The model cost estimate was ₹0 under the owner-confirmed unbilled free tier. Hosting and database costs are separate.

## 10. Suggested 20-minute rehearsal

| Minutes | Topic |
| --- | --- |
| 0 to 2 | Business problem and pilot scope |
| 2 to 4 | Architecture and data flow |
| 4 to 8 | Demo one case, timeline and takeover |
| 8 to 12 | Confirmation, TMS writes and lost responses |
| 12 to 15 | Agent states and operational rules |
| 15 to 18 | Tests, dashboard metrics and limitations |
| 18 to 20 | Wrong booking scenario and first-week plan |

## 11. Questions to prepare

1. **Why use both rules and Gemini?** Explain which decisions are deterministic and when an intent hint helps.
2. **What happens when two confirmations arrive together?** Explain the revision check and why an old confirmation cannot approve a changed draft.
3. **What happens when a TMS write times out?** Describe read-back, matching the requested effect, uncertainty and desk review.
4. **How do you prevent duplicate cases?** Explain the NDR identity, uniqueness constraints and scan cursor.
5. **What happens after STOP?** Explain immediate suppression and the TMS opt-out outcome.
6. **What if the customer changes their address halfway through?** Explain draft validation, serviceability and fresh confirmation.
7. **How does the system resume after a restart?** Explain persisted due times, action records and recurring job cycles.
8. **What does rescue rate mean?** Explain the numerator, denominator and why it is a booking proxy.
9. **Why is the web chat acceptable?** Refer to the assignment’s explicit allowance for a WhatsApp-style web chat.
10. **What would you improve for a larger rollout?** Discuss actual delivery outcomes, an approved messaging channel, monitoring and scalable event storage.
11. **What if the model is unavailable?** Explain local rules, clarification and handoff.
12. **What would you measure in week one?** Describe the cohort, contact timing, completed deliveries, RTOs and cost per recovery.

## 12. Code to review

Read `app/main.py` for request handling, `app/service.py` for case transitions and action execution, `app/agent.py` for conversation rules, `app/interpret.py` for model hints, `app/tms.py` for integration behavior, `app/store.py` for persistence, and `app/feed.py` plus `app/jobs.py` for background work. Review `migrations/001_rescue.sql` and `migrations/002_background_cron.sql` for the data model and schedule.

For the live demo, open the public demo, select a case, switch between conversation and timeline, and explain how takeover changes ownership. Use the connected desk only with the authorized operator account. Rehearse the full explanation aloud and check the current deployment before the interview.

## 13. Sample answers for practice

1. **Why rules and Gemini?** Local rules handle dates, confirmations and supported actions consistently. Gemini provides a limited hint for ambiguous intent. The application validates the final choice.
2. **What if two confirmations arrive?** Both may read the same revision. Only one matching revision update succeeds. The other cannot authorize the same action from the stale state.
3. **What if the write response is lost?** Read the shipment from the TMS and compare it with the saved request. Record a verified effect if it matches. Otherwise mark it uncertain and send it for review without blindly repeating the booking.
4. **How are duplicate cases avoided?** The database enforces uniqueness for the tenant and NDR. A scan cursor and lease coordinate background scans.
5. **What happens after STOP?** The application records suppression immediately and requests the TMS opt-out. Further contact remains blocked if that request needs recovery.
6. **What if the address changes?** Update the draft, check the pincode and ask the customer to confirm the new details before sending an action.
7. **What happens after restart?** The case, due time and action history are persistent. The next job cycle checks due work and reconciles uncertain actions.
8. **What is the rescue rate?** Verified scheduled re-attempts divided by contacted cases. It measures bookings. Actual delivery requires a later outcome record.
9. **Why web chat?** The assignment permits a WhatsApp-style web chat. It lets us demonstrate the conversation and TMS flow within the pilot scope.
10. **What would you change at scale?** Add a delivery outcome feed, agree an approved messaging channel with operations, and consider separate event rows for growing histories.
11. **What if Gemini fails?** Common requests continue through local rules. Unclear cases receive a clarification or go to the desk.
12. **What would you measure in week one?** Agree on an eligible cohort and observation window. Track contact delay, replies, verified bookings, completed deliveries, returns, open age and cost per recovery.

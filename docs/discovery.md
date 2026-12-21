# Dellivery NDR Rescue | Pilot discovery
21 December 2026 · Decision draft for Last-Mile Operations

## Where the desk loses time

Ritu Malhotra’s client brief puts first-attempt failure at about 18% of COD shipments. The 40-person Gurugram desk calls from a spreadsheet and reaches about 35% of customers, often after the courier has marked the parcel for return. Each return costs a brand ₹150–200 in freight. Ritu links high return rates to brand churn. A duplicate booking also penalises the courier.

Customers need a timely way to correct delivery instructions. Fatima’s desk needs the full conversation, a reliable handoff and control of outbound messages. Couriers need one correct update on the next run. Karan’s TMS team owns the transport record. Brands, finance, legal and the operations head need evidence of recovery, cost and consent.

## Confirmed pilot requirements

- Reach every eligible customer within 30 minutes of the failed attempt in their language. Cover English, Roman Hinglish, Hindi and Tamil. End abusive exchanges politely.
- Offer a re-attempt today through three days ahead in IST, excluding Sundays, in the morning, afternoon or evening. Correct house details, landmark and pincode after checking serviceability. For COD issues the TMS can send a prepaid link.
- Confirm the customer’s choice. Clarify disputed orders and honour an insisted return. Avoid duplicate bookings. Show the desk every conversation and allow takeover. One reminder for silence, then hand off.
- STOP requires TMS opt-out and no further outreach. Keep phone numbers and addresses out of external AI logs. Never promise refunds, discounts or free delivery.

## Proposed workflow and boundaries

Poll the paginated feed because webhooks may drop events. Deduplicate each NDR, check suppression and publish one reason-specific message to a private web chat. Ask for missing details, show a summary and require confirmation before the write. Verify the outcome, record a timeline and route ambiguous results to the desk. An address correction alone does not book a courier. A prepaid link leaves payment pending.

The competition web chat demonstrates message availability. It cannot prove proactive reach, reading or physical delivery. Exclude real WhatsApp and voice, payment collection, inventory guarantees, fleet routing and financial concessions. Reserve live rollout for an approved delivery channel and downstream outcome feed.

## Four-week scorecard

Use pilot-brand cohorts by first eligible NDR in IST. Count a shipment once per cohort. Show incomplete follow-up separately. Agree baseline denominators and maturity windows with operations before comparing against targets.

| Client target or concern | Proposed measurement |
|---|---|
| All contacted within 30 min | First message available within 30 min of attempt / eligible new NDRs. Show suppressed and historical records separately. Measure replies separately from reach. |
| RTO from 31% to below 24% | Actual returns / mature pilot NDR shipments, subject to baseline definition. An RTO instruction is a separate count. |
| Re-attempt success above 70% | Delivered on the next physical attempt / completed next attempts, with pending attempts shown separately. |
| Median resolution under 2 hours | Median failed-attempt to verified disposition among resolved shipments. Also show open age and the unresolved share. |
| Finance review above ₹10 per rescue | All pilot operating spend / distinct verified recoveries. Report scheduled, delivered and incremental recoveries separately. |

## Assumptions and risks

Propose a reminder after 30 minutes of silence and desk transfer at 60 minutes from first contact. Confirm timing with Fatima. Treat STOP as immediate silence despite a sample requesting acknowledgement. Clarify missing language by offering a choice. Start fresh SLA tracking prospectively and report backlog separately. Limit TMS traffic per key, persist each write before dispatch and reconcile lost replies. Review stale cases, consent breaches, duplicate actions and queue age daily.

Sources are the pilot pack client brief and kickoff transcript, the competition requirements, and synthetic sandbox observations recorded in [the Phase 0 review](phase-0-review.md).

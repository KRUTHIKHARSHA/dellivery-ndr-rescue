# AI usage log

## 26 December 2026 | Submission checks

Codex assisted with customer tracking, unread indicators, chat feedback, README screenshots, deployment and walkthrough preparation. It tested both evaluation endpoints, checked sandbox read-back, exercised mobile chat and operator takeover, and corrected the missing sign-in illustration on Railway. [Release checks](preflight.md) record the external write failures and the limits of the offline replay.

Codex added an opt-in hosted booking check and tested its success and failure paths against an in-memory TMS. Live setup stopped at tenant creation after three server errors.

## 23 December 2026 | Scheduled background caller

At the owner's request, Codex added timestamped HMAC-SHA256 authentication for the protected job endpoint, stored the existing Railway cron secret in Supabase Vault, enabled `pg_cron` and `pg_net`, and installed a one-minute Supabase Cron job. The Railway API deployment became ready, and the first scheduled HTTP request returned 200. Thirteen preflight tests passed, including valid and expired signatures. No public GitHub push or competition submission occurred. The recurring request may keep Railway awake and consume trial credits; ongoing usage and uptime are not yet known.

## 21 December 2026 | Phase 0 discovery

Kruthik Harsha B requested independent discovery and architecture review before implementation. OpenAI Codex read the provided instructions, pilot pack and TMS documentation, ran temporary Python and PowerShell analyses over all NDRs and sample conversations, and compared public infrastructure and model documentation.

Codex used three disposable sandbox tenants and six synthetic NDRs to inspect documented response shapes, same-key booking replay, address validation, prepaid mode, RTO and opt-out. It checked serviceability for distinct sample postal codes. No production shipment was used. Keys were kept in memory. A serviceability lookup returned HTTP 500 and the affected set was checked again. These were contract probes, not application tests.

Codex drafted [discovery](discovery.md) and the [Phase 0 review](phase-0-review.md), including engineering estimates, trade-offs, proposed tests and a walkthrough outline. Human approval and independent explanation are pending. No application code, model evaluation, Git publication, deployment or submission occurred. Future entries should record actual assistance, changes, verification and remaining limitations as work happens.

## 21 December 2026 | First working local build

After Kruthik authorized building the pilot, Codex initialized local Git, created the FastAPI application, encrypted Supabase case storage, SQL migration and quota function, deterministic multilingual flows, optional Gemini hint adapter, browser interfaces and evaluation harness. Codex generated missing local credentials, provisioned a sandbox tenant and applied the additive migration. Existing user credentials were retained.

Codex ran the offline suite and replay, live synthetic action checks, lost-response simulation, browser tests and a local jobs check. The [verification record](verification.md) includes failures, fixes, limitations and what the scores actually measure. No Gemini generation, paid purchase, public repository push, external web deployment or competition submission occurred. The owner still needs to review the implementation and explain it independently.

## 21 December 2026 | Live multilingual Gemini check

After the owner confirmed an unbilled free-tier project, Codex enabled Gemini 3.1 Flash-Lite locally, added request caps and cooldowns, extended the keyword vocabulary, wrote a four-language integration test, and verified the saved cases and sandbox effects. Gemini classified ambiguous delivery keywords. Application rules controlled the wording, confirmations and TMS updates. See [verification](verification.md) for scope and missing telemetry. No billing setup, external deployment or customer outreach was performed.

## 21 December 2026 | Operations and customer interface redesign

At the owner's request, Codex redesigned the dashboard and mobile customer chat, drew the SVG parcel mark and illustration, bundled Inter with its OFL license, and added an offline browser test. The layout draws on [Apple split views](https://developer.apple.com/design/human-interface-guidelines/split-views) and [Android list-detail layouts](https://developer.android.com/develop/ui/compose/layouts/adaptive/list-detail). Metric charts use the pilot case opening and resolution events. Scheduled re-attempts remain a proxy for rescue.

Codex ran 21 unit tests, checked the existing pilot queue read-only in headless Edge at widths from 350 through 1920 pixels and tested customer replies and human takeover using an in-memory shipment. Browser checks caught a hidden panel layout error and a duplicate back-button ID. The offline test also needed blank public config fields. All three were fixed and the checks rerun. The browser widths simulate devices. Production sign-in and physical phones were outside this check. No external deployment or live shipment action occurred.

## 21 December 2026 | Sign-in and sample desk

After the owner reported a dashboard visible below the sign-in form, Codex separated the pages, added a sign-in illustration, a one-click demo, public sample credentials and sign-out. Demo cases and replies exist only in page memory. The local pilot keeps its existing development access on loopback.

Codex ran the 21 unit tests, checked the JavaScript syntax and used headless Edge to verify the page separation, demo isolation, mobile layout, customer invite flow, takeover and exit. The local preview was checked on port 8000. The operator login and session clearing check used mocked authentication and queue responses. No live Supabase sign-in or external deployment was performed.

## 21 December 2026 | Shipment queue, actions and clean URLs

Codex used [Carbon button guidance](https://carbondesignsystem.com/components/button/usage/) and [W3C target size guidance](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) to refine the action hierarchy and queue controls. The new desk highlights the brand and selected shipment, filters counts by the current search and failure reason, and supports keyboard navigation. Local routes redirect old HTML paths. Vercel uses [clean URLs](https://vercel.com/docs/project-configuration/vercel-json#cleanurls).

Codex ran 21 unit tests, verified local redirects and extended the offline Edge flow to cover filtering, ordering, keyboard selection and disabled sending. Browser screenshots covered seven viewport widths from 320 to 1920 pixels. The Vercel settings were checked locally. No external deployment or live shipment action occurred.

## 21 December 2026 | Failure reasons, calendar and case activity

Codex added reason-specific icons and labels, a filter menu with counts and sorting, a calendar for inclusive failed-attempt dates in IST, and a dated event timeline with message text and reversible order. The eight fictional demo cases now span multiple days so the calendar can be exercised. The connected case records were left unchanged.

Codex ran 21 unit tests, expanded the offline browser checks to cover combined filtering, calendar navigation, search focus and activity order, and inspected Edge layouts from 320 to 1920 pixels with the browser set to a US timezone. The first expanded check typed the search shortcut into an already focused field. The corrected test checks focus and the shortcut separately and passed.

## 21 December 2026 | Merchant artwork and loading states

Codex drew five fictional merchant marks as SVG symbols and added brand matching, fallback initials, loading skeletons and retry controls. The demo artwork is scoped to the sample desk. No customer photographs or remote logo service were used.

Codex ran 21 unit tests and the offline Edge smoke test. Local browser checks simulated slow responses, failed loading, recovery, switching shipments out of order, reduced motion and background refresh. A one-pixel overflow and a customer link that did not switch views in the same tab were found, fixed and retested. Screens were checked at widths from 320 to 1920 pixels. No external deployment or connected shipment update occurred.

## 22 December 2026 | Pre-deployment checks

Codex implemented dialogue corrections, named fictional merchant rules, time-limited customer access, operator checks, request limits, conditional queue refresh, aggregate diagnostics and an opt-in local scheduler. Codex generated 104 regression sequences and exercised local HTTP, browser, restart and concurrency scenarios. The [release record](preflight.md) distinguishes simulated results from synthetic live TMS, Supabase and Gemini checks. Four live keyword classification requests consumed 275 reported tokens. No real customer was contacted and no public deployment was made.

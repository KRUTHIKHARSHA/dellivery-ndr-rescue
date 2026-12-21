# AI usage log

## 21 December 2026 | Phase 0 discovery

Kruthik Harsha B requested independent discovery and architecture review before implementation. OpenAI Codex read the provided instructions, pilot pack and TMS documentation, ran temporary Python and PowerShell analyses over all NDRs and sample conversations, and compared public infrastructure and model documentation.

Codex used three disposable sandbox tenants and six synthetic NDRs to inspect documented response shapes, same-key booking replay, address validation, prepaid mode, RTO and opt-out. It checked serviceability for distinct sample postal codes. No production shipment was used. Keys were kept in memory. A serviceability lookup returned HTTP 500 and the affected set was checked again. These were contract probes, not application tests.

Codex drafted [discovery](discovery.md) and the [Phase 0 review](phase-0-review.md), including engineering estimates, trade-offs, proposed tests and a walkthrough outline. Human approval and independent explanation are pending. No application code, model evaluation, Git publication, deployment or submission occurred. Future entries should record actual assistance, changes, verification and remaining limitations as work happens.

## 21 December 2026 | First working local build

After Kruthik authorized building the pilot, Codex initialized local Git, created the FastAPI application, encrypted Supabase case storage, SQL migration and quota function, deterministic multilingual flows, optional Gemini hint adapter, browser interfaces and evaluation harness. Codex generated missing local credentials, provisioned a sandbox tenant and applied the additive migration. Existing user credentials were retained.

Codex ran the offline suite and replay, live synthetic action checks, lost-response simulation, browser tests and a local jobs check. The [verification record](verification.md) includes failures, fixes, limitations and what the scores actually measure. No Gemini generation, paid purchase, public repository push, external web deployment or competition submission occurred. The owner still needs to review the implementation and explain it independently.

## 21 December 2026 | Live multilingual Gemini check

After the owner confirmed an unbilled free-tier project, Codex enabled Gemini 3.1 Flash-Lite locally, added request caps and cooldowns, extended the keyword vocabulary, wrote a four-language integration test, and verified the saved cases and sandbox effects. Gemini classified ambiguous delivery keywords. Application rules controlled the wording, confirmations and TMS updates. See [verification](verification.md) for scope and missing telemetry. No billing setup, external deployment or customer outreach was performed.

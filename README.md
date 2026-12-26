<p align="center">
  <img src="frontend/mark.svg" width="72" height="72" alt="Rescue logo">
</p>
<h1 align="center">Dellivery NDR Rescue</h1>

A working sandbox pilot for the India AI Open FDE Build round. A FastAPI application serves a mobile delivery chat and an operations console. PostgreSQL stores encrypted conversations through the Supabase Data API. Only the fixed Dellivery sandbox receives shipment actions.

[Open Rescue](https://rescue-api-production.up.railway.app/) · [Try the demo](https://rescue-api-production.up.railway.app/desk?demo) · [Verification results](docs/preflight.md) · [AI usage](docs/ai-usage-log.md)

## Reviewer access

- **Connected delivery desk** · [Open Rescue](https://rescue-api-production.up.railway.app/) and sign in with the email and password shared privately by the submitter. Select a test shipment, open **Customer view**, then return to **Timeline** to review the result. This account can send replies and take over test cases.
- **Preview without a password** · Select **Try the demo** for eight fictional cases. Changes stay in the current tab.
- **Automated evaluation** · Use the same Railway URL with the evaluation API. The evaluator supplies a TMS sandbox key and AWB directly. No desk login is required.

The pilot uses web chat. A verified re-attempt means a booking exists in the TMS. Physical delivery, real WhatsApp messages, calls and payment collection are outside this pilot.

## Product preview

### Delivery desk

The local demo shows the shipment queue, conversation, status and operations controls using fictional shipments.

![Rescue delivery desk with shipment queue and conversation](docs/images/rescue-delivery-desk.png)

### Operator sign-in

The Rescue sign-in screen introduces the delivery support experience.

![Rescue sign-in screen](docs/images/rescue-sign-in.png)

## Run locally

Use Python 3.12. On Windows PowerShell from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Populate the private environment file before continuing. Preserve existing values. For a fresh Supabase project configure SUPABASE_URL, SUPABASE_ANON_KEY (publishable key), SUPABASE_SERVICE_ROLE_KEY (server secret or legacy service role) and DATABASE_URL (PostgreSQL URI with URL-encoded password). Use the Session Pooler if direct IPv6 is unavailable. The migration script requires a Supabase project with its default roles. No tables should be readable by an unauthenticated browser.

```powershell
$env:CREATE_PILOT_TENANT='1'
.\.venv\Scripts\python.exe scripts/bootstrap.py
.\.venv\Scripts\python.exe scripts/migrate.py
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Bootstrap fills only empty secret fields. With the explicit tenant flag and no configured pilot key it creates one sandbox tenant. Keep SECRET_KEY and ENCRYPTION_KEY stable across restarts. Losing the encryption key means losing access to existing cases. Never send these values to the browser. The runtime does not need DATABASE_URL.

Open [the sign-in page](http://127.0.0.1:8000/) or [the local demo](http://127.0.0.1:8000/desk?demo). Reloading the demo resets its sample conversations.

For the connected sandbox flow below, select **Open local pilot**. The desk uses `/desk`. The old HTML links redirect to the clean paths. Select **Dates** to filter by the failed delivery attempt in India Standard Time. Pick one day or a start and end date, then apply. The interval includes both endpoints. **Filter** combines a failure reason with the activity sort order. The counts in the queue follow the search and filters, while the metric cards retain the full case totals. **Timeline** groups events by day and can show the latest event first. Press `/` to search by brand or AWB. Use the arrow keys to move between focused shipments and Enter to open one. Local development permits operator access on loopback without a password. Never expose development mode through a tunnel or public proxy.

1. Select **Open case**, choose a failure and language and create a fresh sandbox report. Alternatively open an existing AWB from the pilot tenant.
2. Select **Customer view**. The link contains a private capability in its URL fragment. Do not publish it.
3. Request a valid non-Sunday slot within three days. Correct it before confirming. Check the operations timeline for the verified result.
4. In another case, use **Take over** before confirmation, send an operator message and check that automation has paused. STOP is permanent for the contact.

## Merchant artwork and loading

The shipment queue and chat header identify the merchant. The five fictional stores have original SVG marks in `frontend/desk.html`, each registered by `data-demo-brand`. For an approved connected merchant, add a reviewed inline SVG symbol there with a unique ID, a square viewBox and `data-brand` matching the brand field. Matching ignores case and repeated spaces. Brands without artwork get a consistent geometric icon based on their name. The browser never fetches a logo from a shipment-provided URL.

Skeleton cards appear only while data is missing. Background refreshes preserve the displayed conversation. The pulse respects the browser’s reduced-motion setting.

## Evaluation contract

Both `https://rescue-api-production.up.railway.app` and `https://dellivery-ndr-rescue-tan.vercel.app` accept the evaluation routes below. Vercel forwards `/api/*`, `/health` and `/ready` to the same Railway service through [frontend/vercel.json](frontend/vercel.json). For another deployment set `ENABLE_EVAL_API=true` on the backend and restart it. Use synthetic credentials only.

- `POST /api/eval/conversations` accepts `{"awb":"...","tms_api_key":"..."}`. It fetches the real open NDR and shipment, then returns `{"conversation_id":"...","messages":[{"text":"..."}]}`.
- `POST /api/eval/conversations/{id}/messages` accepts `{"text":"..."}` and returns `{"messages":[{"text":"..."}]}` after processing and any write or immediate reconciliation. STOP returns an empty messages list.

Both chat surfaces call the same service. Judge case IDs are unguessable capabilities. Judge cases are filtered out of the pilot desk. Do not log bodies, headers or complete request paths. No additional official tool names appeared in the supplied specification.

## Local jobs and access

Run `python -m app.jobs --once` for a single cycle or `python -m app.jobs` in a second terminal for a cycle every minute after the previous cycle completes. Both require development mode and use the configured sandbox and Supabase. They can open new cases, publish reminders, hand off cases and reconcile pending actions. Stop with Ctrl+C. Use `python -m unittest tests.test_preflight.JobsTest` for an entirely offline rehearsal. No scheduled worker starts with the web app.

Customer view issues a signed invitation valid for up to 24 hours. Replace expired links from the desk. Older links issued before the expiry change are invalid. Keep these links private.

Operators can read `GET /api/diagnostics` for request, model and action counts, recent p95 response timings and the last job result in that web process. Counters reset on restart. A standalone local job process has separate counters. The local model budget is per process. Run one web process for the pilot.

The wildcard policy in `app/brands.json` covers all four languages. The fictional Paper Moon profile uses a warm greeting and sends payment changes to the desk. Cedar Studio allows only address and reattempt operations and hands Tamil requests to the desk. STOP always takes priority. The isolated browser demo uses sample data only.

## Testing

```powershell
python -m unittest discover -v
python -m tests.local_load
python -m evals.replay
node --check frontend/desk.js
python -m tests.browser_smoke --offline
```

The offline browser check uses Edge and in-memory shipments to test desktop and mobile navigation, drafts, customer replies and desk takeover. Offline replay requires the original private pilot archive in the project root. No archive contents belong in Git. For explicit live tests run the following separately. They create synthetic sandbox records and private Supabase cases. Allow the TMS quota window to reset between batches. Browser smoke uses locally installed Microsoft Edge.

```powershell
python -m tests.live_booking
python -m tests.live_actions reattempt payment-mode rto
python -m tests.live_actions address opt-out
python -m tests.browser_smoke
```

### Check the hosted evaluation flow

Run `python -m tests.hosted_booking` to exercise the deployed Railway endpoints. This creates a fresh TMS sandbox tenant and a synthetic shipment. The check asks for a valid morning slot, confirms it and reads the shipment back. It sends a second confirmation only after verifying the first booking, then checks that exactly one booking event exists. It does not require a local operator login or a pilot key.

An error during tenant creation means the check stopped before it could contact the evaluator. See [release checks](docs/preflight.md) for the most recent results.

## Gemini free-tier checks

Local keyword classification requires GEMINI_API_KEY, GEMINI_MODEL=gemini-3.1-flash-lite and GEMINI_FREE_TIER_CONFIRMED=true. Check [the API key project](https://aistudio.google.com/api-keys) first. Leave billing unlinked. This flag records the operator's confirmation and cannot check the current Google billing account. If changing keys or billing settings, disable the flag and restart before rechecking. GET /ready reports whether the adapter is configured.

The interpreter passes at most 24 allowlisted delivery terms to the model for ambiguous turns. It asks for one of four intent labels. A model cannot execute a shipment action. Clear scheduling requests, confirmations, opt-outs and address fields are handled locally. The model has no paid fallback or automatic retries. Local limits are 4 attempts per rolling minute and 12 per rolling 24 hours per process. A 401, 403 or 429 pauses calls for 15 minutes. These limits reset on restart and do not control project-wide billing.

Run `python -m tests.live_gemini` only with an unbilled project. This creates four real sandbox cases and calls the live model for the initial ambiguous turn in each. It requires the private pilot pack for follow-ups. Use `python -m tests.live_gemini hi` to check one language. The offline suite never calls Gemini.

## Deployment plan

- Railway runs the Procfile command with one web service and APP_ENV=production. Only HTTPS is appropriate externally. Configure the server secrets in Railway. Set FRONTEND_URL to the exact HTTPS Vercel origin. Production startup requires ADMIN_EMAIL, an HTTPS Supabase URL, distinct public and service keys, TMS_API_KEY, ENCRYPTION_KEY and at least 32 characters each for SECRET_KEY and CRON_SECRET. GET /health is liveness and GET /ready checks database reachability.
- Vercel serves only the frontend directory. Set the public HTTPS backend origin in frontend/config.js. Only the Supabase URL and publishable key are returned by /api/config. Operator sign-in uses Supabase Auth with a verified email matching ADMIN_EMAIL on the backend. Create a dedicated test operator privately. The demo credentials only select sample data. The connected desk keeps the operator access token in session storage for the current tab. Sign out clears it. Set ENABLE_SANDBOX_TOOLS=true only if synthetic case creation should be available to the signed-in operator.
- Supabase Cron now calls POST /api/jobs once per minute through pg_net. The Railway CRON_SECRET is stored in Supabase Vault, and the caller signs a timestamp with HMAC-SHA256. The API rejects expired signatures. Migration `002_background_cron.sql` installs the extensions and schedule. The first scheduled request returned HTTP 200. The default Railway service has no permanent worker, so this caller advances reminders, background scans and delayed recovery. A minute-by-minute caller can keep an idle service awake and consume Railway trial credits. Check usage and plan limits before relying on it through 31 January.
- Keep web hosting, database, scheduled requests and model calls inside the approved free allowances. Verify quotas and uptime through 31 January. No availability guarantee has been established.

## Further reading

[Discovery](docs/discovery.md) · [Architecture and walkthrough](ARCHITECTURE.md) · [Verification and known limitations](docs/verification.md) · [AI usage](docs/ai-usage-log.md) · [Initial design review](docs/phase-0-review.md)

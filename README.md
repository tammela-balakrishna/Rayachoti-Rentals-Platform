# Rayachoti Rentals — Bala Tech IT Solutions

A local, zero-brokerage rental advertising and discovery marketplace for Rayachoti, Andhra Pradesh. Tenants browse properties and contact owners directly. Optional Free, Boost and Assisted listing services are not rental payments or deposits.

## Architecture
- Frontend: Next.js App Router, TypeScript, Tailwind CSS, English/Telugu, Vercel.
- Backend: FastAPI, SQLAlchemy async, Alembic, AWS Lambda container image.
- Data: Supabase PostgreSQL, TLS certificate verification; Lambda uses NullPool.
- Authentication: Supabase browser/server sessions, email/password and signup email OTP, tenant Google OAuth, recovery, admin authenticator MFA. Application roles and unique auth_user_id come from PostgreSQL. Legacy sign-in is disabled by default; existing accounts retain their IDs.
- Media: signed direct Cloudinary uploads, API confirmation of media ownership and size.
- Payments: Razorpay optional advertising plans, server-authoritative amounts, verified webhooks; never collect rent or deposits.
- CI: isolated backend pytest, frontend TypeScript/build and local Playwright mocks.

## Local development
Copy the backend and frontend example environment files to local env files; keep secrets out of Git. Use a dedicated disposable development database (not production). From backend:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
pytest -q
uvicorn app.main:app --reload --port 8000
```
From frontend:
```powershell
npm ci
npm run dev
```
Local frontend: http://localhost:3000. API: http://localhost:8000/docs. /live checks process; /health checks database.

## Listing rules
- Free: one currently public free listing per owner, 5 photos, no video, 30-day advertising window. Boost: 12 photos and optional video. Assisted: 20 photos and optional video. Actual prices/durations and free quota are backend configuration.
- Publication is evaluated at request time: inactive/suspended owners, paused properties, expired advertising and expired availability confirmations are excluded. Owners explicitly confirm availability every 14 days. Free confirmation renews its advertising window. Expired paid plans can be explicitly renewed as Free after satisfying the current free limits; otherwise purchase a new paid plan, then confirm availability.
- Payment extends advertising only; it never confirms vacancy or overrides a manual pause. Inspection badges indicate field verification, separate from paid placement.
- Public detail responses exclude exact address and stored coordinates; owners/admins retain private editable data. Owners should omit exact addresses from public descriptions, landmarks and photographs.
- Account removal is reversible suspension via API/admin dashboard; records are retained. Only assigned staff can record field visits, while approval/rejection is admin-controlled.
- Migration 20261219_0006 adds suspension and freshness columns without deleting data. Existing listings get a 30-day availability grace period; existing Free listings with no expiry receive a 30-day advertising grace period. Paid listings without expiry require renewal. Backup and review before applying migrations to production. Downgrade intentionally refuses to discard new records.

## Local rental discovery
- Browse existing BHK and commercial categories plus Single Room, Studio / 1RK, PG / Hostel, Office and Godown. Existing category values remain valid.
- Filter by locality, rental type, monthly rent range, furnishing, tenant preference, amenities and field verification; sort by rent, estimated initial rent plus deposit, or recent listings. English and Telugu locality names and curated aliases match the same area.
- Estimated initial rent plus deposit is the first month's listed rent plus the listed refundable security deposit; other charges are excluded. No rent or deposits are collected by the platform.
- Migration `20261219_0007_rental_types` adds five enum values without changing or removing existing rows; downgrade intentionally refuses to remove potentially used values. Apply to staging before deploying the updated API. Keep separate house/flat classification for a future data-model enhancement.

## Deployment
Use a separate development/staging environment and verify builds before production. Backend deployment instructions: DEPLOYMENT.md and infra/template.yaml. Run Alembic upgrades with the intended database configuration **before** deploying code that uses new columns. Vercel requires public API URL, internal API URL, site URL, Supabase URL and publishable key. Never deploy database credentials or service keys as NEXT_PUBLIC variables. Configure Google redirects, email templates and SMTP in Supabase; see docs/authentication.md and docs/auth-email-templates.md.

### Local discovery: tenant rental requests

The `/requirements` page lets a tenant publish structured, anonymous criteria
(property type, curated Rayachoti locality, monthly budget and optional desired
move-in date). Tenants explicitly agree to share these criteria with signed-in
landlords; the API never returns tenant identity, phone or email. A tenant may
have up to five open requests, close one at any time, and view owner responses.
Requests expire after 30 days at read time, without a scheduled task.

Landlords can browse open requests and send only their own currently available
listings matching type, locality and maximum rent. A desired move-in date is
informational, not a guaranteed availability appointment. Duplicate offers are
idempotent, and offers disappear from the tenant's view when a listing becomes
unavailable or stops matching. Contact remains via the existing property page;
there are no new payments, chat, or external notification services. Up to 100
matching listings or responses are displayed per request; request history and
open requests are paginated in groups of 20.

Migration `20261219_0008` creates two new tables with restricted foreign keys,
leaving existing accounts, listings, payments and relationships intact. Run
`alembic upgrade head` only against the intended database after a backup and
deployment approval. Local tests use an isolated database and mock external
services; browser tests use loopback-only API and auth fixtures.

### Local discovery: saved properties and comparison

Tenants can privately save up to 100 property references, synced to their
account across devices. Guest users are prompted to sign in before saving.
The `/saved` page retrieves current public listing details; hidden, expired,
or unavailable listings are shown without private information and can be
removed. Save and remove operations are idempotent.

Anyone can add up to three public listings to the comparison at `/compare`.
Comparison selection stores only property IDs for the current browser tab
(session storage, not an account-level list). Actual rental values, locality,
deposit, first-month rent plus deposit, furnishing, tenant preference, field
verification and amenities come from the live API; no extra fees are inferred.
The comparison table scrolls within its container on small screens.

Migration `20261219_0009` adds the composite-key `saved_properties` table and
enables PostgreSQL row-level security / revokes browser Data API access on
the three new discovery tables (saved properties, rental requirements and
offers). The FastAPI database role must retain authorized access, as with the
existing private legal tables. No production records are changed by the
migration, and no paid API or new external service is required.

### Local discovery phase 4: rental availability and property visits

- Landlords can mark a rental available now, specify a future move-in date,
  temporarily hide it, or mark it rented from the owner dashboard. A status
  change back to available checks listing plan expiration, media limits and
  the Free listing quota. Existing listing IDs and paid-plan state are retained.
- Tenants can request one of the owner-offered 30-minute visit slots from the
  property detail page. Owners confirm or decline requests from **Visits**;
  either participant can cancel before the scheduled start. Owners can record
  completed visits and no-shows after the appointment ends.
- All times are displayed in IST, from 09:00 to 18:00. Slots must fall within
  the current listing advertising and availability windows, with at most 30
  open upcoming slots per listing and ten upcoming bookings per tenant.
- An active booking reserves a slot; tenant and owner conflicts are checked
  server-side. Pausing or marking a property unavailable cancels upcoming
  bookings and closes its slots. Expired or suspended listings cannot accept
  new bookings or confirmations. Anonymous users see only unreserved times,
  never tenant data. Visit history is visible only to its participants.
- This release uses existing FastAPI, Supabase PostgreSQL and Next.js. No paid
  external scheduling service, background worker or extra API key is required.
  Owners and tenants should check the Visits page for updates; push/email
  reminders are not part of this phase. Visit confirmation is not a rental
  agreement or a guarantee of the property's availability.

Migration: `20261219_0010_property_visits.py` adds two columns and two tables,
with restrictive foreign keys, database uniqueness constraints, and RLS on
the new tables. Review the migration in a staging database before applying
it in production. Existing rows default to available; existing publication
and expiry conditions still apply. Deploy backend after migration and then
frontend. Production rollout is manual.

### Local discovery phases 5–7: alerts, local maps, and smart search

**Alerts.** Users with tenant or landlord roles have a private notification inbox
at `/notifications`. A tenant can opt into one alert with an optional locality,
rental type, and monthly budget; a newly published (or deliberately reopened)
matching listing produces a deduplicated notice. Landlords receive matching
tenant rental requests and visit requests; tenants receive owner offers and
visit decisions. Closing a listing/slot notifies affected tenants. The business
transaction records notifications without waiting for a provider. In-app
notifications work without Firebase, email, or scheduled infrastructure.

**Optional browser push.** In the existing Firebase project, enable the FCM
HTTP v1 API, grant the sending service account the narrow Firebase Cloud
Messaging API Admin role, and create a Web app plus its public Web Push VAPID
key. Fill the public `NEXT_PUBLIC_FIREBASE_*` variables in the frontend environment.
In the backend set `FCM_ENABLED=true` and either
`FIREBASE_SERVICE_ACCOUNT_JSON` (server-only JSON) or
`GOOGLE_APPLICATION_CREDENTIALS` (an existing secured credential file for local
execution). Never commit the private key, put it in a frontend variable, or bake
it into a container. The Lambda environment has a combined size limit; if
credentials do not fit, leave push disabled until secure credential storage is
configured. Set `FCM_SITE_URL` to the actual HTTPS site origin.
Browser push requires HTTPS (localhost for development), a supporting browser,
and explicit opt-in. The pinned Firebase Web SDK loads from Google's CDN only
on opt-in; the SDK and service worker depend on that CDN being reachable.
Users can revoke browser push or remove all device registrations. On logout the
client attempts to revoke the current device and subscription. Background
delivery uses generic text to avoid exposing personal data on a lock screen.

Without an always-on worker, configure an optional EventBridge scheduled rule
(e.g. every five minutes) targeting the deployed Lambda, with the normal
`source: aws.events` and `detail-type: Scheduled Event` event. The worker processes
at most ten queued notices per invocation, skips read or expired notices, checks
device opt-in, and retries transient failures up to three times. Securely
configure the Lambda permission for that rule only. Do not expose an HTTP
dispatch endpoint. Local manual test: `python -m app.services.push_service`
when explicitly configured (sends actual push notifications, so use a test
project/account). FCM push is best-effort; delivery may be delayed or duplicated
after a crash, while the inbox is authoritative. Scheduled AWS usage can
consume credits and quotas, so do not enable it if cost is a concern. No paid
service is required for the in-app inbox.

**Local maps.** `/discover` includes a landmark and radius search. Set the
server-only `GEOAPIFY_API_KEY` for optional authenticated geocoding. Use a separate
domain-restricted public `NEXT_PUBLIC_GEOAPIFY_MAP_KEY` for map tiles, if desired;
the fallback coordinate grid and text search work without it. Landlords can
choose an approximate area on create/edit; existing properties without
coordinates remain in regular search until an owner adds a map location. Map
results are restricted to the Rayachoti service rectangle and use rounded
one-kilometre cells, not exact addresses, exact GPS points, or travel distances.
Straight-line approximate radius search is independent of the provider.
Attribution is included. Do not interpret an approximate pin as a verified
address. Public landmarks are sent to Geoapify only when the user chooses
lookup, not the user's device location.

**Smart and voice search.** Set a server-only `GEMINI_API_KEY` and supported
`GEMINI_MODEL` (default `gemini-2.5-flash`). The authenticated endpoint sends
only the typed search phrase and curated filter allowlist; avoid entering
personal information in search. Gemini produces constrained JSON filters,
which FastAPI validates. The user reviews interpreted filters before opening
the existing PostgreSQL-backed search. Provider errors, invalid output,
missing keys and rate limits fall back to deterministic English/Telugu
keyword and budget interpretation; guests use standard search. Voice
recognition uses the browser's optional Web Speech API (English India or
Telugu); availability, speech processing and language quality depend on the
browser. Microphone activation requires explicit user action and the transcript
can be edited before sending. No voice recording or transcription is stored
by the application. Provider requests are bounded per account and globally.

Migration `20261219_0011_notifications.py` adds three private tables with
restrictive foreign keys and RLS. Apply in staging first; do not deploy the
backend before the database migration. Deploy the frontend afterward. Test with
isolated accounts and separate test provider credentials before enabling push.
The default configuration has paid/external provider integrations disabled
until credentials are explicitly set; no production migration or deployment
is performed by this feature branch.

### Rental RAG assistant

The floating bottom-right Ask AI chat and authenticated `/assistant` page let tenants and landlords ask in
English or Telugu about actual listed rentals or how to use the platform. Optional
browser voice input uses the selected site language; the transcript can be edited
before sending. The application does not save chat messages or audio. The active
chat is in browser memory only, clears on account change or New chat, and optionally
carries forward validated search filters for refinements. The floating chat preserves
its draft and messages when minimized or navigating between ordinary pages. Drag its
top-left handle (or use arrow keys) to resize, or use Expand / Restore. It fits the
visual viewport on mobile and is not shown on authentication or admin screens or
the dedicated assistant page. Reloading or switching to those screens clears the
conversation; no chat content or size is persisted.

Retrieval uses the existing PostgreSQL property search (active owner, available,
not expired, matching structured filters) and curated bilingual help documents
about contacts, visits, publishing, saving, alerts, verification and map search.
An optional Gemini interpretation generates validated search filters; after
retrieval Gemini generates a constrained evidence-selection JSON response. The
application renders factual answer templates, retrieved listing cards, counts,
prices, deposits, and source links itself. Unknown or duplicate evidence refs
are rejected. This is structured retrieval-augmented generation, not a free-form
general-purpose chatbot. No embeddings, external vector store, or new database
migration are needed. Results are limited to six retrieved and four displayed
listings per response; use Browse matching rentals for the full list. Live data
can change, so availability must still be confirmed with the owner.

Reuse server-only `GEMINI_API_KEY` and `GEMINI_MODEL`; no new credentials are
required. If disabled, rate limited, unavailable or invalid, the assistant falls
back to the same local search/help retrieval. Each turn may use up to two
bounded Gemini requests, sharing existing search quotas (10 provider requests
per user and 60 globally per ten minutes). The chat endpoint separately limits
requests per user and globally. Only the submitted question and whitelisted
public structured evidence or curated help snippets are sent to the provider;
owner text, contact details, exact locations, account records, and credentials
are not sent as retrieval context. Avoid entering private data in the question;
obvious phone/email strings are rejected, but this is not a comprehensive PII
detector. All listing data and source links come from the application.

Deployment: existing database migrations must already be applied. Deploy the
FastAPI backend, then the Next.js frontend. Automated tests use isolated SQLite
and mocked Gemini/browser network responses. Live credentials, quota and real
microphone quality require manual testing on isolated accounts.

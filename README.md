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

# Signature features — phase 1: rental lifecycle and availability

This branch is based on `feature/local-rental-discovery`. It does not authorize a production deployment. Phases must be independently verified.

## Audit and design

The existing application already has Supabase Auth, application-owned roles, listing limits, owner availability confirmations, saved properties, comparison, visits, requirements, notifications, coarse map search and a grounded rental assistant. It previously treated a future move-in date as an ordinary active listing and allowed older listings without a real owner confirmation into public search. It did not record a consistent lifecycle timeline or property-specific availability subscriptions.

One existing Property UUID remains the durable identifier. The backend derives the state from the stored rental status, active flag, owner status, confirmation/plan deadlines and explicit upcoming flag. Public list, detail, map, comparison, visit and contact endpoints use shared visibility rules. An upcoming date is a forecast, not an automatic vacancy: on or after that date the property remains hidden until explicitly marked available. Field verification is independent of owner confirmation. Scheduled reminders do not make listings public automatically.

The current listing API shows only active owner-confirmed properties ("Available now"). Upcoming search is separate. Stale and expired listings are excluded. This intentionally changes visibility of previously unconfirmed legacy listings; owners must update their availability. Existing IDs, payments, users, roles, visits, inquiries and legal consent are not deleted or changed.

## Migration

`20261220_0012` follows `20261219_0011`. It adds two columns to properties (`availability_upcoming`, `availability_cycle`), the append-only `property_lifecycle_events` table and `property_interests`. The latter uses a composite unique key (tenant, property). An index supports discovery and history lookup. New PostgreSQL tables enable RLS and revoke direct access from public API roles; the FastAPI backend uses its existing authorized database connection. The migration conservatively marks legacy available listings with a stored expected date as upcoming; it does not manufacture confirmation timestamps or historical events. Existing listing IDs and relationships are untouched. Historical timeline only records actual new events; it shows the original creation date separately.

Apply against a dedicated staging database first; inspect revision and backup production before approval. Downgrade refuses to discard new data. Use forward fixes, not drop/recreate.

## API changes

All paths below are relative to /api/v1.

| Method/path | Contract |
|---|---|
| GET /properties | Default available-now; optional `upcoming_days=7/15/30/60`; `sort_by=confirmed_recently`; existing filters/paging retained |
| GET /discovery/nearby | Same windows; optional `neighborhood`; coarse grid only; reports state and expected date |
| POST /properties | Optional expected `available_from` date (up to 180 days). Future date creates an upcoming listing |
| PATCH /properties/{id}/rental-availability | Owner/admin: available, upcoming (future date required), rented or temporarily_unavailable. Explicit confirmation required when date arrives |
| POST /properties/{id}/confirm-availability | Reconfirm ordinary available listing; upcoming requires explicit status update |
| GET /properties/{id}/history | Owner/admin, private, offset and limit, no actor identifiers |
| GET /properties/{id}/interest | Tenant's own subscription state |
| PUT /properties/{id}/interest | Idempotent opt-in for discoverable upcoming property; 100 per tenant maximum |
| DELETE /properties/{id}/interest | Idempotent opt-out |
| GET /properties/me/interests | Tenant's own subscriptions, title omitted when no longer discoverable; allows opt-out |

The frontend has English/Telugu radar filters, cards, expected-date display, owner availability controls and timeline, map filters, upcoming interest and subscription management. Notification deduplication uses existing outbox unique keys with a vacancy-cycle suffix; FCM remains optional. No new API keys or external paid services required. Existing general alerts preserve SEO slug links; interest alerts use the stable property UUID.

## Environment and scheduler

- `AVAILABILITY_CONFIRMATION_DAYS=14` (existing default).
- `AVAILABILITY_REMINDER_DAYS=2` (new, 0–14; 0 means due-date only).
- Existing EventBridge scheduled Lambda invocation now creates up to 100 reminder records per invocation and dispatches the existing push outbox. No additional scheduler or paid service is required if the existing schedule is enabled. In-app notifications work without FCM. Actual scheduled invocation and FCM receipt require staging verification; no real notifications are sent by tests.

## Release preparation (not authorization to deploy)

Run locally first:

```powershell
git checkout feature/rental-market-intelligence
git pull origin feature/rental-market-intelligence
cd backend
.\.venv\Scripts\Activate.ps1
pytest -q
alembic heads
alembic current
# Only after confirming DATABASE_URL points to staging:
alembic upgrade head
cd ..\frontend
npm ci
npx tsc --noEmit
npm run build
```

After staging tests and explicit production approval, back up the database, confirm the migration target and retained Supabase CA file, apply migration, then deploy the backend image to the approved AWS Lambda function (existing ECR and deployment identity). Store the previous image digest before updating. Verify /live, /health, /api/v1/properties, /api/v1/discovery/nearby, auth and CORS; then deploy the approved frontend to Vercel. Use the existing secret-managed runtime environment, never copy secrets to Git. Avoid overlapping production deployments. A previous backend image may not enforce new upcoming semantics; once new lifecycle writes exist, use a forward fix or temporarily disable exposure of affected listings rather than blindly rolling back. Never run destructive migration downgrades. Do not run automated tests against production data.

## Remaining phases

2. Permanent QR and printable boards; community reporting and owner-consent field-agent workflow.
3. Property Passport and anonymized demand analytics.
4. Telugu voice listing, daily digest, smart visit route.
5. Cross-feature release and production verification.

The local search sorting fixture now explicitly confirms its isolated sample records. Backend test cases cover upcoming versus available search, coarse map filters, owner and tenant authorization, opt-in/opt-out, notification deduplication across vacancy cycles, reminder retry/deduplication, and migration preservation. Frontend CI includes mocked responsive flows at 320, 390, 768 and 1440 px. No live provider or production account has been used.

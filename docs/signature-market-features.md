# Rayachoti Rentals — signature feature implementation

This branch builds on the lifecycle and discovery release. It keeps the existing Supabase identity, application IDs, role enforcement, owner listings, legal records and payments.

## Features and entry points

| Feature | Entry points | Behavior |
|---|---|---|
| Permanent QR | Owner dashboard → property tools; public /p/{id} | Stable UUID URL, QR SVG/PNG and downloadable A4 board PDF/PNG/SVG, Telugu/English, WhatsApp, approximate anonymous scan totals |
| Vacancy reporting | /reports | Private reports, owner nomination by assigned staff, explicit consent by nominated landlord, admin approval, owner-reviewed listing form and explicit linking, abuse flags, photo thumbnail and status audit |
| Property passport | Property details and owner property tools | Owner-declared facts, admin verification only against a completed verified inspection, changed facts lose their verified status |
| Tenant demand | /market-intelligence | Real recorded requirements and structured smart searches, public active supply, min/max/median rent, budget/type/weekly/locality breakdowns, small-cell suppression, CSV, approximate geographic demand markers and demand intensity cards; admin response-monitoring (not API billing calls) and report coverage |
| Voice listing | Owner dashboard → voice draft | Browser Telugu/English transcription or typed input; Gemini optional, structured-only extraction, missing-fields feedback, manual review and publish; never sends an API mutation to publish |
| Rental digest | /digest via Notifications | Explicit daily/weekly opt-in; filters; IST quiet hours; availability-cycle dedup; in-app issues; existing FCM worker when configured; disable to pause; private issue links |
| Visit route | /visit-plan via Saved or Visits | Confirmed appointments and shortlist; recently viewed public properties are kept only in the current browser tab and cleared on logout; appointment-aware suggested and manual order; optional bounded Geoapify routing from coarse grid only; walking, motorcycle and car; fallback straight-line estimates |
| Lifecycle history | Owner dashboard listing timeline | Existing status/rent/inspection events and forward-only days-on-market/period observations. No historical duration invented before new snapshots. |

## New migrations

20261220_0013 adds QR aggregate and private community report/audit/abuse tables. 20261220_0014 adds passport and aggregated search trends. 20261220_0015 adds digest tables and two columns to property lifecycle events. 20261220_0016 adds aggregate provider response counters. All use additive schema changes; PostgreSQL new private tables have RLS and public client grants revoked. Do not run destructive downgrades. Apply only to an explicitly selected staging database first; take a verified production backup before an approved release.

## Scheduler and providers

The template includes a 15-minute EventBridge rule. For an existing manually created Lambda, configure an EventBridge scheduled rule targeting that function and grant invocation from that rule; **do not apply a new stack over the existing function**. The scheduled handler runs availability reminders, digest generation, then the optional FCM outbox. Confirm the existing rule does not already invoke it before adding another. Digest generation requires no Firebase credentials; push does. All operations use DB-backed preferences; a read/disabled/quiet digest push is closed without sending. Existing push attempts are bounded and closure is not evidence of device delivery.

Use existing GEMINI_API_KEY, GEMINI_MODEL, GEOAPIFY_API_KEY, FCM_ENABLED, FIREBASE_SERVICE_ACCOUNT_JSON (server only) and FCM_SITE_URL values. FCM_SITE_URL must be the stable HTTPS production origin for permanent QR URLs. Browser map tiles use existing NEXT_PUBLIC_GEOAPIFY_MAP_KEY with domain restrictions. Voice recognition depends on browser support and may use the browser's speech service. Do not put private details in voice input. No new paid services are required. Check provider quotas, and leave optional providers disabled if billing or configuration is uncertain.

## Verification / limits

Test with isolated accounts and fake provider credentials. Never run tests against live production data. QR counts are scan events, not unique people; report ownership is verified by staff, not legal title certification. Small-cell suppression reduces disclosure risk but is not a mathematical anonymity guarantee; analytics represent the platform rather than the town. Voice extraction is a candidate draft, not validated fact. Road estimates use approximate points, do not guarantee live traffic, and fall back to straight-line planning. Printable A4 PDF is downloadable directly. Actual external service delivery, production migrations, and Lambda/Vercel deployment require separately approved staging/production checks.

### Owner tools and map polish

The permanent board can be downloaded directly as A4 PDF (2480 × 3508 embedded image), PNG or scalable SVG, with English, Telugu or bilingual headings. The bare QR PNG/SVG and WhatsApp link remain available. The QR contains only the stable property URL; it does not expose private contacts or freeze a property's availability. Device fonts affect Telugu rendering in raster exports.

The owner/admin demand page includes an approximate geographic marker map alongside the existing locality cards and CSV. Anchors use already-public coarse listing grid cells or an explicit, quota-limited Geoapify lookup for a curated locality. Missing or ambiguous locations remain unmapped; an unavailable tile service displays a coordinate grid instead of invented streets. Demand counts below three stay suppressed; overlapping localities can be inspected separately. Neither the map nor the CSV estimates town-wide demand.

Digest frequency and quiet-time edits recalculate the next run without replaying previously delivered availability cycles. Assigned field staff and administrators can review report audit histories, with event times in IST. No new schema or paid service is required for these refinements.


### Unified tenant workspace and completion workflows

- `/my-rentals` groups saved homes, open requirements, upcoming visit requests, vacancy follows, recent views and rental digest settings. The tenant-only `GET /api/v1/automation/tenant-overview` reads counts from the signed-in tenant's records; optional digest scheduling fields reflect the actual saved preference.
- Voice drafts offer a guided bilingual review of locality, type, rent, deposit, furnishing and availability date. The basic parser works without Gemini and accepts explicitly stated amenities and a labeled ISO availability date. Descriptions are built from extracted facts, not AI-invented promotional claims. Corrections transfer into the owner form; the owner must still enter a private address and publish. New forms have no placeholder sample rent, deposit or amenity selections.
- Suggested visit order preserves confirmed appointment times, estimates a 30-minute visit and a 10-minute travel buffer, and attempts to fit saved stops into a same-day gap. Unplaced stops stay suggestions, not appointments. Unknown travel times and scheduling conflicts are surfaced; users may still reorder stops manually. Nothing reschedules an existing booking.
- Upcoming availability confirmation and expected-date reminders have separate idempotency keys. Reaching the expected date does not make a property available; the owner must confirm it.
- Admin-only `GET /api/v1/intelligence/listing-review` supports `scope=needs_review|all` with bounded offset/limit. The market intelligence page shows actual availability, confirmation dates, field verification and the existing property timeline. Private address/contact data are excluded.

These completion changes require no additional schema migration beyond the four additive revisions above. Browser tests use isolated mocked identities and providers; production delivery, real routing, microphones and live billing are not verified by those tests.

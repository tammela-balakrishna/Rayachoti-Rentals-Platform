# Local-first performance and reliability

Rayachoti Rentals remains a **modular monolith**: Vercel serves the Next.js UI;
one FastAPI Lambda owns business rules and PostgreSQL access. Supabase Auth,
Cloudinary, Gemini and Firebase are integrations, not separate application
services. Ordinary browsing must work without AI, mapping or push delivery.

## Phase 1: changes

| Path | Before | After |
| --- | --- | --- |
| Public property search | Separate total and verified scans; page and select-in owner loads | One filtered aggregate, one page query with public owner columns; empty/out-of-range pages use only the aggregate |
| Supabase onboarding | Two requests to the Auth provider for the same token | One remote validation; confirmed provider email and validated claims from the same response |
| Lambda import | boto3 initialized even for unrelated requests | Legacy S3 SDK imported only inside the presign worker; no endpoint removed |
| Floating assistant | Conversation mounted when hidden | Deferred client chunk and first-open mount; identity-keyed chat and minimize/restore behavior retained |
| Photo delivery | Original photos requested even for narrow cards | Three reusable Cloudinary widths across public cards/detail, auto format and quality; legacy URLs untouched, original URL fallback, lazy secondary photos and no video preload |
| Public reads | Unbounded fetch; backend errors mistaken for missing detail; duplicate metadata/detail reads possible | 12-second deadline, request-local detail deduplication, separate not-found and temporary-error states, no cross-request listing cache |
| Upcoming homepage | Serial network reads | Concurrent independent public inventory requests |
| Availability and formatting | Listing cards coupled to booking controls; per-call Intl constructors | Lightweight badge and reusable formatting helpers |

The Cloudinary transformations reuse the existing provider and a small fixed
set of variants; they may consume that account's existing transformation and
delivery quota. If the account prohibits a transformation, the original
image is used. No new subscription or infrastructure is required.

## Verification and guardrails

- The SQL query budget is enforced in a disposable SQLite fixture with
  confirmed, verified, rented, stale and suspended-owner listings.
- The authenticated onboarding test stubs only the provider's identity
  response, exercising the real session claim and role checks.
- The lazy import and mocked S3 signing tests preserve the legacy API.
- The image URL tests reject rewriting non-Cloudinary, signed, transformed
  and queried URLs.
- SSR tests use a local HTTP mock and check upstream outage, actual 404,
  recovery and one request for both detail metadata and content.
- Responsive chat regression tests check that the input does not mount
  before first open, then check minimize, resize, conversation and language.
- No migrations, shared auth/profile cache, removed roles, or production data
  mutations. Listing reads remain authoritative and uncached across requests.

## Remaining priorities (measurement first)

1. **Deploy reproducibly.** The checked-in Lambda Dockerfile does not include
   the previously required Supabase DB CA bundle from the manual local build.
   Preserve the working verified TLS setup and test the exact image in a
   disposable environment before replacing a live function. Never disable
   certificate verification. Keep credentials and local env files out of Git.
2. **Verify production providers.** Test Supabase email/password and OAuth
   using an isolated test account, Gemini retrieval fallback, and FCM dry-run
   plus a consenting test device. A successful mock is not live verification.
3. **Inspect scheduled rules.** Earlier production logs showed two rules
   targeting the same all-task Lambda handler. Confirm their live state and
   intended cadence; consolidate duplicate invocations only after checking
   delivery backlog, retry semantics and permissions. Do not change schedules
   during this code-only optimization.
4. **Measure PostgreSQL hot paths.** Test search with synthetic 1k/10k+ listings
   in isolated PostgreSQL. Existing neighborhood index does not directly match
   `lower(neighborhood)`; consider a matching expression/partial index only
   if EXPLAIN (ANALYZE, BUFFERS) justifies it. Consider trigram search only if
   contains-search scans dominate latency. Do not add indexes blindly.
5. **Profile images and browsers.** Compare transferred image bytes, LCP,
   INP, CLS and JavaScript on a real 390px device with throttled networking
   after deployment. Track failures and Cloudinary usage. Preserve usable
   search when optional integrations are down.
6. **Bound backend dependencies.** Measure warm/cold Lambda durations and
   database connection waits, then tune connection and provider deadlines.
   Keep the execution role scoped and review function concurrency against
   the Supabase pool. Do not add Redis, queues, Kubernetes or microservices
   without evidence.

Suggested initial service targets (not measured production results): p95
warm public listing API under 500 ms, failure rate below 1%, mobile LCP at
or below 2.5 s at the 75th percentile. Track cold starts separately. Sample
CloudWatch and Vercel metrics before tuning. Escalate architecture only
after sustained load or measured bottlenecks warrant it.

## Local before/after measurements for this phase

The same isolated checkout and Next.js build configuration were used for both
builds. These are build-reported first-load JS estimates, not browser timing.

| Route | Before | After |
| --- | ---: | ---: |
| Homepage | 200 kB | 198 kB |
| Compare | 193 kB | 191 kB |
| Discover | 194 kB | 192 kB |
| Notifications | 191 kB | 188 kB |
| Daily rental digest | 189 kB | 186 kB |
| Visits | 188 kB | 186 kB |
| Property details | 197 kB | 198 kB |

The property detail route adds a small image/error-handling component.
The lazy AWS SDK change removes 170 imported modules on first import
(1,122 to 952 in local Python); three trial imports had medians of about
2.27 s before and 1.38 s after. These noisy local timings are **not** measured
Lambda cold starts; use production telemetry after an authorized deployment.

Local verification: 94 backend tests passed (2 existing Starlette deprecation
warnings), TypeScript and Next.js production build passed, 9 image policy
cases, 6 itinerary cases, and 6 local SSR checks passed. Chromium is not
installed in the local execution environment; responsive browser checks
are covered by the GitHub frontend workflow, not claimed from local testing.

# Product improvement cycle — Rayachoti Rentals

Base feature branch: `89f32d1d39eed0bf0b25c6135230ae480f0e86f1`.
The previous redesign already provides the design tokens, responsive search,
property cards, role-aware navigation, existing voice draft/RAG, notification,
QR, passport, demand, visit and availability workflows. This cycle adds to
those implementations rather than replacing the existing backend architecture.

## New and refined functionality

- Rental affordability calculator, with explicit editable cost assumptions,
  estimates for monthly and initial cost, and a public search link.
- Owner posting form: transparent completeness score, upload batch progress,
  image reorder/remove, draft restoration and discard. Same-tab session storage
  is scoped to the application user and expires after 24 hours; exact address
  and map coordinates are not saved and must be re-entered. Sign-out removes
  stored drafts. This is not server-synced or cross-device draft storage.
- Owner dashboard: backend-derived active/upcoming/rented/inactive counters,
  status filters, tenant requests and visits shortcuts, payment history.
- Authorized, read-only payment history at /dashboard/payments, with server
  status, refresh, client-side pagination, filters and a downloadable payment
  record for completed INR transactions, explicitly not a GST invoice. No new
  collection or payment endpoint.
- Checkout cancellation and pending verification feedback. Server status is
  authoritative; no real payment during testing.
- Property details: share public link via WhatsApp, estimate rental costs,
  locality discovery/reporting links, lazy nearby listing query.
- Admin workspace: desktop collapsible sidebar, mobile native dialog navigation,
  local user pagination and no invented totals when API data is unavailable.
- English/Telugu strings for added controls and selected existing owner/admin
  controls; not a claim of complete localization across every pre-existing page.
- PWA manifest and real raster icons; existing Firebase worker caches only
  a static offline information page, does not cache listings or private API
  responses, and does not replace an existing configured messaging worker.
- Canonical public URLs, bounded sitemap for public known localities and actual
  active listings, robots instructions, social metadata and unknown-locality 404.
- ESLint configuration and targeted unit/browser regression cases.

## Data / security

No database migration, backend behavior change, production data write,
new paid provider, payment custody, or deployment. Existing passport
nearby-essential descriptions remain explicitly owner declared or field verified;
no invented provider distances or unapproved new paid lookups. Existing
provider calls, auth/MFA, roles and permissions are unchanged.

## Final validation

The feature branch CI uses synthetic mock API/auth servers, not production.
It runs lint, TypeScript, production build, utility checks, all existing browser
regressions and new calculator/draft/ledger cases in one consolidated workflow.
Backend CI is also triggered by the new cross-module browser test. Deploy
job remains gated to manually approved main workflow only.

Production verification of Gmail/Supabase, Firebase delivery, maps, Gemini
and Razorpay, real-device PWA installation, formal WCAG and measured field
Web Vitals require appropriate test accounts/devices and configuration.
No claims of live validation or full localization.

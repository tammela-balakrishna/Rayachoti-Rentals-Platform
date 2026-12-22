# Rental operations release candidate

Baseline: feature/rental-market-intelligence at dc8ff41572053e6161001260cc82944866a6d4cb.

This additive release introduces private rental lifecycle operations at
`/api/v1/rental-operations` and the role-aware `/rental-workspace` page.
The property detail page provides message/report entry points, the rental
requirements page handles offer responses, and the owner listing form has
explicit account-draft save/restore/delete controls.

## Workflows and safeguards

- Lead records deduplicate contact events by property/tenant. Existing inquiries
  are backfilled from the first event per pair. Private notes and follow-up
  dates are owner-only; a scheduled reminder is entered in the existing outbox.
- Tenant-owner conversations permit participant-only reads and writes, limited
  message posting, blocking, read status and bounded polling on an open thread.
- Offer acceptance/decline/withdrawal is role checked; acceptance indicates
  interest only and creates a lead. Expired or closed requirements cannot be
  accepted.
- Listing abuse reports and post-tenancy reviews require moderation; reports do
  not automatically deactivate listings.
- Owners propose tenancy terms based on a lead. Tenant acceptance activates the
  tenancy and hides the listing, closes pending visits and logs lifecycle
  history. Active tenancies prevent an availability override. Ending requires
  owner request and tenant confirmation; an ended property remains offline
  until the owner separately confirms availability.
- Rent amounts in the new tables are integer paise. Owners explicitly generate
  one invoice per active-tenancy billing month. Offline payment declarations
  require the other party's confirmation and cannot exceed the invoice amount.
  The printable payment record is not a payment gateway receipt or tax invoice.
  Existing Razorpay listing plan payments are unchanged. The scheduled job
  creates a deduplicated due reminder for unpaid invoices in its due-date window.
- Maintenance tickets are tenant-created for an active tenancy and owner managed
  with ordered status changes and participant comments.
- Building records group separately managed listings as units. A property can
  be assigned to at most one building/unit. Existing property IDs remain stable.
- Account draft sync stores explicitly selected basic listing fields, not
  exact addresses, map coordinates, photos, or arbitrary user data. The browser
  draft still supports its existing media/amenities workflow.
- Reviews are available for completed, mutually confirmed tenancies, one review
  per tenancy, after admin moderation. The public read does not expose tenant
  identifiers.

## Rollout

1. Work on this feature branch; do not use the old main branch as the base.
2. Run isolated test suite and Next TypeScript/lint/build checks.
3. On an explicitly selected staging PostgreSQL/Supabase database, back up and
   upgrade Alembic from 20261221_0019 to 20261222_0020; confirm exact head.
   New private tables enable RLS and revoke PUBLIC, anon and authenticated
   grants. The migration has no destructive downgrade.
4. Deploy candidate backend to staging and verify /ready, role isolation,
   scheduler and all participant workflows with synthetic accounts.
5. Deploy staging frontend and confirm auth, mobile/desktop routing,
   notifications and browser installation. Verify QR using the stable HTTPS
   FCM_SITE_URL origin. No production deployment or provider charge is implied.
6. Only after approved live backup and rollout, deploy the backend before the
   frontend. Keep previous deployments and use forward migrations for fixes.

## Limits

This is a source-code release candidate: the new tenancy record is not a signed
or legally validated rental agreement; online rent collection, automatic monthly
invoice generation, real-time sockets, moderation of individual chat messages,
maintenance media attachments and full English/Telugu coverage are follow-on
work. Existing optional providers require real staging configuration and device
verification. No production migration, payment or deployment has been performed.

**Completion candidate:** see [Phase 2 rental operations completion](rental-completion-phase2.md)
for the later additive 0021 migration, opt-in billing, private maintenance media,
agreement PDFs and bilingual workspace. The above limits describe the original
0020 candidate; online rent collection and electronic signatures are still
outside scope.

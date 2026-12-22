# Phase 2 rental operations completion

Extends the original Phase 2 candidate on the same feature branch. No live data,
payments, provider requests, or deployment are required for local validation.

## Billing
- Migration `20261222_0021` adds opt-in automatic billing (existing tenancies
  default to off). Owners may enable/disable it; tenants can see the setting.
- The existing lifecycle scheduler creates at most 100 eligible records per run
  for the current India billing month. Confirmed active tenancies only; existing
  invoices take precedence and concurrent manual/automatic requests cannot
  duplicate the tenancy/month. No retroactive backfill or money collection.
- Automatic records use full agreed monthly rent (no proration); the due date
  is clamped to the tenancy dates in the applicable month.

## Private maintenance media
- Participants use sign, upload, confirm, list and download endpoints scoped to
  the maintenance request. Up to five JPEG/PNG/WebP photos, 5 MiB each.
- Signed uploads use authenticated Cloudinary assets, not the public property
  picture flow; verification checks the uploaded asset and size. Short-lived
  download URLs are issued only after authorization. Unconfirmed reservations
  are not visible as ready photos. No upload after the request is resolved.
- Validate provider signing/delivery against a staging Cloudinary account before
  release. Review orphaned unconfirmed provider assets with an approved cleanup
  policy; this change does not delete existing assets.

## Agreement and interface
- Agreement endpoint is participant-only for confirmed or ended tenancies.
  New confirmations save a snapshot; previously confirmed records use clearly
  labeled current facts rather than inventing historical snapshots.
- Browser-generated A4 multi-page PDF supports English and Telugu, blank
  signatures and terms. It is an unsigned record for review, not a legally
  executed agreement. PDF pages are rasterized; device Telugu font availability
  affects rendering and PDF text is not selectable.
- Owner and tenant dashboards link to scoped operational counts and the
  responsive bilingual rental workspace. User-entered content is not translated.

## Release
Run backend tests, Next.js TypeScript/lint/build and local browser smoke tests.
Before any approved rollout, back up the chosen database, apply Alembic
`20261222_0020 -> 20261222_0021` in staging and verify RLS, authenticated
Cloudinary delivery and the existing lifecycle scheduler. Deploy backend before
frontend only after approval. No production migration or deployment was done.

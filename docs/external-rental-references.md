# Admin-managed rental references

Administrator-collected rental references are distinct from verified rental inventory. No fixed seed dataset or seed import route is shipped; import your actual CSV or JSON data in the admin portal. Existing seed-imported records are preserved.

## Admin workflow

1. Sign in as an administrator with MFA and open Admin → Properties.
2. Upload or paste CSV/JSON with up to 100 rows. Optional preview shows errors and duplicate rows. The import itself always validates the data.
3. Choose **Import as drafts** or confirm permission for the whole batch and choose **Import and publish all**. There is no individual property verification or source-link requirement. Do not claim ownership or availability is confirmed; public references explicitly state those are unconfirmed.
4. Photos are optional. Use the signed Cloudinary uploader or authorized Cloudinary asset URLs; illustrative photos are always labeled representative.
5. Select existing rows to publish or unpublish them together. Public references appear at /external-listings, not in owner-confirmed listing, booking, payment, tenancy or market workflows.

The migration does not import, delete or update any record. RLS and client grant restrictions remain enabled. Public API projections exclude admin identifiers and permission flags.

## Release

Review and apply forward migration 20261226_0022 → 20261226_0023 only after a current backup has been recovered in an isolated environment. The migration replaces the publication check constraint only: published references require permission but not an original URL. Coordinate schema and backend promotion in a maintenance window because the old backend expects the previous revision. Do not stamp, downgrade, reset or deploy before readiness and CI checks pass.

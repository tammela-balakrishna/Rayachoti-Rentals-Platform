# Admin bulk rental reference import

Open **Admin → Properties → Bulk property import**. Download a CSV or JSON template, choose a file or paste its text, and optionally select **Validate and preview**. Select **Import as drafts** or confirm publication permission for the whole batch and select **Import and publish all**. No individual property verification or edit is needed. Correct invalid rows if import rejects them. Duplicates are skipped; existing rows are never overwritten. The history panel shows the 50 most recent successful bulk requests.

## Import contract

- CSV (including UTF-8 BOM and quoted cells) or JSON array of objects; 1–100 rows, maximum 256,000 characters per request.
- Required fields: `locality`, `configuration`, `monthly_rent_inr`. Source platform defaults to Admin collected when not supplied.
- Source platforms: OLX India, Housing.com, MagicBricks, 99acres, Admin collected. Source links are optional; any supplied link must match its selected external platform.
- Optional stable `listing_id` scoped to the source platform. Use distinct stable identifiers for separate homes. If supplied, source listing URL takes precedence as the duplicate identity.
- Optional fields: `property_type`, `furnishing`, `bathrooms`, `area_sqft`, `deposit_inr`, `deposit_approximate`, `source_url`, `representative_image_url`. Empty optional values are stored as null. Other known collected CSV metadata columns are explicitly listed as ignored in the preview; unknown columns cause validation errors.
- Photo URLs must be owned Cloudinary upload assets from the authenticated administrator; alternatively upload photos row-by-row in the preview. Maximum 15 distinct images per batch; no arbitrary URL fetching. Stock images are representative. Batch mode controls publication; spreadsheet flags cannot grant publishing permission. Published references are explicitly unverified, with missing source links labeled honestly.
- Authenticated administrator and MFA are required for all endpoints. The signed-in administrator is the manager; import never assigns a landlord or modifies actual bookable inventory.
- Preview does not write to the database; photo ownership and type are verified again on commit. Invalid rows block the whole batch; duplicate keys are protected by the existing unique constraint. Duplicate detection also compares known existing source URLs and matching source-less row data. Identical-looking source-less homes may need a distinct source URL to disambiguate.
- Import history stores only batch IDs and numeric counts in the existing admin audit table; no input data or credentials. New Alembic head 20261226_0023 replaces only the check constraint to permit published references without original source URLs. The fixed seed import and dataset were removed; no existing records are deleted.

## API

All paths are under `/api/v1/admin/external-listings/bulk`.

- POST `/preview` — JSON body containing `format` (`csv`/`json`), `data` (raw CSV/JSON text), optional `images` map (1-based row number → uploaded Cloudinary URL). Returns row statuses and counts.
- POST `/import` — same body; revalidates before an atomic database transaction. Returns batch ID, created, published and skipped counts. Set `publish: true` and `confirm_rights: true` for immediate publication; defaults to drafts.
- POST `/publish` — selected existing reference IDs, `publish` and `confirm_rights` (required for publish); one atomic update. Unpublishing does not delete data.
- GET `/history` — most recent completed batches (including duplicate-only runs).

## Release

Run isolated backend tests (`pytest -q tests/test_external_listings.py`), frontend lint and build, and review CI. Release backend before frontend using the existing approved Phase 2 deployment workflow. No production deployment is part of the implementation commit.

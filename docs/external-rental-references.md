# Admin-managed external rental references

These records are references collected from third-party rental platforms, not owner-verified inventory. The supplied 15-row dataset is stored in a normalized JSON fixture without individual contact names or detailed street addresses. The import is private, repeatable, and does not overwrite admin edits. Missing deposits and areas remain null.

## Admin workflow

1. After a reviewed migration and coordinated backend/frontend deployment, sign in as an administrator using the existing MFA flow.
2. Open Admin → External properties and choose **Import 15 collected listings**. Confirm 15 private drafts were created. Repeating the import skips existing records.
3. For each property, verify that the original listing is current, add its individual HTTPS source URL, and confirm permission to republish the information. Do not infer the property's actual ownership or availability.
4. Upload a properly licensed or generated illustrative photo using the existing Cloudinary signed upload workflow. The site always labels it as representative, not an actual photo. An image is optional; an unavailable photo is displayed honestly.
5. Publish or hide the reference using the checkbox. Public records are separately displayed at /external-listings and are never bookable or included in owner-confirmed property listings, payments, tenancy records or market intelligence.

No records are imported by the migration. No existing property or account is modified. Public API projections exclude admin identifiers and permission flags. The actual owner can register and create a genuine property listing after verification; hide the old reference to avoid duplication.

## Release

Deploy only after the branch CI is green, a current backup is restored successfully in an isolated environment, and the new Alembic revision is reviewed. This migration adds a protected table with RLS enabled and client grants revoked. Exact schema readiness advances from 20261222_0021 to 20261226_0022; coordinate the migration and backend deployment in a maintenance window because the previous backend's readiness check expects the old revision. Do not stamp or downgrade production, and do not reuse an old release tag. Recheck the release verifier and health endpoints before frontend promotion.

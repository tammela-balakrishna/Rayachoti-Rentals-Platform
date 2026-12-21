# Security hardening Phase 3: rollout and recovery procedures

## Browser Content Security Policy

`frontend/next.config.ts` now sends `Content-Security-Policy-Report-Only` with
`default-src 'self'`, explicit third-party resource origins, `object-src 'none'`,
`frame-ancestors 'none'`, and `base-uri 'self'`. Existing clickjacking,
sniffing, and referrer protections remain active. **This CSP is NOT enforced**:
Next.js App Router inserts inline bootstrap scripts and this application loads
third-party Google OAuth, Razorpay Checkout, Cloudinary, Firebase, and Geoapify.
The temporary inline-script allowance is a known limitation, not a strong CSP.

Before enforcing: test login and account recovery (tenant, owner, staff, admin
MFA), browser push opt-in and background delivery, AI chat, map tiles,
video/media, Razorpay test-mode checkout, mobile view, and browser console CSP
violations on a staging deployment. Record only resource origins and directive
names; strip query strings and tokens from reports. Do not configure a public
CSP reporting endpoint without authentication, rate limiting and retention.
Use a request-scoped nonce with framework-supported propagation and dynamic
rendering, then remove script unsafe-inline before moving to an enforced policy.
Security impact is limited until enforcement is enabled.

## Access control regression

`backend/tests/test_role_isolation_matrix.py` checks all three private admin
functions (overview, list users, user creation), and mutation endpoints for
tenant, owner, and field assistant using mocked verified Supabase sessions,
as well as a missing token. No real user credentials, production API or database
are touched. API authorization, not hidden frontend controls, is authoritative.
Run from `backend` with `python -m pytest -q`.

## Recovery rehearsal (no production writes)

A disaster recovery plan is only trustworthy after an isolated restore test.
1. Confirm current Supabase plan, PITR availability, backup schedule, encryption,
   database retention, restoration options and associated costs in the project
   dashboard. Do not assume free-plan snapshots or point-in-time recovery.
2. Identify the *actual* production database URL and record only its database
   name, server host, backup timestamp and Alembic revision; never paste or
   commit connection URLs, passwords, snapshots or personal records.
3. On an authorized, isolated workstation, use `pg_dump` with SSL and a
   read-only backup role if configured. Use a password prompt / protected
   environment; do not add credentials to command history. Encrypt the backup,
   restrict filesystem permissions and remove plaintext copies securely.
4. Restore a copy to a **disposable isolated Postgres instance**, never the
   production database; test with synthetic/non-personal data where possible.
   Verify table counts, Alembic revision, representative queries and application
   startup without sending messages, charging payments, or triggering scheduled
   jobs. Exercise the rollback document and record results.
5. Rehearse rebuilding the exact Lambda image by SHA, environment
   configuration recovery, Cloudinary media references, Vercel frontend rollback
   and DNS. Keep payment reconciliation separate; a database restore can cause
   duplicate webhooks or stale plan status. Prefer Razorpay read-only comparison
   and operator approval before any corrective transaction.
6. Set restore-point and recovery-time targets after measuring real tests.
   Never claim that backups exist or recovery succeeds until proven.

Other caveats: the frontend may be unavailable while backend or DB is healthy.
CloudWatch monitoring in `infra/monitoring.json` is optional and NOT deployed,
and may incur cost; do not attach it without reviewing pricing.

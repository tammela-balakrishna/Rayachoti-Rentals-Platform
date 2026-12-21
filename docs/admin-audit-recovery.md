# Administrative audit history and recovery rehearsal

Migration `20261221_0018` adds an indexed audit table without altering existing
application accounts, listings, payments, or consent records. The database owner
used by FastAPI can write it; Supabase anonymous and authenticated Data API roles
receive no table privileges or RLS policies. Follow the normal database migration
procedure before deploying a backend containing this code.

The admin user-create, update and suspend routes, field verification update,
and legal grievance resolution record a history entry in the same transaction
as a successful change. Entries store UTC timestamps, application actor/target
UUIDs, actor role, operation name and the allowlisted **submitted field names**,
not their values. No new public API, password values, tokens, phone numbers,
addresses, grievance descriptions or notes are stored in the audit table.
Field names indicate requests, not a full before/after state diff. Denied
requests do not generate successful-action entries.

`GET /api/v1/admin/audit-events?limit=50` requires a valid Supabase administrator
MFA session; it returns at most 100 rows. Filter by action, and use the final
row's created_at and id as before and before_id to fetch the next page. The
response is private; there are no audit update/delete endpoints. This is a
limited application-level audit trail, not a tamper-proof ledger: privileged DB
operators can alter it, past events are not backfilled, and other operations
(e.g. standalone payment recovery or raw SQL) are outside its scope. Choose an
appropriate retention policy before automatic cleanup. A visual admin audit
dashboard remains future work.

The PostgreSQL recovery-rehearsal job applies the actual migration chain to a
disposable service, inserts synthetic user, linked identity, property, payment
and legal consent records before revision 0018, applies the additive migration,
and inserts a synthetic audit record. It checks relations and audit privileges,
uses a custom-format pg_dump archive and restores into a separate empty database,
and repeats the checks. No production data or cloud credentials are involved.
The restore uses the same PostgreSQL major version and role setup.

This exercise does not establish the user's real backup availability or recover
Supabase Auth identities, Cloudinary objects or external provider settings.
An approved recovery drill using a secured, separate environment and an
authorized encrypted backup is still needed. Never restore an archive into
the live database or treat CI synthetic records as a live backup.

The frontend's CSP remains report-only. Its exact API and Supabase origins
come from validated frontend configuration, and CI checks the actual response
header. Live Google/Firebase/Razorpay/Cloudinary/map browser behavior must
still be tested before enforcing the policy.

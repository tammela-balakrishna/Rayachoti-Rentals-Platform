# Production readiness and operational safeguards

These changes preserve existing data and require migration `20261221_0019` after
0018 before deploying the candidate backend. No cloud resources are allocated
by merging this branch alone.

## Admin console

Open **Admin dashboard → System health & audit** after administrator MFA.
It shows the database query latency (not connection-pool round-trip time),
scheduled job state, last observed run and last successful run, configured
provider flags, and paginated field-name-only audit history. Red/amber alerts
indicate failed, stale or unobserved scheduled jobs. The API uses existing
administrator RBAC/MFA. It does not collect private provider responses.

One database row for each reminders/digests/push job is updated at the end of a
production or staging scheduled invocation. Maintenance heartbeat stale
threshold is 40 minutes; dedicated push is 15 minutes. The status dashboard
does not reach out to external providers or auto-refresh. Unknown means no
heartbeat yet; disabled push is not an outage. If the database is down, the
admin API is unavailable and Lambda error logs/public health checks are the
independent signals. Push jobs with retryable delivery errors now report failure;
normal retry/idempotency and upper attempt limits remain in force.

## Public monitoring (optional)

Set repository variables BACKEND_URL and FRONTEND_URL to the HTTPS origins.
Once this workflow is on the default branch, set ENABLE_PUBLIC_HEALTH_MONITOR
to true to opt into the two-hour scheduled GitHub check, or run it manually.
It checks /live, /health (bounded database connection), the listing response,
anonymous authentication rejection and CORS. Failed workflow runs appear in
Actions; enable GitHub Actions failure notifications in your account for
email. Scheduled runs can be delayed and may consume Actions minutes and
Lambda requests; review your free allowance before opting in.

`infra/monitoring.json` also contains optional CloudWatch filters/alarms for
database-health failures and scheduled failures, in addition to the existing
error, throttle and duration alarms. Existing subscribed SNS topic required.
Review costs, permissions and metric filter matching before applying. No
CloudWatch stack, SNS topic, notification delivery, or monitor schedule has
been enabled automatically.

## Read-only live credential checks

On the trusted backend machine with its existing .env and virtual environment:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m scripts.check_providers --live-readonly
```

The command uses SELECT 1, Supabase Auth settings, Gemini model metadata,
Razorpay read-only filtered order retrieval, and a Firebase HTTP v1
validate_only request with OAuth. It deliberately does not generate an AI
response, create a Razorpay order/payment, send a notification, log in as a
user or print response bodies/credentials. An isolated/mock test confirms
these request methods. Success does not prove webhook settlement, Google
OAuth/OTP/MFA, generated answers or real browser push. Test those separately
using isolated test accounts and Razorpay **test mode**, with explicit
approval before any real charge. A live connector credential check is not the
same as validating the Lambda's configured key.

## Backup drill

CI runs every Alembic migration, inserts synthetic user/property/payment/consent
records, migrates to head, adds audit/heartbeat records, backs up via pg_dump,
restores into a separate database, and checks preservation and table privilege
restrictions. For a real application-only, authorized, encrypted-at-rest backup
exported in custom pg_dump format, choose a trusted local machine with sufficient
disk space. Never paste or upload a production archive to CI.

```powershell
python -m scripts.restore_drill --archive "C:\secure-backups\application.dump" --postgres-major 16 --confirm-isolated
```

The script runs an isolated, disposable Docker PostgreSQL container without
network access, published ports or production credentials; it creates local
placeholder Supabase roles and validates application table presence and
foreign-key constraints after restore. It refuses plain SQL input and does
not connect to production. Supply the actual source major version. Full
Supabase-managed schemas/extensions/Auth users/files and external provider
settings require a separate, authorized recovery procedure. This drill is not
a replacement for a secured, tested production backup, comparison to an
approved expected record inventory or actual recovery-time measurement.

## CSP

A conservative enforced baseline blocks foreign embedding, plugins and
untrusted base URIs. The complete configured-source policy remains report-only
for real provider validation. For an isolated production-like staging preview,
set RENTAL_CSP_MODE=full and rebuild; test Google sign-in, Razorpay test checkout,
Cloudinary uploads, Firebase push registration, maps, images and Next.js page
hydration on desktop/mobile. This option still permits Next.js inline scripts;
a strict nonce-based policy is separate work. Do not set full on production
until staging is verified. Remove the variable and rebuild to return to baseline.

## Protected deployment

Backend workflow deploys only on an explicit main-branch workflow_dispatch, with
ENABLE_AWS_DEPLOY=true, the production environment and configured AWS OIDC role.
Configure required reviewers in GitHub environment settings before enabling.
Set BACKEND_URL, FRONTEND_URL, ECR_REPOSITORY, LAMBDA_FUNCTION_NAME and AWS_ROLE_ARN.
Apply the approved additive database migrations first, retain the previous ECR
digest, and verify rollback compatibility. The workflow resolves the candidate
digest, uses the Lambda code revision as a compare-and-swap guard, waits for the
update, checks image/revision and public smoke endpoints including /ready
(expected exact Alembic head). On failed smoke, rollback is attempted only when
the current code image and revision are still the candidate's. Uncertain or
concurrent changes fail closed for manual review. Database changes are never
automatically reversed. A rollback does not restore secrets, configuration or a
deleted ECR digest. Retain the previous deployment and image until verified.

For the frontend, retain the old Vercel deployment before release; review the
preview with test credentials, deploy only when authorized, then use the
documented Vercel instant rollback to restore the previous frontend if needed.
Backend and frontend remain separate rollout steps.

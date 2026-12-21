# Security scans, monitoring and payment recovery

## Automated security checks

The `Security scanning` workflow runs on pushes to main and the rental-market
feature branch, PRs targeting them, manual dispatch and weekly on the default
branch. It uses separate jobs for Python dependency auditing (pip-audit), npm
high/critical auditing, and Gitleaks on reachable Git history. Gitleaks outputs
are fully redacted, scans are not allowed to silently pass on failure, and no
production credentials are used. Dependabot configuration proposes weekly
dependency updates when it is present on the default branch; review/CI-test
changes before merging. Do not automatically upgrade or suppress findings.
A weekly workflow is only active once its definition is on the default branch.
The Python audit resolves the current requirements rather than proving the exact
contents of an already-deployed Lambda image; pin/rebuild and audit that image
separately for exact production coverage. Findings in Git history require
credential revocation/rotation even if a file was later removed. Never paste
keys into issue reports or logs.

## CloudWatch monitoring (optional; may incur charges)

The standalone `infra/monitoring.json` template does **not** alter the existing
Lambda/API/database, and creates no SNS topic. It attaches four alarms to the
existing function/log group and a pre-existing subscribed SNS topic:
* Lambda invocation errors or throttles: >= 1 per five minutes.
* Lambda invocation duration p95: >= 15 seconds per five minutes.
* Application HTTP 5xx responses: >= 3 per five minutes, using the existing
  sanitized request log messages. Lambda invocation Errors alone do not count
  normal HTTP 500 responses returned by the app.

Missing metrics are not treated as failures (idle workloads are normal).
The 5xx log filter assumes the current application log format and INFO level;
check it against actual CloudWatch log events before relying on alerts. These
alarms do not detect all outages; check /live and /health separately.
CloudWatch custom metrics/alarms and SNS delivery can cost money; review pricing,
budget, permissions, and SNS subscriptions first. Do not deploy automatically.

Read-only checks from project root (PowerShell):

```powershell
aws cloudformation validate-template --template-body file://infra/monitoring.json --region ap-south-1
aws cloudwatch describe-alarms --region ap-south-1
```

When authorized, use a CloudFormation change set for review before creating
the standalone monitoring stack. Supply the existing function name, log group
and subscribed SNS topic ARN. Test alerts with synthetic events in a non-production
environment and confirm delivery. Remove the monitoring stack separately if
you no longer need it; no application resources are owned by this stack.

## Recover a known payment after a lost callback/webhook

Use the dedicated operator CLI only from a trusted machine with the intended
database and matching Razorpay account credentials in environment/.env. No
credentials appear on the command line. Do not use real production payments
for testing. Default mode only reads the recorded row and provider payment
collection. Example from backend:

```powershell
.\.venv\Scripts\Activate.ps1
python -m scripts.reconcile_payment order_EXAMPLE
```

Outcomes:
* `eligible`: exactly one matching captured payment, exact amount/currency,
  no refund, and a known ledger order. Review the order/payment on Razorpay.
* `not_captured`: do not activate; check again later.
* `manual_review`: malformed, partial, ambiguous, refunded or changed data.
  Investigate manually; do not retry an uncertain charge.
* `already_completed`: no reactivation.
* `unknown_order`, `invalid_order`, `provider_unconfigured`: no changes.

After confirming an eligible payment and the correct environment, an authorized
operator may explicitly apply the repair:

```powershell
python -m scripts.reconcile_payment order_EXAMPLE --apply
```

The command re-fetches authoritative data, locks/rechecks the existing payment
row, refuses payment IDs already linked to another row, and uses the normal
idempotent activation path. It does not create, capture, refund or otherwise
modify Razorpay payments. No scheduler runs it automatically. It cannot recover
an order missing from the local ledger, reconcile settlements, reverse refunded
plans, or guarantee that an external refund cannot race the database commit.
Multiple paid orders for the same property may need manual review before applying
because normal activation extends expiry and sets the purchased plan. Repeat
reconciliation is safe for a completed order; review property expiry and plan
after an applied recovery. Operator identity/history auditing is not added here;
record the repair in your restricted operations log.

These changes require no new database migrations.

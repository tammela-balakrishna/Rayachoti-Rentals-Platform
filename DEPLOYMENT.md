# Deployment and safe upgrades

The production architecture is Vercel Next.js → AWS Lambda (FastAPI/Mangum container) → Supabase PostgreSQL. The existing Lambda Function URL or an API Gateway HTTP API can be used as the API base. Browser media uploads use signed Cloudinary requests; Razorpay is used solely for optional listing advertising plans.

## Local setup (PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
alembic upgrade head
pytest -q
uvicorn app.main:app --reload
```

Use a separate development database, never the production database for tests. For Lambda use the Supabase Connect session pooler URI (port 5432) with the `postgresql+asyncpg` scheme and certificate verification enabled (`DB_SSL_REQUIRE=true`). Ensure any required trusted CA is available inside the deployed image; do not disable verification.

Configure `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` and a securely generated JWT secret. Keep `ALLOW_LEGACY_AUTH=false` except during an explicitly approved migration. Configure Google redirects, email OTP settings, branded templates and SMTP in Supabase using [the authentication guide](docs/authentication.md). Cloudinary and Razorpay backend credentials must be stored securely, never in frontend public variables or Git. Configure Razorpay webhook at `/api/v1/payments/webhook` and leave `ALLOW_MOCK_PAYMENTS=false` in production.

## Listing lifecycle upgrade

The additive migration `20261219_0006` introduces account suspension and listing availability expiry. It preserves existing IDs, foreign keys, legal records and financial history. Existing listings receive a 30-day grace period for availability; Free listings lacking a plan expiry receive a 30-day plan window. Review paid listings with missing expiry before the upgrade; their entitlement is not inferred. Before any production deployment:

1. Create and verify a restorable backup of the intended Supabase database.
2. Apply the migration and exercise the new behavior on staging.
3. Confirm the intended production database connection privately, and apply `alembic upgrade head` from the updated backend before updating Lambda.
4. Build and publish a new uniquely tagged Lambda image, then update the existing function. Keep existing environment variables and previous image tags.
5. Verify `/live`, `/health`, public listing and pagination behavior, CORS, and isolated test-account authentication.

The migration downgrade intentionally refuses to remove preservation fields. Roll back application code first if necessary; do not drop columns or restore a backup over newer records without an approved recovery procedure.

## AWS and Vercel (after approval)

Use a scoped deployment role and the existing ECR repository and Lambda function. To build the image locally:

```powershell
$region = "ap-south-1"
$account = aws sts get-caller-identity --query Account --output text
$registry = "$account.dkr.ecr.$region.amazonaws.com"
$tag = git rev-parse --short HEAD
$image = "${registry}/rayachoti-rentals-api:$tag"
aws ecr get-login-password --region $region | docker login --username AWS --password-stdin $registry
docker build --platform linux/amd64 --provenance=false -f Dockerfile.lambda -t $image .
docker push $image
# Only after the migration and production approval:
aws lambda update-function-code --function-name rayachoti-rentals-api --image-uri $image --region $region
aws lambda wait function-updated-v2 --function-name rayachoti-rentals-api --region $region
```

An optional SAM template is provided at `infra/template.yaml` for new infrastructure. It does not replace the existing Function URL deployment; ensure the Supabase authentication settings and all required runtime variables are set before exposing a newly created function.

Set Vercel `NEXT_PUBLIC_API_URL` and `INTERNAL_API_URL` to the deployed API base, `NEXT_PUBLIC_SITE_URL` to the canonical frontend origin, and the documented public Supabase variables. Set `NEXT_PUBLIC_EMAIL_OTP_LENGTH` to the configured Supabase OTP length. Configure backend CORS for exact approved frontend origins, then rebuild Vercel. Verify authenticated role-specific flows using isolated test accounts. Avoid real payment transactions during automated checks.

GitHub Actions runs isolated backend and frontend tests. Keep automatic production deployment disabled unless approved; review the GitHub Actions settings and enable AWS deployment only with a scoped role and explicit approval. ECR image storage, Lambda, logging and API traffic can incur charges.

### Authentication connectivity smoke test

The database CA and public HTTPS trust stores are separate. Supabase Auth uses
an explicit verified public CA bundle (Certifi); a database-only
`SSL_CERT_FILE` must not replace that bundle. Never disable certificate
verification.

After updating the Lambda image, verify the database and the authentication
connection from PowerShell using the existing function URL:

```powershell
curl.exe -i "$backendUrl/health"
curl.exe -i "$backendUrl/api/v1/auth/me" -H "Authorization: Bearer diagnostic-invalid-token"
```

The first response should be HTTP 200; the second should be HTTP 401
(invalid token). A 503 on the second request indicates a Supabase Auth
connectivity or upstream problem, even when the database is healthy.
Check CloudWatch for `Supabase Auth connection failed` (exception type and TLS
certificate error flag) or `Supabase Auth upstream HTTP status`. Logs do not
include headers or token values. Then verify a real sign-in with an isolated
test account; the invalid-token probe alone does not verify valid sessions.

# Serverless deployment (migration in progress)

Vercel Next.js → API Gateway HTTP API → Lambda FastAPI/Mangum → Supabase PostgreSQL.
Browser uploads directly to Cloudinary; Razorpay handles listing payments.

## Local setup (PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```
Use a dedicated development database. Never run migrations against production without a backup.
Supabase Connect → Session pooler URI, port 5432; change scheme to postgresql+asyncpg.
Set DB_SSL_REQUIRE=true. Keep custom JWT; disable Supabase Data API if unused.
Generate JWT and webhook secrets separately using python -c "import secrets; print(secrets.token_hex(32))".
Cloudinary dashboard API keys supply CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET.
Configure upload restrictions and verify actual uploaded size. Razorpay live keys require merchant approval; webhook path /api/v1/payments/webhook.

## AWS (only after approval)
```powershell
aws configure
aws ecr create-repository --repository-name rayachoti-rentals-api --region ap-south-1
$account = aws sts get-caller-identity --query Account --output text
$registry = "$account.dkr.ecr.ap-south-1.amazonaws.com"
aws ecr get-login-password --region ap-south-1 | docker login --username AWS --password-stdin $registry
docker build --platform linux/amd64 --provenance=false -f Dockerfile.lambda -t "${registry}/rayachoti-rentals-api:initial" .
docker push "${registry}/rayachoti-rentals-api:initial"
cd ..
sam deploy --guided --template-file infra/template.yaml --region ap-south-1
```
Supply template parameters securely; do not commit secrets or saved SAM configuration containing secrets.
Use the stack BackendUrl for NEXT_PUBLIC_API_URL and INTERNAL_API_URL, and configure CORS to the exact frontend origin.
Set up GitHub OIDC role restricted to this repository and main branch, ECR push and Lambda update permissions. Set AWS_ROLE_ARN, ECR_REPOSITORY, LAMBDA_FUNCTION_NAME, BACKEND_URL repository variables. ENABLE_AWS_DEPLOY remains disabled until approved.
Rollback by updating Lambda to the previous ECR image tag; retain previous images.
Lambda has no idle invocation compute charge, but ECR storage, logging and API requests may incur charges.

## Known blockers
The original repository omitted frontend/src/lib due to a broad gitignore rule. Restore the original files from the local checkout before building. Cloudinary helper exists but must be wired into the original API client; legacy S3 endpoints remain until migration is verified. Media association and deletion validation, end-to-end testing, ECR lifecycle policy and deployment verification are outstanding.

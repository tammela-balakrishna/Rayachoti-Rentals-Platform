# Docker-free Phase 2 backend release

This runbook only updates the existing Lambda container. It never modifies
production data, Lambda environment variables, IAM configuration, the ECR
repository policy, or the Vercel deployment. The operator must configure the
prerequisites below and verify backups before requesting a release.

## 1. Supabase: back up and migrate separately

Confirm the production project matches the existing Lambda's database; use
Dashboard > Connect and the production configuration privately. Create and
verify a recoverable backup before making changes. For free-tier projects,
retain a private logical backup and rehearse restoration in isolation.

In the production SQL Editor run `SELECT version_num FROM public.alembic_version;`.
Generate pending SQL using the exact current Alembic revision and the release
branch, e.g. `alembic upgrade 20261222_0020:20261222_0021 --sql` **only if**
current revision is 0020. Review the SQL, execute it transactionally, and verify
that the revision is 20261222_0021. Do not stamp, reset, or downgrade production.

Create a **new dedicated login** `rr_release_verifier` (no admin role, no
membership in postgres, anon, authenticated, or service_role). Use the SQL
Editor to create the role and grant only the revision read:

```sql
CREATE ROLE rr_release_verifier LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
GRANT CONNECT ON DATABASE postgres TO rr_release_verifier;
GRANT USAGE ON SCHEMA public TO rr_release_verifier;
GRANT SELECT ON public.alembic_version TO rr_release_verifier;
ALTER ROLE rr_release_verifier SET default_transaction_read_only = on;
```

If that role already exists, inspect it rather than recreating it. Set its
strong unique password privately using psql's `\password rr_release_verifier`
while connected as the database owner, or the dashboard's secure role-password
control if offered. Do not paste the password in chat, source, command history,
or the SQL editor. Do not grant it access to application records. The workflow
uses the session pooler (port 5432, not transaction mode 6543) or direct host,
TLS certificate verification and a read-only transaction. The SQL also fails
if the verifier has access to tenancies/users or private maintenance photos
are exposed to anonymous/authenticated roles. Test the read-only role before
release. If the runner is blocked by the production project's network rules,
stop: don't open the database to the public to work around this.

## 2. AWS: configure a dedicated OIDC role (one-time)

Use PowerShell from a private local folder, after `aws login --region ap-south-1`.
These are administrator setup commands, NOT deployment commands. Confirm the
AWS account and function URL before creating IAM resources. No long-lived AWS
access keys are needed in GitHub.

```powershell
$region = "ap-south-1"
$function = "rayachoti-rentals-api"
$account = aws sts get-caller-identity --query Account --output text
if ($LASTEXITCODE -ne 0 -or $account -notmatch '^\d{12}$') { throw "AWS authentication failed" }
$url = aws lambda get-function-url-config --function-name $function --region $region --query FunctionUrl --output text
if ($LASTEXITCODE -ne 0 -or $url.TrimEnd('/') -ne 'https://24kvh7nmeoasc3amy32qsuy6te0chuip.lambda-url.ap-south-1.on.aws') { throw "Unexpected Lambda" }
$oldImage = aws lambda get-function --function-name $function --region $region --query Code.ResolvedImageUri --output text
if ($LASTEXITCODE -ne 0 -or $oldImage -notmatch "@sha256:[0-9a-f]{64}$") { throw "Unexpected Lambda image" }
$prefix = "$account.dkr.ecr.$region.amazonaws.com/"
if (!$oldImage.StartsWith($prefix)) { throw "Unexpected ECR account/region" }
$repo = (($oldImage -split "@")[0]).Substring($prefix.Length)
$role = "rayachoti-phase2-deployer"
$provider = "arn:aws:iam::${account}:oidc-provider/token.actions.githubusercontent.com"
aws iam get-open-id-connect-provider --open-id-connect-provider-arn $provider
# If and ONLY if the preceding result is NoSuchEntity, create it:
# aws iam create-open-id-connect-provider --url https://token.actions.githubusercontent.com --client-id-list sts.amazonaws.com
# If already present, verify ClientIDList contains sts.amazonaws.com.
```

Use the same PowerShell session. Protect the environment and release tag
creation before enabling this role. AWS supports GitHub OIDC ref, workflow
and repository ID conditions; restrict both the subject and the permitted
refs. Never replace them with a repository-wide wildcard. This repository uses
GitHub's immutable OIDC subject format. Confirm `use_immutable_subject` and
`sub_claim_prefix` with `gh api repos/tammela-balakrishna/Rayachoti-Rentals-Platform/actions/oidc/customization/sub`.

```powershell
$trust = @{
    Version = "2012-10-17"
    Statement = @(@{
        Effect = "Allow"
        Principal = @{ Federated = $provider }
        Action = "sts:AssumeRoleWithWebIdentity"
        Condition = @{
            StringEquals = @{
                "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
                "token.actions.githubusercontent.com:sub" = "repo:tammela-balakrishna@175537805/Rayachoti-Rentals-Platform@1491109238:environment:production-phase2"
                "token.actions.githubusercontent.com:repository_id" = "1491109238"
                "token.actions.githubusercontent.com:workflow" = "Backend CI and deployment"
            }
            StringLike = @{
                "token.actions.githubusercontent.com:ref" = @(
                    "refs/heads/feature/phase-2-rental-operations",
                    "refs/tags/phase2-backend-release-*"
                )
            }
        }
    })
}
$policy = @{
    Version = "2012-10-17"
    Statement = @(
        @{ Effect = "Allow"; Action = "ecr:GetAuthorizationToken"; Resource = "*" },
        @{ Effect = "Allow"; Action = @(
            "ecr:BatchCheckLayerAvailability","ecr:GetDownloadUrlForLayer",
            "ecr:BatchGetImage","ecr:InitiateLayerUpload","ecr:UploadLayerPart",
            "ecr:CompleteLayerUpload","ecr:PutImage","ecr:DescribeImages",
            "ecr:GetRepositoryPolicy"
        ); Resource = "arn:aws:ecr:${region}:${account}:repository/$repo" },
        @{ Effect = "Allow"; Action = @(
            "lambda:GetFunction","lambda:GetFunctionConfiguration",
            "lambda:GetFunctionUrlConfig","lambda:UpdateFunctionCode"
        ); Resource = "arn:aws:lambda:${region}:${account}:function:$function" }
    )
}
$trust | ConvertTo-Json -Depth 12 | Set-Content -Encoding ascii phase2-trust.json
$policy | ConvertTo-Json -Depth 12 | Set-Content -Encoding ascii phase2-policy.json
aws iam get-role --role-name $role
# Only if NoSuchEntity:
# aws iam create-role --role-name $role --assume-role-policy-document file://phase2-trust.json
# After reviewing the dedicated role and its trust/absence of unrelated policies:
# aws iam put-role-policy --role-name $role --policy-name RayachotiPhase2Release --policy-document file://phase2-policy.json
Write-Host "Account: $account; Repository: $repo; Role: arn:aws:iam::${account}:role/$role"
```

If the role exists, verify its current trust and permissions against these
documents instead of overwriting blindly. Do not attach AdministratorAccess,
IAM write, Lambda configuration write or ECR repository-policy write.
If Lambda cannot pull its existing repository, inspect its existing ECR
repository policy separately with an administrator. Never delete previous
image digests; the rollback script needs them. The existing function must use
x86_64 (the tested image architecture).

## 3. GitHub environment (before any tag or dispatch)

Repository Settings > Environments > New environment:
`production-phase2`. Configure required reviewer(s), preferably an independent
reviewer, prevent self-review if possible, and restrict deployment branches and
tags to the exact feature branch and `phase2-backend-release-*` tags. Create
repository rulesets restricting edits to this workflow/branch and creation,
updates and deletion of release tags to authorized maintainers. If rules are
unavailable on your plan, use the explicit approved SHA/backup controls and
restrict repository write access; do not enable a role until the desired
security protections are confirmed.

Configure **environment**, not repository-wide, variables:

| Name | Value |
| --- | --- |
| ENABLE_PHASE2_AWS_DEPLOY | false initially; true only for the approved release |
| PHASE2_APPROVED_SHA | complete 40-character SHA of reviewed current feature-branch head |
| PHASE2_BACKUP_REFERENCE | non-secret backup timestamp or verified backup ID |
| PHASE2_AWS_ACCOUNT_ID | account from AWS commands |
| PHASE2_AWS_ROLE_ARN | arn:aws:iam::ACCOUNT:role/rayachoti-phase2-deployer |
| PHASE2_ECR_REPOSITORY | repository name discovered from existing Lambda digest |
| PHASE2_SUPABASE_PROJECT_REF | existing production project reference |
| PHASE2_DB_HOST | direct db.PROJECT_REF.supabase.co or actual session pooler host from Connect |
| SUPABASE_CA_PEM | production CA certificate PEM (public, not private key), if required |

Add environment secret `PHASE2_DB_VERIFY_PASSWORD` containing only the dedicated
read-only verifier password. Never use the production backend DATABASE_URL,
service-role key, or AWS access keys.

## 4. Manual deployment without Docker Desktop

The default branch may not yet contain the workflow. A normal branch push does
not start production deployment. Explicitly push a **new lightweight tag**
named after the entire approved current feature-branch SHA. This is the manual
trigger that works without changing main. The tag run first runs the existing
test, synthetic PostgreSQL migration/recovery, and image checks. The production
job waits for configured environment approval, verifies the branch head,
approved SHA, backup attestation, and read-only schema check, then obtains
short-lived AWS credentials. It never automatically applies migrations.

Once the backup, schema, IAM, environment, and exact release SHA have all been
verified and approved, run from the repository:

```powershell
git fetch origin
git switch feature/phase-2-rental-operations
git pull --ff-only origin feature/phase-2-rental-operations
$sha = git rev-parse HEAD
# Compare SHA with PHASE2_APPROVED_SHA before proceeding.
$tag = "phase2-backend-release-$sha"
git tag $tag $sha
if ($LASTEXITCODE -ne 0) { throw "Tag creation failed; do not force it" }
git push origin "refs/tags/$tag"
```

Alternatively, if this workflow exists on the default branch later, Actions >
Backend CI and deployment > Run workflow, select the feature branch and check
phase2_release. The same environment gates apply. Do not dispatch main as a
substitute. No force-push, branch merge or Vercel deploy is necessary.

Open the tag run in Actions, review the prerequisites and approve the
production-phase2 environment when prompted. After the job succeeds, set
ENABLE_PHASE2_AWS_DEPLOY=false and clear the approved SHA/backup reference until
the next approved release. A failed step stops the pipeline; investigate it
before retrying. The existing deployment script verifies /live, /health,
/ready, listing access, 401 auth rejection, and CORS; it attempts code-only
rollback with compare-and-swap revision safety on candidate failure. If a
rollback cannot be verified, inspect the Lambda revision manually. Never undo
a production migration automatically.

If the update response and final Lambda revision differ, the script does not
assume it owns the final revision. It can verify the desired candidate read-only
when the exact image digest is active, the update is successful, all readiness
checks pass, and a second observation confirms the same revision and state.
It logs the ownership uncertainty and never rolls back using an observed
revision. An unexpected digest, unstable update, failed health check or a
revision change during verification requires manual review. A successful
read-only verification proves the desired live state, not who installed it.

Confirm https://24kvh7nmeoasc3amy32qsuy6te0chuip.lambda-url.ap-south-1.on.aws/ready
returns status ok. Only then separately stage and promote the Vercel frontend
at https://rcthomerentals.balatech.tech. Verify bilingual UI, uploads, invoices,
and PDF downloads with approved test accounts. No production resources have
been deployed by adding this workflow.

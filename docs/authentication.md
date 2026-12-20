# Authentication refactor: rollout and QA

Supabase Auth is the browser's only session provider. FastAPI validates the exact
bearer token via Supabase /auth/v1/user (signature validation by the issuer),
then rejects wrong issuer/audience/subject/expiry and loads the application
profile with the unique auth_user_id. Daily sign-in uses email/password for all roles
or Google for tenants and property owners; email OTP is only for signup confirmation. After
confirmation the browser ends the temporary session and asks for the password.
FastAPI rejects OTP-only application sessions. Existing OTP-only users should set
a password using recovery before rollout. The provider's native OTP endpoint remains
available for email verification; it must not grant application API access.
The application database authorizes roles
and MFA. Browser metadata is onboarding input only, never authority for staff roles.

## Safe rollout (do not deploy until ready)

1. Back up the database using the normal provider backup procedure. Do not delete
   application users or create a second profile table. Existing migration
   20261218_0003 added the unique nullable auth_user_id. The additive
   20261218_0004 migration creates only auth_attempts, keyed by HMAC of the
   credential-attempt identifier, with RLS on PostgreSQL. No existing records
   are rewritten. Revision 20261218_0005 allows a NULL mobile number only for
   administrators with a registered email and no phone-verification flag.
   Existing phones, unique constraints, user IDs and relationships are unchanged.
   Downgrade refuses to run if phone-free administrators exist; do not delete
   or invent mobile numbers to force rollback. Run alembic upgrade head on a
   staging clone first.
2. Set NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY and
   NEXT_PUBLIC_API_URL on the frontend; set SUPABASE_URL and
   SUPABASE_PUBLISHABLE_KEY on FastAPI to the same project. Never use a service
   role key in public config. Use the existing strong JWT_SECRET_KEY for
   HMAC rate-limit counters. ALLOW_LEGACY_AUTH defaults false. It can temporarily
   permit old non-admin legacy clients, but **never** legacy admin access or
   linked accounts; turn it off after migration. Legacy public signup and
   mobile OTP are development-only. Public migration forms have been removed;
   old /migrate-account bookmarks redirect to login. Keep the protected migration
   API available until all existing accounts have been verified and linked.
3. Verify admin/field-agent email addresses on existing application records via
   an authorized operator before migration. For new staff, an MFA-verified
   admin creates the application record with the registered email and temporary
   migration password using the existing admin UI. Communicate temporary
   credentials securely. Legacy migrations and new staff provisioning require
   a controlled operator-assisted process before rollout. The account owner must
   obtain a verified Supabase password session and, from their own trusted client,
   call POST /api/v1/auth/supabase/link with their bearer token and their existing
   phone and password. Administrators do not need a phone: sign in with the
   registered Supabase email/password and verify the authenticator. If the
   existing administrator profile is unlinked, the same security screen asks
   for their previous application password once. This submits only the password
   to the link endpoint; FastAPI derives the email from the verified Supabase
   identity, requires password + TOTP (aal2), and never creates an admin record.
   Already linked administrators have no activation prompt. Other roles retain
   their mobile requirement. Do not send tokens or passwords to support; no
   direct DB identity assignment or email-only matching. The API verifies the
   old credentials, email, role and rate limits.
   Staff use email/password, not OTP
   or Google. An admin with no registered email needs operator identity
   verification and corrective email assignment before rollout. For admin
   migration, complete TOTP before calling the protected migration API.
   Existing ID and role are preserved; the legacy password hash for a
   successfully linked account is replaced with a non-usable marker.
   Legacy users who have forgotten their old password require an authorized
   identity-verified recovery process BEFORE linking; never infer ownership
   from phone/email matching alone. Password reset is for Supabase accounts.
   Account conflicts return to the regular login page with a support notice.
   Do not launch until the operator-assisted procedure has been tested, all legacy
   users requiring access have been migrated, and an existing administrator has
   verified admin APIs using MFA in staging. This change does not migrate any users.
4. Supabase Authentication: enable Email and Google ONLY for this project,
   enable Confirm email, set minimum password length >=8, enable TOTP MFA.
   Configure the Site URL and allowlist exact app origins + /auth/callback
   and /reset-password (including http://localhost:3000 for local tests).
   In Google Cloud OAuth Testing, add tenant and property-owner test addresses; configure the
   Supabase callback URL shown by the dashboard as the authorized redirect URI.
   Do not expose the client secret. Google OAuth is allowed for tenants and landlords, never staff. New Google users choose Tenant or Property owner in the verified profile form and explicitly accept the current legal policies; an existing linked user retains the application ID and stored role. Unlinked account conflicts still require the controlled migration process. No additional database migration is needed for this change.
5. Supabase Auth SMTP: configure the already authorized Gmail SMTP inbox
   using an app password with 2-step verification. Never commit SMTP secrets.
   Set email OTP length to 8 to match the frontend default, or set
   NEXT_PUBLIC_EMAIL_OTP_LENGTH=6 if the project issues six-digit email codes.
   Rebuild the frontend after changing this public setting. Set expiry to
   300 seconds if desired, and resend
   minimum interval to 60 seconds. The app's countdown is a UI cooldown,
   not a security limit; Supabase enforces actual delivery and expiry limits.
   Configure rate limits in Supabase plus API Gateway/WAF for general auth API
   abuse; migration credential attempts use database-backed counters
   (8/identity, 12/verified-email and 12/phone where provided, per 10-min window). Template examples in
   docs/auth-email-templates.md. Verify provider delivery with an isolated
   test inbox before rollout.
6. Password reset: use a recovery token hash link; PKCE recovery redirects
   are supported only with the original browser verifier. After success
   globally sign out and sign in again. MFA is not bypassed by reset.
   Lost authenticator recovery must be performed by an authorized Supabase
   operator after identity verification; do not allow self-service MFA bypass.
7. Test tenant and landlord Google and email/password; signup email verification;
   OTP-only API access denial;
   staff password; admin password + TOTP; role redirects and access denials,
   expiry, refresh, logout, account link collision, legal consent and recovery.
   No production records or live payments in automated tests.

## Testing

Run backend/.venv/bin/pytest in backend after installing requirements.txt.
Frontend: npm ci, npx tsc --noEmit, npm run build. Browser QA harness
(frontend/tests/auth_ui.py) uses local dummy config and mocked services; run
against a running local dev or production preview, not real accounts.
Live OAuth, email delivery, hosted Auth token validation, global revocation
and TOTP must be verified with approved test accounts on an isolated project.

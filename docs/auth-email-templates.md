# Supabase branded authentication email templates
These are candidate dashboard templates; they have not been applied to the live project.
Set OTP expiry in Auth settings; use 5 minutes in text only if expiry is configured to 300 seconds.

## Confirm signup
Subject: Verify your Rayachoti Rentals account
```html
<h2>Rayachoti Rentals — Bala Tech IT Solutions</h2>
<p>Your email verification code is:</p><h1>{{ .Token }}</h1>
<p>Use the code before it expires. Do not share it with anyone.</p>
```
## Magic link (email login OTP)
Subject: Your Rayachoti Rentals sign-in code
```html
<h2>Rayachoti Rentals — Bala Tech IT Solutions</h2>
<p>Your sign-in code is:</p><h1>{{ .Token }}</h1>
<p>Use the code before it expires. Do not share it with anyone.</p>
```
## Reset password
Subject: Reset your Rayachoti Rentals password
```html
<h2>Rayachoti Rentals — Bala Tech IT Solutions</h2>
<p>Use this one-time link to reset your password:</p>
<p><a href="{{ .SiteURL }}/reset-password?token_hash={{ .TokenHash }}&amp;type=recovery">Reset password</a></p>
<p>If you did not request this, ignore this email.</p>
```
## Change email / reauthentication
Use Supabase's supported confirmation URL or OTP variables for the exact template.
Do not enable account email changes through the app until verified email
synchronization with the application record has been implemented and tested.

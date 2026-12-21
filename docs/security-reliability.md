# Security and reliability hardening

The existing modular monolith, Supabase identities, database roles, TLS trust
bundle, direct Cloudinary uploads and EventBridge rules are retained. No schema
migration, new infrastructure or credential changes are required by this patch.

## HTTP boundary
* Mutating requests are limited to 1 MiB, including streamed bodies, before JSON
  parsing. The existing local-development-only multipart upload is exempt; production
  media uploads go directly to Cloudinary.
* Validation errors and otherwise unhandled application exceptions return generic
  messages rather than echoing submitted credentials or exception details.
* API responses carry a server-generated request ID, nosniff, frame denial,
  referrer protection and private/no-store. Production HTTPS responses include HSTS.
  Standard CORS preflights are handled separately.
* Frontend headers disable framing and the framework disclosure header; camera,
  microphone and geolocation remain available to the same origin. A strict CSP
  is deferred until Google, Razorpay, Cloudinary, Geoapify and Firebase browser
  integration can be tested with a report-only policy.

## Payments
* Checkout creation is limited to ten attempts per authenticated user per ten
  minutes; verification is limited to twenty. Shared database counters are
  atomic and bounded; clock rollback does not reset a newer window.
* A property-row lock serializes checkout creation on PostgreSQL. A matching
  pending recorded order is reused for 15 minutes. Callback/webhook activation
  uses payment and property locks; a repeat with a different payment ID conflicts.
* Razorpay transport calls use connect/read timeouts with sanitized failures,
  not automatic retries. Signatures are checked against the exact body bytes
  before parsing. Malformed signed events return controlled 400s.
* The owner dashboard disables checkout buttons while checkout is active and
  handles asynchronous verification failures without encouraging another charge.

This reduces duplicate orders but does not guarantee exactly-once payment
creation if the provider accepts an order before the response or database commit
is lost. An explicit reconciliation workflow for uncertain orders is a future
task. Do not test live payments using this regression suite.

## Background work
Scheduled reminders, digests and push are attempted independently. Logs contain
job name, result, duration and error type, without exception values. A retryable
failure causes the Lambda invocation to fail after other jobs are attempted.
AWS asynchronous retries and notification delivery remain at-least-once; actual
retry configuration and CloudWatch alerts must be checked in AWS.

## Verification and rollout
Run isolated `pytest -q`, frontend TypeScript checks/build, and CI. Before
production rollout, verify the prior database migration is at head and retain
the existing Lambda image digest for rollback. Test invalid tokens, test-mode
Razorpay callbacks, browser Google/OTP/MFA flows, mobile camera/voice/map,
Firebase test accounts and scheduled invocation logs without modifying existing
production records. Review CloudWatch error rate, duration, throttles, and
EventBridge failed invocations. Set billing alerts before adding paid resources.

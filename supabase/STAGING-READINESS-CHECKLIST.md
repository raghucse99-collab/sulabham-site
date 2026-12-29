# Sulabham Premium — staging readiness and release gate

This checklist is the owner-facing gate for moving the Premium Store scaffold from local validation to a real Supabase staging project. A green GitHub Actions run is necessary, but it is not proof that email/SMS delivery, browser authentication, private PDF delivery or payment-provider integration works against a cloud project.

## 1. Repository and local validation

- [ ] Work only from the feature branch until the owner approves the pull request.
- [ ] Confirm the latest push and pull-request GitHub Actions runs are successful.
- [ ] Confirm all migrations apply to a clean disposable database.
- [ ] Confirm pgTAP security tests pass.
- [ ] Confirm Edge Function TypeScript checks and static browser-page checks pass.
- [ ] Review the current diff for accidental changes to legacy UPI/device unlock, course content, current affairs, DP777 or customer data.
- [ ] Keep the product catalogue inactive until the owner reviews every product's price, contents and access period.

## 2. Create an isolated Supabase staging project

- [ ] Create a separate project named Sulabham Premium Staging.
- [ ] Choose a supported region after reviewing latency, data-residency requirements, backups and pricing.
- [ ] Do not connect this project to production customer data or production payment credentials.
- [ ] Apply migrations from this feature branch to the staging project using the Supabase CLI.
- [ ] Confirm the Storage bucket `course-files` is private and accepts only PDF files up to the configured 50 MB limit.
- [ ] Keep the service-role key exclusively in Supabase Function Secrets. Never put it in Git, GitHub Pages, browser JavaScript, screenshots or chat.
- [ ] Set the browser config file `supabase-public-config.js` to the staging project URL and publishable/anon key only.

## 3. Configure and verify student identity

- [ ] Enable email OTP and configure a working SMTP provider.
- [ ] Enable phone OTP and configure a supported SMS provider; confirm sender registration, India delivery and applicable provider compliance requirements.
- [ ] Configure email templates to send the OTP token and review OTP expiry, resend limits and abuse protection.
- [ ] Test email sign-in, phone sign-in, invalid OTP, expired OTP, reused OTP, rate limits, sign-out and session refresh.
- [ ] Test email-first sign-in, link and verify mobile, then sign in with mobile; confirm the same Auth user UUID.
- [ ] Test mobile-first sign-in, link and verify email, then sign in with email; confirm the same Auth user UUID.
- [ ] Test already-registered identifiers and duplicate-account conflicts. Do not silently merge accounts.
- [ ] Verify unauthenticated users cannot access student library or admin functions.
- [ ] Do not announce account linking as production-ready until these cloud tests pass.

## 4. Verify administration and access codes

- [ ] Bootstrap the first administrator only after verifying the exact Auth user UUID in the staging Dashboard.
- [ ] Grant the admin role through the private SQL Editor; do not create public admin registration.
- [ ] Verify non-admin requests receive HTTP 403.
- [ ] Test a small batch against an active staging product.
- [ ] Test quantity boundaries, invalid product, inactive product, expiry and duplicate-code hash handling.
- [ ] Confirm raw codes are shown only once, are absent from database rows and logs, and are stored securely by the administrator.
- [ ] If the response is lost after batch creation, inspect the batch in the SQL Editor before any retry.

## 5. Verify private course materials

- [ ] Upload synthetic, non-customer PDFs to the private `course-files` bucket.
- [ ] Register each file in `public.product_assets` with the correct product UUID and bucket-relative object path.
- [ ] Verify a student with a valid entitlement sees only their entitled course assets.
- [ ] Verify another student, an anonymous visitor, and a student with expired, future or revoked entitlement cannot obtain a signed URL.
- [ ] Verify signed URLs expire after five minutes and download access is audited.
- [ ] Confirm the browser never receives service-role credentials or private storage object paths.
- [ ] Confirm the student understands that a downloaded PDF can still be copied or shared; signed URL expiry does not revoke a file already downloaded.

## 6. Payment provider gate — intentionally not enabled

- [ ] Obtain merchant onboarding approval with the selected provider (Razorpay or Cashfree, decision pending).
- [ ] Confirm supported business category, settlement account, fees, refund process and required KYC.
- [ ] Implement server-side order creation using the active database price; never trust a client-supplied amount.
- [ ] Implement provider-specific raw request-body signature verification and replay/idempotency protection.
- [ ] Verify provider order ID, payment ID, event ID, captured state, INR amount and currency before granting entitlement.
- [ ] Test success, failure, cancellation, duplicate webhook, wrong amount, wrong currency, invalid signature and replay in provider sandbox.
- [ ] Reconcile provider events with internal order/payment records and audit logs.
- [ ] Keep checkout returning HTTP 503 and webhook fail-closed until all the above tests pass.
- [ ] Never use live payment credentials in staging or activate public checkout without explicit owner approval.

## 7. Owner sign-off before production

- [ ] Owner reviews product descriptions, price, inclusions, validity and refund/support wording.
- [ ] Owner reviews privacy policy, terms, cancellation/refund policy and student support contact.
- [ ] Owner confirms the legacy UPI/device-unlock flow remains unchanged and is regression-tested.
- [ ] Owner approves a separate production Supabase project and production secrets.
- [ ] Owner approves the pull request and production release explicitly.
- [ ] Run production smoke tests with a controlled test product and a test account before public promotion.

## Current status

- Local Supabase migrations and database security tests are automated in GitHub Actions.
- Static checks cover the admin page, student account page and fail-closed payment endpoints.
- The repository currently contains a staging scaffold only; no cloud Supabase project is configured by this change.
- Email/SMS providers, merchant onboarding, payment adapter and real PDF assets are not configured.
- No public checkout or production deployment is authorized by this checklist.

**Release rule:** Do not merge, deploy, activate products or accept real payments until the owner has reviewed the evidence and explicitly approved the next stage.

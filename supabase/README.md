# Supabase staging setup — Sulabham Premium

This folder contains the first backend implementation scaffold. It is not deployed and must not be connected to the public website until the test plan passes.

**Owner release gate:** follow [STAGING-READINESS-CHECKLIST.md](STAGING-READINESS-CHECKLIST.md) before creating a cloud staging project, enabling providers, onboarding a payment gateway, or approving production. A green GitHub Actions run validates the repository against a disposable local database; it does not prove cloud OTP delivery, real PDF downloads or payment-provider behaviour.

## What is included
- Versioned Postgres schema for profiles, roles, products/prices, orders, payment attempts/events, entitlements, code batches/codes, redemption attempts and audit logs.
- RLS on every application table. Students can read only their own profile, orders, payments and entitlements; active catalogue rows are public. No browser policies permit payment or access-code writes.
- Server-only RPCs for idempotent verified-payment entitlement grants, atomic access-code batch creation and atomic single-use code redemption.
- Edge Functions for admin code batch creation and student code redemption.
- Checkout and payment webhook endpoints fail closed until a merchant account and provider-specific signature adapter exist.

## Local staging workflow
1. Install the current Supabase CLI and Docker.
2. Run `supabase start`.
3. Run `supabase db reset` to apply migrations to the local disposable database.
4. Run `supabase status` and configure local Edge Function secrets in the local environment only.
5. Serve functions locally and test with synthetic users and products.
6. Review RLS using two separate student accounts and one admin account.
7. Only after local checks, create a separate Supabase staging project and apply migrations there. Never point production site at staging.

## First project bootstrap
- Create a new Supabase project named Sulabham Premium Staging, in an India region if the project offers a suitable supported region; verify region, backup and pricing before selection.
- Keep project URL, publishable/anon key and secret/service-role key in local environment or Supabase Function Secrets. The secret/service-role key must never enter GitHub or browser JavaScript.
- Enable both email OTP and phone/SMS OTP in Supabase Auth. Configure SMTP for email and an approved SMS provider (for example, a supported Twilio/Vonage/MessageBird integration) for phone; set OTP expiry, rate limits and abuse protection before inviting real students.
- The feature-branch `account.html` provides a first-pass dual-channel sign-in screen and reads account entitlements. `supabase-public-config.js` contains public placeholders only; replace them with the staging project URL and publishable/anon key before testing. Never put the secret/service-role key in this file.
- Email and phone OTP are both supported as sign-in channels. Supabase can create separate Auth users if a student independently starts with email and phone before linking them; do not merge accounts automatically or infer that two identifiers belong to the same person.
- The account page now offers a signed-in user a verified secondary-contact flow: call `supabase.auth.updateUser({ email })` or `updateUser({ phone })`, then verify the received code using `verifyOtp({ email, token, type: "email_change" })` or `verifyOtp({ phone, token, type: "phone_change" })`. This links the additional identifier to the current Auth user only after successful verification.
- Enable email confirmations and phone confirmations in Auth settings before testing this flow. For email OTP delivery, configure the email template to include the OTP token (for example, `{{ .Token }}`) and test the exact template. For phone changes, Supabase requires phone confirmations to be enabled; otherwise a phone change may take effect without an OTP. Test the project's actual settings before student rollout.
- If an email or phone is already attached to another Auth user, the link operation should fail; do not bypass that conflict or silently merge the accounts. Resolve any legitimate duplicate account only through a separately designed, verified migration/support process.
- Until staging tests prove the complete flow, tell students to keep using their original sign-in method and do not advertise cross-channel linking as production-ready.
- Create the first admin using a one-time SQL operation in the staging SQL Editor after verifying the exact Auth user UUID. Do not provide a public admin-signup route.
- Do not import real customer records, payment screenshots, master codes or production PDFs into staging.

Example one-time admin grant (replace UUID only in the private Dashboard):
```sql
insert into public.user_roles(user_id, role)
values ('YOUR_VERIFIED_AUTH_USER_UUID', 'admin');
```

## Restricted administrator code issuance
- The unlinked `/admin-codes.html` page is a noindex administrative interface for one-time access-code batches. It is not linked from public navigation.
- Sign-in uses the configured email or SMS OTP provider. The page does not grant admin privileges: every issuance request is checked by the `admin-create-code-batch` Edge Function against the server-side `user_roles` table.
- The selected product must be active. The function limits batches to 1–500 codes and accepts an optional future expiry.
- Raw codes are returned once to the authenticated administrator and are never stored in the database. The page keeps them only in the current browser session and offers copy/CSV export. Treat the export as sensitive; do not email it in bulk or commit it to Git.
- Before use, configure staging Auth, create the intended admin Auth user, grant that exact UUID the `admin` role using the one-time SQL operation above, and test a small batch against an active staging product. Unauthorized users must receive HTTP 403.
- If the browser loses the response after a successful batch insert, do not blindly retry: check the batch list in the trusted Supabase SQL Editor first. The raw codes cannot be recovered from the database.

## Private course PDF delivery
- Migration `202612290001_private_course_assets.sql` creates a private Storage bucket named `course-files` (PDF-only, 50 MB per object) and a server-only `product_assets` catalogue. Do not make this bucket public and do not add browser read policies to `storage.objects` or `product_assets`.
- Upload course PDFs into Storage using the Dashboard or an authenticated server-side process. Use stable bucket-relative paths such as `appsc-group2/lesson-01.pdf`; never put public URLs in the catalogue.
- For each uploaded PDF, insert one `public.product_assets` row from the trusted SQL Editor with its product UUID, display title, exact object path, file name and sort order. Do not add customer-specific paths or expose object paths to the browser.
- `get-my-library` returns only assets attached to a student's currently active, in-date entitlements. `create-course-download` independently checks the signed-in user and the asset's product entitlement before issuing a signed URL valid for 5 minutes.
- The Edge Functions use the service-role key only inside Supabase Functions. The browser receives only the short-lived signed URL after the entitlement check. Never put the service-role key in GitHub, `supabase-public-config.js`, or browser code.
- A signed URL is a bearer link until it expires; it can be forwarded during that window. The 5-minute expiry reduces exposure but cannot prevent a student from saving or sharing a file after downloading. For stronger revocation/streaming controls, use an authenticated proxy rather than signed URLs.
- To revoke a file, set its `product_assets.active` to false and remove/move the underlying object using the Storage API. Existing signed URLs may remain usable until their expiry; do not promise instant revocation.

Example catalogue registration (run only in the staging SQL Editor after uploading the file and confirming the product UUID):
```sql
insert into public.product_assets
  (product_id, title, description, object_path, file_name, sort_order)
values
  ('YOUR_PRODUCT_UUID', 'Course PDF — Chapter 1',
   'Chapter 1 study material', 'appsc-group2/chapter-01.pdf',
   'chapter-01.pdf', 10);
```

## Current limitations / disabled behaviour
- The seeded product catalogue is a staging snapshot and all products start inactive. Review product names, inclusions and prices before activation.
- No payment provider adapter exists yet. Checkout returns HTTP 503 and the webhook rejects all events. This is intentional.
- No live payment credentials, merchant account, live order, or public admin page exists.
- Access codes are generated only inside the admin Edge Function, hashed before database storage, displayed once, and redeemable once. Treat the one-time export as sensitive.
- Current browser website still uses its existing UPI/device-specific unlock process. No legacy unlock has been modified or migrated.

## Security test plan
- Student A cannot read Student B profile/order/payment/entitlement or obtain a signed URL for Student B's product assets.
- Anonymous user sees only active products and active prices.
- Browser cannot insert/update orders, payments, events, entitlements, roles, codes, attempts or audit logs.
- Non-admin cannot create batches.
- Batch quantity outside 1..500 is rejected; inactive product rejected; duplicate hashes rejected.
- Raw code never appears in database or logs; only SHA-256 hash is stored.
- Redeem succeeds once, then fails on second use, expired code, revoked batch, wrong user/session or invalid code.
- More than 10 redemption attempts per user per 15 minutes are throttled.
- Checkout returns 503 and does not create an order while provider is unconfigured.
- Webhook returns 503 and never grants entitlement while provider is unconfigured.
- Payment grant RPC rejects non-service-role caller, wrong amount, wrong currency, wrong gateway, failed/cancelled order and duplicate event.
- Duplicate payment event is idempotent; entitlement is created only after trusted server-side provider signature verification.
- Admin grant, code creation, redemption, payment capture and signed course-file URL issuance are audited.

## Student OTP staging checklist
- Add the staging Supabase URL and publishable/anon key to `supabase-public-config.js` only after the staging project is created.
- In Supabase Auth, enable Email OTP and Phone OTP; configure and verify SMTP and an approved SMS provider. Confirm SMS sender registration and India delivery/compliance requirements with the selected provider before real-user use.
- Configure the email OTP template to expose the token and enable email confirmations and phone confirmations for identity changes.
- Test email OTP and SMS OTP separately with synthetic accounts, invalid/expired/reused OTPs, rate limits, sign-out and session refresh.
- Sign in using email, link a phone, verify the phone-change OTP, sign out and sign in using the linked phone; confirm the same Auth user UUID and entitlements. Repeat in reverse: phone sign-in, link email, verify email-change OTP, then sign in using email.
- Test already-used identifiers, duplicate-account conflicts, expired OTPs, incorrect OTPs, and attempts to link without an authenticated session. No silent account merging is allowed.
- Verify Student A cannot see Student B entitlements and that empty libraries show a clear message.

## Next required implementation
- Add product-specific Razorpay or Cashfree adapter after merchant onboarding.
- Verify raw webhook body/signature and provider event ID, order ID, captured state, amount and INR currency.
- Implement server-side order creation with amount looked up from active database price, not client input.
- Complete staging verification of the implemented email/phone identity-linking flow, including same-UUID sign-in tests and duplicate-identity conflict handling.
- Test private PDF upload, entitlement checks, cross-student denial, signed URL expiry and the new account-page download flow in staging. The account page does not migrate legacy device unlocks.
- Run local Supabase migrations and Edge Function tests, then staging tests. No production deployment before sign-off.

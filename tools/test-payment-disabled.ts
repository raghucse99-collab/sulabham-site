// Static fail-closed checks for payment endpoints.
// These checks do not replace provider sandbox and signature-verification tests.
const checkout = await Deno.readTextFile("supabase/functions/create-checkout/index.ts");
const webhook = await Deno.readTextFile("supabase/functions/payment-webhook/index.ts");
const checks: Array<[string, boolean]> = [
  ["checkout requires an authenticated user", /authenticatedUser\(req\)/.test(checkout)],
  ["checkout responds 503 while provider is unconfigured", /json\(503,\s*\{[\s\S]*?payment_provider_not_configured/.test(checkout)],
  ["checkout explicitly confirms no order or entitlement is created", /No order or entitlement has been created/.test(checkout)],
  ["checkout does not call a payment or entitlement RPC", !/\.rpc\s*\(/.test(checkout)],
  ["webhook accepts POST only", /req\.method !== ["']POST["']/.test(webhook)],
  ["webhook remains disabled with HTTP 503", /json\(503,\s*\{\s*error:\s*["']payment_provider_not_configured["']/.test(webhook)],
  ["webhook explicitly rejects unverified events", /accepted:\s*false/.test(webhook)],
  ["webhook contains no entitlement grant call", !/grant_entitlement_from_verified_payment|\.rpc\s*\(/.test(webhook)],
  ["webhook documents raw-body signature verification requirement", /raw-body signature verifier/.test(webhook)],
];
const failures = checks.filter(([, ok]) => !ok).map(([label]) => label);
if (failures.length) {
  console.error("Payment fail-closed checks failed:");
  for (const failure of failures) console.error("- " + failure);
  Deno.exit(1);
}
console.log("Payment fail-closed checks passed (" + checks.length + " checks).");

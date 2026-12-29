// Static safety checks for the restricted administrator page.
// These checks do not replace runtime testing against a real Supabase staging project.
const html = await Deno.readTextFile("admin-codes.html");
const required = [
  ['noindex directive', /<meta\\s+name=["']robots["']\\s+content=["']noindex,nofollow["']/i],
  ['public Supabase config import', /from ["']\\.\\/supabase-public-config\\.js["']/],
  ['admin Edge Function invocation', /functions\\.invoke\\(["']admin-create-code-batch["']/],
  ['server-side admin gate notice', /Admin access is checked again by the server/],
  ['self-registration disabled', /shouldCreateUser:\\s*false/],
  ['email OTP verification', /type:\\s*["']email["']/],
  ['SMS OTP verification', /type:\\s*["']sms["']/],
  ['UUID validation', /const uuid\\s*=\\s*\\//],
  ['bounded batch quantity', /quantity>500/],
  ['one-time raw code warning', /Raw codes are shown only in this browser response/],
];
const failures: string[] = [];
for (const [label, pattern] of required) {
  if (!pattern.test(html)) failures.push(label);
}
if (/service_role|SUPABASE_SERVICE_ROLE_KEY/i.test(html)) {
  failures.push("no service-role secret in browser page");
}
if (failures.length) {
  console.error("Admin page safety checks failed:");
  for (const failure of failures) console.error("- " + failure);
  Deno.exit(1);
}
console.log(`Admin page static safety checks passed (${required.length + 1} checks).`);

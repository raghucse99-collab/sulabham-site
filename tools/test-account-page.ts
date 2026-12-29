// Static safety checks for the student account page.
// These checks do not replace runtime testing against a real Supabase staging project.
const html = await Deno.readTextFile("account.html");
const required = [
  ["public Supabase config import", /from ["']\.\/supabase-public-config\.js["']/],
  ["email OTP sign-in", /signInWithOtp\(payload\)/],
  ["mobile OTP sign-in", /type:\s*["']sms["']/],
  ["email OTP verification", /type:\s*["']email["']/],
  ["E.164 phone validation", /\^\\\+\[1-9\]\[0-9\]\{7,14\}\$/],
  ["secondary email/phone linking", /supabase\.auth\.updateUser\(attrs\)/],
  ["verified email-change flow", /type:\s*["']email_change["']/],
  ["verified phone-change flow", /type:\s*["']phone_change["']/],
  ["library loaded from server function", /functions\.invoke\(["']get-my-library["']/],
  ["download uses server entitlement function", /functions\.invoke\(["']create-course-download["']/],
  ["download requires returned signed URL", /result\?\.signed_url/],
  ["legacy unlock preservation notice", /existing UPI\/device-unlock purchases continue to work/],
];
const failures: string[] = [];
for (const [label, pattern] of required) {
  if (!pattern.test(html)) failures.push(label);
}
if (/service_role|SUPABASE_SERVICE_ROLE_KEY/i.test(html)) {
  failures.push("no service-role secret in browser page");
}
if (/innerHTML\s*=/.test(html)) {
  failures.push("avoid unsafe innerHTML assignment");
}
if (failures.length) {
  console.error("Student account page safety checks failed:");
  for (const failure of failures) console.error("- " + failure);
  Deno.exit(1);
}
console.log("Student account page static safety checks passed (" + (required.length + 2) + " checks).");

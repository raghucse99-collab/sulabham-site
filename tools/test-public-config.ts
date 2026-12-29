// Public browser config must contain only publishable/anon credentials.
// Real staging values are supplied later; never commit a service-role key.
const config = await Deno.readTextFile("supabase-public-config.js");
const checks: Array<[string, boolean]> = [
  ["Supabase URL export exists", /export\s+const\s+SUPABASE_URL\s*=\s*["'][^"']+["']/.test(config)],
  ["publishable/anon key export exists", /export\s+const\s+SUPABASE_ANON_KEY\s*=\s*["'][^"']+["']/.test(config)],
  ["URL is still a safe placeholder or a Supabase HTTPS project URL", /SUPABASE_URL\s*=\s*["'](?:https:\/\/YOUR_PROJECT_REF\.supabase\.co|https:\/\/[-a-z0-9]+\.supabase\.co)["']/.test(config)],
  ["no service-role or secret key is embedded", !/(?:SUPABASE_SERVICE_ROLE_KEY|service_role_key|secret_key)\\s*[:=]/i.test(config)],
  ["no private key material is embedded", !/-----BEGIN (?:RSA |EC )?PRIVATE KEY-----/.test(config)],
];
const failures = checks.filter(([, ok]) => !ok).map(([label]) => label);
if (failures.length) {
  console.error("Public Supabase config checks failed:");
  for (const failure of failures) console.error("- " + failure);
  Deno.exit(1);
}
console.log("Public Supabase config checks passed (" + checks.length + " checks).");

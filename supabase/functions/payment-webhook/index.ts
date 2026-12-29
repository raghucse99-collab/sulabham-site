import { corsHeaders, json } from "../_shared/security.ts";

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (req.method !== "POST") return json(405, { error: "method_not_allowed" });

  // Fail closed. Add a provider-specific raw-body signature verifier before enabling.
  // This endpoint must never grant access from an unverified or generic webhook.
  return json(503, { error: "payment_provider_not_configured", accepted: false });
});

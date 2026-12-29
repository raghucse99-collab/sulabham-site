import { authenticatedUser, corsHeaders, json } from "../_shared/security.ts";

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (req.method !== "POST") return json(405, { error: "method_not_allowed" });
  const user = await authenticatedUser(req);
  if (!user) return json(401, { error: "authentication_required" });

  // Intentionally disabled until a merchant account is approved, a provider adapter
  // is implemented and sandbox tests pass. Never accept client-supplied prices.
  return json(503, {
    error: "payment_provider_not_configured",
    message: "Checkout is disabled. No order or entitlement has been created.",
  });
});

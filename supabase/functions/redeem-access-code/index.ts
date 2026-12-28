import { authenticatedUser, corsHeaders, json, serverClient, sha256Hex } from "../_shared/security.ts";

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (req.method !== "POST") return json(405, { error: "method_not_allowed" });
  const user = await authenticatedUser(req);
  if (!user) return json(401, { error: "authentication_required" });
  try {
    const body = await req.json();
    if (typeof body.code !== "string" || body.code.length < 12 || body.code.length > 64) {
      return json(400, { error: "invalid_code" });
    }
    const normalized = body.code.trim().toUpperCase().replace(/\s+/g, "");
    const hash = await sha256Hex(normalized);
    const db = serverClient();
    const { data, error } = await db.rpc("redeem_access_code_hash", {
      p_user_id: user.id,
      p_code_hash: hash,
    });
    if (error) {
      console.error("redeem_access_code_hash failed", error.message);
      return json(500, { error: "redemption_unavailable" });
    }
    if (!data?.ok) return json(400, { error: "code_invalid_expired_or_already_used" });
    return json(200, { success: true, product_id: data.product_id });
  } catch (_error) {
    return json(400, { error: "invalid_request" });
  }
});

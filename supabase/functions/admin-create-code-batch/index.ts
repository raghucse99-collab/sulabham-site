import { authenticatedUser, corsHeaders, isAdmin, json, serverClient, sha256Hex } from "../_shared/security.ts";

function randomCode() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  const hex = Array.from(bytes).map((b) => b.toString(16).padStart(2, "0")).join("").toUpperCase();
  return "SLB-" + hex.match(/.{1,8}/g)!.join("-");
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (req.method !== "POST") return json(405, { error: "method_not_allowed" });
  const user = await authenticatedUser(req);
  if (!user) return json(401, { error: "authentication_required" });
  if (!await isAdmin(user.id)) return json(403, { error: "admin_required" });

  try {
    const body = await req.json();
    const quantity = Number(body.quantity);
    if (!Number.isInteger(quantity) || quantity < 1 || quantity > 500) {
      return json(400, { error: "quantity_must_be_1_to_500" });
    }
    if (typeof body.name !== "string" || body.name.trim().length < 2 || body.name.trim().length > 120) {
      return json(400, { error: "invalid_batch_name" });
    }
    if (typeof body.product_id !== "string") return json(400, { error: "product_required" });
    let expiresAt: string | null = null;
    if (body.expires_at !== undefined && body.expires_at !== null && body.expires_at !== "") {
      const parsed = Date.parse(body.expires_at);
      if (!Number.isFinite(parsed) || parsed <= Date.now()) return json(400, { error: "invalid_expiry" });
      expiresAt = new Date(parsed).toISOString();
    }

    const codes = Array.from({ length: quantity }, randomCode);
    const hashes = await Promise.all(codes.map(sha256Hex));
    const db = serverClient();
    const { data: batchId, error } = await db.rpc("create_access_code_batch", {
      p_actor: user.id,
      p_name: body.name.trim(),
      p_product_id: body.product_id,
      p_expires_at: expiresAt,
      p_code_hashes: hashes,
    });
    if (error) {
      console.error("create_access_code_batch failed", error.message);
      return json(400, { error: "batch_creation_failed_check_product_and_inputs" });
    }
    // Raw codes are returned exactly once. They are never stored in the database or logs.
    return json(201, { batch_id: batchId, quantity, codes });
  } catch (_error) {
    return json(400, { error: "invalid_request" });
  }
});

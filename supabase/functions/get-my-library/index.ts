import { authenticatedUser, corsHeaders, json, serverClient } from "../_shared/security.ts";

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (req.method !== "POST") return json(405, { error: "method_not_allowed" });
  const user = await authenticatedUser(req);
  if (!user) return json(401, { error: "authentication_required" });

  try {
    const db = serverClient();
    const now = new Date().toISOString();
    const { data: entitlements, error } = await db.from("entitlements")
      .select("id,product_id,starts_at,ends_at,status,products(id,title,slug,description)")
      .eq("user_id", user.id).eq("status", "active").lte("starts_at", now)
      .or(`ends_at.is.null,ends_at.gt.${now}`)
      .order("created_at", { ascending: false });
    if (error) throw error;

    const productIds = [...new Set((entitlements || []).map((row) => row.product_id))];
    let assets: Array<Record<string, unknown>> = [];
    if (productIds.length) {
      const { data, error: assetError } = await db.from("product_assets")
        .select("id,product_id,title,description,asset_type,file_name,sort_order")
        .in("product_id", productIds).eq("active", true)
        .order("sort_order", { ascending: true });
      if (assetError) throw assetError;
      assets = data || [];
    }

    const library = (entitlements || []).map((entry) => ({
      entitlement_id: entry.id,
      product_id: entry.product_id,
      starts_at: entry.starts_at,
      ends_at: entry.ends_at,
      product: entry.products,
      assets: assets.filter((asset) => asset.product_id === entry.product_id)
        .map(({ product_id: _productId, ...asset }) => asset),
    }));
    return json(200, { library });
  } catch (error) {
    console.error("get-my-library failed", error instanceof Error ? error.message : "unknown");
    return json(500, { error: "library_unavailable" });
  }
});

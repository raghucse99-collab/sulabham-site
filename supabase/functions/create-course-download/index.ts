import { authenticatedUser, corsHeaders, json, serverClient } from "../_shared/security.ts";

const BUCKET = "course-files";
const SIGNED_URL_SECONDS = 300;

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (req.method !== "POST") return json(405, { error: "method_not_allowed" });
  const user = await authenticatedUser(req);
  if (!user) return json(401, { error: "authentication_required" });

  try {
    const body = await req.json();
    if (typeof body.asset_id !== "string" ||
        !/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(body.asset_id)) {
      return json(400, { error: "invalid_asset" });
    }

    const db = serverClient();
    const { data: asset, error: assetError } = await db.from("product_assets")
      .select("id,product_id,title,file_name,object_path")
      .eq("id", body.asset_id).eq("active", true).maybeSingle();
    if (assetError) throw assetError;
    if (!asset) return json(404, { error: "file_not_found" });

    const now = new Date().toISOString();
    const { data: entitlement, error: entitlementError } = await db.from("entitlements")
      .select("id").eq("user_id", user.id).eq("product_id", asset.product_id)
      .eq("status", "active").lte("starts_at", now)
      .or(`ends_at.is.null,ends_at.gt.${now}`).limit(1).maybeSingle();
    if (entitlementError) throw entitlementError;
    if (!entitlement) return json(403, { error: "active_entitlement_required" });

    const { data: signed, error: signError } = await db.storage.from(BUCKET)
      .createSignedUrl(asset.object_path, SIGNED_URL_SECONDS, { download: asset.file_name });
    if (signError || !signed?.signedUrl) throw signError || new Error("signed_url_unavailable");

    const { error: auditError } = await db.from("audit_logs").insert({
      actor_user_id: user.id,
      action: "course_file_signed",
      target_type: "product_asset",
      target_id: asset.id,
      details: { product_id: asset.product_id, expires_in_seconds: SIGNED_URL_SECONDS },
    });
    // Do not release the bearer URL if the access event could not be audited.
    if (auditError) throw auditError;

    return json(200, { signed_url: signed.signedUrl, expires_in_seconds: SIGNED_URL_SECONDS, title: asset.title });
  } catch (error) {
    console.error("create-course-download failed", error instanceof Error ? error.message : "unknown");
    return json(500, { error: "download_unavailable" });
  }
});

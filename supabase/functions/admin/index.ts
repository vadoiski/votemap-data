// Admin actions for the account list. Only emails listed in the ADMIN_EMAILS secret may use it.
// POST with header Authorization: Bearer <signed-in user's access token>
//   { action: "me" }                         -> { admin: true|false }
//   { action: "list" }                       -> { users: [...] }
//   { action: "password", id, password }     -> sets a new password (and marks the email confirmed)
//   { action: "delete", id }                 -> removes the account
import { createClient } from "npm:@supabase/supabase-js@2";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
// Works with both the older keys (SUPABASE_ANON_KEY / SUPABASE_SERVICE_ROLE_KEY) and the newer
// publishable / secret keys (SUPABASE_PUBLISHABLE_KEYS / SUPABASE_SECRET_KEYS).
function envKey(legacy: string, multi: string): string {
  const v = Deno.env.get(legacy);
  if (v) return v;
  const m = Deno.env.get(multi) || "";
  try {
    const j = JSON.parse(m);
    if (typeof j === "string") return j;
    if (Array.isArray(j)) return j[0];
    return j.default || Object.values(j)[0] as string;
  } catch (_) { return m.split(",")[0].trim(); }
}
const json = (b: unknown, status = 200) =>
  new Response(JSON.stringify(b), { status, headers: { ...CORS, "Content-Type": "application/json" } });

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return json({ error: "Use POST" }, 405);
  const admin = createClient(Deno.env.get("SUPABASE_URL")!, envKey("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEYS"), {
    auth: { persistSession: false },
  });
  const token = (req.headers.get("authorization") || "").replace(/^Bearer\s+/i, "");
  const { data: who, error: we } = await admin.auth.getUser(token);
  if (we || !who?.user) return json({ error: "Please log in again." }, 401);
  const admins = (Deno.env.get("ADMIN_EMAILS") || "").toLowerCase().split(",").map((s) => s.trim()).filter(Boolean);
  const isAdmin = admins.includes((who.user.email || "").toLowerCase());

  let body: any;
  try { body = await req.json(); } catch (_) { return json({ error: "Bad request" }, 400); }
  if (body?.action === "me") return json({ admin: isAdmin });
  if (!isAdmin) return json({ error: "Not allowed" }, 403);

  if (body.action === "list") {
    const users: any[] = [];
    for (let page = 1; page < 50; page++) {
      const { data, error } = await admin.auth.admin.listUsers({ page, perPage: 1000 });
      if (error) return json({ error: error.message }, 500);
      for (const u of data.users) {
        const s = (u.app_metadata as any)?.signup || {};
        users.push({
          id: u.id, email: u.email, created: u.created_at, lastLogin: u.last_sign_in_at,
          confirmed: !!u.email_confirmed_at, ip: s.ip || "", city: s.city || "", region: s.region || "",
          country: s.country || "", isp: s.isp || "",
        });
      }
      if (data.users.length < 1000) break;
    }
    users.sort((a, b) => (a.created < b.created ? 1 : -1));
    return json({ users });
  }
  if (body.action === "password") {
    const pw = String(body.password || "");
    if (pw.length < 8) return json({ error: "Use at least 8 characters." }, 400);
    const { error } = await admin.auth.admin.updateUserById(String(body.id), { password: pw, email_confirm: true });
    return error ? json({ error: error.message }, 400) : json({ ok: true });
  }
  if (body.action === "delete") {
    if (String(body.id) === who.user.id) return json({ error: "You can't remove your own account here." }, 400);
    const { error } = await admin.auth.admin.deleteUser(String(body.id));
    return error ? json({ error: error.message }, 400) : json({ ok: true });
  }
  return json({ error: "Unknown action" }, 400);
});

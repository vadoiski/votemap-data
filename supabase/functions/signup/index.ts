// Creates an account and records where it was made.
// POST { email, password } -> { ok, confirm }  (confirm: true when the person must click the link in their email first)
// Passwords go straight to Supabase Auth, which stores only a bcrypt hash.
// The signup IP and its approximate location (city, region, country) are saved in the
// account's app_metadata.signup, which the person cannot change and only the admin function reads.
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

function clientIp(req: Request): string {
  const xff = req.headers.get("x-forwarded-for") || "";
  return (xff.split(",")[0] || req.headers.get("cf-connecting-ip") || req.headers.get("x-real-ip") || "").trim();
}

async function locate(ip: string) {
  if (!ip) return {};
  const tries: [string, (j: any) => any][] = [
    [`https://ipwho.is/${encodeURIComponent(ip)}`, (j) => j.success === false ? null :
      { city: j.city, region: j.region, country: j.country, isp: j.connection?.isp, lat: j.latitude, lon: j.longitude }],
    [`https://ipapi.co/${encodeURIComponent(ip)}/json/`, (j) => j.error ? null :
      { city: j.city, region: j.region, country: j.country_name, isp: j.org, lat: j.latitude, lon: j.longitude }],
  ];
  for (const [url, pick] of tries) {
    try {
      const r = await fetch(url, { signal: AbortSignal.timeout(4000) });
      if (!r.ok) continue;
      const loc = pick(await r.json());
      if (loc) return loc;
    } catch (_) { /* try the next service */ }
  }
  return {};
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return json({ error: "Use POST" }, 405);
  let body: any;
  try { body = await req.json(); } catch (_) { return json({ error: "Bad request" }, 400); }
  const email = String(body?.email || "").trim().toLowerCase();
  const password = String(body?.password || "");
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) return json({ error: "Enter a valid email address." }, 400);
  if (password.length < 8) return json({ error: "Use a password of at least 8 characters." }, 400);

  const url = Deno.env.get("SUPABASE_URL")!;
  const anon = createClient(url, envKey("SUPABASE_ANON_KEY", "SUPABASE_PUBLISHABLE_KEYS"), { auth: { persistSession: false } });
  const admin = createClient(url, envKey("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEYS"), { auth: { persistSession: false } });

  // signUp respects the project's "Confirm email" setting and sends the confirmation email.
  const { data, error } = await anon.auth.signUp({ email, password });
  if (error) {
    const m = /already/i.test(error.message) ? "An account with this email already exists. Log in instead." : error.message;
    return json({ error: m }, 400);
  }
  const user = data.user;
  // With email confirmation on, signing up an existing address returns a user with no identities.
  if (!user || (user.identities && user.identities.length === 0)) {
    return json({ error: "An account with this email already exists. Log in instead." }, 400);
  }

  const ip = clientIp(req);
  const signup = { ip, at: new Date().toISOString(), ua: (req.headers.get("user-agent") || "").slice(0, 200), ...(await locate(ip)) };
  const { error: e2 } = await admin.auth.admin.updateUserById(user.id, { app_metadata: { signup } });
  if (e2) console.error("could not save signup location", e2.message);

  return json({ ok: true, confirm: !data.session });
});

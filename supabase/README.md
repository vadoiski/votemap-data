# Accounts (sign-up and login)

The map asks people to log in with an email and password before it opens. Accounts live in
[Supabase](https://supabase.com) Auth, which stores only a bcrypt hash of each password.

When someone creates an account, the `signup` function records the IP address the request came
from and looks up its approximate location (city, state or region, country, internet provider)
through ipwho.is, with ipapi.co as a backup. That is saved in the account's `app_metadata.signup`,
which the person can't edit. The sign-up screen tells people this is recorded. Accounts made
another way (for example added in the Supabase dashboard) get the IP and location of their first
login instead, marked `via: "first login"`.

The login stays off until `SB_URL` and `SB_KEY` are filled in near the top of the accounts script
in `web/index.html`.

## One-time setup

1. Create a free project at supabase.com (any name and region). Save the database password somewhere.
2. **Authentication > Sign In / Providers**: keep Email on. "Confirm email" is turned **off** here,
   because Supabase's built-in mailer only sends a few emails an hour and sign-ups hit that limit.
   People can log in right after creating an account.
3. **Authentication > URL Configuration**: set Site URL to the web map's address, if it has one.
   That's where the confirmation link lands after confirming.
4. **Edge Functions > Deploy a new function > Via Editor**, twice:
   - name `signup`, paste `functions/signup/index.ts`
   - name `admin`, paste `functions/admin/index.ts`
   For each one, open its settings and turn **off** "Verify JWT with legacy secret" (both functions
   check the caller themselves). With the CLI instead: `supabase functions deploy signup admin`
   from this repo; `config.toml` already turns the check off.
5. **Edge Functions > Secrets**: add `ADMIN_EMAILS` = your email (comma-separate several).
6. **Project Settings > API Keys**: copy the Project URL and the publishable key (or the legacy
   `anon` key). Both are safe to put in the page. Never put the `service_role` / secret key in the page.
7. Put them in `web/index.html` (`SB_URL`, `SB_KEY`), then rebuild and publish the app screens
   with `tools/build_app.py` as usual.
8. Create your own account in the app. Your Settings now show **Account** with "Show all accounts".

## Admin

In the app, Settings > Account > Show all accounts lists every account with its sign-up date, last
login, sign-up IP, location and provider, plus a count by state. Each account has
**Set new password** (also marks the email confirmed, handy if the email never arrived) and
**Remove**. Supabase's own dashboard (Authentication > Users) works too; the sign-up location is
under each user's raw app metadata.

# Operation Christmas — cloud edition

17 participants, 51 individual missions, four secret bonus teams (68 total assignments). No media uploads or WhatsApp integration. Evidence is handled outside the app. Each mission has one Mark as submitted button. Host approval awards points according to server-side submission order; rejected attempts may be retried with a new timestamp. The public leaderboard polls every two seconds. Participant pages refresh every 15 seconds.

## Deploy (no localhost needed)
1. Create a Supabase project at https://supabase.com/dashboard. Save the database password. Open SQL Editor, paste the entire `schema.sql` and run it. It creates and seeds the game; do not expose the database password or connection string.
2. In Supabase, use Connect to copy the **transaction pooler** PostgreSQL connection URI (port 6543). Replace its password placeholder with the database password, URL-encoded if necessary. Use this URI as DATABASE_URL. Do not use the public anon key. The schema enables RLS and denies browser roles access; the server connects using database credentials.
3. Extract this ZIP. Upload the contents of the `christmas-cloud` folder (including `api/`, `vercel.json`, `game.py`, `assignments.py`, `scoring.py`, `requirements.txt`) to a new **private** GitHub repository. Do not commit credentials or .env files. The mission assignments are private source code.
4. Go to https://vercel.com/new, import that repository, and use the Other framework preset, with the repository root and default build settings. Add these environment variables to Production before deploying:
   - DATABASE_URL: transaction pooler URI from step 2.
   - SESSION_SECRET: a long random secret (e.g. run `python3 -c 'import secrets; print(secrets.token_hex(32))'` on your Mac).
   - ADMIN_PASSWORD: a different strong random password (e.g. `python3 -c 'import secrets; print(secrets.token_urlsafe(24))'`).
   - HTTPS: `1` (default).
5. Deploy. The app uses the Vercel Python function in `api/index.py`, with a rewrite for Flask routes. Open the generated HTTPS domain. Optionally set PUBLIC_URL to that domain and redeploy so generated invitations always use the canonical domain.
6. Open `/admin/login`, enter ADMIN_PASSWORD, and generate individual invitation links. Each link is shown once; copy it privately to its intended recipient. Regenerating a link revokes the previous link and session. Links are bearer credentials: anyone who receives a forwarded link can impersonate its owner. Do not share the repository or SQL file with players.
7. Open `/leaderboard` on your TV. It exposes names, totals, and approved mission counts only. Admin review queue can be refreshed manually; it accepts approve/reject and optional rejection feedback. Team assignments are fixed, while regular mission wording may be edited before submissions.

## Pre-party testing
Use a separate test Supabase project and Vercel deployment to avoid contaminating real scores. Verify private links, cross-user submission denial, reverse-order approvals, rejection/retry, duplicate submissions, all-member bonus gating, team approval and leaderboard refresh. Delete the test project after testing. Keep the production project free of test submissions.

## Scoring
Individual categories independently: 20, 19, 18, 17, 16, 15, 15, 14, 14, 13, 13, 12, 12, 11, 11, 10, 10. Bonus team order: 16, 14, 12, 10 per member. Only approved submissions count. Pending earlier submissions can change ranks once approved. Bonus description unlocks after own three approved tasks, but group submission is blocked until all teammates qualify. One member submits for the team. Max 76, min 40 for all four approved.

## Test status
`python -m unittest -v` runs dependency-free scoring and assignment tests. Python syntax validation passed. Flask/psycopg runtime, live PostgreSQL transactions, and Vercel deployment have not been verified in the creation environment. Free-tier availability and limits depend on your accounts; use a personal/noncommercial project and check provider terms. No Supabase Storage is needed.

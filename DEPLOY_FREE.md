# Role Finder AI | Manual public deployment with a ₹0 limit

This is a personal, non-commercial publishing option. The React build uses the existing dashboard styles and shared components. Its FastAPI service uses the existing role synonyms and searches up to 50 published matches at a time. The public service has no scraping, remote AI, credential vault, edits, bulk export, or agent jobs. Keep using start.bat for the full local workflow. Your local SQLite records stay on your PC.

## Updating the existing public dashboard

The public build uses the original React overview. Its cards, review totals and charts come from frontend/summary.json, a dated snapshot of counts without profile details. To refresh it, run the local app, run `python deploy/snapshot.py`, review the JSON, commit it and manually deploy the latest main branch on Vercel. No Render changes are needed for this dashboard.

The public directory reads Supabase when the page opens. To select profiles, run `python deploy/select_profiles.py` locally. Check each listed name, employer, title and source in the local dashboard and confirm you have permission to share them. Run the command again with only chosen numeric IDs separated by spaces. Review the generated SQL and run it yourself in Supabase SQL Editor. The script never uploads data. Do not commit this SQL. Hide a profile by changing published to false in Supabase.

The public Agent Monitor shows historical counts. Reviews, local search jobs, credentials, and private Excel exports remain on the local app. Public Find People searches published rows only.

## 1. Check eligibility before creating resources

Use only [GitHub Free](https://docs.github.com/en/get-started/learning-about-github/githubs-plans), [Vercel Hobby](https://vercel.com/pricing), [Render Free](https://render.com/docs/free) in a free workspace and a [Supabase Free organization](https://supabase.com/docs/guides/platform/billing-on-supabase). Vercel Hobby requires personal, non-commercial use. Stop if this is for a business or commercial recruiting.

Check each account's plan and billing page. Use accounts without a payment method, paid trial, credits that convert to a paid plan, metered overages or add-ons. Stop if asked for payment details, if the plan is unavailable, or if any amount above zero appears. Do not add a disk, extra database, paid domain, uptime service, hosted model, marketplace integration or paid build capacity. Repository files cannot enforce account billing.

## 2. Verify locally and publish source manually

From the role_finder_ai folder in PowerShell, with Docker Desktop, the local postgres:16-alpine image, Edge, Node 24, npm dependencies, Python 3.12, Playwright and the deployment requirements installed, these optional checks run locally.

    python -B -m pytest -q -p no:cacheprovider tests/test_job_planner.py
    python -B deploy/check_local.py

The second check starts a disposable loopback database and serves the separate public build on temporary local ports. It stops its services when done. The original frontend/dist is unchanged.

Review the files and run these only when ready to publish source.

    git add DEPLOY_FREE.md render.yaml deploy/public_api.py deploy/requirements.txt deploy/schema.sql deploy/check_local.py frontend/.gitignore frontend/build-public.mjs frontend/directory.jsx frontend/directory.css frontend/vercel.json
    git diff --cached --stat
    git diff --cached
    git commit -m "Prepare manual free hosting for the public role directory"
    git push origin main

Never commit passwords, connection strings, .env files, SQLite files or exports. Keep any old hosting hooks disconnected before pushing.

## 3. Prepare Supabase Free

1. Create one new project in a Free organization. Store its owner password privately. Keep the role_finder schema out of the Data API exposed schemas.
2. Open SQL Editor and run deploy/schema.sql once. It creates a private table and a view that only includes published profiles. The backend login can read that view.
3. In a separate SQL Editor query run the block below once. It generates a password without embedding it in your SQL history. Copy the returned password directly to a password manager. Repeating this rotates the password.

~~~sql
begin;
select set_config('role_finder.generated_password',
  replace(gen_random_uuid()::text, '-', '') || replace(gen_random_uuid()::text, '-', ''), true);
do $$
begin
  execute format('alter role finder_reader password %L',
    current_setting('role_finder.generated_password'));
end $$;
select current_setting('role_finder.generated_password') as reader_password;
commit;
~~~

4. Open **Connect → Session pooler**. Use the [shared IPv4 session pooler](https://supabase.com/docs/guides/database/connecting-to-postgres) on port 5432. Replace only the username prefix postgres with finder_reader, retain the project reference, use the reader password and require TLS. The template below belongs only in Render's secret environment variable.

    postgresql://finder_reader.PROJECT_REF:READER_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require

5. Optionally insert this fictional test row in SQL Editor.

~~~sql
insert into role_finder.directory (name, company_name, actual_title, published)
values ('Demo Person', 'Example Studio', 'Chief Technology Officer', true);
~~~

## 4. Configure one Render Free web service

1. Choose **New → Web Service** and select Saireethika4/Role_finder_ai, branch main. Use Python, leave the root at repository root, choose Free and set Auto-Deploy to Off. Use the settings below from render.yaml. Do not create a second service through Blueprints.
2. Set the build command to `python -m pip install -r deploy/requirements.txt`.
3. Set the start command to `python -m uvicorn deploy.public_api:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log`. Keep the local api:app and serve.py private.
4. Set PYTHON_VERSION to 3.12.12, DATABASE_URL to the secret reader URI, and FRONTEND_ORIGIN to the intended production URL such as https://role-finder-example.vercel.app with no trailing slash. Correct this value after step 5 if needed. Add no other secrets.
5. Confirm Free and zero cost again, then manually create the web service. Copy the assigned https://…onrender.com origin. Visit /health on it and expect {"status":"ok"}. A 503 indicates a database connection or permissions issue. Check the reader role, password, session host, TLS and project activity.

## 5. Publish the React build on Vercel Hobby

1. In a personal Hobby account import the same GitHub repository. Choose frontend as Root Directory, Other as the framework and Node 24.x. Confirm the settings from frontend/vercel.json. Install with `npm ci --no-audit --no-fund`, build with `node build-public.mjs` and serve **public-dist**. Avoid the local dashboard output directory dist.
2. Set only PUBLIC_API_ORIGIN to the exact Render HTTPS origin without a trailing slash or path. This value is visible to everyone. Never put DATABASE_URL or keys here.
3. Confirm Hobby and manually click Deploy. If Git deployments are skipped, use the project's manual Create Deployment action with main. [Automatic Git deployments](https://vercel.com/docs/project-configuration/git-configuration) are disabled in vercel.json.
4. Copy the stable production .vercel.app origin. If it differs from FRONTEND_ORIGIN, change that variable on Render and manually redeploy the backend. Only that exact browser origin is allowed. Cross-origin settings are not authentication. Anyone can read published data directly.

## 6. Verify and maintain

Open the production URL in a private browser and search CTO. The fictional row should appear if inserted. Try an unrelated company and expect no matches. Check that /credentials and /agent/start are absent on Render. To hide the demo run this in Supabase.

~~~sql
update role_finder.directory set published = false
where name = 'Demo Person' and company_name = 'Example Studio';
~~~

Use SQL Editor or the table editor to add only records you have permission to publish. Rows default to unpublished. Explicitly set published to true for selected rows. Never upload the full local database. A blank search lists the latest published profiles.

Monitor usage on all four dashboards. Render Free sleeps after 15 idle minutes and can take a minute to resume. Free resources can pause, reject requests or exhaust quotas. Keep independent backups of the directory. Wait for quota resets or resume a paused Free project manually. Do not upgrade, add payment details or set up keep-alive requests. For future changes use manual deployments. Recheck all four plans before each release.

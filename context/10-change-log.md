# 10 · Change log

Every code change adds an entry **at the top**: date, type (Added / Changed / Fixed / Removed), what and why,
files touched, context files updated. Deletions and bug fixes are logged too. (Rule: `CLAUDE.md`.)

## 2026-12-14 · Changed · Split into two repos: ImpactMesh-backend and ImpactMesh-frontend
- The one repo `ImpactMesh-AI` became two sibling folders and GitHub repos. Backend repo = the old `backend/`
  at its root; frontend repo = the old `frontend/` at its root. Both carry `context/`, `CLAUDE.md`,
  `.gitattributes` and the old main README as `OVERVIEW.md` (two copies to keep in step).
- Pipelines: `.github/workflows/backend.yml` (tests, upload docs, update the instance) and
  `.github/workflows/frontend.yml` (lint, build, Terraform + Amplify publish), paths updated for the new roots.
- EC2: the instance clones the backend repo into `/opt/impactmesh/backend`, so every path on it stays the same
  (`user_data.sh.tftpl`, `update.sh`, `backend-deploy.ps1`, the workflow). Changing `user_data` rebuilds the
  instance once (same database and Elastic IP). `repo_url` points at the new repo.
- Other paths: `docs.tf` reads `context/` from the repo root; `web-deploy.ps1` builds `..\..\ImpactMesh-frontend`;
  `app/core/config.py` reads only `.env` in the repo root. READMEs updated.
- Terraform: backend state moved with the folder (`terraform/terraform.tfstate`); frontend state stays in S3.
  Backups of the old layout: the `ImpactMesh-AI` folder itself (to be archived on GitHub).

## 2026-12-14 · Changed · Frontend pipeline deploys to Amplify by itself
- New `.github/workflows/frontend.yml` (replaces `frontend/.github/frontend.yml`, which targeted S3 + CloudFront and
  could not run there): lint, build, then `terraform apply` (creates the Amplify app and branch if missing, imports
  an app made by hand) and publishes the build, waiting for Amplify. Skips the deploy until `AWS_ACCESS_KEY_ID`,
  `AWS_SECRET_ACCESS_KEY`, `TF_STATE_BUCKET` and `BACKEND_DOMAIN` are set.
- `frontend/terraform/versions.tf`: state in S3 (`backend "s3" {}`, settings given at init) so the PC and the
  pipeline share one state. README: one-time setup (state bucket, `-migrate-state`, GitHub settings).
- Files: `.github/workflows/frontend.yml`, `frontend/terraform/{versions.tf,README.md}`, `frontend/README.md`,
  `README.md`. Context: `02-architecture.md`, `13-known-issues.md`. Backup: `backups/ImpactMesh-pipeline-20261214/`.

## 2026-12-14 · Added · HTTPS website (Let's Encrypt); Amplify forwards /api over HTTPS
- `terraform apply` for Amplify failed: Amplify custom rules only accept HTTPS targets, and the backend was HTTP.
  `web.sh` now takes a domain, gets a Let's Encrypt certificate (certbot in `/opt/certbot`, webroot check on port
  80) and serves the app and `/api` on 443; port 80 redirects. A systemd timer renews it. `web_domain` defaults to
  `<ip with dashes>.sslip.io`; `web_cidr` opens 80 and 443; new outputs `web_domain`, `web_url` (https).
  `web-deploy.ps1` uploads `web.sh` with the build and runs that copy. Frontend: `backend_domain` replaces
  `backend_origin_domain` + `backend_port`; the `/api` rule targets `https://<backend_domain>/api/<*>`.
- Files: `backend/terraform/{web.sh,web-deploy.ps1,network.tf,variables.tf,outputs.tf,terraform.tfvars.example,
  README.md}`, `frontend/terraform/{main.tf,variables.tf,terraform.tfvars(.example),README.md}`, `README.md`.
  Context: `02-architecture.md`, `13-known-issues.md`. Backup: `backups/ImpactMesh-https-20261214/`.
- `frontend/terraform/deploy.ps1` no longer runs `npm ci`: it failed (EPERM) while the dev server held a file in
  `node_modules`. It only builds now, like `web-deploy.ps1`.
- The workflow copies now sit in `backend/.github/backend.yml` and `frontend/.github/frontend.yml` (moved there by
  hand; docs updated). GitHub still does not run them.

## 2026-12-14 · Changed · Frontend on Amplify Hosting; workflows moved into backend/ and frontend/
- `frontend/terraform` now creates an AWS Amplify Hosting app instead of S3 + CloudFront: AWS refused this account
  its own CloudFront distributions, and Amplify runs CloudFront itself. HTTPS address, `/api/<*>` proxied to the
  backend, app addresses served `index.html`. `deploy.ps1` builds, zips `dist` and publishes a manual deployment.
  Applying it removes the unused S3 bucket, origin access control and CloudFront function created earlier.
- Workflows moved (asked for): `.github/workflows/deploy-backend.yml` -> `backend/backend.yml`,
  `deploy-frontend.yml` -> `frontend/frontend.yml`, content unchanged. GitHub no longer runs them, so pushes do not
  deploy; new `backend/terraform/backend-deploy.ps1` does the backend update by hand.
- Files: `frontend/terraform/{main.tf,variables.tf,outputs.tf,terraform.tfvars.example,deploy.ps1,README.md}`,
  `backend/terraform/{backend-deploy.ps1,README.md}`, `README.md`, `frontend/README.md`. Context:
  `02-architecture.md`, `13-known-issues.md`. Backup: `backups/ImpactMesh-amplify-20261214/`.

## 2026-12-13 · Changed · Docs match the live AWS setup; one-command website publish
- AWS support refused CloudFront for this account for now, but the READMEs still described S3 + CloudFront as the
  live setup. They now say the site is served from the EC2 instance (nginx, port 80) and keep CloudFront as the
  later option. New `backend/terraform/web-deploy.ps1` replaces the six manual commands: build, upload to the docs
  bucket, run `web.sh` through SSM and wait for the result.
- Files: `README.md`, `frontend/README.md`, `backend/terraform/{README.md,web-deploy.ps1}`,
  `frontend/terraform/README.md`. Context: `02-architecture.md`, `13-known-issues.md` (plain HTTP, DB password
  rotation, `generate.py` length). Backup: `backups/ImpactMesh-docs-web-20261213/`.

## 2026-12-13 · Removed · Project folder clean-up
- The copies `backend/deploy.backend.yml` and `frontend/deploy.frontend.yml` were identical to
  `.github/workflows/`, so they were removed; the terraform READMEs now point to `.github/workflows/`.
- Cache folders (`__pycache__`, `.pytest_cache`, `.ruff_cache`, a stray `frontend/.pytest_cache`) removed; they
  are rebuilt when needed. `frontend/terraform/.terraform.lock.hcl` is now committed, like the backend one.
  Backup: `backups/ImpactMesh-cleanup-20261213/`. Context: none.

## 2026-12-13 · Added · Website served from the EC2 instance (no CloudFront)
- CloudFront was refused ("account must be verified"). Until AWS verifies the account, the instance serves the
  built frontend itself: nginx on port 80 serves `site/dist/` (synced from the docs bucket) and forwards `/api/` to
  the backend on 127.0.0.1:8000, so the app stays same-origin. Port 80 opens only for `web_cidr`; plain HTTP, so
  for demos only. New output `web_url`. Port 8000 stays CloudFront-only, and the CloudFront path still works once
  verified. Files: `backend/terraform/{web.sh,network.tf,variables.tf,outputs.tf,terraform.tfvars.example}`.
  Context: none.

## 2026-12-13 · Fixed · Pre-push check of the frontend
- A stray `frontend/.pytest_cache/` (pytest once started from frontend/) would have been committed: the root
  `.gitignore` now ignores `.pytest_cache/`, `.ruff_cache/` and `__pycache__/` anywhere.
- Checked: no hard-coded backend address (the app calls relative `/api`, which CloudFront forwards), no secrets,
  `.env` and `dist/` ignored. Context: none.

## 2026-12-13 · Fixed · EC2 start-up script printed the database password in its log
- `user_data.sh.tftpl` traced every command (`set -x`), so the line with `PGPASSWORD` reached
  `/var/log/impactmesh-setup.log`. Tracing now stops before any secret is read (`set +x`); each later step prints a
  short `== step` line instead. Applying this replaces the instance; rotate the DB password in the same apply
  (`-replace=random_password.db`). The carsales data source is now upserted, so its saved password follows a
  change. File: `backend/terraform/user_data.sh.tftpl`. Context: none.

## 2026-12-13 · Fixed · Backend deploy: "fatal: $HOME not set" on the instance
- SSM runs commands as root without HOME, so `git config --global` failed. The deploy command now sets
  `HOME=/root` and passes `-c safe.directory=/opt/impactmesh` to each git call. File: `backend/deploy.backend.yml`
  (copied to `.github/workflows/deploy-backend.yml`). Context: none.

## 2026-12-13 · Fixed · Terraform fits the AWS Free plan
- `terraform apply` failed: RDS backup retention 7 days exceeds the Free plan maximum; `t3.medium` is not a Free plan
  instance type either. Defaults now: EC2 `m7i-flex.large` (Free plan eligible, 8 GB), RDS backups 1 day, storage gp2;
  new variables `db_backup_retention_days`, `db_storage_type` for Paid plans.
- Files: `backend/terraform/variables.tf`, `rds.tf`, `README.md`. Context: none.

## 2026-12-13 · Changed · Deploy workflows skip cleanly until the AWS secrets exist
- First push: "Deploy to EC2" failed with "Could not load credentials" because the repository secrets are added
  only after `terraform apply`. Both workflows now start the deploy job with a check: if any secret is missing the
  deploy steps are skipped with a notice naming the missing secrets (job green); the checks still run.
- Files: `backend/deploy.backend.yml`, `frontend/deploy.frontend.yml` (copied to `.github/workflows/`). Context: none.

## 2026-12-13 · Added · `.gitattributes` (line endings)
- Keeps Linux line endings for `*.sh`, `*.tftpl`, `*.yml`, `*.tf` (the EC2 start-up script and `update.sh` would
  fail with Windows endings); `*.ps1` keeps Windows endings. No code changed. Context: none.

## 2026-12-11 · Added · GitHub Actions deploy workflows for backend and frontend
- `.github/workflows/deploy-backend.yml`: on push to `main` (backend/ or context/ changed) runs ruff and pytest,
  uploads knowledge and context documents to the docs bucket, then via SSM makes the instance pull the commit and
  run `backend/terraform/update.sh` (packages, knowledge sync, restart the four services, health check).
- `.github/workflows/deploy-frontend.yml`: on push to `main` (frontend/ changed) runs lint and build, uploads
  `dist` to S3 (long cache for hashed files, no-cache for index.html) and invalidates CloudFront.
- Pull requests run only the checks. Both use a `production` environment and repository secrets (listed in the
  terraform READMEs). The files are kept as `backend/deploy.backend.yml` and `frontend/deploy.frontend.yml`; GitHub
  runs them only once copied to `.github/workflows/deploy-backend.yml` and `deploy-frontend.yml`. No app code changed. Context: README; terraform READMEs.

## 2026-12-11 · Fixed · Pre-push review: docs brought up to date
- Checked before the first git push: no secrets in tracked files, no stray or oversized files (car_sales.sql is
  3 MB), no references to removed code; ruff, pytest (19), oxlint and the build pass.
- README: demo score text (no fixed 61 → 87), sign-in and assistant paragraph, structure map (12 pages, auth,
  monitoring, schemas, inventory-api, terraform folders), removed Recharts (not used), cloud row.
- Context: 04 (Terraform + AWS CLI), README (demo script list).

## 2026-12-11 · Added · Terraform for AWS: backend (EC2 + RDS + S3 docs) and frontend (S3 + CloudFront)
- `backend/terraform/`: default VPC; EC2 Amazon Linux 2023 with Elastic IP running the API and the three mock APIs
  as systemd services; security group allows port 8000 only from CloudFront; RDS PostgreSQL (private, encrypted,
  backups); private S3 bucket with `knowledge/` and `context/` documents (synced to the instance at boot);
  secrets (database URL and password, admin password, OpenAI key) in SSM SecureString, read at boot to write
  `backend/.env`; IAM role for Session Manager, its SSM settings and the docs bucket; optional carsales database,
  loaded and registered as a data source. README with deploy and day-to-day steps.
- `frontend/terraform/`: private S3 bucket + CloudFront (origin access control, HTTPS, SPA route function,
  `/api/*` to the backend with caching off and the sign-in token passed through); `deploy.ps1` builds and uploads.
- `.gitignore` of both parts ignore Terraform state, providers and `terraform.tfvars`.
- No app code changed. Context: 02, 13; READMEs.

## 2026-12-11 · Fixed · ruff warnings in the assistant files
- `services/assistant.py`: import order (I001). `services/assistant_context.py`: first line built before the list
  (ISC004). Same behaviour. Context: none.

## 2026-12-11 · Changed · Assistant on every page, about the problems on screen; removed from Discover
- A round chat button (bottom right) on every signed-in page opens the assistant. It sends the page name and,
  on Live Investigation / Report / Fix & Validate, the investigation id; the backend adds that investigation's
  problems, root cause, fixes (status, approver, read-only) and re-scan result, so it can explain problems,
  which fix solves what, why the score is what it is and the next step. Starter questions change per page.
- Discover: "Ask a question" removed. The assistant's rules no longer say added sources skip API/Pipeline agents.
- Added: `services/assistant_context.py`, `layout/AssistantLauncher.tsx`; moved `discover/AssistantPanel.tsx` to
  `assistant/AssistantPanel.tsx`. Changed: `services/assistant.py`, `routes/assistant.py`, `schemas/requests.py`,
  `lib/api.ts`, `layout/AppShell.tsx`, `discover/Hero.tsx`. Backup: `backups/ImpactMesh-before-assistant-bot-20261211`.
- Context: 01, 05, 07, 11, 12, 13.

## 2026-12-11 · Changed · Backend and frontend each have their own README, .env and .gitignore
- `backend/`: `README.md` (set up, settings, run, checks, admin, layout), `.env.example` (moved from the root, plus
  `INVENTORY_API_URL`), `.gitignore`. Settings are read from `backend/.env` (the real `.env` was moved there on
  2026-12-11); a root `.env` would still be read as a fallback.
- `frontend/`: `README.md`, `.env.example` and `.env` with `VITE_PROXY_TARGET`, `.gitignore`. `vite.config.ts`
  reads it with `loadEnv`, so `npm run dev` no longer needs `$env:VITE_PROXY_TARGET` (a terminal value still wins).
- Root `.gitignore` now only keeps secrets and personal settings out; root README points to both READMEs.
- Messages that named `.env` now say `backend/.env`.
- Files: `core/config.py`, `auth/service.py`, `services/assistant.py`, `core/sources.py`, `connect/DataSources.tsx`,
  `vite.config.ts`, the READMEs and ignore files. Backup: `backups/ImpactMesh-before-split-env-readme-20261211`.
- Context: 02, 03, 04, 13; README.

## 2026-12-11 · Fixed · "Reset demo scenario" gave a 500 when payments-api was not running
- Now answers 503 with "payments-api is not running (...): start the mock APIs in terminal 2, then press Reset
  demo scenario again". Files: `demo/scenario.py`, `routes/connections.py`. Context: none.

## 2026-12-11 · Changed · "Pipelines" page renamed "Data Quality"
- Menu label and page eyebrow now read Data Quality; the address (`/pipelines`), the API (`/api/custom-pipelines`)
  and all code names stay the same, so links and saved pipelines keep working. Discover step 02 already reads
  "Data quality". The Pipeline agent (built-in ETL jobs) keeps its name.
- Files: `layout/nav.ts`, `pages/PipelinesPage.tsx`. Context: wording in 01, 02, 05, 06, 11, 12, 13; README.

## 2026-12-11 · Fixed · New pipeline form: empty Database list gave no hint
- The form now shows "Loading databases…" / "Loading tables…" and a clear error when the list or the tables
  cannot be loaded, instead of an empty drop-down. File: `pipelines/PipelineForm.tsx`. Context: none.

## 2026-12-11 · Changed · Discover "How it works": step 02 is "Data quality"
- The pipeline step reads "Data quality: pipeline files are checked before they load ... You approve what goes in."
  File: `discover/HowItWorks.tsx`. Context: none.

## 2026-12-11 · Changed · Discover "How it works" includes pipelines
- New step 02 "Check pipelines" (files checked before they load, you approve); now 8 steps in two rows of four.
- File: `discover/HowItWorks.tsx`. Context: none.

## 2026-12-11 · Changed · Honest after-fix score; Report shows only the found score
- Re-scan: a fix still proposed (or failed) now counts as an open risk and lowers the after-fix score by its worst
  finding's weight, so the score reaches 100 only when every fix is applied, run by hand or rejected. The panel says
  how many fixes are open and how many points they cost.
- Suggestion-only SQL (read-only sources): new "I ran this SQL on the database → Mark as done" and "Not needed"
  (reject) on the fix, recorded with the signed-in user (`POST .../fixes/{fix_id}/done`).
- Report: the health card shows only the score from when the investigation ran (no "→ after"); the after-fix
  score stays on Fix & Validate.
- Files: `services/investigations.py`, `routes/investigations.py`, `report/HealthCard.tsx`,
  `fix/ValidationPanel.tsx`, `fix/ApproveBox.tsx`, `lib/types.ts`, `lib/api.ts`.
  Backup: `backups/ImpactMesh-before-open-fix-score-20261211`. Context: 07, 08.

## 2026-12-11 · Removed · `samples/` folder
- The two Pipelines test files (`customers_new_batch.csv` / `.xlsx`) are kept outside the project now; no code used
  them. Context: 12 (demo step points to "a test file such as customers_new_batch.csv").

## 2026-12-10 · Changed · Sign-in: only the mesh shows red / green
- A wrong password now turns only the mesh red (the card no longer wiggles or turns its fields red; the message
  still shows); a correct one turns the mesh green. Files: `pages/LoginPage.tsx`, `styles/login.css`. Context: none.

## 2026-12-10 · Changed · "Step 02" label removed from Connect
- The small "Step 02" line above "Connect your systems" is gone (the page eyebrow is now optional).
- Files: `pages/ConnectPage.tsx`, `shared/PageHeader.tsx`. Context: none.

## 2026-12-10 · Changed · No Start investigation button in the app's top bar
- Inside the app the top bar ends with the alerts bell and the gear (Settings) in the right corner; Command Center
  is in the menu. File: `layout/TopNav.tsx`. Context: none.

## 2026-12-10 · Changed · Discover top bar is just the logo; sign-in mesh turns red on a wrong password
- Discover's top bar shows only the centred ImpactMesh AI logo (its page buttons start the app). The gear
  (Settings, signed-in user, sign out) and the alerts bell appear inside the app once signed in.
- Sign-in: the mesh turns red after a wrong password and green after a correct one.
- Files: `layout/TopNav.tsx`, `auth/MeshArt.tsx`, `pages/LoginPage.tsx`, `styles/login.css`. Context: 01.

## 2026-12-10 · Changed · The app starts at Connect; Discover left out of the menu
- "Start investigation" on Discover (hero, bottom band and top bar) now opens **Connect**, the first step; after
  sign-in the app opens there too (or on the page that was asked for). Inside the app the menu starts at Connect;
  the ImpactMesh AI logo leads back to Discover. The assistant returns guests to Discover after sign-in.
- Files: `layout/nav.ts`, `layout/TopNav.tsx`, `discover/Hero.tsx`, `discover/CtaBand.tsx`, `pages/LoginPage.tsx`,
  `discover/AssistantPanel.tsx`. Context: 01, 12.

## 2026-12-10 · Changed · Simpler top bar on Discover; signed-in user in the Settings menu
- On Discover the top bar shows only the ImpactMesh AI logo (centred), the gear and Start investigation (no Discover
  link there; the logo leads home); the other pages (Connect,
  Pipelines, Command Center, ...) and the alerts bell appear once you are inside the app.
- The separate account button is gone: the gear (Settings) menu now shows "Signed in as" with the name and role,
  Sign out, and Manage users for admins.
- Files: `layout/TopNav.tsx`, `layout/SettingsMenu.tsx`; removed `layout/UserMenu.tsx` (to backups).
  Backup: `backups/ImpactMesh-before-simple-topbar-20261210`. Context: 01; README.

## 2026-12-10 · Changed · Discover is open; sign-in appears when you start
- Discover (home) no longer needs sign-in. "Start investigation", the menu pages and every other page show the
  sign-in page first, then open the page that was asked for. Signed out, the top bar shows "Sign in" and hides the
  alerts bell; the assistant sends guests to sign in. Sign out returns to Discover; the sign-in page links home.
- The backend is unchanged: every `/api` call still needs a signed-in user.
- Files: `App.tsx`, `layout/RequireAuth.tsx`, `layout/TopNav.tsx`, `layout/UserMenu.tsx`,
  `discover/AssistantPanel.tsx`, `pages/LoginPage.tsx`. Backup: `backups/ImpactMesh-before-public-home-20261210`.
- Context: 01, 13.

## 2026-12-10 · Fixed · Sign-in with an email as the username
- The admin from `.env` was only created when there were no users at all, so changing `ADMIN_USERNAME` later (for
  example to an email) never took effect. Now the backend creates that account on start whenever it does not exist
  (an existing account's password is never changed). Usernames may be email addresses; labels say "Username or email".
- Files: `auth/service.py`, `schemas/requests.py`, `pages/LoginPage.tsx`, `users/AddUserForm.tsx`. Context: none.

## 2026-12-10 · Fixed / Added · Sign-in: weak admin password no longer stops the backend; admin reset command
- `auth/service.ensure_admin`: a too-weak `ADMIN_PASSWORD` now logs a clear error instead of stopping start-up.
- New `python -m app.auth.create_admin` (from `backend\`): creates an admin or resets a password, typed hidden.
- Files: `auth/service.py`, `auth/create_admin.py` (new). Context: 13.

## 2026-12-10 · Added · Sign-in page animation (mesh draw-in)
- Chosen from the design canvas (option A2): the mesh draws itself line by line and the nodes pop in; the card comes in
  from a blur; a wrong password turns the fields red and wiggles the card; a correct one turns the mesh green and
  shows "Welcome back" for about a second before opening the app. The mesh has its own column (hidden on narrow
  screens), so it never runs under the card. Animations are off for people who ask their system for reduced motion.
- Files: `pages/LoginPage.tsx`, `components/features/auth/MeshArt.tsx` (new), `styles/login.css` (new).
  Backup: `backups/ImpactMesh-before-signin-animation-20261210`.
- Context: none.

## 2026-12-10 · Fixed · Two lint warnings from the sign-in work
- Fast-refresh warnings: `useAuth` and the auth context moved to `hooks/useAuth.ts`; `ROLE_HELP` moved to
  `lib/auth.ts`. Same behaviour.
- Context: none.

## 2026-12-10 · Added · Sign-in with roles (viewer, reviewer, admin)
- Every page needs sign-in; every `/api` call needs a token. Viewers can look, reviewers can investigate and
  approve fixes and loads, admins also manage data sources, settings and users (new **Users** page in the account
  menu). Approvals and pipeline loads now record the signed-in user instead of a typed name.
- Security: scrypt password hashes (standard library, no new package), random session tokens stored only as
  SHA-256, 12 h expiry, 5 failed sign-ins lock a username for 5 minutes, admins cannot remove their own access,
  switching a user off signs them out. First admin from `ADMIN_USERNAME` / `ADMIN_PASSWORD` in `.env`.
- Added: `backend/app/auth/{passwords,service,guard}.py`, `routes/auth.py`, `tests/test_auth.py`,
  `lib/auth.ts`, `lib/authApi.ts`, `layout/{AuthProvider,RequireAuth,UserMenu}.tsx`, `pages/{LoginPage,UsersPage}.tsx`,
  `features/users/{AddUserForm,UserTable}.tsx`.
- Changed: `main.py`, `core/config.py`, `schemas/requests.py`, `sql/app_schema.sql` (users, sessions),
  `routes/investigations.py`, `routes/custom_pipelines.py`, `.env.example`, `lib/api.ts` (token header, `REVIEWER`
  removed), `lib/pipelinesApi.ts`, `App.tsx`, `layout/TopNav.tsx`, `fix/ApproveBox.tsx`, `pipelines/LoadDecision.tsx`,
  `README.md`. Backup: `backups/ImpactMesh-before-signin-20261210`.
- Context: 01, 02, 03, 07, 11, 12, 13.

## 2026-12-10 · Changed / Fixed · Report shows problems only; Fix page in review order; honest health score
- Fixed: the health score counted only database findings, so 60 failing API calls and a failed pipeline still
  gave 96. It now counts every finding (database, API, pipeline); car sales reads about 69 before fixes, 100 after.
  Validation re-scores the same way. File: `services/investigations.py`.
- Report: only the problems (root cause, health score, all issues) and the "Review and approve fixes" button.
  Removed the system-impact panel and the problem/solution list added earlier today (moved to backups).
- Fix & Validate: each fix reads 1 Problem -> 2 Solution -> 3 Approval -> result, then re-scan.
- Files: `pages/ReportPage.tsx`, `pages/FixPage.tsx`, `fix/FixDetail.tsx`; removed `report/SystemImpact.tsx`,
  `report/ProblemSolution.tsx`. Backup: `backups/ImpactMesh-before-report-approval-20261210`.
- Context: 01, 05, 08, 12.

## 2026-12-10 · Added · Report shows problem → solution → approval
- New Report section lists each fix as one row: the problem(s) it solves, the solution (change and rollback on
  expand), and approve / reject right there. Approving on the Report works exactly like Fix & Validate.
- The approval controls moved out of `FixDetail.tsx` into `fix/ApproveBox.tsx` so both pages share them (no
  behaviour change on Fix & Validate). Backup: `backups/ImpactMesh-before-report-approval-20261210`.
- Files: `report/ProblemSolution.tsx` (new), `fix/ApproveBox.tsx` (new), `fix/FixDetail.tsx`, `pages/ReportPage.tsx`.
- Context: 01, 08.

## 2026-12-10 · Added / Fixed · Excel sample file; Excel dates read correctly
- `samples/customers_new_batch.xlsx`: the same 9 rows as the CSV, with real Excel date cells.
- Fixed: Excel date cells were read as "2024-01-05 00:00:00" and would have been flagged as wrong formats;
  `pipeline/filecheck.read` now keeps just the date. New test in `tests/test_filecheck.py` (16 tests).
- Context: none.

## 2026-12-10 · Changed · Pipelines moved next to Connect in the top menu
- Menu order now follows the journey: Discover, Connect, Pipelines, Command Center, ... (data in before investigating).
- Files: `components/layout/nav.ts`. Context: 01.

## 2026-12-10 · Added · Sample file for the Pipelines page
- `samples/customers_new_batch.csv`: 9 rows for carsales `customers` with one of each problem (duplicate, dd/mm
  date, empty city, gender "Male", impossible date, an existing customer) to demo the quality report and approval.
- Context: 12.

## 2026-12-10 · Fixed · ruff warnings in the Pipelines code
- `main.py`: route imports on one line (I001). `pipeline/filecheck.py`: length check returns the condition directly
  (SIM103). Same behaviour.
- Context: none.

## 2026-12-10 · Added · Pipelines page: check a file, approve, then load
- New **Pipelines** page: create a pipeline in the app (source, table, key, expected and required columns, optional
  inbox folder). Each file is checked first: column changes (missing, new, likely renames) and a data quality report
  (duplicates, empty values, wrong formats, rows already in the table, unknown references, with row numbers).
  Nothing is written until a person picks Load all / Load clean rows only / Fix and load / Reject and confirms.
  Held rows go to a review list; every load is recorded in `app.etl_runs`.
- Agents now run only where there is something to check (`systems.agents_for`); the Pipeline agent also watches
  these pipelines (`file_waiting`). Built-in jobs, investigations and fixes work as before.
- Added: `pipeline/filecheck.py`, `defs.py`, `tablemeta.py`, `loader.py`, `inbox.py`, `routes/custom_pipelines.py`,
  `tests/test_filecheck.py`, `lib/pipelineTypes.ts`, `lib/pipelinesApi.ts`, `pages/PipelinesPage.tsx`,
  `components/features/pipelines/*` (7 files).
- Changed: `sql/app_schema.sql` (3 tables), `schemas/requests.py`, `core/systems.py`, `agents/graph.py`,
  `agents/pipeline_agent.py`, `routes/sources.py`, `monitoring/scheduler.py`, `main.py`, `.gitignore`,
  `lib/api.ts` (helpers exported), `lib/sourceTypes.ts`, `App.tsx`, `layout/nav.ts`, `command/AgentScope.tsx`,
  `command/PromptComposer.tsx`, `monitoring/AddScheduleForm.tsx`.
- Context: 01, 02, 05, 06, 07, 11, 12, 13; README.

## 2026-12-10 · Fixed · Clearer messages on Monitoring and uploads
- Monitoring "Simulate vendor file change", guard switches and drift actions showed raw JSON; they now show one
  readable sentence (paused by the guard / loaded / mapped and re-run / guard on or off).
- Upload said "Loaded into crm.<table>" even when another source was active; uploads always go to the demo
  database (added sources are read-only), and the message and API response (`schema`) now say so.
- Files: `monitoring/DriftPanel.tsx`, `connect/AddConnection.tsx`, `lib/api.ts`, `routes/connections.py`.
- Context: 07.

## 2026-12-10 · Fixed · ruff warnings in the moved car-sales generator
- `backend/sql/carsales/generate.py` (now inside the repo, so ruff checks it): wrapped the multi-line SQL strings in
  the `TABLES` dict in parentheses (ISC004) and removed an unneeded `noqa`. No change in what it generates.
- Context: none.

## 2026-12-10 · Fixed / Changed · Ready for git
- Fixed `.gitignore`: it ignored `.env.example` (the template must be committed); now also ignores
  `.claude/settings.local.json`. `.env`, `node_modules`, `.venv`, `frontend/dist`, `backend/.chroma` stay ignored.
- Car-sales sample data moved into the repo: `backend/sql/carsales/` (`car_sales.sql`, `generate.py`,
  `stock_pipeline_setup.sql`, `README.md`), so a fresh clone can create the carsales database. References in
  README, `stock_etl.py`, `assistant.py`, the Connect card and `12-demo-script.md` point there.
- Removed the build output `frontend/dist` (regenerated by `npm run build`; moved to backups).
- Context: 12.

## 2026-12-10 · Changed / Removed · `docs/` merged into `context/`
- Why: one place for project notes; no two architecture descriptions.
- `docs/architecture.md` -> safety rows and a Decisions section added to `02-architecture.md`.
  `docs/modules.md` -> `11-module-plan.md`. `docs/demo-script.md` -> `12-demo-script.md` (now also the car-sales
  and Prevent demos). `docs/known-issues.md` -> `13-known-issues.md` (updated: security, systems, drift guard,
  scheduler limits; the stale "API and Pipeline agents only know the demo" line removed).
- Removed: `docs/` (moved to `backups/ImpactMesh-docs-20261210/`).
- References updated: `CLAUDE.md`, `README.md` (banner, demo link, structure map, Docs section), `context/README.md`,
  01, 05, 09, and `services/assistant.py`, which now grounds answers in README + `context/*.md` (not the change log)
  + `backend/knowledge` (limit raised to 60,000 characters).

## 2026-12-10 · Removed · `scripts/` (one-click setup and start/stop)
- Why: the app is started by hand in three terminals; the scripts were not used by any code.
- Removed: `scripts/setup.cmd`, `setup.ps1`, `stop.cmd`, `logs/` (moved to `backups/ImpactMesh-scripts-20261210/`).
- README Quick start now lists the first-time setup commands (`.env`, venv + pip, `npm ci`) and points to the
  manual three-terminal start; `docs/known-issues.md`, `docs/modules.md`, `.gitignore` comment updated.
- Context: 02 (processes no longer mention the scripts).

## 2026-12-10 · Fixed · Last lint and ruff warnings
- ruff RUF100: removed two unneeded `noqa` comments (`monitoring/scheduler.py`; `pipeline/stock_etl.py`, where the
  price lambda is now inline). oxlint set-state-in-effect: `layout/AlertsBell.tsx` starts its first load from a
  timer instead of directly in the effect. Result checked by the user: 12 tests passed, build OK.
- Removed: `recharts` package (`npm uninstall recharts`). Context: 04.

## 2026-12-10 · Fixed / Removed · Code clean-up pass
- Fixed: the Fix page now shows the investigated source's own pipeline runs (report carries `jobs`), even when the
  pipeline had no finding; before, a car-sales report without pipeline findings showed etl_daily_orders.
- Fixed: the alerts panel now closes on a click outside it or on Escape.
- Removed (unused): `pipeline/contract.py` (old shim; tests use `pipeline/jobs.py`), `etl.set_aliases` and
  `etl.latest_runs` wrappers, the `order_ids` duplicate in API findings (`keys` covers it), `WORKER_AGENTS`
  (only the removed agent mesh used it), the `__all__` re-export in `pipeline/runner.py`, 70 stray
  Python 3.10 bytecode files. Moved to `backups/ImpactMesh-cleanup-20261210/`.
- Changed: `lib/types.ts` (216 lines) split into `types.ts` (investigations), `sourceTypes.ts` and
  `systemTypes.ts`; `types.ts` re-exports both, so imports are unchanged.
- Still to do by hand: `npm uninstall recharts` (no longer imported).
- Files: `pipeline/etl.py`, `pipeline/runner.py`, `agents/api_agent.py`, `agents/rca_agent.py`,
  `services/investigations.py`, `routes/operations.py`, `tests/test_contract.py`, `tests/test_resolution.py`,
  `frontend/src/lib/{types,sourceTypes,systemTypes,agents}.ts`, `pages/FixPage.tsx`, `layout/AlertsBell.tsx`.
- Context: 03, 08.

## 2026-12-09 · Fixed · Connect "ETL pipeline" card always said etl_daily_orders
- The card now shows the active source's own job and its last run (etl_vehicle_stock for carsales), not the
  newest run of any job under the demo job's name.
- Files: `routes/connections.py`. Context: none.

## 2026-12-09 · Fixed · Pipeline agent crashed on schema drift ("_finding() got multiple values for argument 'job'")
- The schema-drift finding passes `job=` in its meta, which clashed with `_finding`'s first parameter, so every
  investigation with a drifted pipeline run failed (seen first on the scheduled carsales check, INV-1016).
- Fix: the parameter is now `name`. Test added: `test_schema_drift_finding_carries_its_job_in_meta`.
- Files: `agents/pipeline_agent.py`, `tests/test_carsales.py`. Context: none (behaviour as documented).

## 2026-12-09 · Fixed · Failed investigations showed an empty report
- "Open report" on a failed scheduled check showed only a one-line notice. The Report page now explains that the
  investigation failed and shows its error message; the alert text carries the same error.
- `GET /api/investigations/{id}` now returns `error` (the last error event).
- Files: `routes/investigations.py`, `monitoring/scheduler.py`, `frontend/src/pages/ReportPage.tsx`, `lib/types.ts`.
- Context: 07.

## 2026-12-09 · Changed · How it works cards glow and grow on hover
- Each step card scales up (1.08) and gets a blue-violet glow while the pointer is over it.
- Files: `discover/HowItWorks.tsx`. Context: none needed (visual only).

## 2026-12-09 · Changed · Discover hero shows agent names; agent mesh section removed
- The chips floating around the 3D core now name the five agents (Database, API Health, Pipeline, Root Cause,
  Resolution) instead of sample signals. The "The agent mesh" card section is removed from the page.
- Files: `discover/Hero.tsx`, `pages/DiscoverPage.tsx`; removed `discover/AgentMesh.tsx` (moved to
  `backups/ImpactMesh-swiss-discover-20261209/_moved/AgentMesh-old.tsx`).
- Context: 01.
- Follow-up: the Database chip moved to the top of the purple ring (`SPOTS[0]` = 8 % top, 42 % left).

## 2026-12-09 · Changed · Discover page back to the old dark design
- Why: the user preferred the original home page over the Swiss Bright redesign.
- Restored from backup: `discover/Hero.tsx`, `HeroCore.tsx` (3D hero), `AgentMesh.tsx`, `CtaBand.tsx`, old
  `HowItWorks.tsx`, `pages/DiscoverPage.tsx`; `vite.config.ts` chunk-size limit for the 3D chunk.
- Kept: "Ask a question" (now a ghost button in the hero; `AssistantPanel.tsx` restyled to the dark glass theme),
  How it works order with Connect before Prompt, start-up splash.
- Removed: `SwissHero.tsx`, `AgentCards.tsx`, `AgentArt.tsx`, `styles/discover.css` (moved to
  `backups/ImpactMesh-swiss-discover-20261209/_moved/`).
- Context: 01, 03, 04; `docs/known-issues.md`.

## 2026-12-09 · Added · Context folder and change-log rule
- Why: one place that explains the project, kept current with the code.
- Files: `context/*.md` (new), `CLAUDE.md` (rule "Context folder"), `README.md` (Docs link).
- Context updated: all files created.

## 2026-12-09 · Added · Car-sales pipeline and API (all agents work on carsales)
- `etl_vehicle_stock` (stock CSV -> `carsales.public.vehicle_stock`) and `inventory-api` on 8103 (price quotes).
- `core/systems.py` links each data source to its pipelines and APIs; sources API returns `linked`.
- Root cause chain generalised (target table, key `order_id`/`vin`, system); pipeline fix carries its job.
- SQL fixes on added sources stay suggestions; pipeline re-runs and API replays can be approved.
- Demo reset now clears only its own runs, logs and baselines.
- Files: `pipeline/jobs.py`, `pipeline/runlog.py`, `pipeline/stock_etl.py`, `pipeline/runner.py`, `pipeline/etl.py`,
  `pipeline/contract.py`, `core/systems.py`, `core/sources.py`, `agents/*`, `resolution/*`,
  `services/investigations.py`, `demo/carsales.py`, `demo/scenario.py`, `mock_services/inventory_api/`,
  `routes/operations.py`, `routes/sources.py`, `tests/test_carsales.py`, `scripts/setup.ps1`,
  `sample-data/car-sales/stock_pipeline_setup.sql`; frontend Connect card, AgentScope, PromptComposer, FixPage.
- Context: 01, 02, 05, 06, 07.

## 2026-12-09 · Added · Monitoring: drift guard, scheduled checks, alerts
- Drift guard per job pauses a drifted file before loading (`blocked`), opens a drift event, raises an alert.
- Scheduled checks every N minutes, health history, table-drift snapshots, alerts bell in the top bar.
- New tables: `schema_baselines`, `drift_events`, `schedules`, `health_history`, `alerts`; `pipeline_config.drift_guard`.
- Files: `pipeline/guard.py`, `monitoring/*`, `routes/monitoring.py`, `sql/app_schema.sql`, `main.py` (scheduler task);
  frontend `pages/MonitoringPage.tsx`, `features/monitoring/*`, `layout/AlertsBell.tsx`, `lib/monitoringTypes.ts`.
- Context: 02, 03, 05, 07, 08.

## 2026-12-09 · Added · Start-up splash
- "ImpactMesh AI" splash for about 2.2 s on every open or refresh (plain HTML/CSS, fades out).
- Files: `frontend/index.html`, `src/main.tsx`, `src/lib/splash.ts`. Context: 05.

## 2026-12-09 · Added · Ask-a-question assistant
- Discover "Ask a question" opens a chat answered from README, docs, knowledge and key facts (OpenAI, else Ollama).
- Files: `services/assistant.py`, `routes/assistant.py`, `schemas/requests.py`, `discover/AssistantPanel.tsx`.
- Context: 05, 07.

## 2026-12-09 · Changed · Discover page redesigned (Swiss Bright)
- White full-width home page: rolling headline, 7-step How it works (hover highlight), five animated agent cards.
- Removed: 3D hero (`Hero.tsx`, `HeroCore.tsx`), `AgentMesh.tsx`, `CtaBand.tsx`.
- Files: `pages/DiscoverPage.tsx`, `features/discover/*`, `styles/discover.css`, `index.html` (fonts). Context: 01, 04.

## 2026-12-09 · Fixed · Lint warnings in hooks
- `useTheme` split into `hooks/useTheme.ts` + `layout/ThemeProvider.tsx`; `useAsync` and `useAgentEvents` no longer
  set state synchronously in effects. Context: 03.

## Earlier (before this log)
- Data sources (any PostgreSQL, read-only via MCP), Report page "Signal" design, Docker and Alembic migrations
  removed, `.env` moved to the project root. See `docs/` for the original design notes.

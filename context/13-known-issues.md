# 13 · Known issues and limits

Listed openly so nobody discovers them in a demo. Add a gap here the moment you find it.

## Not yet verified

- **Ollama narrative path not exercised.** Without a reachable model the root-cause text uses a template (the UI
  says so). The OpenAI path has been used by the assistant, not by the root-cause narrative.
- **sentence-transformers embeddings not exercised**; RAG was tested with `EMBEDDING_BACKEND=onnx`.
- **Docker was removed**, and so were the one-click start scripts; the app runs natively on Windows.

## Security (POC level)

- Saved data-source passwords are plain text in `app.data_sources`.
- Sign-in with roles (viewer / reviewer / admin); approvals record the signed-in user. Passwords are scrypt
  hashes; sessions last `SESSION_HOURS` (12) and only token hashes are stored. Five wrong passwords lock a
  username for 5 minutes (in memory). No HTTPS in dev: use it when deployed. The backend listens on 127.0.0.1.
- Discover is public and has no assistant; the chat button appears on signed-in pages only.
- The assistant explains the investigation on screen but cannot run or approve anything.
- Locked out or forgot the password: from `backend\` run `.\.venv\Scripts\python.exe -m app.auth.create_admin`.
- The live-investigation stream takes the token in its URL (EventSource cannot send headers).
- Sample rows (up to 5 per finding) are stored in reports and may contain personal data.
- Connections to external databases do not force TLS.
- The OpenAI key in `backend/.env` must be kept private; replace it if it was ever shared.

- AWS (Terraform): CloudFront reaches the backend over plain HTTP on port 8000 (only CloudFront's addresses may
  connect); production should add a load balancer with HTTPS. Terraform state holds the secrets: keep it private.
- AWS: CloudFront distributions are not allowed on the account yet; the frontend uses Amplify Hosting instead.
  Amplify's long-connection limit may cut the live investigation stream early (refresh shows the result).
- HTTPS uses `<ip>.sslip.io` (a free public DNS service) until a real domain is set as `web_domain`.
- The backend deploy is by hand (`backend-deploy.ps1`): `backend/.github/backend.yml` is where GitHub does not run it.
- AWS: the database password appeared in an early setup log; rotate it with
  `terraform apply -replace="random_password.db"` (this also replaces the instance).
- `backend/sql/carsales/generate.py` is over 150 lines: it is mostly sample-data tables, kept as one file.

## Limits

- One PostgreSQL holds demo client data (`crm`) and platform data (`app`); a real deployment needs separate
  credentials per client database.
- API and Pipeline agents work only for sources listed in `core/systems.py` (demo, carsales).
- Fix templates cover the demo categories (duplicates, invalid formats, NULLs, orphans, text numbers, schema drift,
  API failures). Other problems get an "advice" item.
- Correlation rule is specific: schema drift -> NULLs in the loaded batch -> API failures for those keys.
- Investigation events are kept in memory while a run is live; a backend restart mid-run loses that run.
- The OpenAI key set on the Settings page is kept in memory only (lost on restart, by design).
- Rolling back the dedupe fix clears every `merged_into`, including merges done earlier by hand.
- CSV/Excel uploads replace a table named `upload_<file name>` in the profiled schema.
- The 3D hero is a ~240 KB (gzipped) lazy chunk loaded only on Discover.
- Drift guard "Map and re-run" saves the alias, so the same renamed file no longer pauses; reset to demo again.
- Data Quality page: the target table needs a primary key or unique index on the key column (upsert), and the
  source login needs INSERT and UPDATE on it (for example `GRANT INSERT, UPDATE ON public.sales TO impactmesh;`).
- The inbox is checked only while the backend runs (on the scheduler tick); loads always wait for approval.
- Quality checks cover the file and the target's foreign keys; business rules (ranges, allowed values) are not checked.
- Scheduled checks need the backend running; there is no catch-up for runs missed while it was off.

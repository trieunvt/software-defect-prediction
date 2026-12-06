# ModuleScope deployment

The application supports a single-instance deployment with persistent local files, matching the approved architecture. Docker packages the application, dataset and dependencies, but excludes existing accounts, audit data, model artifacts, notebooks, screenshots and demo credentials.

## Container setup

For an initialized workspace, resume and check the existing service:

```bash
docker compose up -d --wait
docker compose ps
```

Open <http://127.0.0.1:8000> when the service is healthy. Use `docker compose logs --tail 50 web` to inspect errors and `docker compose stop` to stop without deleting persistent data.

For a new workspace, run from the project directory:

```bash
docker compose build
docker compose run --rm -it web python -m app.manage init
docker compose up -d
docker compose ps
```

Initialization asks for an administrator email and a password of 10–128 characters and trains the initial JM1 model. Do not add --demo to a real workspace. Create staff/user accounts through Accounts; account holders can change the assigned password on My account.

The service binds to 127.0.0.1:8000. Place an HTTPS reverse proxy in front of it for remote users. Set FORWARDED_ALLOW_IPS to the actual trusted proxy peer address observed by the container. With Docker port forwarding this may be the bridge gateway rather than 127.0.0.1; inspect the deployed network rather than guessing. Never trust arbitrary forwarded headers from the public internet. Correct HTTPS forwarding is needed for Secure cookies and origin checks.

The container runs as UID 10001, with one Uvicorn worker, dropped Linux capabilities and no-new-privileges. Keep the single worker: sessions and file locks are process-local. The named volume workspace-data persists runtime records, credentials, active models and model archives across container replacement.

When moving an existing workspace to another directory, retain its Compose project name through `COMPOSE_PROJECT_NAME` in the local `.env` file. Check `docker compose ps` before starting it. This keeps the same named volume; changing only the source directory does not migrate data into a differently named volume.

## Health and operations

- GET /api/health: process liveness, HTTP 200 while the application is running.
- GET /api/ready: HTTP 200 only when accounts exist and a model can be loaded; otherwise HTTP 503. Docker healthcheck uses this endpoint.
- An account lock, role/password change, or self-service password change revokes affected sessions. Restarting the application revokes all sessions.
- Web uploads validate a pending candidate. Explicit activation and rollback update disk and memory together; history retains its original versions. Local CLI --activate requires restarting an already-running server.
- Back up the complete volume while writes are paused, then periodically verify restore. Preserve users, predictions, reviews, feedbacks.csv, logs and active/archive models together.
- Set reverse-proxy upload/time limits to accommodate a 50 MB model plus multipart overhead.

Offline train/update:

```bash
docker compose run --rm web python -m app.manage train --output /var/lib/modulescope/models/candidate.pkl
```

Download or copy the candidate to the Data Scientist workspace and upload through Model, or run training in Jupyter/Colab using the documented bundle format. Compatible artifacts must use scikit-learn 1.7.2 and the ordered 21-feature schema. A pickle allowlist reduces risk but is not a sandbox for hostile artifacts; model publishers must be trusted workspace staff.

Validation runs in a child process with a 40-second wall deadline, 20-second CPU limit, 2 GB address-space limit on Linux and a 128 MB file-size limit. Keep container memory above the validator's peak needs plus the serving model; CPU and memory are shared with the web process. The default batch inference budget is 2000 ms and can be set through SDP_MODEL_BATCH_MS. Native macOS may not support the address-space limit; the validation report shows null when it cannot be installed. Docker uses the Linux limits. An interrupted validation is rejected at server startup, while the previous active model remains available.

Backups must preserve models/registry.json, candidates, insights and runtime/batches along with the existing runtime and archives. Candidate and archive activation requires a fresh expected_version, checks the validated artifact hash and records the operator in the log. This remains a single trusted-staff deployment, not an environment for public anonymous model uploads.

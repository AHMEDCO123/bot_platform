# Railway deployment (multi-service)

The application remains Docker-based and platform-neutral. Railway uses the same
Dockerfiles as Docker Compose and AWS; no Railway SDK or Railway-only code is
required in Django or React.

## Create the Railway project

Connect the GitHub repository to Railway, then create these services from the
same repository. Set each service's **Root Directory** and **Dockerfile Path**
as shown:

| Railway service | Root directory | Dockerfile path | Purpose |
|---|---|---|---|
| `backend` | `/` | `/backend/Dockerfile` | Django API, admin, webhooks |
| `frontend` | `/` | `/frontend/Dockerfile` | React + Nginx reverse proxy |
| `worker` | `/` | `/backend/Dockerfile` | Celery background jobs |

For `worker`, set the Start Command to:

```sh
celery -A config worker --loglevel=INFO --concurrency=2
```

Set `RUN_DJANGO_INIT=false` on the worker service. Do not set it on the backend.
The backend entrypoint performs database readiness checks, pgvector setup,
migrations, static collection, and initial admin setup. The worker must not run
those web startup operations.

## Add managed services

Add Railway PostgreSQL and Redis services. Enable the PostgreSQL `vector`
extension on the database before the first application deployment:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Use Railway's variable references in the backend and worker services:

- `DATABASE_URL=${{Postgres.DATABASE_URL}}`
- `REDIS_URL=${{Redis.REDIS_URL}}`

If Railway generated different service names, select the corresponding service
name in the variable reference picker.

## Backend variables

Set the following on both `backend` and `worker` (except where noted), then set the worker-only flag separately:

```env
DJANGO_DEBUG=False
DJANGO_SECRET_KEY=<long-random-secret>
DJANGO_ALLOWED_HOSTS=<backend-domain>,<frontend-domain>
CSRF_TRUSTED_ORIGINS=https://<backend-domain>,https://<frontend-domain>
CORS_ALLOWED_ORIGINS=https://<frontend-domain>
SECURE_SSL_REDIRECT=True
ENCRYPTION_KEY=<existing-key-or-new-fernet-key>
ADMIN_EMAIL=<admin-email>
ADMIN_PASSWORD=<strong-unique-password>
PUBLIC_BASE_URL=https://<backend-domain>
DATABASE_URL=${{Postgres.DATABASE_URL}}
REDIS_URL=${{Redis.REDIS_URL}}
```

Set `RUN_DJANGO_INIT=false` on the `worker` service only. Leave it unset on `backend`.

Use the existing `ENCRYPTION_KEY` when migrating a database containing encrypted
integration credentials. Never generate a replacement key for an existing
production database unless those credentials have been re-entered.

Set the backend service health check path to `/health/`. Expose the backend service publicly if external Telegram/WhatsApp webhooks need
to reach it. Set `PUBLIC_BASE_URL` to that public backend URL. The frontend can
remain the main public application domain.

## Frontend variables

Set on `frontend`:

```env
BACKEND_UPSTREAM=backend.railway.internal:8000
```

Railway injects `PORT` automatically; do not define or hardcode it manually.
The internal backend hostname assumes the Railway service is named `backend`.
If you use another service name, update `BACKEND_UPSTREAM` to its private
hostname and port. Nginx proxies `/api/`, `/admin/`, `/static/`, and `/health/`
to Django, so the browser uses same-origin relative API paths.

## Persistent uploaded documents

For Railway, configure an S3-compatible bucket and set these variables on both
`backend` and `worker` so the web process and Celery worker access the same PDF:

```env
OBJECT_STORAGE_BUCKET=<bucket-name>
OBJECT_STORAGE_REGION=<bucket-region>
OBJECT_STORAGE_ENDPOINT_URL=<optional-s3-compatible-endpoint>
OBJECT_STORAGE_ACCESS_KEY_ID=<access-key>
OBJECT_STORAGE_SECRET_ACCESS_KEY=<secret-key>
```

For AWS S3, omit `OBJECT_STORAGE_ENDPOINT_URL` and use an IAM-backed credential
strategy where possible. For Cloudflare R2 or another S3-compatible provider,
set its endpoint URL. Keep the bucket private. If `OBJECT_STORAGE_BUCKET` is
empty, the application uses `UPLOAD_DIR` on the local filesystem; that is only
appropriate when the web and worker processes share persistent storage.

## GitHub Actions behavior

Railway deploys from its GitHub integration after pushes to the connected branch.
The existing SSH deployment workflow is retained for traditional Docker hosts,
but its job is disabled by default. To explicitly use the old SSH deployment,
set the GitHub Actions repository variable `DEPLOY_TARGET` to `docker-ssh` and
configure its existing secrets. Do not set that variable for Railway-only use.

## Moving to AWS or another Docker host

Use the same `backend/Dockerfile` and `frontend/Dockerfile`, or the existing
`docker-compose.production.yml`. Set environment variables for the target
platform, use PostgreSQL with pgvector, Redis, and durable object storage (S3 or
an equivalent). The application code and API routes do not need platform-specific
changes. Migrate the PostgreSQL data, uploaded objects, encryption key, and
secrets separately before switching traffic.

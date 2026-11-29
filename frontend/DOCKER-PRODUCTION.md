# Production Docker build and run

This project keeps two Docker workflows:

- `Dockerfile` + `compose.yaml`: development server with source bind mounts and hot reload.
- `Dockerfile.prod` + `compose.prod.yaml`: optimized Next.js standalone production image.

## 1. Configure FastAPI address

Create `frontend/.env.production` (or export the variables in your shell):

```env
FASTAPI_BASE_URL=http://host.docker.internal:8000
FASTAPI_LOGIN_PATH=/api/users/login
FRONTEND_PORT=3000
```

Use `http://host.docker.internal:8000` when FastAPI runs on your Mac host and publishes port 8000.

If FastAPI is a service on the same Docker network, use its Compose service name, for example `http://api:8000`. Both containers must share a Docker network.

## 2. Build the production image

From the frontend directory:

```bash
docker compose -f compose.prod.yaml build --no-cache
```

Or build directly:

```bash
docker build -f Dockerfile.prod -t books-chat-ui:latest .
```

## 3. Start the production container

```bash
docker compose --env-file .env.production -f compose.prod.yaml up -d
```

If you do not use `.env.production`, export `FASTAPI_BASE_URL` and run:

```bash
docker compose -f compose.prod.yaml up -d
```

## 4. Inspect and verify

```bash
docker compose -f compose.prod.yaml ps
docker compose -f compose.prod.yaml logs -f books-chat-ui
```

Open `http://localhost:3000` and `http://localhost:3000/login`.

Check the session endpoint:

```bash
curl -i http://localhost:3000/api/auth/session
```

An unauthenticated response should be HTTP 200 with `{"authenticated":false}`.

## 5. Rebuild after code changes

```bash
docker compose -f compose.prod.yaml down
docker compose -f compose.prod.yaml build --no-cache
docker compose -f compose.prod.yaml up -d
```

Do not use `docker compose down -v`; this frontend does not need a persistent Docker volume.

## Notes

- The image uses Node 22 Alpine and Next.js standalone output.
- The JWT remains in an HTTP-only cookie; do not expose it through `NEXT_PUBLIC_*` variables.
- Docker build requires access to npm registry.
- The uploaded project did not contain `package-lock.json`. For reproducible builds, generate and commit one on a machine with npm registry access, then use `npm ci` in the dependency stage.

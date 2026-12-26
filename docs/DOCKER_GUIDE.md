# Docker guide

## One command

```bash
docker compose up --build          # add -d to run in the background
```

| Service | Image | Port on your machine | Role |
|---|---|---|---|
| `db` | `postgres:16-alpine` | not published | database, data in volume `db_data` |
| `api` | built from `backend/Dockerfile` (Ubuntu 24.04, Python 3.12, ffmpeg 6.1.1) | 8000 | FastAPI |
| `web` | built from `frontend/Dockerfile` (Node 22 build → nginx 1.27) | 3000 | site + `/api` proxy |

## What happens at start

1. `db` starts; its health check is `pg_isready`.
2. `api` waits for `db` to be healthy (`depends_on: condition: service_healthy`),
   then `backend/entrypoint.sh` runs, stopping on the first error:
   `python -m app.wait_for_db` → `alembic upgrade head` → `python -m app.seed`
   → `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
3. `api` is healthy when `curl /health` succeeds, which is only after the
   seed has finished.
4. `web` starts after `api` is healthy and serves the built site. nginx
   forwards `/api/...` to `http://api:8000/...` (prefix removed).

The seed is idempotent: a sample clip whose `kind` already exists is skipped,
and demo boxes are inserted only together with a newly created clip.
Restarting does not duplicate anything.

## Data

- `db_data`: PostgreSQL files. `media_data` (mounted at `/data` in `api`):
  original videos and extracted frames.
- `docker compose down` keeps both. `docker compose down -v` deletes them;
  the next start seeds again from the committed sample clips.

## Configuration

Every variable has a default in `docker-compose.yml`. To change one, copy
`.env.example` to `.env`:
`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `WEB_PORT`, `API_PORT`,
`SEED_DEMO_DATA`, `MAX_UPLOAD_MB`. The database password is a local default,
not a secret; the database port is not published to the host.

## Useful commands

```bash
docker compose ps                                   # health of the three services
docker compose logs -f api                          # migrations, seed, requests
docker compose exec api python -m pytest -q         # backend tests (creates and drops database framesure_test)
docker compose exec api python /srv/scripts/verify_frame_accuracy.py
docker compose cp api:/srv/reports/. reports/       # copy fresh reports to the host
docker compose exec api python /srv/scripts/generate_test_videos.py --out /tmp/clips   # regenerate test clips
docker compose exec db psql -U framesure -c "select id, kind, total_frames from videos"
docker compose down -v                              # start again from nothing
```

## If something goes wrong

| Symptom | Likely cause | What to do |
|---|---|---|
| `port is already allocated` | 3000 or 8000 in use | set `WEB_PORT` / `API_PORT` in `.env` |
| `api` keeps restarting | see `docker compose logs api`; the entrypoint stops at the failing step | fix and `docker compose up --build` |
| site loads, list shows "Cannot reach the server" | `api` not healthy yet or stopped | `docker compose ps`, then logs |
| build fails downloading packages | no internet during build | the build needs Docker Hub, Ubuntu, PyPI and npm |

## Verification status of this file

The Compose file passes `docker compose config`. The entrypoint sequence was
run natively against PostgreSQL 16 on a fresh database, twice (first start
and restart), from a copied directory layout matching the image
(`/srv/backend`, `/srv/sample_data`, `/srv/scripts`). The production
frontend bundle was tested behind Vite's preview proxy, which applies the
same `/api` rewrite as `nginx.conf`. **The images themselves were not built
and `docker compose up` was not executed on the build machine**, because it
had no access to Docker Hub. Run it once on a machine with Docker.

# friendly-fiesta

## Docker Compose delivery

Copy the environment example and start both services:

```sh
cp .env.example .env
docker compose up --build --detach
docker compose ps
```

The frontend is exposed on `http://localhost:8080` by default. The backend is
exposed on `http://localhost:8000`; override either port in `.env` with
`FRONTEND_PORT` or `BACKEND_PORT`.

Wait for backend readiness before using the application:

```sh
until docker compose exec backend python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready', timeout=2)"; do sleep 2; done
```

The named volume `cast-data` is mounted at `/data` and persists the SQLite
database at `/data/tasks.db` across container replacement. Use
`docker compose down` to stop the services while retaining that data. Remove
the development database with:

```sh
docker compose down --volumes
```

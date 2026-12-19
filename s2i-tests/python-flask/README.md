# python-flask

Minimal Python 3.14 Flask + Gunicorn web application used to verify the Python
S2I builder and runtime images.

## Endpoints

| Method | Path      | Response                                     |
|--------|-----------|----------------------------------------------|
| `GET`  | `/health` | `200` `{"status":"UP"}` (`application/json`) |
| `GET`  | `/`       | `200` `Hello from python-flask`              |

## Configuration

| Variable     | Default   | Description                         |
|--------------|-----------|-------------------------------------|
| `PORT`       | `8080`    | HTTP listening port                 |
| `APP_MODULE` | `app:app` | WSGI module passed to Gunicorn      |

## Build & Run

Requires Python 3.14.

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Run unit tests
.venv/bin/python -m unittest discover -v

# Run with Gunicorn and check health
.venv/bin/gunicorn --bind 0.0.0.0:8080 app:app &
curl http://localhost:8080/health
```

## S2I Test

`Dockerfile` performs a two-stage build (`localhost/python-builder:dev` ->
`localhost/python-runtime:dev`) with unit tests enabled by default (`RUN_TESTS=true`).
`test-config.mk` configures the health-check path (`/health`).

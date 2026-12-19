# python-flask-uv

Minimal Python 3.14 Flask + Gunicorn web application managed with **uv**
(`pyproject.toml` + `uv.lock`) used to verify `uv` support in the Python S2I
builder and runtime images.

## Endpoints

| Method | Path      | Response                                     |
|--------|-----------|----------------------------------------------|
| `GET`  | `/health` | `200` `{"status":"UP"}` (`application/json`) |
| `GET`  | `/`       | `200` `Hello from python-flask-uv`           |

## Configuration

| Variable     | Default   | Description                    |
|--------------|-----------|--------------------------------|
| `PORT`       | `8080`    | HTTP listening port            |
| `APP_MODULE` | `app:app` | WSGI module passed to Gunicorn |

## Build & Run

Requires Python 3.14 and `uv`.

```bash
# Sync dependencies (including dev group with pytest)
uv sync --frozen

# Run unit tests
uv run pytest

# Run with Gunicorn and check health
uv run gunicorn --bind '[::]:8080' app:app &
curl http://localhost:8080/health
```

## S2I Test

`Dockerfile` performs a two-stage build (`localhost/python-builder:dev` ->
`localhost/python-runtime:dev`) with `RUN_TESTS=true`. The builder detects
`uv.lock`, runs `pytest`, prunes dev dependencies with
`uv sync --frozen --no-dev --no-editable`, and copies `/opt/app-root/venv` and
`/opt/app-root/src` into `python-runtime`.

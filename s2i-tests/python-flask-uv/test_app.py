from app import app


def test_health() -> None:
    client = app.test_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.mimetype == "application/json"
    assert response.headers.get("Cache-Control") == "no-store"
    assert response.get_json() == {"status": "UP"}


def test_root() -> None:
    client = app.test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert response.get_data(as_text=True) == "Hello from python-flask-uv\n"


def test_unknown_path() -> None:
    client = app.test_client()
    response = client.get("/nope")
    assert response.status_code == 404

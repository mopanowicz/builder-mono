import os

from flask import Flask, Response, jsonify

app = Flask(__name__)


@app.get("/health")
def health() -> Response:
    response = jsonify({"status": "UP"})
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def index() -> Response:
    return Response("Hello from python-flask-uv\n", mimetype="text/plain; charset=utf-8")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port)

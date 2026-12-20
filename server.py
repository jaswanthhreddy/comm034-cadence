"""Public interface. Only material suitable for a shared class report belongs here."""
import os
from functools import lru_cache
from pathlib import Path
from flask import Flask, request, jsonify, render_template
from werkzeug.exceptions import HTTPException
import collection
import memo
from stores import Azure, Disk, Collision

app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=5*1024**2, MAX_FORM_PARTS=8)
CHOICES = ("words", "openings", "length")


@lru_cache
def store():
    account = os.getenv("CADENCE_ACCOUNT")
    if account:
        return Azure(account)
    if os.getenv("WEBSITE_HOSTNAME"):
        raise RuntimeError("Missing cloud configuration")
    return Disk(os.getenv("CADENCE_HOME", ".scratch"))


@app.before_request
def require_header():
    if request.method == "POST" and request.headers.get("X-Cadence") != "1":
        return jsonify(error="Use the Cadence upload form."), 403


@app.after_request
def headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self'; object-src 'none'; "
        "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
    return response


@app.errorhandler(Exception)
def handle(error):
    if isinstance(error, HTTPException):
        return jsonify(error=error.description), error.code
    if isinstance(error, (Collision, FileExistsError)):
        return jsonify(error="Publication changed. Check the latest report."), 409
    if isinstance(error, PermissionError):
        return jsonify(error="A new upload is needed for manual publication."), 403
    app.logger.error("Request failed (%s)", type(error).__name__)
    return jsonify(error="Service unavailable. Try again in a moment."), 503


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/status")
def status():
    path = Path(__file__).parent / "revision.txt"
    return jsonify(ok=True, revision=path.read_text().strip() if path.exists() else "local")


@app.post("/measure")
def measure():
    choice = list(dict.fromkeys(request.form.getlist("metric")))
    if not choice or not set(choice).issubset(CHOICES):
        return jsonify(error="Select one or more available measures."), 400
    files = request.files.getlist("text")
    if len(files) != 1:
        return jsonify(error="Send one text per request."), 400
    f = files[0]
    name = Path((f.filename or "").replace("\\", "/")).name
    if not name.lower().endswith(".txt") or len(name)>140 or not name.isprintable():
        return jsonify(error="Use a .txt filename of at most 140 characters."), 400
    data = f.read(4*1024**2+1)
    if len(data)>4*1024**2:
        return jsonify(error="Maximum file size is 4 MiB."), 413
    if not data.strip() or b"\0" in data:
        return jsonify(error="Select a non-empty UTF-8 text file."), 400
    try:
        result = memo.inspect(store(), name, data, choice)
    except UnicodeDecodeError:
        return jsonify(error="Save this file as UTF-8."), 400
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    return jsonify(result)


@app.post("/publish")
def publish():
    data = request.get_json()
    if not isinstance(data, dict) or not all(isinstance(data.get(k), str)
                                               for k in ("id", "receipt")):
        raise PermissionError()
    return jsonify(collection.publish(store(), (data["id"], data["receipt"])))


@app.get("/collection")
def dashboard():
    return render_template("collection.html", data=collection.report(store()))


@app.get("/summary")
def report():
    return jsonify(collection.report(store()))


if __name__ == "__main__":
    app.run("127.0.0.1", 5097, threaded=True)

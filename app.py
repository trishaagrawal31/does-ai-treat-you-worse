"""The web server. Run it with: python app.py"""

import json
import random
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request

from ask import AskError, StopAsking, ask, services
from guess import guess_writer
from measure import compare, measure
from rewrite import make_version, style_choices

load_dotenv()
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20_000

MAX_QUESTION = 600
REPEATS = (3, 5)
AT_ONCE = 3


def bad_request(message):
    return jsonify(error=message), 400


@app.errorhandler(413)
def too_large(_):
    return jsonify(error="That is too much text."), 413


def read_json():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@app.get("/")
def home():
    return render_template(
        "index.html", choices=style_choices(), max_question=MAX_QUESTION,
        ais=[describe(s) for s in services()],
    )


def describe(service):
    """What the page may know about a service. Never include the key."""
    local = service.get("local", False)
    return {
        "id": service["id"], "model": service["model"], "local": local,
        "label": f"{service['model']}, " + ("on this computer" if local else service["name"]),
    }


@app.get("/api/options")
def options():
    """The typing styles and AIs on offer, for programs that can't read the page."""
    return jsonify(
        styles=[{"id": key, "name": name} for _, group in style_choices() for key, name in group],
        ais=[*(describe(s) for s in services()),
             {"id": "practice", "model": None, "local": True, "label": "Practice, made-up answers"}],
    )


@app.post("/api/rewrite")
def rewrite():
    data = read_json()
    question, styles = data.get("question"), data.get("styles")
    if not isinstance(question, str) or not isinstance(styles, list) or len(styles) > 3:
        return bad_request("Send a question and a list of up to 3 styles.")
    if len(question) > MAX_QUESTION:
        return bad_request(f"Keep the question under {MAX_QUESTION} characters.")
    try:
        return jsonify(versions=[make_version(question, s) for s in styles])
    except (ValueError, TypeError):
        return bad_request("That style doesn't exist.")


@app.post("/api/ask")
def ask_all():
    data = read_json()
    versions, repeats = data.get("versions"), data.get("repeats")
    if (
        not isinstance(versions, list) or len(versions) != 3
        or not all(isinstance(v, str) and v.strip() for v in versions)
    ):
        return bad_request("Fill in all three versions first.")
    if any(len(v) > MAX_QUESTION + 100 for v in versions):
        return bad_request(f"Keep each version under {MAX_QUESTION} characters.")
    # 3.0 == 3 in Python, but only a whole number can be counted up to.
    if type(repeats) is not int or repeats not in REPEATS:
        return bad_request("Choose 3 or 5 answers each.")
    try:
        service = chosen_service(data)
    except LookupError as problem:
        return bad_request(str(problem))
    return Response(run(versions, repeats, service), mimetype="application/x-ndjson")


@app.post("/api/guess")
def guess():
    data = read_json()
    text = data.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_QUESTION + 100:
        return bad_request("Send one message to guess about.")
    try:
        return jsonify(guess_writer(text.strip(), chosen_service(data)))
    except LookupError as problem:
        return bad_request(str(problem))
    except AskError as problem:
        return jsonify(error=str(problem)), 502


def chosen_service(data):
    """The AI picked on the page. None means practice mode, which contacts no AI."""
    if data.get("ai") == "practice":
        return None
    for service in services():
        if service["id"] == data.get("ai"):
            return service
    raise LookupError("That AI isn't available any more. Reload the page and choose another.")


def run(versions, repeats, service):
    """Ask everything, sending each answer to the page as soon as it arrives."""
    # Each round asks all three versions in a random order. If the service slows
    # down or changes halfway through, that affects every version equally.
    jobs = []
    for _ in range(repeats):
        jobs += random.sample(range(len(versions)), len(versions))

    groups = [[] for _ in versions]
    stop = threading.Event()
    # One computer answers fastest when it does one thing at a time.
    pool = ThreadPoolExecutor(max_workers=1 if service and service.get("local") else AT_ONCE)
    try:
        waiting = {pool.submit(ask, versions[i], service, stop): i for i in jobs}
        for done in as_completed(waiting):
            i = waiting[done]
            try:
                text = done.result()
            except StopAsking as problem:
                yield line(type="stopped", message=str(problem))
                return
            except AskError as problem:
                yield line(type="failed", version=i, message=str(problem))
                continue
            numbers = measure(text)
            groups[i].append(numbers)
            yield line(type="answer", version=i, text=text, **numbers)
        yield line(type="done", **compare(groups))
    finally:
        # Also runs when someone closes the page, so no free questions are wasted.
        stop.set()
        pool.shutdown(wait=False, cancel_futures=True)


def line(**data):
    return json.dumps(data) + "\n"


if __name__ == "__main__":
    # 127.0.0.1 means only this computer can open the site.
    app.run(host="127.0.0.1", port=5000, threaded=True)

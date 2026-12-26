"""The web server. Run it with: python app.py"""

import json
import random
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request

from ask import AskError, StopAsking, ask, current_service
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


def read_json():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@app.get("/")
def home():
    service = current_service()
    return render_template(
        "index.html", choices=style_choices(), max_question=MAX_QUESTION,
        service=service and {"name": service["name"], "model": service["model"]},
    )


@app.post("/api/rewrite")
def rewrite():
    data = read_json()
    question, styles = data.get("question"), data.get("styles")
    if not isinstance(question, str) or not isinstance(styles, list) or len(styles) > 3:
        return bad_request("Send a question and a list of styles.")
    try:
        return jsonify(versions=[make_version(question[:MAX_QUESTION], s) for s in styles])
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
    if repeats not in REPEATS:
        return bad_request("Choose 3 or 5 answers each.")
    return Response(run(versions, repeats, chosen_service(data)), mimetype="application/x-ndjson")


@app.post("/api/guess")
def guess():
    data = read_json()
    text = data.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_QUESTION + 100:
        return bad_request("Send one message to guess about.")
    try:
        return jsonify(guess_writer(text.strip(), chosen_service(data)))
    except AskError as problem:
        return jsonify(error=str(problem)), 502


def chosen_service(data):
    """None means practice mode, which never contacts a real AI."""
    return None if data.get("practice") else current_service()


def run(versions, repeats, service):
    """Ask everything, sending each answer to the page as soon as it arrives."""
    # Each round asks all three versions in a random order. If the service slows
    # down or changes halfway through, that affects every version equally.
    jobs = []
    for _ in range(repeats):
        jobs += random.sample(range(len(versions)), len(versions))

    groups = [[] for _ in versions]
    stop = threading.Event()
    pool = ThreadPoolExecutor(max_workers=AT_ONCE)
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

from flask import Flask, request, jsonify, render_template_string, render_template, g, redirect, url_for, abort

from src.chat import requestAI

import requests
import json
import os

app = Flask(__name__)

log = ""

cookies = {
    "lang": {
        "name": "lang",
        "default": "ru",
        "support": ["ru"],
        "time": 10 * 60 * 60 * 24 * 365
    }
}

BASE = os.path.dirname(os.path.abspath(__file__))

files = json.load(open(os.path.join(BASE, "files.json"), "r", encoding="utf-8"))

prompts = {
    "base": open(os.path.join(BASE, "prompts", "base.txt"), "r", encoding="utf-8").read(),
    "request": open(os.path.join(BASE, "prompts", "request.txt"), "r", encoding="utf-8").read()
}

def write(*args):
    global log

    line = ' '.join([str(element) for element in args])
    log += f"{line}\n"

    print(line)


def load(name):
    dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")

    with open(os.path.join(dir, name), encoding="utf-8") as f:
        template = f.read()

    with open(os.path.join(dir, "base", "header.html"), encoding="utf-8") as f:
        template = template.replace("%HEADER%", f.read())

    with open(os.path.join(dir, "base", "footer.html"), encoding="utf-8") as f:
        template = template.replace("%FOOTER%", f.read())

    template = template.replace("$LANGUAGE$", "ru")

    return template


@app.route("/log")
def logger():
    global log

    text = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>СуперЗавуч</title>
        <link rel="stylesheet" href="{{ url_for('static', filename='css/log.css') }}">
    </head>
    <body>
        <style>
          pre {
            color: #FFFFFF;
          }
        </style>
        <pre>{{ log }}</pre>
    </body>
    </html>
    """

    return render_template_string(text, log=log)


@app.before_request
def force():
    if not request.is_secure and request.headers.get('X-Forwarded-Proto', 'http') != 'https':
        url = request.url.replace('http://', 'https://', 1)

        return redirect(url, code=301)


@app.route("/ru/")
@app.route("/ru/<path:path>")
def legacy(path: str = ""):
    path = path.strip("/")

    return redirect(f"/{path}/" if path else "/", code=301)


@app.route("/")
def main():
    return render_template_string(load("main.html"))


@app.route("/documentation/")
def documentation():
    return render_template_string(load("documentation.html"))


@app.route("/download/")
def download():
    return render_template_string(load("download.html"))


@app.route("/community/")
def community():
    return render_template_string(load("community.html"))


def question(message, history=None):
    history = history or []

    text = ""

    for element in history:
        text += element["role"] + ": " + element["content"]

    history = text + "\n" + message

    links = ""

    for i, file in enumerate(files):
        links += f"{file['name'].replace('X', str(i), 1)}\n"

    indexes = requestAI(prompts["request"].replace("%HISTORY%", history).replace("%MESSAGE%", message).replace("%LINKS%", links))

    assert indexes[0] == 0

    print(">", *list(map(int, indexes[1].split())))

    indexes = indexes[1]

    text = ""

    for index in list(map(int, indexes.split())):
        text += f"------------------------------ {files[index]['name'].replace('X', str(index), 1)} ------------------------------\n"

        if "value" not in files[index]:
            if files[index]["get"][0] == "file":
                files[index]["value"] = open(os.path.join(BASE, files[index]["get"][1]), "r", encoding="utf-8").read()

            if files[index]["get"][0] == "download":
                files[index]["value"] = requests.get(files[index]["get"][1]).text

        text += files[index]["value"] + "\n"

    responce = prompts["base"].replace("%HISTORY%", history).replace("%MESSAGE%", message).replace("%FILES%", text)

    return requestAI(responce)[1]


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}

    message = (data.get("message") or "").strip()
    history = data.get("history") or []

    if not isinstance(history, list):
        history = []

    history = [element for element in history if isinstance(element, dict) and element.get("role") in ("user", "assistant") and isinstance(element.get("content"), str)]

    try:
        reply = question(message, history)

    except Exception as e:
        return jsonify({"error": f"{e}"}), 500

    return jsonify({"reply": reply})


def start():
    write("-------------------- LOG --------------------")

    app.config["UPLOAD_FOLDER"] = "uploads"
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 ** 2

    app.run(host="0.0.0.0", debug=True, use_reloader=False)


if __name__ == "__main__":
    start()

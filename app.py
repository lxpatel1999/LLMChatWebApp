import os
import uuid
from collections import defaultdict
from flask import Flask, request, jsonify, render_template, make_response
import requests
import tiktoken

app = Flask(__name__)

AZURE_OPENAI_ENDPOINT   = os.getenv("AZURE_OPENAI_ENDPOINT", "").rstrip("/")
AZURE_OPENAI_API_KEY    = os.getenv("AZURE_OPENAI_API_KEY", "")
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21")

SYSTEM_PROMPT = os.getenv("SYSTEM_PROMPT", "You are a helpful assistant.")
MAX_HISTORY_TOKENS = int(os.getenv("MAX_HISTORY_TOKENS", "1500"))
MAX_RESPONSE_TOKENS = int(os.getenv("MAX_RESPONSE_TOKENS", "512"))

chat_store = defaultdict(list)


def approximate_count_tokens(messages):
    enc = tiktoken.get_encoding("cl100k_base")
    total = 0
    for m in messages:
        content = m.get("content", "") or ""
        total += len(enc.encode(content))
        total += 4
    total += 2
    return total


def trim_history_to_budget(messages, budget_tokens):
    if not messages:
        return messages
    system = messages[0] if messages[0].get("role") == "system" else None
    non_system = messages[1:] if system else messages[:]
    kept = [system] if system else []
    kept.extend(non_system)
    while approximate_count_tokens(kept) > budget_tokens and len(kept) > (1 if system else 0):
        if system:
            kept = [system] + kept[2:]
        else:
            kept = kept[1:]
    return kept


def azure_openai_chat(messages, temperature=0.2, max_response_tokens=512):
    url = f"{AZURE_OPENAI_ENDPOINT}/openai/deployments/{AZURE_OPENAI_DEPLOYMENT}/chat/completions"
    params = {"api-version": AZURE_OPENAI_API_VERSION}
    headers = {
        "Content-Type": "application/json",
        "api-key": AZURE_OPENAI_API_KEY,
    }
    payload = {
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_response_tokens,
    }
    resp = requests.post(url, params=params, headers=headers, json=payload, timeout=60)
    if resp.status_code >= 400:
        raise RuntimeError(f"Azure OpenAI error {resp.status_code}: {resp.text}")
    data = resp.json()
    return data["choices"][0]["message"]["content"]


def get_sid(resp=None):
    sid = request.cookies.get("sid")
    if not sid:
        sid = uuid.uuid4().hex
        if resp is None:
            resp = make_response()
        resp.set_cookie("sid", sid, httponly=True, samesite="Lax")
    return sid, resp


@app.route("/")
def index():
    resp = make_response(render_template("index.html"))
    sid, resp = get_sid(resp)
    if sid not in chat_store or not chat_store[sid]:
        chat_store[sid] = [{"role": "system", "content": SYSTEM_PROMPT}]
    return resp


@app.route("/chat", methods=["POST"])
def chat():
    if not (AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY and AZURE_OPENAI_DEPLOYMENT):
        return jsonify({"error": "Server missing Azure OpenAI configuration."}), 500

    sid = request.cookies.get("sid")
    if not sid:
        sid, _ = get_sid()

    user_message = (request.json or {}).get("message", "").strip()
    if not user_message:
        return jsonify({"error": "Empty message"}), 400

    history = chat_store[sid]
    history.append({"role": "user", "content": user_message})
    trimmed = trim_history_to_budget(history, MAX_HISTORY_TOKENS)

    if not trimmed or trimmed[0].get("role") != "system":
        trimmed = [{"role": "system", "content": SYSTEM_PROMPT}] + trimmed

    try:
        reply = azure_openai_chat(trimmed, temperature=0.2, max_response_tokens=MAX_RESPONSE_TOKENS)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    chat_store[sid] = trimmed + [{"role": "assistant", "content": reply}]

    return jsonify({"reply": reply})


@app.route("/reset", methods=["POST"])
def reset():
    sid = request.cookies.get("sid")
    if sid in chat_store:
        chat_store[sid] = [{"role": "system", "content": SYSTEM_PROMPT}]
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")), debug=True)

import os
import re
from urllib.parse import urljoin

import requests
from flask import Flask, Response, abort, request

app = Flask(__name__)

UPSTREAM_BASE_URL = os.getenv(
    "UPSTREAM_BASE_URL",
    "https://MazingService.eu.pythonanywhere.com",
).rstrip("/")
REQUEST_TIMEOUT = (8, 35)
MAX_RESPONSE_BYTES = 8 * 1024 * 1024

HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
    "content-encoding",
}

session = requests.Session()


def upstream_headers():
    """Forward client headers needed by Happ/Karing and device identification."""
    blocked = {"host", "content-length", "connection", "accept-encoding"}
    return {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in blocked
    }


def copy_response_headers(source):
    """Keep subscription metadata headers; remove transport-specific headers."""
    result = {}
    for key, value in source.headers.items():
        if key.lower() not in HOP_BY_HOP_HEADERS:
            result[key] = value
    return result


def proxy_subscription(token):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", token):
        abort(404)

    target = f"{UPSTREAM_BASE_URL}/sub/{token}"
    if request.query_string:
        target = f"{target}?{request.query_string.decode('latin-1')}"

    try:
        upstream = session.get(
            target,
            headers=upstream_headers(),
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
            stream=True,
        )
        body = upstream.raw.read(MAX_RESPONSE_BYTES + 1, decode_content=True)
        if len(body) > MAX_RESPONSE_BYTES:
            upstream.close()
            return Response("Upstream response is too large", status=502)

        response = Response(
            body,
            status=upstream.status_code,
            headers=copy_response_headers(upstream),
        )
        upstream.close()
        return response
    except requests.RequestException:
        app.logger.exception("Subscription upstream request failed")
        return Response(
            "Subscription service is temporarily unavailable",
            status=502,
            content_type="text/plain; charset=utf-8",
            headers={"Cache-Control": "no-store"},
        )


@app.get("/")
def home():
    return Response(
        """<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#0e1116">
  <title>MazingVPN · Mirror</title>
  <style>
    :root{color-scheme:dark;--bg:#0e1116;--panel:#161b22;--line:#27313b;--accent:#4fd1c5;--muted:#9aa8b5}
    *{box-sizing:border-box}body{margin:0;min-height:100vh;background:radial-gradient(ellipse at 50% 0%,#18302f 0,transparent 42%),var(--bg);color:#f3f6f8;font:16px/1.6 Manrope,Inter,system-ui,sans-serif;display:grid;place-items:center;padding:24px}
    main{width:min(100%,520px);padding:34px;border:1px solid var(--line);border-radius:24px;background:rgba(22,27,34,.94);box-shadow:0 24px 80px #0006}
    .mark{display:inline-flex;align-items:center;gap:9px;color:var(--accent);font-weight:800;letter-spacing:.12em;font-size:12px}
    .dot{width:9px;height:9px;border-radius:50%;background:var(--accent);box-shadow:0 0 16px var(--accent)}
    h1{font-size:clamp(28px,7vw,40px);line-height:1.12;margin:24px 0 12px;letter-spacing:-.04em}
    p{color:var(--muted);margin:0}.status{display:flex;align-items:center;gap:10px;margin-top:28px;padding:14px 16px;border:1px solid var(--line);border-radius:14px;background:#10151b;font-size:14px}
    .status strong{color:var(--accent);font-weight:650}.note{font-size:13px;margin-top:18px}
  </style>
</head>
<body><main>
  <div class="mark"><span class="dot"></span> MAZINGVPN · MIRROR</div>
  <h1>Зеркало сервиса</h1>
  <p>Используйте прежнюю ссылку подписки, заменив только домен на адрес этого зеркала. Токен менять не нужно.</p>
  <div class="status"><span class="dot"></span><strong>Зеркало запущено</strong></div>
  <p class="note">Если подписка не обновляется, проверьте доступность основного сервера. Зеркало передаёт запросы в основную систему и не хранит клиентские базы.</p>
</main></body></html>""",
        content_type="text/html; charset=utf-8",
    )


@app.get("/health")
def health():
    return Response("OK", status=200, content_type="text/plain; charset=utf-8")


@app.route("/sub/<token>", methods=["GET"])
def subscription(token):
    return proxy_subscription(token)


@app.errorhandler(502)
def bad_gateway(error):
    return error


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)

#!/usr/bin/env python3
"""Ally web server — serves the pages in web/ and the live status API.

Settings come from dashboard.json (host, port, url, title).
Run:  python3 web.py
Then open the url from dashboard.json (default http://127.0.0.1:8000).

Pages:
    /            web/_web.html        landing
    /features    web/features.html    feature overview
    /commands    web/commands.html    command reference
    /dashboard   web/dashboard.html   live overview + commands
    /servers     web/servers.html     server list
    /api/status  status.json          live bot stats (written by main.py)
    /api/config  dashboard.json       hosting target (host, port, url, title)
"""

import json
import os
import sys
import time

# Re-exec with the project's virtual environment so `python3 web.py` just works.
_VENV_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".venv")
_VENV_PY = os.path.join(_VENV_DIR, "bin", "python")
if os.path.exists(_VENV_PY) and os.path.abspath(sys.prefix) != os.path.abspath(_VENV_DIR):
    os.execv(_VENV_PY, [_VENV_PY, os.path.abspath(__file__), *sys.argv[1:]])

from aiohttp import web

BASE = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(BASE, "web")
CONFIG_FILE = os.path.join(BASE, "dashboard.json")

DEFAULT_CONFIG = {"host": "127.0.0.1", "port": 8000, "url": "http://127.0.0.1:8000", "title": "Ally Dashboard"}


def load_config() -> dict:
    config = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            config.update({k: v for k, v in data.items() if v is not None})
    except (OSError, ValueError):
        pass
    if os.getenv("PORT"):
        config["port"] = int(os.getenv("PORT"))
    config["port"] = int(config["port"])
    return config


CONFIG = load_config()
HOST = CONFIG["host"]
PORT = CONFIG["port"]
PUBLIC_URL = CONFIG["url"]


def _read_web(filename: str) -> str:
    with open(os.path.join(WEB_DIR, filename), encoding="utf-8") as f:
        return f.read()


def _page(filename: str, content_type: str = "text/html"):
    async def handler(_request: web.Request) -> web.Response:
        body = _read_web(filename)
        if content_type == "text/html":
            body = body.replace("{{TITLE}}", str(CONFIG.get("title", "Ally"))).replace("{{URL}}", str(PUBLIC_URL))
        return web.Response(text=body, content_type=content_type, headers={"Cache-Control": "no-store"})

    return handler


async def api_status(_request: web.Request) -> web.Response:
    try:
        with open(os.path.join(BASE, "status.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {"online": False}
    # The bot rewrites status.json every 10s; treat older data as offline.
    if data.get("online") and time.time() - data.get("updated", 0) > 35:
        data["online"] = False
    return web.json_response(data, headers={"Cache-Control": "no-store"})


async def api_config(_request: web.Request) -> web.Response:
    return web.json_response(CONFIG, headers={"Cache-Control": "no-store"})


async def not_found(request: web.Request) -> web.Response:
    if request.path.startswith("/api/"):
        return web.json_response({"error": "not found"}, status=404, headers={"Cache-Control": "no-store"})
    return web.Response(text=_read_web("404.html"), status=404, content_type="text/html", headers={"Cache-Control": "no-store"})


def build_app() -> web.Application:
    app = web.Application()
    index = _page("_web.html")
    dashboard = _page("dashboard.html")
    servers = _page("servers.html")
    features = _page("features.html")
    commands = _page("commands.html")

    app.router.add_get("/", index)
    app.router.add_get("/_web.html", index)
    app.router.add_get("/index.html", index)
    app.router.add_get("/features", features)
    app.router.add_get("/features.html", features)
    app.router.add_get("/commands", commands)
    app.router.add_get("/commands.html", commands)
    app.router.add_get("/dashboard", dashboard)
    app.router.add_get("/dashboard.html", dashboard)
    app.router.add_get("/servers", servers)
    app.router.add_get("/servers.html", servers)
    app.router.add_get("/404.html", _page("404.html"))

    assets = {
        "/glass.css": ("glass.css", "text/css"),
        "/_web.js": ("_web.js", "application/javascript"),
        "/home.js": ("home.js", "application/javascript"),
        "/dashboard.js": ("dashboard.js", "application/javascript"),
        "/servers.js": ("servers.js", "application/javascript"),
        "/commands.js": ("commands.js", "application/javascript"),
        "/favicon.svg": ("favicon.svg", "image/svg+xml"),
        "/logo.svg": ("logo.svg", "image/svg+xml"),
        "/manifest.json": ("manifest.json", "application/json"),
        "/robots.txt": ("robots.txt", "text/plain"),
    }
    for route, (filename, content_type) in assets.items():
        app.router.add_get(route, _page(filename, content_type))

    app.router.add_get("/api/status", api_status)
    app.router.add_get("/api/config", api_config)
    app.router.add_route("*", "/{tail:.*}", not_found)
    return app


APP = build_app()


def main() -> None:
    print(f"Ally dashboard running at {PUBLIC_URL} (bound to {HOST}:{PORT})", flush=True)
    web.run_app(APP, host=HOST, port=PORT, print=None, access_log=None)


if __name__ == "__main__":
    main()

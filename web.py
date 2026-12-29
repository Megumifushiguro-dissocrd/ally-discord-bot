#!/usr/bin/env python3
"""Ally web server — serves the pages in web/ and the live status API.

Run:  python3 web.py   (or PORT=9000 python3 web.py)
Then open http://127.0.0.1:8000 on the phone.

Pages:
    /            web/_web.html        landing
    /dashboard   web/dashboard.html   live overview + commands
    /servers     web/servers.html     server list
    /_web.js     web/_web.js          shared js + styles
    /api/status  status.json          live bot stats (written by main.py)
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
PORT = int(os.getenv("PORT", "8000"))


def _page(filename: str, content_type: str = "text/html"):
    async def handler(_request: web.Request) -> web.Response:
        with open(os.path.join(WEB_DIR, filename), encoding="utf-8") as f:
            return web.Response(text=f.read(), content_type=content_type, headers={"Cache-Control": "no-store"})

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


def main() -> None:
    app = web.Application()
    index = _page("_web.html")
    dashboard = _page("dashboard.html")
    servers = _page("servers.html")
    app.router.add_get("/", index)
    app.router.add_get("/_web.html", index)
    app.router.add_get("/dashboard", dashboard)
    app.router.add_get("/dashboard.html", dashboard)
    app.router.add_get("/servers", servers)
    app.router.add_get("/servers.html", servers)
    app.router.add_get("/_web.js", _page("_web.js", "application/javascript"))
    app.router.add_get("/api/status", api_status)
    print(f"Ally dashboard running at http://127.0.0.1:{PORT}", flush=True)
    web.run_app(app, host="127.0.0.1", port=PORT, print=None)


if __name__ == "__main__":
    main()

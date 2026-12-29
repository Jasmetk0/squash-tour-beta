"""Serve only the local client build in the dedicated, explicit Gen II process."""
from pathlib import Path
import re

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles


def _allowed(request: Request, host: str, origin: str):
    headers = request.headers
    if headers.getlist("host") != [host]:
        return False
    if headers.getlist("sec-fetch-site") not in ([], ["none"], ["same-origin"]):
        return False
    if headers.getlist("origin") not in ([], [origin]):
        return False
    if request.method in ("GET", "HEAD"):
        return True
    if request.method != "POST" or headers.getlist("origin") != [origin]:
        return False
    if headers.getlist("content-type") != ["application/json"]:
        return False
    values = headers.getlist("x-gen2-snapshot")
    return len(values) == 1 and re.fullmatch(r"[a-f0-9]{64}", values[0]) is not None


def mount_web(app, run, branch, port, *, ranking_only=False):
    if not 1024 <= port <= 65535 or run in (".", "..") or branch in (".", ".."):
        raise ValueError("Use an explicit local port and scoped Run/Branch")
    dist = Path(__file__).resolve().parents[3] / "web" / "dist"
    index, assets = dist / "index.html", dist / "assets"
    if any(p.is_symlink() for p in (dist, index, assets)) or not index.is_file() or not assets.is_dir():
        raise ValueError("Build the trusted local web client before starting --web")
    host = f"127.0.0.1:{port}"
    origin = f"http://127.0.0.1:{port}"
    mode = "ranking" if ranking_only else "active"
    page = f"/admin/runs/{run}/tour/editions"

    @app.middleware("http")
    async def restrict_local_admin(request: Request, call_next):
        if not _allowed(request, host, origin):
            return Response(status_code=403)
        if ranking_only and request.method == "POST":
            prefix = f"/admin/runs/{run}/branches/{branch}/calendar-tour/"
            if request.url.path not in {prefix + op for op in ("preview", "execute", "save", "ranking-policy/impact")}:
                return Response(status_code=403)
        response = await call_next(request)
        response.headers.update({
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
        })
        return response

    @app.get("/internal-gen2/history-status", include_in_schema=False)
    async def history_status():
        # One process, one scoped reader and no other Branches on this host.
        return {"busy": False if ranking_only else app.state.active_read.lock.locked()}

    @app.get(page, include_in_schema=False)
    async def admin_page(request: Request):
        if request.query_params.getlist("gen2") != [mode] or request.query_params.getlist("branch") != [branch]:
            raise HTTPException(404)
        return FileResponse(index, media_type="text/html")

    app.mount("/assets", StaticFiles(directory=assets), name="local-admin-assets")
    print(f"Gen II Admin {origin}{page}?gen2={mode}&branch={branch}", flush=True)

"""Copperline on http://127.0.0.1:8118 (loopback only): upload a .kicad_pcb, get a design review and a corrected copy."""

import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
from copperline import board, checks, fix  # noqa: E402

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
app.mount("/static", StaticFiles(directory="static"))


@app.middleware("http")
async def guard(request: Request, call_next):
    h = request.headers
    if h.get("sec-fetch-site") in {"cross-site", "same-site"} or (
        "origin" in h and h["origin"] != "http://" + h["host"]
    ):
        return PlainTextResponse("Only same-origin requests are accepted.", 403)
    r = await call_next(request)
    r.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'"
    )
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Referrer-Policy"] = "no-referrer"
    return r


class Req(BaseModel):
    pcb: str = ""
    sample: bool = False
    fab: str = "JLCPCB"
    oz: float = 1.0
    amps: float = 1.0


def text(r):
    t = (ROOT / "samples" / "sensor-node.kicad_pcb").read_text() if r.sample else r.pcb
    if len(t) > 30_000_000:
        raise HTTPException(413, "File too large")
    return t


@app.get("/", response_class=HTMLResponse)
def index():
    return (ROOT / "pages" / "index.html").read_text(encoding="utf-8")


@app.post("/api/review")
def review(r: Req):
    if r.fab not in checks.FABS:
        raise HTTPException(400, "Unknown fab")
    try:
        b = board.load(text(r))
    except Exception as e:
        raise HTTPException(400, f"Could not read the board: {str(e)[:150]}") from e
    return {
        "board": {k: b[k] for k in ("tracks", "vias", "outline", "footprints", "bbox")},
        "stats": checks.stats(b),
        "fab": r.fab,
        "rules": checks.FABS[r.fab],
        "issues": checks.review(b, r.fab, r.oz, r.amps),
        "fabs": list(checks.FABS),
    }


@app.post("/api/fix")
def do_fix(r: Req):
    t = text(r)
    b = board.load(t)
    nt, ch = fix.apply(t, b["nets"], r.fab, r.oz, r.amps)
    after = checks.review(board.load(nt), r.fab, r.oz, r.amps)
    return {
        "pcb": nt,
        "changes": ch,
        "before": len(checks.review(b, r.fab, r.oz, r.amps)),
        "after": len(after),
        "remaining": after,
    }


if __name__ == "__main__":
    print("Copperline → http://127.0.0.1:8118")
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=int(os.environ.get("COPPERLINE_PORT", "8118")),
        log_level="warning",
    )

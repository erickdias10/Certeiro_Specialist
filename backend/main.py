"""Certeiro · DIAS (Dados · IA · Segurança) — API do preparatório SCS-C03.

Serve o front (index.html, PWA e assets) e guarda o progresso de estudo no Postgres,
protegido pelo código de sincronização (variável de ambiente SYNC_SECRET).
Apenas HTTP request/response: compatível com Render e com AWS App Runner.

Autor: Erick Dias Pessoa <ds.erickdias@gmail.com>
"""

from __future__ import annotations

import hashlib
import hmac
import mimetypes
import os
import threading
import time
from pathlib import Path
from typing import Any

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg.types.json import Jsonb
from starlette.concurrency import run_in_threadpool

mimetypes.add_type("application/manifest+json", ".webmanifest")

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
SECRET = os.environ.get("SYNC_SECRET", "")
DB_URL = os.environ.get("DATABASE_URL", "")
MAX_BODY = 8 * 1024 * 1024
VERSION = "1.3.0"

app = FastAPI(
    title="Certeiro · DIAS",
    description="Preparatório para a AWS Certified Security – Specialty (SCS-C03). DIAS · Dados · IA · Segurança.",
    version=VERSION,
    contact={"name": "Erick Dias Pessoa", "email": "ds.erickdias@gmail.com", "url": "https://github.com/erickdias10"},
    docs_url=None,
    redoc_url=None,
)

# ---------------------------------------------------------------- banco
# Tabela própria (certeiro_kv): o banco pode ser compartilhado com outros apps.
_db = {"ready": False, "created": None}
_db_lock = threading.Lock()


def _connect() -> psycopg.Connection:
    return psycopg.connect(DB_URL, connect_timeout=8)


def init_db() -> None:
    if not DB_URL:
        return
    with _db_lock:
        if _db["ready"]:
            return
        try:
            with _connect() as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS certeiro_kv ("
                    " k text PRIMARY KEY, v jsonb NOT NULL, updated_at timestamptz NOT NULL DEFAULT now())"
                )
                conn.execute(
                    "INSERT INTO certeiro_kv (k, v) VALUES ('meta', jsonb_build_object('createdAt', now()))"
                    " ON CONFLICT (k) DO NOTHING"
                )
                row = conn.execute("SELECT v->>'createdAt' FROM certeiro_kv WHERE k = 'meta'").fetchone()
                _db.update(ready=True, created=row[0] if row else None)
        except Exception as exc:  # banco expirado, sem rede etc.
            _db["ready"] = False
            print(f"Banco indisponível: {exc}", flush=True)


# ---------------------------------------------------------------- autenticação
def _sha(value: str) -> bytes:
    return hashlib.sha256(value.encode("utf-8")).digest()


_SECRET_HASH = _sha(SECRET)
_fails: dict[str, dict[str, float]] = {}


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "")) or "?"


def _auth(request: Request) -> str:
    ip = _client_ip(request)
    now = time.time()
    entry = _fails.get(ip)
    if entry and entry["until"] > now:
        return "blocked"
    header = request.headers.get("authorization", "")
    token = header[7:] if header.startswith("Bearer ") else ""
    if len(SECRET) >= 12 and token and hmac.compare_digest(_sha(token), _SECRET_HASH):
        _fails.pop(ip, None)
        return "ok"
    count = (0 if not entry or (entry["until"] and entry["until"] <= now) else entry["n"]) + 1
    _fails[ip] = {"n": count, "until": now + 15 * 60 if count >= 10 else 0}
    return "no"


# ---------------------------------------------------------------- mesclagem (mesma regra do app)
def merge(old: dict[str, Any] | None, new: dict[str, Any]) -> dict[str, Any]:
    if not old:
        return new
    out = {**old, **new}
    p = dict(old.get("p") or {})
    for k, v in (new.get("p") or {}).items():
        cur = p.get(k)
        if not cur or (v.get("t") or 0) >= (cur.get("t") or 0):
            p[k] = v
    out["p"] = p
    seen = {h.get("at") for h in old.get("hist") or []}
    hist = list(old.get("hist") or []) + [h for h in new.get("hist") or [] if h.get("at") not in seen]
    out["hist"] = sorted(hist, key=lambda h: h.get("at") or 0)[-400:]
    les = dict(old.get("les") or {})
    for k, v in (new.get("les") or {}).items():
        cur = les.get(k)
        if not cur or (v.get("n") or 0) >= (cur.get("n") or 0):
            les[k] = v
    out["les"] = les
    xd = dict((old.get("xp") or {}).get("d") or {})
    for k, v in ((new.get("xp") or {}).get("d") or {}).items():
        xd[k] = max(xd.get(k, 0), v)
    out["xp"] = {"d": xd, "tot": max((old.get("xp") or {}).get("tot", 0), (new.get("xp") or {}).get("tot", 0))}
    labs = dict(old.get("labs") or {})
    for k, v in (new.get("labs") or {}).items():
        cur = labs.get(k)
        if not cur or not cur.get("done") or v.get("done"):
            labs[k] = v
    out["labs"] = labs
    out["notes"] = {**(old.get("notes") or {}), **(new.get("notes") or {})}
    maps = dict(old.get("maps") or {})
    for k, v in (new.get("maps") or {}).items():
        cur = maps.get(k)
        if not cur or (v.get("n") or 0) > (cur.get("n") or 0) or ((v.get("n") or 0) == (cur.get("n") or 0) and (v.get("t") or 0) > (cur.get("t") or 0)):
            maps[k] = v
    out["maps"] = maps
    if old.get("place") and new.get("place") and (old["place"].get("at") or 0) > (new["place"].get("at") or 0):
        out["place"] = old["place"]
    out["t"] = int(time.time() * 1000)
    return out


def _read_progress() -> dict[str, Any]:
    with _connect() as conn:
        row = conn.execute("SELECT v, updated_at FROM certeiro_kv WHERE k = 'progress_scs'").fetchone()
    return {"data": row[0], "updatedAt": row[1].isoformat()} if row else {"data": None}


def _write_progress(incoming: dict[str, Any]) -> None:
    with _connect() as conn:
        with conn.transaction():
            row = conn.execute("SELECT v FROM certeiro_kv WHERE k = 'progress_scs' FOR UPDATE").fetchone()
            merged = merge(row[0] if row else None, incoming)
            conn.execute(
                "INSERT INTO certeiro_kv (k, v, updated_at) VALUES ('progress_scs', %s, now())"
                " ON CONFLICT (k) DO UPDATE SET v = EXCLUDED.v, updated_at = now()",
                (Jsonb(merged),),
            )


# ---------------------------------------------------------------- rotas
NO_STORE = {"Cache-Control": "no-store"}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    path = request.url.path
    if path in ("/", "/index.html", "/sw.js", "/manifest.webmanifest"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/info")
def api_info() -> dict[str, str]:
    return {
        "service": "certeiro",
        "brand": "DIAS · Dados · IA · Segurança",
        "author": "Erick Dias Pessoa",
        "version": VERSION,
        "message": "Preparatório SCS-C03: front estático + API de progresso na mesma imagem.",
    }


@app.get("/api/health")
def api_health():
    if not _db["ready"]:
        init_db()
    return JSONResponse(
        {"app": "certeiro", "db": _db["ready"], "dbCreated": _db["created"], "dbExpires": os.environ.get("DB_EXPIRES_AT") or None, "sync": len(SECRET) >= 12},
        headers=NO_STORE,
    )


async def _guard(request: Request) -> JSONResponse | None:
    status = _auth(request)
    if status == "blocked":
        return JSONResponse({"error": "muitas tentativas; espere 15 minutos"}, status_code=429)
    if status != "ok":
        return JSONResponse({"error": "código inválido"}, status_code=401)
    if not _db["ready"]:
        await run_in_threadpool(init_db)
    if not _db["ready"]:
        return JSONResponse({"error": "banco indisponível"}, status_code=503)
    return None


@app.get("/api/progress")
async def get_progress(request: Request):
    denied = await _guard(request)
    if denied:
        return denied
    return JSONResponse(await run_in_threadpool(_read_progress), headers=NO_STORE)


@app.put("/api/progress")
async def put_progress(request: Request):
    denied = await _guard(request)
    if denied:
        return denied
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "corpo grande demais"}, status_code=413)
    body = await request.body()
    if len(body) > MAX_BODY:
        return JSONResponse({"error": "corpo grande demais"}, status_code=413)
    try:
        import json

        incoming = json.loads(body)
    except ValueError:
        return JSONResponse({"error": "corpo inválido"}, status_code=400)
    if not isinstance(incoming, dict):
        return JSONResponse({"error": "corpo inválido"}, status_code=400)
    await run_in_threadpool(_write_progress, incoming)
    return {"ok": True}


@app.on_event("startup")
def _startup() -> None:
    init_db()
    print(
        f"Certeiro {VERSION} · banco: {'ok' if _db['ready'] else 'indisponível'}"
        f" · sync: {'ativo' if len(SECRET) >= 12 else 'SYNC_SECRET ausente ou curto'}",
        flush=True,
    )


app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")

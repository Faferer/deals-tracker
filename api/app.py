from __future__ import annotations

import os
import re
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from fastapi import BackgroundTasks, Cookie, Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

DB_PATH = os.getenv("DEALS_DB", "/data/deals.db")
API_KEY = os.getenv("DEALS_API_KEY", "")
NTFY_URL = os.getenv("NTFY_URL", "")
SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def normalize_ts(value: str | None) -> str:
    if not value:
        return utcnow()
    text = value.strip().replace("T", " ")
    if text.endswith("Z"):
        text = text[:-1]
    text = re.sub(r"[+-]\d{2}:\d{2}$", "", text)
    return text[:19]


def detect_source(url: str) -> str:
    host = urlparse(url).netloc.lower()
    mapping = (
        ("ozon.ru", "ozon"),
        ("wildberries.ru", "wildberries"),
        ("market.yandex.ru", "yandex"),
        ("avito.ru", "avito"),
        ("aliexpress.ru", "aliexpress"),
        ("dns-shop.ru", "dns"),
        ("kns.ru", "kns"),
        ("citilink.ru", "citilink"),
        ("compday.ru", "compday"),
    )
    for needle, name in mapping:
        if needle in host:
            return name
    return host or "unknown"


@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = sqlite3.connect(DB_PATH, timeout=15)
    try:
        conn.executescript(schema)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(agent_status)")}
        if "action_url" not in columns:
            conn.execute("ALTER TABLE agent_status ADD COLUMN action_url TEXT")
        if "check_requested_at" not in columns:
            conn.execute("ALTER TABLE agent_status ADD COLUMN check_requested_at TEXT")
        conn.execute(
            "INSERT OR IGNORE INTO agent_status (id, state, last_seen) VALUES (1, 'idle', ?)",
            (utcnow(),),
        )
        conn.commit()
    finally:
        conn.close()


def require_key(
    x_api_key: str | None = Header(default=None),
    deals_key: str | None = Cookie(default=None),
) -> None:
    supplied = x_api_key or deals_key
    if API_KEY and supplied != API_KEY:
        raise HTTPException(status_code=401, detail="invalid api key")


def send_ntfy(title: str, body: str) -> None:
    if not NTFY_URL:
        return
    try:
        httpx.post(
            NTFY_URL,
            content=body.encode("utf-8"),
            headers={
                "Title": title,
                "Tags": "moneybag",
                "Priority": "default",
                "Content-Type": "text/plain; charset=utf-8",
            },
            timeout=8,
        )
    except Exception as exc:  # notification must never break ingestion
        print(f"ntfy failed: {exc}", flush=True)


class ProductIn(BaseModel):
    url: str = Field(min_length=8, max_length=2000)
    name: str | None = Field(default=None, max_length=300)
    source: str | None = Field(default=None, max_length=50)
    target_price: int | None = Field(default=None, ge=0, le=100_000_000)
    check_interval_minutes: int = Field(default=240, ge=15, le=10_080)


class ProductPatch(BaseModel):
    url: str | None = Field(default=None, min_length=8, max_length=2000)
    name: str | None = Field(default=None, max_length=300)
    target_price: int | None = Field(default=None, ge=0, le=100_000_000)
    check_interval_minutes: int | None = Field(default=None, ge=15, le=10_080)
    active: bool | None = None


class PriceIn(BaseModel):
    product_id: int
    price: int = Field(gt=0, le=100_000_000)
    currency: str = Field(default="RUB", max_length=8)
    seller: str | None = Field(default=None, max_length=300)
    url: str | None = Field(default=None, max_length=2000)
    captured_at: str | None = None
    raw: str | None = Field(default=None, max_length=20_000)


class AgentStatusIn(BaseModel):
    state: str = Field(pattern="^(idle|working|error)$")
    current_product: str | None = Field(default=None, max_length=300)
    message: str | None = Field(default=None, max_length=2000)
    action_url: str | None = Field(default=None, max_length=2000)


class RunFinishIn(BaseModel):
    checked: int = Field(default=0, ge=0)
    errors: int = Field(default=0, ge=0)
    message: str | None = Field(default=None, max_length=4000)
    status: str = Field(default="finished", pattern="^(finished|failed)$")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Deals Tracker API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root() -> dict[str, Any]:
    return {"service": "deals-api", "docs": "/docs", "health": "/healthz"}


@app.get("/healthz")
def healthz() -> dict[str, Any]:
    with db() as conn:
        products = conn.execute("SELECT COUNT(*) FROM products WHERE active=1").fetchone()[0]
        prices = conn.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
    return {"ok": True, "products": products, "prices": prices, "time": utcnow()}


@app.post("/api/products", dependencies=[Depends(require_key)])
def create_product(body: ProductIn) -> dict[str, Any]:
    url = body.url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(status_code=422, detail="url must be http(s)")

    source = body.source or detect_source(url)
    fallback_name = f"{source}: {parsed.path.rstrip('/').split('/')[-1] or parsed.netloc}"
    now = utcnow()

    with db() as conn:
        existing = conn.execute("SELECT * FROM products WHERE url=?", (url,)).fetchone()
        if existing:
            name = body.name or existing["name"]
            interval = (
                body.check_interval_minutes
                if "check_interval_minutes" in body.model_fields_set
                else existing["check_interval_minutes"]
            )
            conn.execute(
                """UPDATE products
                   SET name=?, target_price=COALESCE(?, target_price),
                       check_interval_minutes=?, active=1
                   WHERE id=?""",
                (
                    name,
                    body.target_price,
                    interval,
                    existing["id"],
                ),
            )
            row = conn.execute("SELECT * FROM products WHERE id=?", (existing["id"],)).fetchone()
            return {"ok": True, "created": False, "product": dict(row)}

        cur = conn.execute(
            """INSERT INTO products
               (name, url, source, target_price, check_interval_minutes, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                body.name or fallback_name,
                url,
                source,
                body.target_price,
                body.check_interval_minutes,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM products WHERE id=?", (cur.lastrowid,)).fetchone()
        return {"ok": True, "created": True, "product": dict(row)}


@app.get("/api/products")
def list_products(include_inactive: bool = Query(default=False)) -> list[dict[str, Any]]:
    with db() as conn:
        where = "" if include_inactive else "WHERE p.active=1"
        rows = conn.execute(
            f"""SELECT p.*,
                      (SELECT price FROM prices WHERE product_id=p.id
                       ORDER BY captured_at DESC, id DESC LIMIT 1) AS last_price,
                      (SELECT captured_at FROM prices WHERE product_id=p.id
                       ORDER BY captured_at DESC, id DESC LIMIT 1) AS last_price_at,
                      (SELECT MIN(price) FROM prices WHERE product_id=p.id
                       AND captured_at >= datetime('now','-90 days')) AS min_90d
               FROM products p
               {where}
               ORDER BY p.active DESC, p.id DESC"""
        ).fetchall()
        return [dict(row) for row in rows]


@app.get("/api/products/{product_id}")
def get_product(product_id: int) -> dict[str, Any]:
    with db() as conn:
        row = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="product not found")
        return dict(row)


@app.patch("/api/products/{product_id}", dependencies=[Depends(require_key)])
def patch_product(product_id: int, body: ProductPatch) -> dict[str, Any]:
    fields: list[str] = []
    values: list[Any] = []

    if "url" in body.model_fields_set:
        if not body.url:
            raise HTTPException(status_code=422, detail="url cannot be empty")
        parsed = urlparse(body.url.strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise HTTPException(status_code=422, detail="url must be http(s)")
        fields.append("url=?")
        values.append(body.url.strip())

    if "name" in body.model_fields_set:
        if not body.name or not body.name.strip():
            raise HTTPException(status_code=422, detail="name cannot be empty")
        fields.append("name=?")
        values.append(body.name.strip())

    if "target_price" in body.model_fields_set:
        fields.append("target_price=?")
        values.append(body.target_price)

    if "check_interval_minutes" in body.model_fields_set:
        if body.check_interval_minutes is None:
            raise HTTPException(status_code=422, detail="check_interval_minutes cannot be empty")
        fields.append("check_interval_minutes=?")
        values.append(body.check_interval_minutes)

    if "active" in body.model_fields_set:
        if body.active is None:
            raise HTTPException(status_code=422, detail="active cannot be empty")
        fields.append("active=?")
        values.append(1 if body.active else 0)

    if not fields:
        raise HTTPException(status_code=422, detail="nothing to update")

    values.append(product_id)
    with db() as conn:
        try:
            conn.execute(f"UPDATE products SET {', '.join(fields)} WHERE id=?", values)
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="another product already uses this url")
        row = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="product not found")
        return {"ok": True, "product": dict(row)}


@app.delete("/api/products/{product_id}", dependencies=[Depends(require_key)])
def delete_product(product_id: int) -> dict[str, Any]:
    with db() as conn:
        row = conn.execute("SELECT id FROM products WHERE id=?", (product_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="product not found")
        conn.execute("UPDATE products SET active=0 WHERE id=?", (product_id,))
        return {"ok": True, "deleted": True, "hard": False}


@app.post("/api/products/{product_id}/check-now", dependencies=[Depends(require_key)])
def check_now(product_id: int) -> dict[str, Any]:
    with db() as conn:
        row = conn.execute("SELECT id FROM products WHERE id=?", (product_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="product not found")
        conn.execute("UPDATE products SET last_checked_at=NULL WHERE id=?", (product_id,))
        conn.execute(
            "UPDATE agent_status SET check_requested_at=? WHERE id=1",
            (utcnow(),),
        )
        return {"ok": True, "requested": True}


@app.post("/api/check-request", dependencies=[Depends(require_key)])
def check_request() -> dict[str, Any]:
    now = utcnow()
    with db() as conn:
        conn.execute("UPDATE agent_status SET check_requested_at=? WHERE id=1", (now,))
        return {"ok": True, "requested_at": now}


@app.post("/api/check-request/ack", dependencies=[Depends(require_key)])
def check_request_ack() -> dict[str, Any]:
    with db() as conn:
        conn.execute("UPDATE agent_status SET check_requested_at=NULL WHERE id=1")
        return {"ok": True}


@app.get("/api/due", dependencies=[Depends(require_key)])
def due(limit: int = Query(default=10, ge=1, le=100)) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute(
            """SELECT id, name, url, source, target_price, last_checked_at, check_interval_minutes
               FROM products
               WHERE active=1
                 AND (last_checked_at IS NULL
                      OR datetime(last_checked_at, '+' || check_interval_minutes || ' minutes')
                         <= datetime('now'))
               ORDER BY COALESCE(last_checked_at, '1970-01-01 00:00:00') ASC
               LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


@app.post("/api/prices", dependencies=[Depends(require_key)])
def add_price(body: PriceIn, background: BackgroundTasks) -> dict[str, Any]:
    captured_at = normalize_ts(body.captured_at)
    with db() as conn:
        product = conn.execute("SELECT * FROM products WHERE id=?", (body.product_id,)).fetchone()
        if not product:
            raise HTTPException(status_code=404, detail="product not found")

        cur = conn.execute(
            """INSERT INTO prices (product_id, price, currency, seller, url, captured_at, raw)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                body.product_id,
                body.price,
                body.currency,
                body.seller,
                body.url,
                captured_at,
                body.raw,
            ),
        )
        conn.execute(
            "UPDATE products SET last_checked_at=? WHERE id=?",
            (captured_at, body.product_id),
        )

        alert = False
        target = product["target_price"]
        if target is not None and body.price <= target:
            recent = conn.execute(
                """SELECT 1 FROM alerts
                   WHERE product_id=? AND sent_at >= datetime('now','-1 day')
                   LIMIT 1""",
                (body.product_id,),
            ).fetchone()
            if not recent:
                conn.execute(
                    "INSERT INTO alerts (product_id, price, kind, sent_at) VALUES (?, ?, 'target', ?)",
                    (body.product_id, body.price, captured_at),
                )
                alert = True
                background.add_task(
                    send_ntfy,
                    "Deals price alert",
                    f"{product['name']}: {body.price} RUB (target {target})",
                )

        return {"ok": True, "price_id": cur.lastrowid, "alert": alert}


@app.get("/api/history/{product_id}")
def history(product_id: int, days: int = Query(default=90, ge=1, le=365)) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute(
            """SELECT price, currency, seller, url, captured_at
               FROM prices
               WHERE product_id=? AND captured_at >= datetime('now', ?)
               ORDER BY captured_at ASC, id ASC""",
            (product_id, f"-{days} days"),
        ).fetchall()
        return [dict(row) for row in rows]


@app.post("/api/agent/status", dependencies=[Depends(require_key)])
def agent_status(body: AgentStatusIn) -> dict[str, Any]:
    now = utcnow()
    with db() as conn:
        conn.execute(
            """INSERT INTO agent_status
               (id, state, current_product, message, action_url, last_seen)
               VALUES (1, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET
                   state=excluded.state,
                   current_product=excluded.current_product,
                   message=excluded.message,
                   action_url=excluded.action_url,
                   last_seen=excluded.last_seen""",
            (body.state, body.current_product, body.message, body.action_url, now),
        )
        return {"ok": True, "time": now}


@app.get("/api/status")
def status() -> dict[str, Any]:
    with db() as conn:
        agent = conn.execute("SELECT * FROM agent_status WHERE id=1").fetchone()
        last_run = conn.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 1").fetchone()
        counts = conn.execute(
            """SELECT
                 (SELECT COUNT(*) FROM products WHERE active=1) AS products,
                 (SELECT COUNT(*) FROM prices WHERE captured_at >= date('now')) AS today_prices,
                 (SELECT COUNT(*) FROM prices WHERE captured_at >= datetime('now','-1 day')) AS day_prices,
                 (SELECT COUNT(*) FROM products WHERE active=1 AND
                    (last_checked_at IS NULL OR datetime(last_checked_at,
                     '+' || check_interval_minutes || ' minutes') <= datetime('now'))) AS due,
                 (SELECT MIN(datetime(COALESCE(last_checked_at, created_at),
                     '+' || check_interval_minutes || ' minutes'))
                  FROM products WHERE active=1) AS next_due"""
        ).fetchone()
        return {
            "agent": dict(agent) if agent else None,
            "last_run": dict(last_run) if last_run else None,
            "counts": dict(counts),
            "time": utcnow(),
        }


@app.post("/api/runs/start", dependencies=[Depends(require_key)])
def run_start() -> dict[str, Any]:
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO runs (started_at, status) VALUES (?, 'running')",
            (utcnow(),),
        )
        return {"ok": True, "run_id": cur.lastrowid}


@app.post("/api/runs/{run_id}/finish", dependencies=[Depends(require_key)])
def run_finish(run_id: int, body: RunFinishIn) -> dict[str, Any]:
    with db() as conn:
        conn.execute(
            """UPDATE runs
               SET finished_at=?, status=?, checked=?, errors=?, message=?
               WHERE id=?""",
            (utcnow(), body.status, body.checked, body.errors, body.message, run_id),
        )
        return {"ok": True}


STYLE = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; background: #0b0b14; color: #e9e9f2;
       font-family: "Segoe UI", system-ui, sans-serif; }
main { max-width: 1180px; margin: 0 auto; padding: 28px 20px 60px; }
a { color: #34d399; text-decoration: none; }
a:hover { text-decoration: underline; }
h1 { font-size: 24px; margin: 0 0 6px; }
h2 { font-size: 18px; margin: 0 0 10px; }
.muted { color: #8a8aa0; font-size: 13px; }
.card { background: #14141f; border: 1px solid #292938;
        border-radius: 12px; padding: 16px; margin: 16px 0; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th, td { text-align: left; padding: 9px 8px; border-bottom: 1px solid #292938;
         vertical-align: top; }
th { color: #8a8aa0; font-weight: 500; white-space: nowrap; }
.big { font-size: 26px; font-weight: 600; }
.badge { display: inline-block; padding: 2px 8px; border-radius: 999px;
         background: #1b1b29; color: #e9e9f2; font-size: 12px; }
.badge.warn { background: #3a2a12; color: #f0c674; }
.badge.ok { background: #123326; color: #34d399; }
.grid { display: flex; gap: 24px; flex-wrap: wrap; }
.grid > div { min-width: 160px; }
.topline, .row-between { display: flex; align-items: center; justify-content: space-between;
                         gap: 16px; flex-wrap: wrap; }
.actions { display: flex; gap: 8px; flex-wrap: wrap; }
button, .btn { display: inline-flex; align-items: center; justify-content: center;
       background: #1b1b29; color: #e9e9f2; border: 1px solid #292938;
       border-radius: 7px; padding: 7px 11px; font: inherit; font-size: 13px;
       cursor: pointer; white-space: nowrap; }
button:hover { border-color: #34d399; }
button.primary { background: #34d399; border-color: #34d399; color: #0b0b14; font-weight: 600; }
button.danger { background: #3a1417; border-color: #5c1f24; color: #ff7b72; }
button.small { padding: 4px 8px; font-size: 12px; }
button:disabled { opacity: .5; cursor: default; }
input, select { background: #0b0b14; color: #e9e9f2; border: 1px solid #292938;
                border-radius: 7px; padding: 8px 10px; font: inherit; font-size: 14px;
                width: 100%; }
input:focus, select:focus { outline: none; border-color: #34d399; }
label { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: #8a8aa0; }
.grid-form { display: grid; grid-template-columns: minmax(260px, 2fr) minmax(170px, 1fr)
             minmax(120px, .6fr) minmax(140px, .7fr) auto; gap: 12px; align-items: end; }
.grid-form button { height: 38px; }
.check { flex-direction: row; align-items: center; gap: 8px; color: #e9e9f2;
         font-size: 13px; white-space: nowrap; }
.check input { width: auto; accent-color: #34d399; }
.status-card { display: flex; gap: 14px; align-items: flex-start; }
.dot { width: 11px; height: 11px; border-radius: 50%; background: #8a8aa0;
       margin-top: 6px; flex: 0 0 auto; }
.dot.working { background: #d29922; }
.dot.error { background: #f85149; }
.dot.idle { background: #34d399; }
.status-card.error { border-color: #5c1f24; background: #1c1215; }
.status-card.working { border-color: #5c4318; }
.table-wrap { overflow-x: auto; }
.sub { color: #8a8aa0; font-size: 11px; margin-top: 3px; }
.actions-cell { white-space: nowrap; }
.actions-cell button { margin: 1px 2px 1px 0; }
.hidden { display: none !important; }
.modal { position: fixed; inset: 0; background: rgba(1,4,9,.75); display: flex;
         align-items: center; justify-content: center; padding: 20px; z-index: 50; }
.modal-card { width: min(520px, 100%); margin: 0; display: flex;
              flex-direction: column; gap: 12px; }
.modal-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px; }
.toast-wrap { position: fixed; right: 18px; bottom: 18px; display: flex;
              flex-direction: column; gap: 8px; z-index: 60; max-width: 360px; }
.toast { background: #14141f; border: 1px solid #292938; border-left: 4px solid #34d399;
         border-radius: 8px; padding: 11px 14px; font-size: 13px;
         box-shadow: 0 8px 24px rgba(0,0,0,.35); }
.toast.error { border-left-color: #f85149; }
.toast.ok { border-left-color: #34d399; }
.empty { text-align: center; color: #8a8aa0; padding: 24px 8px; }
@media (max-width: 900px) {
  .grid-form { grid-template-columns: 1fr 1fr; }
  .grid-form button { width: 100%; }
}
@media (max-width: 620px) {
  .grid-form { grid-template-columns: 1fr; }
  main { padding: 18px 12px 40px; }
}
"""


def fmt_price(value: float | int) -> str:
    return f"{int(round(value)):,}".replace(",", " ") + " ₽"


def render_page(title: str, body: str) -> HTMLResponse:
    html = f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%230b0b14'/%3E%3Cpath d='M14 42l11-11 8 6 17-19' fill='none' stroke='%2334d399' stroke-width='5' stroke-linecap='round' stroke-linejoin='round'/%3E%3Ccircle cx='50' cy='18' r='4.5' fill='%2334d399'/%3E%3C/svg%3E">
<title>{escape(title)}</title>
<style>{STYLE}</style>
</head>
<body><main>{body}</main></body>
</html>"""
    return HTMLResponse(content=html)


DASHBOARD_BODY = """
<div class="topline">
  <div>
    <h1>Deals tracker</h1>
    <div class="muted">Локальная история цен. Проверки выполняет Windows-фетчер через Chrome.</div>
  </div>
  <div class="actions">
    <span id="keyState" class="badge">ключ не задан</span>
    <button type="button" id="keyBtn">API-ключ</button>
    <button type="button" id="refreshBtn">Обновить</button>
  </div>
</div>

<div id="statusCard" class="card status-card hidden">
  <span id="stateDot" class="dot"></span>
  <div>
    <strong id="stateLabel">—</strong>
    <div id="stateMessage" class="muted"></div>
    <div id="statusMeta" class="muted"></div>
  </div>
</div>

<div class="card">
  <div class="row-between">
    <h2>Добавить товар</h2>
    <span class="muted">Ссылка на карточку Ozon, WB, Яндекс Маркета, Авито или магазина</span>
  </div>
  <form id="addForm" class="grid-form">
    <label>Ссылка
      <input name="url" type="url" required placeholder="https://...">
    </label>
    <label>Название
      <input name="name" maxlength="300" placeholder="необязательно">
    </label>
    <label>Цель, ₽
      <input name="target_price" type="number" min="0" step="1" placeholder="необязательно">
    </label>
    <label>Интервал, мин
      <input name="check_interval_minutes" type="number" min="15" max="10080"
             step="15" value="240" required>
    </label>
    <button type="submit" class="primary">Добавить</button>
  </form>
  <div class="muted" style="margin-top:10px">15 минут — минимум, 10080 минут — неделя.
    Если ссылка уже есть, настройки обновятся, история сохранится.</div>
</div>

<div class="card">
  <div class="row-between">
    <h2>Товары <span id="productCount" class="badge">0</span></h2>
    <label class="check"><input type="checkbox" id="hiddenToggle"> показывать скрытые</label>
  </div>
  <div class="table-wrap">
    <table>
      <thead><tr>
        <th>Товар</th><th>Площадка</th><th>Сейчас</th><th>Мин. 90 дней</th>
        <th>Цель</th><th>Интервал</th><th>Проверен</th><th></th>
      </tr></thead>
      <tbody id="productsBody"></tbody>
    </table>
  </div>
</div>

<div class="muted">
  <a href="/docs">API</a> · <a href="/healthz">health</a> ·
  <span id="hiddenCount"></span>
</div>

<div id="editModal" class="modal hidden" role="dialog" aria-modal="true" aria-labelledby="editTitle">
  <form id="editForm" class="card modal-card">
    <h2 id="editTitle">Редактировать товар</h2>
    <input type="hidden" name="id">
    <label>Название <input name="name" maxlength="300" required></label>
    <label>Ссылка <input name="url" type="url" required></label>
    <label>Цель, ₽ <input name="target_price" type="number" min="0" step="1"
                         placeholder="пусто — без цели"></label>
    <label>Интервал, мин <input name="check_interval_minutes" type="number"
                                min="15" max="10080" step="15" required></label>
    <label class="check"><input name="active" type="checkbox"> активен (участвует в проверках)</label>
    <div class="modal-actions">
      <button type="button" id="cancelEditBtn">Отмена</button>
      <button type="submit" class="primary">Сохранить</button>
    </div>
  </form>
</div>

<div id="keyModal" class="modal hidden" role="dialog" aria-modal="true" aria-labelledby="keyTitle">
  <form id="keyForm" class="card modal-card">
    <h2 id="keyTitle">API-ключ</h2>
    <div class="muted">Ключ хранится только в этом браузере (localStorage) и уходит в заголовке
      X-API-Key. Он нужен для добавления, изменения и удаления товаров.</div>
    <label>Ключ <input id="keyInput" type="password" autocomplete="off"
                       placeholder="ключ сохранён — введи новый, чтобы заменить"></label>
    <div class="modal-actions">
      <button type="button" id="clearKeyBtn" class="danger">Удалить ключ</button>
      <button type="button" id="cancelKeyBtn">Отмена</button>
      <button type="submit" class="primary">Сохранить</button>
    </div>
  </form>
</div>

<div id="toasts" class="toast-wrap"></div>
"""

DASHBOARD_JS = """
<script>
const KEY_STORAGE = "deals_api_key";
let apiKey = localStorage.getItem(KEY_STORAGE) || "";
let products = [];
let showHidden = false;

const $ = (selector) => document.querySelector(selector);
const tbody = $("#productsBody");
const editModal = $("#editModal");
const keyModal = $("#keyModal");
const editForm = $("#editForm");
const keyState = $("#keyState");

function esc(value) {
  return String(value == null ? "" : value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[char]));
}

function fmtPrice(value) {
  if (value == null || value === "") return "—";
  return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 }).format(value) + " ₽";
}

function parseUtc(value) {
  if (!value) return null;
  const parsed = new Date(String(value).replace(" ", "T") + "Z");
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

function fmtTime(value) {
  const parsed = parseUtc(value);
  if (!parsed) return "—";
  return parsed.toLocaleString("ru-RU", {
    day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"
  });
}

function fmtInterval(minutes) {
  const value = Number(minutes) || 240;
  if (value % 1440 === 0) return (value / 1440) + " дн";
  if (value % 60 === 0) return (value / 60) + " ч";
  return value + " мин";
}

function isDue(product) {
  if (!product.active) return false;
  if (!product.last_checked_at) return true;
  const last = parseUtc(product.last_checked_at);
  if (!last) return true;
  return last.getTime() + Number(product.check_interval_minutes || 240) * 60000 <= Date.now();
}

function toast(message, kind) {
  const node = document.createElement("div");
  node.className = "toast " + (kind || "");
  node.textContent = message;
  $("#toasts").appendChild(node);
  setTimeout(() => node.remove(), 7000);
}

async function api(path, options) {
  const opts = Object.assign({}, options || {});
  opts.headers = Object.assign({}, opts.headers || {});
  if (opts.body) opts.headers["Content-Type"] = "application/json";
  if (apiKey) opts.headers["X-API-Key"] = apiKey;
  const response = await fetch(path, opts);
  const text = await response.text();
  let data = null;
  if (text) {
    try { data = JSON.parse(text); } catch { data = text; }
  }
  if (!response.ok) {
    let detail = data && data.detail ? data.detail : data;
    if (Array.isArray(detail)) detail = detail.map((item) => item.msg || item).join("; ");
    if (typeof detail !== "string") detail = "HTTP " + response.status;
    throw new Error(detail);
  }
  return data;
}

function requireKey() {
  if (apiKey) return true;
  openKeyModal();
  toast("Сначала сохрани API-ключ — без него нельзя менять товары.", "error");
  return false;
}

function updateKeyState() {
  keyState.textContent = apiKey ? "ключ сохранён" : "ключ не задан";
  keyState.className = "badge " + (apiKey ? "ok" : "warn");
}

function renderStatus(status) {
  const card = $("#statusCard");
  const agent = status.agent || {};
  const state = agent.state || "idle";
  const message = agent.message || "";
  let label = { working: "РАБОТАЕТ", error: "ОШИБКА", idle: "ПРОСТОЙ" }[state] || "ПРОСТОЙ";
  if (/CHROME_CLOSED|браузер закрыт|Target closed|has been closed/i.test(message)) {
    label = "БРАУЗЕР ЗАКРЫТ";
  }

  card.classList.remove("hidden", "error", "working");
  if (state === "error") card.classList.add("error");
  if (state === "working") card.classList.add("working");
  $("#stateDot").className = "dot " + state;
  $("#stateLabel").textContent = label;

  if (message) {
    $("#stateMessage").textContent = message;
  } else if (state === "working" && agent.current_product) {
    $("#stateMessage").textContent = "Проверяю: " + agent.current_product;
  } else {
    $("#stateMessage").textContent = "Фетчер ждёт следующую проверку.";
  }

  const meta = [];
  const run = status.last_run;
  if (run) {
    meta.push("последний прогон: " + fmtTime(run.started_at)
      + " · проверено " + run.checked + " · ошибок " + run.errors);
  }
  if (status.counts) {
    meta.push("товаров " + status.counts.products
      + " · к проверке " + status.counts.due
      + " · цен сегодня " + status.counts.today_prices);
  }
  if (agent.check_requested_at) meta.push("запрошена внеочередная проверка");
  $("#statusMeta").textContent = meta.join(" · ");
}

function actionButtons(product) {
  const id = product.id;
  const edit = `<button type="button" class="small" data-action="edit" data-id="${id}">Изменить</button>`;
  if (!product.active) {
    return `<button type="button" class="small" data-action="restore" data-id="${id}">Вернуть</button>${edit}`;
  }
  return `<button type="button" class="small" data-action="check" data-id="${id}">Проверить</button>`
    + edit
    + `<button type="button" class="small danger" data-action="delete" data-id="${id}">Удалить</button>`;
}

function productRow(product) {
  const due = isDue(product);
  const status = product.active
    ? (due ? '<span class="badge warn">пора</span>' : '<span class="badge ok">ок</span>')
    : '<span class="badge">скрыт</span>';
  return `<tr data-id="${product.id}">
    <td>
      <a href="/product/${product.id}">${esc(product.name)}</a> ${status}
      <div class="sub"><a href="${esc(product.url)}" target="_blank" rel="noreferrer">${esc(product.url)}</a></div>
    </td>
    <td><span class="badge">${esc(product.source)}</span></td>
    <td>${fmtPrice(product.last_price)}</td>
    <td>${fmtPrice(product.min_90d)}</td>
    <td>${product.target_price == null ? "—" : fmtPrice(product.target_price)}</td>
    <td>${fmtInterval(product.check_interval_minutes)}</td>
    <td>${fmtTime(product.last_price_at || product.last_checked_at)}</td>
    <td class="actions-cell">${actionButtons(product)}</td>
  </tr>`;
}

function renderProducts() {
  const hiddenCount = products.filter((product) => !product.active).length;
  const visible = products.filter((product) => showHidden || product.active);
  $("#productCount").textContent = visible.length;
  $("#hiddenCount").textContent = hiddenCount
    ? "скрытых товаров: " + hiddenCount + " (включи переключатель, чтобы вернуть)"
    : "скрытых товаров нет";
  tbody.innerHTML = visible.length
    ? visible.map(productRow).join("")
    : '<tr><td colspan="8" class="empty">Пока нет товаров. Добавь ссылку в форме выше.</td></tr>';
}

async function load(showToasts) {
  try {
    const results = await Promise.all([
      api("/api/status"),
      api("/api/products?include_inactive=1"),
    ]);
    renderStatus(results[0]);
    products = results[1] || [];
    renderProducts();
  } catch (error) {
    if (showToasts !== false) toast("Не удалось загрузить данные: " + error.message, "error");
    $("#stateLabel").textContent = "СЕРВЕР НЕДОСТУПЕН";
    $("#statusCard").classList.remove("hidden");
    $("#statusCard").classList.add("error");
    $("#stateMessage").textContent = "Проверь, что deals-api запущен и доступен по этому адресу.";
  }
}

function openEdit(product) {
  if (!product) return;
  editForm.elements.id.value = product.id;
  editForm.elements.name.value = product.name || "";
  editForm.elements.url.value = product.url || "";
  editForm.elements.target_price.value = product.target_price == null ? "" : product.target_price;
  editForm.elements.check_interval_minutes.value = product.check_interval_minutes || 240;
  editForm.elements.active.checked = Boolean(product.active);
  editModal.classList.remove("hidden");
  editForm.elements.name.focus();
}

function openKeyModal() {
  $("#keyInput").value = "";
  keyModal.classList.remove("hidden");
  $("#keyInput").focus();
}

$("#addForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!requireKey()) return;
  const form = event.currentTarget;
  const data = new FormData(form);
  const body = {
    url: String(data.get("url") || "").trim(),
    check_interval_minutes: Number(data.get("check_interval_minutes")) || 240,
  };
  const name = String(data.get("name") || "").trim();
  const target = String(data.get("target_price") || "").trim();
  if (name) body.name = name;
  if (target !== "") body.target_price = Number(target);
  if (!body.url) return;

  try {
    const result = await api("/api/products", {
      method: "POST",
      body: JSON.stringify(body),
    });
    toast(result.created ? "Товар добавлен." : "Товар уже был — настройки обновлены.", "ok");
    form.reset();
    form.elements.check_interval_minutes.value = 240;
    await load(false);
  } catch (error) {
    toast("Не удалось добавить: " + error.message, "error");
  }
});

tbody.addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  if (!requireKey()) return;
  const id = Number(button.dataset.id);
  const product = products.find((item) => item.id === id);
  if (!product) return;
  const action = button.dataset.action;

  try {
    if (action === "edit") {
      openEdit(product);
      return;
    }
    if (action === "delete") {
      if (!confirm("Удалить «" + product.name + "»? Товар скроется, история цен сохранится — его можно вернуть.")) return;
      await api("/api/products/" + id, { method: "DELETE" });
      toast("Товар удалён. История сохранена.", "ok");
    } else if (action === "restore") {
      await api("/api/products/" + id, {
        method: "PATCH",
        body: JSON.stringify({ active: true }),
      });
      toast("Товар возвращён.", "ok");
    } else if (action === "check") {
      await api("/api/products/" + id + "/check-now", { method: "POST" });
      toast("Проверка запрошена. Фетчер запустится в течение 5 минут или сразу из окна статуса.", "ok");
    }
    await load(false);
  } catch (error) {
    toast("Ошибка: " + error.message, "error");
    load(false);
  }
});

$("#editForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!requireKey()) return;
  const data = new FormData(editForm);
  const id = Number(data.get("id"));
  const target = String(data.get("target_price") || "").trim();
  const body = {
    name: String(data.get("name") || "").trim(),
    url: String(data.get("url") || "").trim(),
    target_price: target === "" ? null : Number(target),
    check_interval_minutes: Number(data.get("check_interval_minutes")),
    active: Boolean(editForm.elements.active.checked),
  };
  try {
    await api("/api/products/" + id, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
    editModal.classList.add("hidden");
    toast("Изменения сохранены.", "ok");
    await load(false);
  } catch (error) {
    toast("Не удалось сохранить: " + error.message, "error");
  }
});

$("#keyForm").addEventListener("submit", (event) => {
  event.preventDefault();
  const value = $("#keyInput").value.trim();
  if (value) {
    apiKey = value;
    localStorage.setItem(KEY_STORAGE, apiKey);
    toast("API-ключ сохранён в этом браузере.", "ok");
  } else {
    toast("Ключ не введён.", "error");
    return;
  }
  keyModal.classList.add("hidden");
  updateKeyState();
});

$("#clearKeyBtn").addEventListener("click", () => {
  apiKey = "";
  localStorage.removeItem(KEY_STORAGE);
  $("#keyInput").value = "";
  keyModal.classList.add("hidden");
  updateKeyState();
  toast("Ключ удалён из браузера.", "ok");
});

$("#keyBtn").addEventListener("click", openKeyModal);
$("#cancelKeyBtn").addEventListener("click", () => keyModal.classList.add("hidden"));
$("#cancelEditBtn").addEventListener("click", () => editModal.classList.add("hidden"));
$("#refreshBtn").addEventListener("click", () => load(true));
$("#hiddenToggle").addEventListener("change", (event) => {
  showHidden = event.target.checked;
  renderProducts();
});

[editModal, keyModal].forEach((modal) => {
  modal.addEventListener("click", (event) => {
    if (event.target === modal) modal.classList.add("hidden");
  });
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    editModal.classList.add("hidden");
    keyModal.classList.add("hidden");
  }
});

updateKeyState();
load(true);
setInterval(() => load(false), 10000);
</script>
"""


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard() -> HTMLResponse:
    return render_page("Deals tracker", DASHBOARD_BODY + DASHBOARD_JS)


@app.get("/product/{product_id}", response_class=HTMLResponse)
def product_page(product_id: int) -> HTMLResponse:
    with db() as conn:
        product = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if not product:
            raise HTTPException(status_code=404, detail="product not found")
        prices = conn.execute(
            """SELECT price, seller, url, captured_at
               FROM prices
               WHERE product_id=?
               ORDER BY captured_at ASC, id ASC""",
            (product_id,),
        ).fetchall()

    values = [row["price"] for row in prices]
    if len(values) >= 2:
        width, height, pad_x, pad_y = 900, 320, 68, 36
        plot_w, plot_h = width - pad_x - 24, height - 2 * pad_y
        low, high = min(values), max(values)
        if low == high:
            high = low + 1
        coords = []
        for index, row in enumerate(prices):
            x = pad_x + plot_w * index / (len(prices) - 1)
            y = height - pad_y - (row["price"] - low) / (high - low) * plot_h
            coords.append((x, y))
        points = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)

        grid = []
        for step in range(5):
            y = pad_y + plot_h * step / 4
            value = high - (high - low) * step / 4
            grid.append(
                f'<line x1="{pad_x}" y1="{y:.1f}" x2="{width - 24}" y2="{y:.1f}" stroke="#292938"/>'
            )
            grid.append(
                f'<text x="8" y="{y + 4:.1f}" fill="#8a8aa0" font-size="11">{fmt_price(value)}</text>'
            )
        circles = "".join(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#34d399"/>'
            for x, y in coords
        )
        graph = f"""<svg viewBox="0 0 {width} {height}" width="100%" role="img">
{''.join(grid)}
<polyline points="{points}" fill="none" stroke="#34d399" stroke-width="2.5"/>
{circles}
</svg>"""
    else:
        graph = '<div class="muted">Пока одна точка — график появится после второй проверки.</div>'

    last = values[-1] if values else None
    table_rows = []
    for row in reversed(prices[-25:]):
        table_rows.append(
            f"<tr><td>{escape(row['captured_at'])}</td>"
            f"<td>{fmt_price(row['price'])}</td>"
            f"<td>{escape(row['seller'] or '—')}</td></tr>"
        )

    body = f"""
<div class="muted"><a href="/dashboard">← все товары</a></div>
<h1>{escape(product['name'])}</h1>
<div class="muted">
  <span class="badge">{escape(product['source'])}</span>
  · <a href="{escape(product['url'])}" target="_blank" rel="noreferrer">открыть карточку</a>
</div>

<div class="card">
  <div class="grid">
    <div><div class="muted">Сейчас</div><div class="big">{fmt_price(last) if last else '—'}</div></div>
    <div><div class="muted">Минимум</div><div class="big">{fmt_price(min(values)) if values else '—'}</div></div>
    <div><div class="muted">Максимум</div><div class="big">{fmt_price(max(values)) if values else '—'}</div></div>
    <div><div class="muted">Точек</div><div class="big">{len(values)}</div></div>
    <div><div class="muted">Цель</div><div class="big">{fmt_price(product['target_price']) if product['target_price'] is not None else '—'}</div></div>
    <div><div class="muted">Интервал</div><div class="big">{product['check_interval_minutes']} мин</div></div>
  </div>
</div>

<div class="card">
  <h2>История цены</h2>
  {graph}
</div>

<div class="card">
  <h2>Последние проверки</h2>
  <table>
    <thead><tr><th>Время (UTC)</th><th>Цена</th><th>Продавец</th></tr></thead>
    <tbody>{''.join(table_rows) if table_rows else '<tr><td colspan="3" class="muted">Пока нет данных</td></tr>'}</tbody>
  </table>
</div>
"""
    return render_page(product["name"], body)

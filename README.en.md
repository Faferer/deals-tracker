<p align="center">
  <img src="assets/readme-banner.png" alt="Deals Tracker: local price tracker" width="100%">
</p>

<p align="center">
  <a href="README.md">Русский</a> · <strong>English</strong> · <a href="docs/INSTALL.md">Install (RU)</a> · <a href="docs/ARCHITECTURE.md">Architecture</a> · <a href="AGENTS.md">AGENTS.md</a> · <a href="llms.txt">llms.txt</a> · <a href="https://github.com/Faferer/deals-tracker/issues">Issues</a> · <a href="https://boosty.to/faferer">Boosty</a>
</p>

<p align="center">
  <a href="https://github.com/Faferer/deals-tracker/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Faferer/deals-tracker/ci.yml?branch=main&style=flat-square&label=tests&labelColor=080d0b&color=16a34a" alt="CI Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0d1612?style=flat-square&labelColor=080d0b" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Python%20%2B%20Node-FastAPI%20%2F%20MCP-0d1612?style=flat-square&labelColor=080d0b" alt="Stack">
</p>

Self-hosted price tracker for a personal list of product URLs. A FastAPI + SQLite server stores items and price history, a Windows fetcher drives a dedicated Chrome profile over CDP to read visible prices (Ozon, Wildberries, Yandex Market, Avito, AliExpress, DNS, KNS, Citilink, Compday), and an MCP server exposes tools to AI agents.

> [!IMPORTANT]
> Designed for a **local network**. Do not expose port `8096` to the public internet. `config.json` and `.env` contain the API key and are git-ignored.

<table>
  <tr>
    <td width="54%" align="center">
      <img src="assets/dashboard.png" alt="Deals Tracker Dashboard">
    </td>
    <td width="46%" align="center">
      <img src="assets/graph.png" alt="Deals Tracker Price Graph">
    </td>
  </tr>
</table>

## Features

Pasting a product link auto-detects the store. You can edit product names, URLs, target prices (clearing stores `null`), active flags, and check intervals (15 to 10080 minutes) in the browser. Soft-deleted items disappear from checks while keeping price history and can be restored anytime.

Each product page at `/product/{id}` renders an SVG price history chart and check log. If Chrome or the active tab is closed mid-run, the run fails honestly with `CHROME_CLOSED` / `TAB_CLOSED` instead of guessing prices. When an anti-bot or captcha appears, Chrome stays open and the Windows WPF status window (`ui/status.ps1`) offers an "Open page" button. Alerts trigger via ntfy at most once per day per item when `price <= target_price`.

## Quick start

```powershell
# Manual fetch run; starts and closes Chrome automatically
cd D:\deals
powershell -ExecutionPolicy Bypass -File scripts\run-fetcher.ps1

# Status window without console
powershell -NoProfile -WindowStyle Hidden -File ui\status.ps1

# Scheduled tasks: fetch, retry, site requests, startup window
powershell -ExecutionPolicy Bypass -File scripts\install-task.ps1
```

Full Linux Docker setup, `real-deals` Chrome profile, scheduler, and MCP guide (in Russian): **[docs/INSTALL.md](docs/INSTALL.md)**.

## Dashboard and browser errors

Open `http://<server>:8096/dashboard`. Writes require `DEALS_API_KEY` from `.env` (stored in browser `localStorage` and sent via `X-API-Key`); reads are open on LAN.

| Code | Meaning | Fix |
|---|---|---|
| `CHROME_CLOSED` | Chrome was closed mid-run | Press Check to restart Chrome |
| `TAB_CLOSED` | Working tab was closed | Press Check |
| `ANTIBOT` | Captcha or block | Open page, solve captcha, press Check |
| `PRICE_NOT_FOUND` | Store layout changed | Run `node fetcher/diag.js "<url>"` and update selectors |
| `401 invalid api key` | `config.json` key differs from `.env` | Align keys and restart API |

## Architecture, API, and MCP

```text
Windows Chrome (real-deals profile, CDP 127.0.0.1:9222)
        │  playwright-core
        ▼
scripts/run-fetcher.ps1  →  fetcher/fetch.js
        │  HTTP + X-API-Key
        ▼
Linux deals-api (FastAPI) → SQLite /data/deals.db → /dashboard, /product/{id}, MCP
```

<details>
<summary>API endpoints, MCP tools, and repository layout</summary>

Swagger UI is at `/docs`. Writes require `X-API-Key` or cookie `deals_key`.

- **Endpoints:** `GET /healthz`, `GET /api/status`, `GET /api/products?include_inactive=1`, `GET /api/products/{id}`, `POST /api/products`, `PATCH /api/products/{id}`, `DELETE /api/products/{id}`, `POST /api/products/{id}/check-now`, `POST /api/check-request`, `POST /api/check-request/ack`, `GET /api/due?limit=10`, `POST /api/prices`, `GET /api/history/{id}?days=90`, `POST /api/agent/status`, `POST /api/runs/start`, `POST /api/runs/{id}/finish`, `GET /dashboard`, `GET /product/{id}`.
- **MCP tools:** `deals_status`, `deals_list`, `deals_history`, `deals_add`, `deals_update`, `deals_delete`, `deals_check_now`, `deals_graph`.

```powershell
cmdc mcp add --scope user --env DEALS_CONFIG=D:\deals\config.json `
  deals -- node D:\deals\mcp\server.js
```

```text
api/          FastAPI + SQLite + HTML dashboard and SVG chart
fetcher/      Playwright fetcher, store selectors, diagnostics
mcp/          MCP server (stdio)
scripts/      runner, Task Scheduler installer, retry, poll helper
ui/           WPF status window
tests/        pytest + node:test
docs/         install guide and architecture
```

</details>

AI agent guidance: [AGENTS.md](AGENTS.md), [llms.txt](llms.txt), [llms-full.txt](llms-full.txt), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Keep the stack, never call `browser.close()` after `connectOverCDP`, never commit secrets, and add stores in `fetcher/sources.js`.

## Tests

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q

node --check fetcher\fetch.js fetcher\sources.js mcp\server.js
node --test tests\sources.test.mjs
```

MIT License ([LICENSE](LICENSE)). Changelog in [CHANGELOG.md](CHANGELOG.md), contributing in [CONTRIBUTING.md](CONTRIBUTING.md), security in [SECURITY.md](SECURITY.md).

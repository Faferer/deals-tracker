<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Русский-1b1b29?style=flat-square" alt="Русский"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-16a34a?style=flat-square" alt="English"></a>
  <a href="llms.txt"><img src="https://img.shields.io/badge/llms.txt-1b1b29?style=flat-square" alt="llms.txt"></a>
  <a href="llms-full.txt"><img src="https://img.shields.io/badge/llms--full.txt-1b1b29?style=flat-square" alt="llms-full.txt"></a>
</p>

<p align="center">
  <img src="assets/readme-banner.png" alt="Deals Tracker: local price tracker" width="100%">
</p>

<p align="center"><strong>Local price tracker for Ozon, Wildberries, Yandex Market, Avito, AliExpress and regular stores.</strong></p>
<p align="center">FastAPI + SQLite on your LAN server, Windows Chrome fetcher, editable web dashboard, and MCP tools for AI agents.</p>

<p align="center">
  <a href="https://github.com/Faferer/deals-tracker/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Faferer/deals-tracker/ci.yml?branch=main&style=for-the-badge&logo=github&label=CI%20tests&labelColor=14141f&color=16a34a" alt="CI Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-1b1b29?style=for-the-badge&labelColor=14141f" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Python-3.12-1b1b29?style=for-the-badge&logo=python&logoColor=white&labelColor=14141f" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Node.js-20%2B-1b1b29?style=for-the-badge&logo=nodedotjs&logoColor=white&labelColor=14141f" alt="Node.js 20+">
  <img src="https://img.shields.io/badge/MCP-8%20tools-16a34a?style=for-the-badge&labelColor=14141f" alt="MCP">
  <a href="docs/INSTALL.md"><img src="https://img.shields.io/badge/Install%20guide-RU-16a34a?style=for-the-badge&labelColor=14141f" alt="Install guide"></a>
  <a href="https://github.com/Faferer/deals-tracker/issues/new/choose"><img src="https://img.shields.io/badge/Issues-open-1b1b29?style=for-the-badge&logo=github&logoColor=white&labelColor=14141f" alt="Issue"></a>
  <a href="https://boosty.to/faferer"><img src="https://img.shields.io/badge/Boosty-support-1b1b29?style=for-the-badge&logo=boosty&logoColor=white&labelColor=14141f" alt="Boosty"></a>
</p>

> **Deals tracker** monitors a personal list of product URLs. A LAN server stores products and price history in SQLite, a Windows fetcher opens a dedicated Chrome profile to read the visible price, and the dashboard plus MCP server let humans and AI agents manage the list.

> [!IMPORTANT]
> Designed for a **local network**. Do not expose port `8096` to the internet. `config.json` and `.env` hold the API key and are never committed.

## Contents

- [Screenshots](#screenshots)
- [Features](#features)
- [Quick start](#quick-start)
- [Dashboard and status window](#dashboard-and-status-window)
- [Fetch flow and browser errors](#fetch-flow-and-browser-errors)
- [API and MCP](#api-and-mcp)
- [Architecture](#architecture)
- [For AI agents](#for-ai-agents)
- [Tests](#tests)
- [License and support](#license-and-support)

## Screenshots

| Dashboard | Price graph |
|---|---|
| ![Dashboard](assets/dashboard.png) | ![Price graph](assets/graph.png) |

## Features

Adding a URL auto-detects Ozon, Wildberries, Yandex Market, Avito, AliExpress, DNS, KNS, Citilink, and Compday. You can edit product names, URLs, target prices, intervals (15 to 10080 minutes), and active flags in the browser; clearing a target stores `null` instead of zero.

Soft delete hides items from the active list and scheduled runs while preserving history, so they can be restored anytime via "show hidden". Each product page at `/product/{id}` renders an SVG price history chart and a table of recent checks.

Manual check requests from the dashboard are picked up by `DealsRequests` every 5 minutes or immediately by the WPF status window. Closing Chrome or the active tab ends the run as `failed` (`CHROME_CLOSED` / `TAB_CLOSED`) instead of guessing prices. When an anti-bot or captcha appears, Chrome stays open and the status window exposes an "Open page" button. Alerts go through ntfy when `price <= target_price` (at most once per product per day).

## Quick start

```powershell
# Manual fetch run; starts and closes Chrome automatically
cd D:\deals
powershell -ExecutionPolicy Bypass -File scripts\run-fetcher.ps1

# Status window without a console
powershell -NoProfile -WindowStyle Hidden -File ui\status.ps1

# Scheduled tasks: fetch every 4h, retry, site requests, startup window
powershell -ExecutionPolicy Bypass -File scripts\install-task.ps1
```

Full Linux server (Docker), Chrome profile, scheduler, and MCP setup (in Russian): **[docs/INSTALL.md](docs/INSTALL.md)**.

## Dashboard and status window

Open **`http://<server>:8096/dashboard`**. The first visit prompts for `DEALS_API_KEY` from `.env`, stores it in `localStorage`, and sends it via `X-API-Key`. Reads are open on LAN; writes require the key. Re-adding an existing URL updates only supplied fields and keeps history.

The WPF status window starts hidden, appears during active runs or errors, and hides 15 seconds after returning to idle.

## Fetch flow and browser errors

1. `DealsFetcher` runs `scripts/run-fetcher.ps1`.
2. The script checks CDP on `127.0.0.1:9222` or starts Chrome with the `real-deals` profile.
3. `fetcher/fetch.js` polls `/api/due`, opens each URL, reads the visible price using `fetcher/sources.js`, and posts points to `/api/prices`.
4. Chrome closes after a clean run and stays open on captcha/errors.

| Code | Meaning | Fix |
|---|---|---|
| `CHROME_CLOSED` | Chrome was closed mid-run | Press Check to restart Chrome |
| `TAB_CLOSED` | Active tab was closed | Press Check |
| `ANTIBOT` | Captcha or block | Open page, solve captcha, press Check |
| `PRICE_NOT_FOUND` | Store markup changed | Run `node fetcher/diag.js "<url>"` and update selectors |
| `401 invalid api key` | `config.json` key differs from `.env` | Align keys and restart API |

## API and MCP

Writes require `X-API-Key` or cookie `deals_key`. Swagger is at `/docs`.

Endpoints: `GET /healthz`, `GET /api/status`, `GET /api/products?include_inactive=1`, `GET /api/products/{id}`, `POST /api/products`, `PATCH /api/products/{id}`, `DELETE /api/products/{id}`, `POST /api/products/{id}/check-now`, `POST /api/check-request`, `POST /api/check-request/ack`, `GET /api/due?limit=10`, `POST /api/prices`, `GET /api/history/{id}?days=90`, `POST /api/agent/status`, `POST /api/runs/start`, `POST /api/runs/{id}/finish`, `GET /dashboard`, `GET /product/{id}`.

MCP registration (`deals_status`, `deals_list`, `deals_history`, `deals_add`, `deals_update`, `deals_delete`, `deals_check_now`, `deals_graph`):

```powershell
cmdc mcp add --scope user --env DEALS_CONFIG=D:\deals\config.json `
  deals -- node D:\deals\mcp\server.js
```

## Architecture

```text
Windows Chrome (real-deals profile, CDP 127.0.0.1:9222)
        │  playwright-core
        ▼
scripts/run-fetcher.ps1  →  fetcher/fetch.js
        │  HTTP + X-API-Key
        ▼
Linux  deals-api (FastAPI)  →  SQLite /data/deals.db
        │
        ├─ /dashboard      management UI
        ├─ /product/{id}   chart and history
        └─ MCP deals       AI agent tools
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for diagrams, schema, and extension points.

## For AI agents

- [AGENTS.md](AGENTS.md): invariants, file map, extension rules, and hard constraints.
- [llms.txt](llms.txt): compact project map.
- [llms-full.txt](llms-full.txt): full technical reference in English.

Rules of thumb: keep the stack, never call `browser.close()` after `connectOverCDP`, never commit secrets, add stores in `fetcher/sources.js`, and keep API, dashboard, MCP, and docs in sync.

## Tests

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q

node --check fetcher\fetch.js
node --check fetcher\sources.js
node --check mcp\server.js
node --test tests\sources.test.mjs
```

GitHub Actions CI also validates PowerShell syntax, UTF-8 BOM on `.ps1` files, and the embedded dashboard JavaScript syntax.

## License and support

Licensed under **MIT** (see [LICENSE](LICENSE)). Guidelines in [CONTRIBUTING.md](CONTRIBUTING.md), security in [SECURITY.md](SECURITY.md), changes in [CHANGELOG.md](CHANGELOG.md).

Issues: [GitHub Issues](https://github.com/Faferer/deals-tracker/issues). Support: [Boosty](https://boosty.to/faferer).

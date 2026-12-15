<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/🇷🇺%20Русский-16a34a?style=flat-square" alt="Русский"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/🇬🇧%20English-1f2937?style=flat-square" alt="English"></a>
  <a href="llms.txt"><img src="https://img.shields.io/badge/🤖%20llms.txt-0f172a?style=flat-square" alt="llms.txt"></a>
  <a href="llms-full.txt"><img src="https://img.shields.io/badge/📄%20llms--full.txt-0f172a?style=flat-square" alt="llms-full.txt"></a>
</p>

<p align="center">
  <img src="assets/readme-banner.png" alt="Deals Tracker — local price tracker" width="100%">
</p>

<p align="center"><strong>Local price tracker for Ozon, Wildberries, Yandex Market, Avito, AliExpress and regular stores.</strong></p>
<p align="center">FastAPI + SQLite on your LAN server · Windows Chrome fetcher · editable web dashboard · MCP server for AI agents.</p>

<p align="center">
  <a href="https://github.com/Faferer/deals-tracker/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Faferer/deals-tracker/ci.yml?branch=main&style=for-the-badge&logo=github&label=CI%20tests" alt="CI Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-3b82f6?style=for-the-badge" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Version-1.0.0-16a34a?style=for-the-badge" alt="Version 1.0.0">
  <img src="https://img.shields.io/badge/Python-3.12-3776ab?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Node.js-20%2B-339933?style=for-the-badge&logo=nodedotjs&logoColor=white" alt="Node.js 20+">
  <img src="https://img.shields.io/badge/Fetcher-Windows%2010%20%2F%2011-0078d4?style=for-the-badge&logo=windows&logoColor=white" alt="Windows 10 / 11">
  <img src="https://img.shields.io/badge/Agent-MCP-f0c674?style=for-the-badge" alt="MCP">
</p>

<p align="center">
  <a href="docs/INSTALL.md"><img src="https://img.shields.io/badge/Install%20guide%20(RU)-16a34a?style=for-the-badge" alt="Install guide"></a>
  <a href="docs/ARCHITECTURE.md"><img src="https://img.shields.io/badge/Architecture-0ea5e9?style=for-the-badge" alt="Architecture"></a>
  <a href="AGENTS.md"><img src="https://img.shields.io/badge/For%20AI%20agents-0f172a?style=for-the-badge" alt="For AI agents"></a>
  <a href="https://github.com/Faferer/deals-tracker/issues/new/choose"><img src="https://img.shields.io/badge/Issue-334155?style=for-the-badge&logo=github&logoColor=white" alt="Issue"></a>
</p>

> **Deals tracker** is not a crawler for the whole internet. It tracks a personal list of
> product URLs. The server stores products and price history, the Windows fetcher opens a
> dedicated Chrome profile and reads the visible price, and the dashboard and MCP server let
> humans and AI agents manage the list.

> [!IMPORTANT]
> This project is designed for a **local network**. Do not expose port `8096` to the
> internet. `config.json` and `.env` contain the API key and are never committed.

## Screenshots

| Dashboard | Price graph |
|---|---|
| ![Dashboard](assets/dashboard.png) | ![Price graph](assets/graph.png) |

## Features

- Add a product by URL; the source is detected for Ozon, Wildberries, Yandex Market, Avito,
  AliExpress, DNS, KNS, Citilink and Compday.
- Edit name, URL, target price, check interval and active flag right in the browser.
- Soft delete: the product disappears from checks and the list, history stays, and it can be
  restored from "show hidden".
- Price history and an SVG chart on `/product/{id}`.
- Immediate check requests from the dashboard: picked up by `DealsRequests` every 5 minutes
  or instantly by the status window.
- Honest browser errors: `CHROME_CLOSED` / `TAB_CLOSED` end the run as `failed` instead of
  writing a guessed price.
- Captcha flow: Chrome stays open, the status window shows an "Open page" button.
- ntfy alerts when `price <= target_price`, at most once per product per day.
- Eight MCP tools for AI agents, including `deals_update` and `deals_delete`.
- WPF status window with a **Site** button that opens the dashboard.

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

Full server, Chrome profile, scheduler and MCP setup (in Russian):
**[docs/INSTALL.md](docs/INSTALL.md)**.

## Dashboard

URL: **`http://<server>:8096/dashboard`**

The first visit asks for the API key (`DEALS_API_KEY` from `.env`). It is stored in the
browser `localStorage` and sent as `X-API-Key`. Reads are open on LAN; writes require the
key.

You can add a product, edit all fields, delete/restore, request a check, and open the graph.
The interval is 15…10080 minutes. Re-adding an existing URL updates only the supplied
fields and keeps the history.

## Browser errors

| Code | Meaning | Fix |
|---|---|---|
| `CHROME_CLOSED` | Chrome was closed mid-run | press Check to start Chrome again |
| `TAB_CLOSED` | only the working tab was closed | press Check |
| `ANTIBOT` | captcha or block | Open page → solve captcha → Check |
| `PRICE_NOT_FOUND` | layout changed | `node fetcher/diag.js "<url>"` and fix selectors |
| `401 invalid api key` | `config.json` key differs from `.env` | align keys and restart the API |

## API summary

Writes require `X-API-Key` or cookie `deals_key`. Swagger is at `/docs`.

`GET /api/status`, `GET /api/products?include_inactive=1`, `GET /api/products/{id}`,
`POST /api/products`, `PATCH /api/products/{id}`, `DELETE /api/products/{id}`,
`POST /api/products/{id}/check-now`, `POST /api/check-request`,
`POST /api/check-request/ack`, `GET /api/due?limit=10`, `POST /api/prices`,
`GET /api/history/{id}?days=90`, `POST /api/agent/status`, `POST /api/runs/start`,
`POST /api/runs/{id}/finish`, `GET /dashboard`, `GET /product/{id}`.

`PATCH {"target_price": null}` clears the target. Duplicate URLs return `409`.

## MCP

```powershell
cmdc mcp add --scope user --env DEALS_CONFIG=D:\deals\config.json `
  deals -- node D:\deals\mcp\server.js
```

Tools: `deals_status`, `deals_list`, `deals_history`, `deals_add`, `deals_update`,
`deals_delete`, `deals_check_now`, `deals_graph`.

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

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for diagrams, schema and extension points.

## For AI agents

- [AGENTS.md](AGENTS.md) — invariants, file map, extension rules and hard constraints.
- [llms.txt](llms.txt) — compact project map.
- [llms-full.txt](llms-full.txt) — full technical reference in English.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — flows, data model, error states.

Rules of thumb: keep the stack, never call `browser.close()` after `connectOverCDP`, do not
commit secrets, add marketplaces in `fetcher/sources.js`, and implement new operations across
API → dashboard → MCP → docs.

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

CI also checks PowerShell syntax, UTF-8 BOM and the inline dashboard JavaScript.

## Limits

- Windows must be powered on to collect new points.
- Ozon/Yandex Market may show a captcha; the fetcher stops on antibot.
- Port 8096 is LAN-only.
- Marketplace selectors require occasional maintenance.
- `config.json` and `.env` are not committed.

## Contributing and security

- [CONTRIBUTING.md](CONTRIBUTING.md) (Russian) — how to contribute.
- [SECURITY.md](SECURITY.md) — security model and private vulnerability reporting.
- [CHANGELOG.md](CHANGELOG.md) — version history.

## License

MIT. See [LICENSE](LICENSE).

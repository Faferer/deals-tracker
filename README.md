<p align="center">
  <img src="assets/readme-banner.png" alt="Deals Tracker: локальный трекер цен" width="100%">
</p>

<p align="center">
  <strong>Русский</strong> · <a href="README.en.md">English</a> · <a href="docs/INSTALL.md">Установка</a> · <a href="docs/ARCHITECTURE.md">Архитектура</a> · <a href="AGENTS.md">Для ИИ</a> · <a href="llms.txt">llms.txt</a> · <a href="https://github.com/Faferer/deals-tracker/issues">Issues</a> · <a href="https://boosty.to/faferer">Boosty</a>
</p>

<p align="center">
  <a href="https://github.com/Faferer/deals-tracker/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Faferer/deals-tracker/ci.yml?branch=main&style=flat-square&label=tests&labelColor=080d0b&color=16a34a" alt="CI Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0d1612?style=flat-square&labelColor=080d0b" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Python%20%2B%20Node-FastAPI%20%2F%20MCP-0d1612?style=flat-square&labelColor=080d0b" alt="Stack">
</p>

Домашний трекер цен по личному списку ссылок. Сервер на FastAPI + SQLite хранит историю цен и отдаёт веб-панель, фетчер на Windows открывает отдельный профиль Chrome через CDP для чтения видимой цены (Ozon, Wildberries, Яндекс Маркет, Авито, AliExpress, DNS, KNS, Citilink, Compday), а MCP-сервер даёт доступ ИИ-агентам.

> [!IMPORTANT]
> Рассчитан на **локальную сеть**. Не публикуйте порт `8096` в интернет. Файлы `config.json` и `.env` содержат API-ключ и исключены из git.

<table>
  <tr>
    <td width="54%" align="center">
      <img src="assets/dashboard.png" alt="Панель управления Deals Tracker">
    </td>
    <td width="46%" align="center">
      <img src="assets/graph.png" alt="График истории цены">
    </td>
  </tr>
</table>

## Что делает система

При добавлении ссылки площадка определяется автоматически. Прямо в браузере меняются название, URL, целевая цена (сброс сохраняется как `null`), активность и интервал проверки (от 15 минут до недели). Удалённый товар скрывается из активных проверок, но история сохраняется и возвращается через переключатель скрытых позиций.

На странице товара `/product/{id}` строится SVG-график и таблица замеров. Если во время проверки закрыли Chrome или рабочую вкладку, прогон честно падает с кодом `CHROME_CLOSED` или `TAB_CLOSED` без записи случайных значений. На антиботе браузер остаётся открытым, а окно статуса на Windows (`ui/status.ps1`) показывает кнопку перехода к капче. Уведомления о снижении цены до цели приходят через ntfy не чаще раза в сутки на позицию.

## Быстрый старт

```powershell
# 1. Ручной прогон (Chrome откроется и закроется сам)
cd D:\deals
powershell -ExecutionPolicy Bypass -File scripts\run-fetcher.ps1

# 2. Окно статуса без консоли
powershell -NoProfile -WindowStyle Hidden -File ui\status.ps1

# 3. Задачи планировщика (проверка, retry, запросы с сайта, автозапуск)
powershell -ExecutionPolicy Bypass -File scripts\install-task.ps1
```

Полная установка Linux-сервера (Docker), Chrome-профиля `real-deals`, планировщика и MCP описана в **[docs/INSTALL.md](docs/INSTALL.md)**.

## Веб-панель и ошибки браузера

Панель доступна по `http://<сервер>:8096/dashboard`. Запись требует ключ `DEALS_API_KEY` из `.env` (в браузере хранится в `localStorage` и уходит в `X-API-Key`); чтение и графики в LAN открыты. Повторная вставка уже добавленного URL обновляет переданные поля, сохраняя историю.

| Код | Причина | Действие |
|---|---|---|
| `CHROME_CLOSED` | Браузер закрыли во время прогона | Нажать «Проверить» для перезапуска |
| `TAB_CLOSED` | Закрыли рабочую вкладку | Нажать «Проверить» |
| `ANTIBOT` | Капча или блокировка площадки | «Открыть страницу», пройти капчу и нажать «Проверить» |
| `PRICE_NOT_FOUND` | Изменилась вёрстка магазина | Запустить `node fetcher/diag.js "<url>"` и обновить селектор |
| `401 invalid api key` | Ключ в `config.json` отличается от `.env` | Выровнять ключи и перезапустить API |

## Архитектура, API и MCP

```text
Windows Chrome (профиль real-deals, CDP 127.0.0.1:9222)
        │  playwright-core
        ▼
scripts/run-fetcher.ps1  →  fetcher/fetch.js
        │  HTTP + X-API-Key
        ▼
Linux deals-api (FastAPI) → SQLite /data/deals.db → /dashboard, /product/{id}, MCP
```

<details>
<summary>Список эндпоинтов API, инструментов MCP и структуры файлов</summary>

Swagger доступен по `/docs`. Запись требует `X-API-Key` или cookie `deals_key`.

- **API:** `GET /healthz`, `GET /api/status`, `GET /api/products?include_inactive=1`, `GET /api/products/{id}`, `POST /api/products`, `PATCH /api/products/{id}`, `DELETE /api/products/{id}`, `POST /api/products/{id}/check-now`, `POST /api/check-request`, `POST /api/check-request/ack`, `GET /api/due?limit=10`, `POST /api/prices`, `GET /api/history/{id}?days=90`, `POST /api/agent/status`, `POST /api/runs/start`, `POST /api/runs/{id}/finish`, `GET /dashboard`, `GET /product/{id}`.
- **MCP-инструменты:** `deals_status`, `deals_list`, `deals_history`, `deals_add`, `deals_update`, `deals_delete`, `deals_check_now`, `deals_graph`.

```powershell
cmdc mcp add --scope user --env DEALS_CONFIG=D:\deals\config.json `
  deals -- node D:\deals\mcp\server.js
```

```text
api/          FastAPI + SQLite + HTML-панель и SVG-график
fetcher/      Playwright-фетчер, селекторы площадок, диагностика
mcp/          MCP-сервер (stdio)
scripts/      запуск, планировщик, retry, опрос очереди
ui/           окно статуса WPF
tests/        pytest + node:test
docs/         установка и архитектура
```

</details>

Для ИИ-агентов подготовлены [AGENTS.md](AGENTS.md), [llms.txt](llms.txt), [llms-full.txt](llms-full.txt) и [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Базовые правила: не вызывать `browser.close()` после `connectOverCDP`, не коммитить секреты, новые магазины добавлять в `fetcher/sources.js`.

## Тестирование и бэкапы

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q

node --check fetcher\fetch.js fetcher\sources.js mcp\server.js
node --test tests\sources.test.mjs
```

CI проверяет тесты Python и Node, синтаксис `.ps1`, UTF-8 BOM и встроенный JS панели. На сервере БД по умолчанию лежит в `/mnt/backups/deals/deals.db`, бэкап через `server/backup.sh` хранит 14 дней.

Лицензия **MIT** ([LICENSE](LICENSE)), изменения в [CHANGELOG.md](CHANGELOG.md), участие в [CONTRIBUTING.md](CONTRIBUTING.md), безопасность в [SECURITY.md](SECURITY.md).

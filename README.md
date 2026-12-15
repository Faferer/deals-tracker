<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Русский-16a34a?style=flat-square" alt="Русский"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-1b1b29?style=flat-square" alt="English"></a>
  <a href="llms.txt"><img src="https://img.shields.io/badge/llms.txt-1b1b29?style=flat-square" alt="llms.txt"></a>
  <a href="llms-full.txt"><img src="https://img.shields.io/badge/llms--full.txt-1b1b29?style=flat-square" alt="llms-full.txt"></a>
</p>

<p align="center">
  <img src="assets/readme-banner.png" alt="Deals Tracker: локальный трекер цен" width="100%">
</p>

<p align="center"><strong>Локальный трекер цен для Ozon, Wildberries, Яндекс Маркета, Авито, AliExpress и других магазинов.</strong></p>
<p align="center">FastAPI + SQLite на домашнем сервере, Chrome-фетчер на Windows, веб-панель управления и MCP для ИИ-агентов.</p>

<p align="center">
  <a href="https://github.com/Faferer/deals-tracker/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Faferer/deals-tracker/ci.yml?branch=main&style=for-the-badge&logo=github&label=CI%20tests&labelColor=14141f&color=16a34a" alt="CI Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-1b1b29?style=for-the-badge&labelColor=14141f" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Python-3.12-1b1b29?style=for-the-badge&logo=python&logoColor=white&labelColor=14141f" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Node.js-20%2B-1b1b29?style=for-the-badge&logo=nodedotjs&logoColor=white&labelColor=14141f" alt="Node.js 20+">
  <img src="https://img.shields.io/badge/MCP-8%20tools-16a34a?style=for-the-badge&labelColor=14141f" alt="MCP">
  <a href="docs/INSTALL.md"><img src="https://img.shields.io/badge/Установка-гайд-16a34a?style=for-the-badge&labelColor=14141f" alt="Установка"></a>
  <a href="https://github.com/Faferer/deals-tracker/issues/new/choose"><img src="https://img.shields.io/badge/Issues-open-1b1b29?style=for-the-badge&logo=github&logoColor=white&labelColor=14141f" alt="Issue"></a>
  <a href="https://boosty.to/faferer"><img src="https://img.shields.io/badge/Boosty-поддержать-1b1b29?style=for-the-badge&logo=boosty&logoColor=white&labelColor=14141f" alt="Boosty"></a>
</p>

> **Deals tracker** следит за ценами по личному списку ссылок. Сервер на домашней машине хранит товары и историю цен в SQLite, Windows-фетчер открывает отдельный профиль Chrome и снимает видимую цену, а веб-панель и MCP позволяют управлять списком вручную и через агентов.

> [!IMPORTANT]
> Проект рассчитан на **локальную сеть**. Порт `8096` не должен смотреть в интернет. Файлы `config.json` и `.env` содержат API-ключ и в git не попадают.

## Содержание

- [Скриншоты](#скриншоты)
- [Возможности](#возможности)
- [Быстрый старт](#быстрый-старт)
- [Веб-панель и окно статуса](#веб-панель-и-окно-статуса)
- [Как идёт проверка и ошибки браузера](#как-идёт-проверка-и-ошибки-браузера)
- [API и MCP](#api-и-mcp)
- [Архитектура](#архитектура)
- [Для ИИ-агентов](#для-ии-агентов)
- [Тестирование и ограничения](#тестирование-и-ограничения)
- [Лицензия и поддержка](#лицензия-и-поддержка)

## Скриншоты

| Панель управления | График цены |
|---|---|
| ![Панель управления](assets/dashboard.png) | ![График цены](assets/graph.png) |

## Возможности

После вставки ссылки трекер сам распознаёт Ozon, Wildberries, Яндекс Маркет, Авито, AliExpress, DNS, KNS, Citilink и Compday. Название, ссылку, целевую цену, интервал проверки (от 15 минут до недели) и активность можно менять в браузере; очистка цели сохраняется как `null`, а не как «0 ₽».

Удаление товара работает мягко: он пропадает из списка и проверок, но история цен остаётся, и его можно вернуть через переключатель скрытых позиций. Для каждого товара на `/product/{id}` строится SVG-график и таблица последних замеров.

Кнопка «Проверить» ставит внеочередную задачу, которую подбирает `DealsRequests` (каждые 5 минут) или окно статуса (сразу). Если во время прогона закрыли Chrome или вкладку, проверка честно фиксируется со статусом `failed` (`CHROME_CLOSED` или `TAB_CLOSED`) без записи фиктивной цены. На антиботе и капче браузер остаётся открытым, а окно статуса даёт кнопку перехода на страницу. Когда цена падает до цели, ntfy отправляет уведомление (не чаще раза в сутки на товар).

## Быстрый старт

```powershell
# 1. Один ручной прогон (Chrome откроется и закроется сам)
cd D:\deals
powershell -ExecutionPolicy Bypass -File scripts\run-fetcher.ps1

# 2. Окно статуса без консоли
powershell -NoProfile -WindowStyle Hidden -File ui\status.ps1

# 3. Задачи планировщика (проверка каждые 4 ч, retry, запросы с сайта, автозапуск)
powershell -ExecutionPolicy Bypass -File scripts\install-task.ps1
```

Полная установка Linux-сервера (Docker), Chrome-профиля, планировщика и MCP описана в **[docs/INSTALL.md](docs/INSTALL.md)**.

## Веб-панель и окно статуса

Панель открывается по адресу **`http://<сервер>:8096/dashboard`**. При первом визите браузер спрашивает `DEALS_API_KEY` из `.env`, сохраняет его в `localStorage` и передаёт в заголовке `X-API-Key`. Чтение списка и графиков открыто в LAN, запись требует ключ. Повторное добавление существующего URL обновляет только переданные поля, сохраняя историю.

| Действие | Где |
|---|---|
| Добавить товар | Форма «Добавить товар»: ссылка, название, цель, интервал |
| Изменить товар | Кнопка «Изменить» открывает модальное окно |
| Удалить или вернуть | «Удалить» в строке, возврат через «показывать скрытые» |
| Проверить сейчас | «Проверить» напротив нужной позиции |
| Посмотреть график | Клик по названию товара |

Окно статуса (`DealsStatus.lnk` в автозапуске) скрыто в простое, само всплывает при работе или ошибке и прячется через 15 секунд после завершения. В нём есть кнопки «Сайт», «Проверить» и «API», при капче появляется «Открыть страницу», а при закрытии браузера окно краснеет и сообщает `БРАУЗЕР ЗАКРЫТ`.

## Как идёт проверка и ошибки браузера

1. Планировщик `DealsFetcher` запускает `scripts/run-fetcher.ps1`.
2. Скрипт проверяет CDP на `127.0.0.1:9222`; если Chrome не запущен, поднимает его с профилем `real-deals`.
3. `fetcher/fetch.js` забирает `/api/due`, открывает страницы, считывает видимую цену через селекторы `fetcher/sources.js` и отправляет точки в `/api/prices`.
4. После чистого прогона браузер закрывается; при ошибке или капче остаётся открыт.

Берётся видимая цена на экране с учётом авторизованного профиля или карты (например, с Ozon Банком), без доставки и кэшбэка.

| Код | Причина | Что делать |
|---|---|---|
| `CHROME_CLOSED` | Chrome закрыли во время проверки | Нажать «Проверить» для перезапуска |
| `TAB_CLOSED` | Закрыли вкладку проверки | Нажать «Проверить» |
| `ANTIBOT` | Капча или блокировка площадки | «Открыть страницу», пройти капчу и нажать «Проверить» |
| `PRICE_NOT_FOUND` | Изменилась вёрстка магазина | Запустить `node fetcher/diag.js "<url>"` и поправить селектор |
| `401 invalid api key` | Ключ в `config.json` расходится с `.env` | Выровнять ключи и перезапустить API |

## API и MCP

Запись требует `X-API-Key` или cookie `deals_key`. Интерактивный Swagger доступен по `/docs`.

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/healthz` | Проверка доступности |
| GET | `/api/status` | Состояние агента, последний прогон, следующая проверка |
| GET | `/api/products?include_inactive=1` | Список товаров, включая скрытые |
| GET | `/api/products/{id}` | Карточка одного товара |
| POST | `/api/products` | Добавить или обновить по URL |
| PATCH | `/api/products/{id}` | Изменить имя, URL, цель (`null` сбрасывает), интервал, активность |
| DELETE | `/api/products/{id}` | Мягкое удаление |
| POST | `/api/products/{id}/check-now` | Поставить товар в очередь проверки |
| POST | `/api/check-request` | Запросить внеочередную проверку |
| POST | `/api/check-request/ack` | Подтвердить, что запрос забран фетчером |
| GET | `/api/due?limit=10` | Список товаров к проверке |
| POST | `/api/prices` | Записать измеренную цену |
| GET | `/api/history/{id}?days=90` | История цен |
| POST | `/api/agent/status` | Обновить статус фетчера |
| POST | `/api/runs/start` | Открыть запись в журнале прогонов |
| POST | `/api/runs/{id}/finish` | Завершить прогон |
| GET | `/dashboard` | Веб-панель |
| GET | `/product/{id}` | График и таблица истории |

Для MCP-сервера (`deals_status`, `deals_list`, `deals_history`, `deals_add`, `deals_update`, `deals_delete`, `deals_check_now`, `deals_graph`):

```powershell
cmdc mcp add --scope user --env DEALS_CONFIG=D:\deals\config.json `
  deals -- node D:\deals\mcp\server.js
```

## Архитектура

```text
Windows Chrome (профиль real-deals, CDP 127.0.0.1:9222)
        │  playwright-core
        ▼
scripts/run-fetcher.ps1  →  fetcher/fetch.js
        │  HTTP + X-API-Key
        ▼
Linux  deals-api (FastAPI)  →  SQLite /data/deals.db
        │
        ├─ /dashboard      панель управления
        ├─ /product/{id}   график и история
        └─ MCP deals       инструменты для ИИ
```

```text
api/          FastAPI + SQLite + HTML-панель и график
fetcher/      Playwright-фетчер, селекторы площадок, диагностика
mcp/          MCP-сервер (stdio)
scripts/      запуск, планировщик, retry, запросы с сайта, общий хелпер
ui/           окно статуса WPF
tests/        pytest + node:test
docs/         установка и архитектура
assets/       баннер, иконка, скриншоты
```

Подробные схемы потоков и модель данных описаны в [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Для ИИ-агентов

- **[AGENTS.md](AGENTS.md)**: инварианты, карта файлов, правила расширения и запреты.
- **[llms.txt](llms.txt)**: компактная карта проекта.
- **[llms-full.txt](llms-full.txt)**: полный технический справочник (API, схема БД, фетчер, ошибки, MCP, тесты).

Коротко: не менять стек, не вызывать `browser.close()` после `connectOverCDP`, не коммитить секреты, новые площадки добавлять в `fetcher/sources.js`, новые операции проводить по цепочке API, панель, MCP и документация.

## Тестирование и ограничения

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q

node --check fetcher\fetch.js
node --check fetcher\sources.js
node --check mcp\server.js
node --test tests\sources.test.mjs
```

CI на GitHub Actions дополнительно проверяет синтаксис PowerShell, наличие UTF-8 BOM в `.ps1` и синтаксис встроенного JS веб-панели.

Ограничения и хранение данных: Windows должен быть включён (Chrome поднимается сам), порт `8096` остаётся только в LAN, БД по умолчанию лежит на сервере по пути `/mnt/backups/deals/deals.db` с ежедневным бэкапом через `server/backup.sh` (хранение 14 дней), логи фетчера пишутся в `logs/`.

## Лицензия и поддержка

Лицензия **MIT** (см. [LICENSE](LICENSE)). Правила участия в [CONTRIBUTING.md](CONTRIBUTING.md), безопасность в [SECURITY.md](SECURITY.md), история изменений в [CHANGELOG.md](CHANGELOG.md).

Сообщить об ошибке: [GitHub Issues](https://github.com/Faferer/deals-tracker/issues). Поддержать: [Boosty](https://boosty.to/faferer).

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/🇷🇺%20Русский-16a34a?style=flat-square" alt="Русский"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/🇬🇧%20English-1f2937?style=flat-square" alt="English"></a>
  <a href="llms.txt"><img src="https://img.shields.io/badge/🤖%20llms.txt-0f172a?style=flat-square" alt="llms.txt"></a>
  <a href="llms-full.txt"><img src="https://img.shields.io/badge/📄%20llms--full.txt-0f172a?style=flat-square" alt="llms-full.txt"></a>
</p>

<p align="center">
  <img src="assets/readme-banner.svg" alt="Deals Tracker — локальный трекер цен" width="100%">
</p>

<p align="center"><strong>Локальный трекер цен для Ozon, Wildberries, Яндекс Маркета, Авито, AliExpress и обычных магазинов.</strong></p>
<p align="center">FastAPI + SQLite на домашнем сервере · Chrome-фетчер на Windows · редактируемая веб-панель · MCP для ИИ-агентов.</p>

<p align="center">
  <a href="https://github.com/Faferer/deals-tracker/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Faferer/deals-tracker/ci.yml?branch=main&style=for-the-badge&logo=github&label=CI%20tests" alt="CI Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-3b82f6?style=for-the-badge" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Version-1.0.0-16a34a?style=for-the-badge" alt="Version 1.0.0">
  <img src="https://img.shields.io/badge/Python-3.12-3776ab?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Node.js-20%2B-339933?style=for-the-badge&logo=nodedotjs&logoColor=white" alt="Node.js 20+">
  <img src="https://img.shields.io/badge/Server-Linux%20%2F%20Docker-0ea5e9?style=for-the-badge&logo=linux&logoColor=white" alt="Linux / Docker">
  <img src="https://img.shields.io/badge/Fetcher-Windows%2010%20%2F%2011-0078d4?style=for-the-badge&logo=windows&logoColor=white" alt="Windows 10 / 11">
  <img src="https://img.shields.io/badge/Agent-MCP-f0c674?style=for-the-badge" alt="MCP">
</p>

<p align="center">
  <a href="docs/INSTALL.md"><img src="https://img.shields.io/badge/%E2%9A%99%EF%B8%8F_%D0%A3%D1%81%D1%82%D0%B0%D0%BD%D0%BE%D0%B2%D0%BA%D0%B0-16a34a?style=for-the-badge" alt="Установка"></a>
  <a href="docs/ARCHITECTURE.md"><img src="https://img.shields.io/badge/%F0%9F%A7%A9_%D0%90%D1%80%D1%85%D0%B8%D1%82%D0%B5%D0%BA%D1%82%D1%83%D1%80%D0%B0-0ea5e9?style=for-the-badge" alt="Архитектура"></a>
  <a href="AGENTS.md"><img src="https://img.shields.io/badge/%F0%9F%A4%96_%D0%94%D0%BB%D1%8F_%D0%98%D0%98-0f172a?style=for-the-badge" alt="Для ИИ"></a>
  <a href="https://github.com/Faferer/deals-tracker/issues/new/choose"><img src="https://img.shields.io/badge/%F0%9F%90%9B_Issue-334155?style=for-the-badge&logo=github&logoColor=white" alt="Issue"></a>
  <a href="https://boosty.to/faferer"><img src="https://img.shields.io/badge/Boosty-%D0%9F%D0%BE%D0%B4%D0%B4%D0%B5%D1%80%D0%B6%D0%B0%D1%82%D1%8C-F15F2C?style=for-the-badge&logo=boosty&logoColor=white" alt="Boosty"></a>
</p>

> **Deals tracker** — это не парсер всего интернета, а личный список ссылок. Сервер хранит
> товары и историю цен, Windows-фетчер открывает Chrome с отдельным профилем и снимает
> видимую цену, а панель и MCP позволяют управлять списком без ручных запросов к API.

> [!IMPORTANT]
> Проект рассчитан на **локальную сеть**. Порт `8096` не должен смотреть в интернет.
> `config.json` и `.env` содержат API-ключ и в git не попадают.

## Скриншоты

| Панель управления | График цены |
|---|---|
| ![Панель управления](assets/dashboard.png) | ![График цены](assets/graph.png) |

## Возможности

- **Добавление по ссылке.** Вставил URL карточки — трекер сам определит Ozon, Wildberries,
  Яндекс Маркет, Авито, AliExpress, DNS, KNS, Citilink или Compday.
- **Редактирование на сайте.** Название, ссылка, целевая цена, интервал и активность
  меняются в модальном окне. Очистка цели сохраняется как `null`, а не «0 ₽».
- **Мягкое удаление.** Товар исчезает из проверок и списка, история цен остаётся.
  Переключатель «показывать скрытые» возвращает товар.
- **История и график.** Каждая проверка добавляет точку; `/product/{id}` строит график
  и таблицу последних измерений.
- **Внеочередная проверка.** Кнопка «Проверить» на сайте ставит запрос; его забирает
  задача `DealsRequests` (раз в 5 минут) или окно статуса (сразу).
- **Честные ошибки.** Если Chrome закрыли во время проверки, прогон завершается как
  `failed` с `CHROME_CLOSED`, а не пишет выдуманную цену. Закрытие вкладки — `TAB_CLOSED`.
- **Капча не теряется.** При антиботе Chrome остаётся открыт, окно статуса даёт кнопку
  «Открыть страницу», после решения капчи — «Проверить».
- **Уведомления.** ntfy, когда цена опустилась до цели, не чаще раза в сутки на товар.
- **MCP для ИИ.** Восемь инструментов: статус, список, история, добавление, изменение,
  удаление, проверка сейчас и ссылки на графики.
- **Окно статуса.** Скрывается в простое, появляется при работе/ошибке; кнопка «Сайт»
  открывает дашборд.

## Быстрый старт

```powershell
# 1. Один ручной прогон: Chrome поднимется и закроется сам
cd D:\deals
powershell -ExecutionPolicy Bypass -File scripts\run-fetcher.ps1

# 2. Окно статуса (без консоли)
powershell -NoProfile -WindowStyle Hidden -File ui\status.ps1

# 3. Задачи: 4 часа, retry, запросы с сайта, автозапуск окна
powershell -ExecutionPolicy Bypass -File scripts\install-task.ps1
```

Полная установка сервера, Chrome-профиля, планировщика и MCP — в
**[docs/INSTALL.md](docs/INSTALL.md)**.

## Веб-панель

Адрес: **`http://<сервер>:8096/dashboard`**  
На текущей установке: **`http://192.168.0.52:8096/dashboard`**.

Первый раз панель попросит API-ключ (`DEALS_API_KEY` из `.env`). Ключ хранится только в
`localStorage` браузера и уходит в заголовке `X-API-Key`. Чтение и графики доступны без
ключа, запись — только с ним.

Что можно делать:

| Действие | Где |
|---|---|
| Добавить товар | форма «Добавить товар»: ссылка, название, цель, интервал |
| Изменить товар | «Изменить» → модальное окно |
| Удалить | «Удалить» → подтверждение, история сохраняется |
| Вернуть удалённый | «показывать скрытые» → «Вернуть» |
| Проверить сейчас | «Проверить» у товара |
| Посмотреть график | клик по названию товара |

Интервал — от 15 минут до недели (10080 минут). Если вставить URL, который уже есть в
базе, обновятся переданные поля, а история и остальные настройки сохранятся.

## Окно статуса

- Стартует скрытым и не мешает.
- Появляется само, когда фетчер работает или упал с ошибкой.
- Через 15 секунд после возврата в простой прячется.
- Кнопка **«Сайт»** открывает дашборд, **«Проверить»** запускает `DealsFetcher`,
  **«API»** — Swagger.
- При капче показывает кнопку **«Открыть страницу»** и остаётся на экране.
- При закрытии браузера краснеет и пишет **«БРАУЗЕР ЗАКРЫТ»**.
- Автозапуск — ярлык `DealsStatus.lnk` в Startup, без консоли.

## Как идёт проверка

1. `DealsFetcher` запускает `scripts/run-fetcher.ps1`.
2. Скрипт проверяет CDP на `127.0.0.1:9222`; если Chrome нет — поднимает его с профилем
   `real-deals` и ждёт порт.
3. `fetcher/fetch.js` берёт `/api/due`, открывает каждый товар, ждёт загрузку, извлекает
   видимую цену из `fetcher/sources.js` и пишет точку в `/api/prices`.
4. После чистого прогона Chrome закрывается. После ошибки остаётся открыт для капчи.
5. Следующая проверка товара — по его `check_interval_minutes`.

Цена берётся видимая, с учётом аккаунта/карты: для Avito это может быть цена с оплатой
через Авито, для Ozon — с Ozon Банком. Доставка, таможня и кэшбэк не входят.

## Ошибки браузера

| Код | Что случилось | Что делать |
|---|---|---|
| `CHROME_CLOSED` | Chrome закрыли во время проверки | нажать «Проверить» — Chrome поднимется заново |
| `TAB_CLOSED` | закрыта только вкладка проверки | нажать «Проверить» |
| `ANTIBOT` | капча или блок площадки | «Открыть страницу» → пройти капчу → «Проверить» |
| `PRICE_NOT_FOUND` | вёрстка изменилась | `node fetcher/diag.js "<url>"` и обновить селектор |
| `401 invalid api key` | ключ в `config.json` не совпадает с `.env` | выровнять и перезапустить API |

Прогон при `CHROME_CLOSED` и `TAB_CLOSED` всегда закрывается в журнале как `failed`, а
следующие товары не проверяются.

## API

Запись требует `X-API-Key` или cookie `deals_key`. Swagger — `/docs`.

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/healthz` | здоровье |
| GET | `/api/status` | агент, последний прогон, следующая проверка |
| GET | `/api/products?include_inactive=1` | список, включая скрытые |
| GET | `/api/products/{id}` | один товар |
| POST | `/api/products` | добавить или обновить по URL |
| PATCH | `/api/products/{id}` | имя, URL, цель, интервал, активность |
| DELETE | `/api/products/{id}` | мягко удалить |
| POST | `/api/products/{id}/check-now` | запросить проверку товара |
| POST | `/api/check-request` | запросить проверку вне очереди |
| POST | `/api/check-request/ack` | подтвердить, что запрос забран |
| GET | `/api/due?limit=10` | что пора проверять (для фетчера) |
| POST | `/api/prices` | записать цену |
| GET | `/api/history/{id}?days=90` | история |
| POST | `/api/agent/status` | статус фетчера |
| POST | `/api/runs/start` | журнал прогонов |
| POST | `/api/runs/{id}/finish` | завершить прогон |
| GET | `/dashboard` | панель управления |
| GET | `/product/{id}` | график и таблица истории |

`PATCH` умеет очистить цель: `{"target_price": null}`. URL должен быть уникальным,
иначе API вернёт `409`.

## MCP для ИИ

```powershell
cmdc mcp add --scope user --env DEALS_CONFIG=D:\deals\config.json `
  deals -- node D:\deals\mcp\server.js
```

Затем `/mcp` в сессии. Сервер отдаёт инструменты:

| Инструмент | Что делает |
|---|---|
| `deals_status` | статус агента, последний прогон, ошибки, капча |
| `deals_list` | список товаров; `include_inactive` показывает скрытые |
| `deals_history` | история цены товара |
| `deals_add` | добавить/обновить товар по URL |
| `deals_update` | изменить имя, URL, цель, интервал, активность |
| `deals_delete` | мягко удалить товар |
| `deals_check_now` | запустить `DealsFetcher` |
| `deals_graph` | ссылки на дашборд и график |

Правило в `AGENTS.md` заставляет агента сначала смотреть трекер, а не отвечать ценой по
памяти.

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

Подробнее — [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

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

## Для ИИ-агентов

Репозиторий подготовлен так, чтобы другой ассистент мог продолжить работу, а не писать
трекер с нуля:

- **[AGENTS.md](AGENTS.md)** — инварианты, карта файлов, правила расширения и запреты.
- **[llms.txt](llms.txt)** — краткая карта проекта для быстрого чтения.
- **[llms-full.txt](llms-full.txt)** — полный технический справочник: API, схема БД,
  фетчер, ошибки, MCP, тесты, сценарии расширения.
- **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** — диаграммы потоков и модель данных.

Коротко: не менять стек, не вызывать `browser.close()` после CDP, не коммитить секреты,
новые площадки добавлять в `fetcher/sources.js`, новые операции проводить через
API → панель → MCP → документацию.

## Тестирование

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q

node --check fetcher\fetch.js
node --check fetcher\sources.js
node --check mcp\server.js
node --test tests\sources.test.mjs
```

CI на GitHub Actions дополнительно проверяет синтаксис PowerShell, UTF-8 BOM и
синтаксис встроенного JS панели.

## Ограничения

- Windows должен быть включён. Chrome держать открытым не нужно: скрипт поднимает его сам.
- Ozon/Яндекс Маркет иногда показывают капчу; фетчер останавливается на антиботе.
- Порт 8096 — только LAN, наружу не публикуется.
- Селекторы площадок живут недолго — это нормальная точка расширения.
- `config.json` и `.env` не коммитятся: в них API-ключ.

## Данные и бэкапы

- БД по умолчанию `/mnt/backups/deals/deals.db` на сервере (volume в `docker-compose.yml`).
- Бэкап: `server/backup.sh`, cron `15 3 * * *`, хранит 14 дней.
- Конфиг фетчера: `config.json` на Windows.
- Логи: `logs/fetcher-YYYY-MM-DD.log`, `logs/retry.log`, `logs/requests.log`.

## Участие и безопасность

- [CONTRIBUTING.md](CONTRIBUTING.md) — как присылать площадки, поля и исправления.
- [SECURITY.md](SECURITY.md) — модель безопасности и приватное сообщение об уязвимостях.
- [CHANGELOG.md](CHANGELOG.md) — история версий.

## Лицензия

MIT. См. [LICENSE](LICENSE).

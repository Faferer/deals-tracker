# Архитектура

Deals tracker — три независимых процесса, связанных HTTP API:

```mermaid
flowchart LR
    subgraph Windows
        Chrome["Chrome (профиль real-deals)<br/>CDP 127.0.0.1:9222"]
        PS["run-fetcher.ps1"]
        Fetch["fetcher/fetch.js"]
        Tasks["Планировщик:<br/>DealsFetcher / DealsRetry / DealsRequests"]
        Status["ui/status.ps1"]
        MCP["mcp/server.js"]
        Tasks --> PS
        Status --> PS
        PS --> Fetch
        Fetch -->|playwright-core| Chrome
    end

    subgraph Linux["Linux (LXC / VM)"]
        API["api/app.py<br/>FastAPI"]
        UI["/dashboard<br/>/product/{id}"]
        DB[("SQLite<br/>deals.db")]
        API --- UI
        API --> DB
    end

    Fetch -->|"X-API-Key"| API
    Status -->|"/api/status"| API
    MCP -->|"X-API-Key"| API
    Browser["Браузер пользователя"] --> UI
```

## Компоненты

### `api/app.py`

Один файл FastAPI:

- схема и миграции БД (`init_db`);
- REST API;
- серверный HTML `/dashboard` с встроенными CSS/JS без сборки;
- серверный `/product/{id}` с SVG-графиком;
- ntfy-уведомления в `BackgroundTasks`.

Почему без ORM и фронтенд-фреймворка: база маленькая, запросы простые, а панель должна
работать без Node-сборки и внешних CDN в локальной сети.

Ключевые функции:

| Функция | Назначение |
|---|---|
| `require_key` | проверяет `X-API-Key` или cookie `deals_key` |
| `detect_source` | определяет площадку по домену URL |
| `normalize_ts` | приводит время к UTC `YYYY-MM-DD HH:mm:ss` |
| `send_ntfy` | отправляет уведомление, ошибки не ломают запись цены |
| `init_db` | создаёт таблицы и добавляет новые колонки через `ALTER TABLE` |

### `fetcher/fetch.js`

Один прогон:

1. `GET /api/due?limit=N` — товары с подошедшим интервалом.
2. `POST /api/runs/start` — журнал прогона.
3. `chromium.connectOverCDP(cdpUrl)` — подключение к **пользовательскому** Chrome.
4. Для каждого товара: `page.goto` → ожидание → `extractPrice` из `sources.js` →
   `POST /api/prices`.
5. `POST /api/runs/{id}/finish` — итог `finished` / `failed`.
6. `POST /api/agent/status` — состояние для окна и дашборда.

Особенности:

- `browser.close()` запрещён: он закроет Chrome пользователя. Закрывается только `page`.
- Закрытие браузера/вкладки ловится событиями `disconnected`, `close` и текстом ошибки
  Playwright; статусы `CHROME_CLOSED` / `TAB_CLOSED` понятны пользователю.
- Heartbeat каждые 15 секунд обновляет `agent_status.state = working`.
- Ошибка одного товара не отменяет остальные, кроме антибота и закрытия браузера.

### `fetcher/sources.js`

Чистая функция `extractPrice(source)` выполняется внутри страницы через
`page.evaluate`. Порядок извлечения:

1. Видимая цена площадки (селекторы, для Ozon — текст «С банками»).
2. Meta-теги `product:price:amount`, `itemprop=price`, `og:price:amount`.
3. JSON-LD `offers` (запасной вариант, на маркетплейсах может быть старая цена).
4. Общие селекторы и текст «Цена: … ₽».

Цена считается валидной от 100 ₽. Функция не зависит от Node/DOM API браузера и
покрыта тестами `tests/sources.test.mjs` через мок `document`.

### `mcp/server.js`

MCP stdio-сервер поверх HTTP API. Инструменты:

| Инструмент | HTTP |
|---|---|
| `deals_status` | `GET /api/status` |
| `deals_list` | `GET /api/products?include_inactive=…` |
| `deals_history` | `GET /api/history/{id}` |
| `deals_add` | `POST /api/products` |
| `deals_update` | `PATCH /api/products/{id}` |
| `deals_delete` | `DELETE /api/products/{id}` |
| `deals_check_now` | `POST /api/products/{id}/check-now` + `schtasks /run DealsFetcher` |
| `deals_graph` | ссылки на дашборд и график |

Конфиг ищется в `DEALS_CONFIG`, иначе `../config.json` рядом с `mcp/server.js`.

### Windows-скрипты

| Скрипт | Роль |
|---|---|
| `scripts/common.ps1` | конфиг, поиск Chrome, профиль, закрытие Chrome по профилю |
| `scripts/run-fetcher.ps1` | поднять CDP при необходимости, `node fetch.js`, закрыть Chrome после успеха |
| `scripts/retry-if-error.ps1` | повтор после ошибки каждые 30 минут, пока ошибке < 2 часов |
| `scripts/run-if-requested.ps1` | выполнить внеочередную проверку, запрошенную с сайта |
| `scripts/install-task.ps1` | задачи планировщика и ярлык окна статуса |
| `ui/status.ps1` | WPF-окно: статус, ошибка, капча, кнопки «Сайт», «Проверить», «API» |

Все `.ps1` хранятся в UTF-8 с BOM и совместимы с PowerShell 5.1.

## Модель данных

```mermaid
erDiagram
    products ||--o{ prices : has
    products ||--o{ alerts : triggers
    products {
        int id PK
        text name
        text url UK
        text source
        int target_price
        int active
        int check_interval_minutes
        text last_checked_at
        text created_at
    }
    prices {
        int id PK
        int product_id FK
        int price
        text currency
        text seller
        text url
        text captured_at
        text raw
    }
    alerts {
        int id PK
        int product_id FK
        int price
        text kind
        text sent_at
    }
    runs {
        int id PK
        text started_at
        text finished_at
        text status
        int checked
        int errors
        text message
    }
    agent_status {
        int id PK
        text state
        text current_product
        text message
        text action_url
        text check_requested_at
        text last_seen
    }
```

- Все временные метки — UTC без суффикса зоны.
- `products.url` уникален; `DELETE` ставит `active=0`, история не удаляется.
- `agent_status` всегда одна строка `id=1`.
- `check_requested_at` — handshake между сайтом и Windows: сайт/API ставит метку,
  `DealsRequests` или окно статуса запускает задачу и очищает метку через `/ack`.

## Поток внеочередной проверки

```mermaid
sequenceDiagram
    participant U as Пользователь
    participant W as /dashboard
    participant A as API
    participant T as DealsRequests (5 мин)
    participant S as Окно статуса (2 сек)
    participant F as DealsFetcher
    U->>W: «Проверить»
    W->>A: POST /api/products/{id}/check-now
    A->>A: last_checked_at=NULL, check_requested_at=now
    alt окно статуса запущено
        S->>A: GET /api/status
        S->>F: schtasks /run
        S->>A: POST /api/check-request/ack
    else окно закрыто
        T->>A: GET /api/status (раз в 5 минут)
        T->>A: POST /api/check-request/ack
        T->>F: run-fetcher.ps1
    end
```

## Ошибки и состояния

| Статус | Где возникает | Поведение |
|---|---|---|
| `ANTIBOT` | капча/блок на странице | прогон остановлен, `action_url` для кнопки «Открыть страницу» |
| `PRICE_NOT_FOUND` | селекторы не нашли цену | ошибка товара, остальные проверяются |
| `CHROME_CLOSED` | браузер закрыт во время прогона | прогон `failed`, красное окно, Chrome не перезапускается сам |
| `TAB_CLOSED` | закрыта вкладка проверки | прогон `failed`, Chrome остаётся открыт |
| `check_requested_at` | запрос с сайта | забирается окном или задачей, затем очищается |

## Точки расширения

- **Новая площадка:** `fetcher/sources.js` (`detectSource`, `sourceSelectors`) и при
  необходимости `detect_source` в API. Проверка — `node fetcher/diag.js "<url>"`.
- **Новое поле:** колонка в `schema.sql` + миграция в `init_db`, модель Pydantic,
  затем панель и MCP.
- **Новая операция:** API → панель → MCP → README/llms. Не добавляйте операцию только
  в один слой.
- **Новый источник уведомлений:** рядом с `send_ntfy`, не блокируя запись цены.

## Ограничения

- Цена — видимая в браузере с учётом аккаунта/карты; доставка, таможня и кэшбэк не входят.
- Windows должен быть включён для появления новых точек.
- Порт 8096 — только LAN.
- Селекторы площадок требуют периодического обновления.

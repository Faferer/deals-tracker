# Deals tracker

Локальный трекер цен для Ozon, Wildberries, Яндекс Маркета, Авито, AliExpress и обычных
магазинов. Сервер хранит товары и историю цен, Windows-фетчер открывает Chrome и снимает
цену со страницы товара. ИИ-агенты работают с трекером через MCP, люди — через веб-панель.

**Новая установка:** [docs/INSTALL.md](docs/INSTALL.md).
**Правила для ИИ-агентов:** [AGENTS.md](AGENTS.md).

## Что умеет

- Добавлять товар по ссылке, задавать название, целевую цену и интервал проверки.
- Редактировать название, ссылку, цель, интервал и активность прямо на сайте.
- Удалять товары мягко: они исчезают из проверок, история цен остаётся, товар можно вернуть.
- Показывать текущую цену, минимум за 90 дней и график по каждому товару.
- Заказывать внеочередную проверку кнопкой «Проверить».
- Присылать уведомление в ntfy, когда цена опустилась до цели.
- Показывать ошибку, если Chrome закрыли во время проверки, вместо выдуманных цен.
- Работать из ИИ-агента через MCP: восемь инструментов, включая update/delete.

## Схема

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

- API и история живут на сервере, поэтому история сохраняется, даже когда Windows выключен.
- Новые точки появляются только когда Windows включён и фетчер может открыть Chrome.
- Chrome запускается только на время проверки и закрывается после чистого прогона.
  При капче он остаётся открыт, чтобы её можно было пройти.
- Фетчер не краулит весь интернет: он проверяет только товары из своего списка.
- Ошибка → задача `DealsRetry` пробует снова каждые 30 минут (не дольше 2 часов).

## Быстрый старт

```powershell
# 1. Ручной прогон: Chrome поднимется и закроется сам
cd D:\deals
powershell -ExecutionPolicy Bypass -File scripts\run-fetcher.ps1

# 2. Окно статуса (без консоли)
powershell -NoProfile -WindowStyle Hidden -File ui\status.ps1

# 3. Задачи: проверка каждые 4 часа, retry, запросы с сайта, автозапуск окна
powershell -ExecutionPolicy Bypass -File scripts\install-task.ps1
```

Полная установка сервера, Chrome-профиля и MCP — в [docs/INSTALL.md](docs/INSTALL.md).

## Веб-панель

`http://<сервер>:8096/dashboard`

Первый раз панель попросит API-ключ (`DEALS_API_KEY` из `.env`). Ключ хранится только в
localStorage браузера и отправляется в заголовке `X-API-Key`. Чтение и графики доступны
без ключа, запись — только с ним.

На панели можно:

- добавить товар: ссылка, название, цель, интервал;
- изменить любые поля, включая ссылку и интервал;
- скрыть товар кнопкой «Удалить» (история сохраняется);
- включить «показывать скрытые» и вернуть товар;
- нажать «Проверить» — сервер отметит товар к проверке.

Кнопка «Проверить» на сайте не может напрямую дёрнуть Windows. Запрос забирает задача
`DealsRequests` (раз в 5 минут) или окно статуса (сразу, если оно запущено). Если ни того,
ни другого нет, проверка произойдёт по обычному расписанию.

## MCP для ИИ

Инструменты: `deals_status`, `deals_list`, `deals_history`, `deals_add`, `deals_update`,
`deals_delete`, `deals_check_now`, `deals_graph`.

```powershell
cmdc mcp add --scope user --env DEALS_CONFIG=D:\deals\config.json `
  deals -- node D:\deals\mcp\server.js
```

Затем `/mcp` в сессии. Правило в `AGENTS.md` заставляет агента сначала смотреть трекер, а
не отвечать ценой по памяти. Скилл `deals-tracker` описывает порядок вызовов; субагент
`product-researcher` нужен для выбора товара с нуля, а не для уже отслеживаемой цены.

## API

Запись требует `X-API-Key` или cookie `deals_key`.

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/healthz` | здоровье |
| GET | `/docs` | Swagger |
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

Пример добавления:

```powershell
$cfg = Get-Content D:\deals\config.json -Raw | ConvertFrom-Json
$headers = @{ "X-API-Key" = $cfg.apiKey }
$body = @{
  name = "Sivga Lyrebird (WB)"
  url = "https://www.wildberries.ru/catalog/1353143454/detail.aspx"
  target_price = 12000
  check_interval_minutes = 240
} | ConvertTo-Json
Invoke-RestMethod -Uri "$($cfg.apiUrl)/api/products" -Method Post `
  -Headers $headers -ContentType "application/json" -Body $body
```

`PATCH` умеет очистить цель: `{"target_price": null}`. Интервал — от 15 минут до недели
(10080). URL должен быть уникальным.

## Как идёт проверка

1. `DealsFetcher` запускает `run-fetcher.ps1`.
2. Скрипт проверяет CDP на `127.0.0.1:9222`; если Chrome нет — поднимает его с профилем
   `real-deals` и ждёт порт.
3. `fetch.js` берёт `/api/due`, открывает каждый товар, ждёт загрузку, извлекает видимую
   цену (`fetcher/sources.js`), записывает точку в `/api/prices`.
4. После чистого прогона Chrome закрывается. После ошибки остаётся открыт для капчи.
5. Следующая проверка товара — по его `check_interval_minutes`.

Цена берётся видимая, с учётом аккаунта/карты: для Avito это может быть цена с оплатой
через Авито, для Ozon — с Ozon Банком. Доставка, таможня и кэшбэк не входят.

## Ошибки браузера

- **`CHROME_CLOSED`** — Chrome закрыли во время прогона. Прогон завершается как failed,
  оставшиеся товары не проверяются, в окне статуса красное «БРАУЗЕР ЗАКРЫТ».
  Нажми «Проверить» — Chrome поднимется заново.
- **`TAB_CLOSED`** — закрыли только вкладку проверки. Chrome жив, повторный запуск
  откроет новую вкладку.
- **Капча** — окно статуса даёт кнопку «Открыть страницу», после капчи нажми «Проверить».
- **`PRICE_NOT_FOUND`** — вёрстка изменилась. `node fetcher/diag.js <url>` покажет, что
  видит браузер. Новый селектор добавляется в `fetcher/sources.js`, остальное не трогай.

## Данные и бэкапы

- БД по умолчанию `/mnt/backups/deals/deals.db` на сервере (volume в `docker-compose.yml`).
- Бэкап: `server/backup.sh`, cron `15 3 * * *`, хранит 14 дней.
- Конфиг фетчера: `config.json` на Windows, в git не попадает (там API-ключ).
- Логи: `logs/fetcher-YYYY-MM-DD.log`, `logs/retry.log`, `logs/requests.log`.

## Ограничения

- Windows должен быть включён. Chrome держать открытым не нужно: скрипт поднимает его сам.
- Ozon/Яндекс Маркет иногда показывают капчу. Фетчер останавливается на антиботе, окно
  краснеет; после прохождения капчи нажми «Проверить».
- Порт 8096 — только LAN, наружу не публикуется.
- Селекторы площадок живут недолго. Это нормальная точка расширения, а не повод
  переписывать проект.

## Структура

```text
api/          FastAPI + SQLite + HTML-панель
fetcher/      Playwright-фетчер и селекторы площадок
mcp/          MCP-сервер (stdio)
scripts/      запуск, планировщик, retry, запросы с сайта, бэкап
ui/           окно статуса WPF
docs/         установка
```

## Обслуживание

```bash
ssh lxc101
cd /opt/services/deals
docker compose ps
docker compose up -d --build
docker logs deals-api --tail 50
./server/backup.sh
```

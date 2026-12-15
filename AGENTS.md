# AGENTS.md — правила для ИИ-агентов

Этот файл читают ИИ-ассистенты перед изменением проекта. Цель — **развивать существующий
трекер, а не писать его заново**.

## Сначала прочитай

1. `README.md` — что уже умеет проект и как устроен.
2. `docs/INSTALL.md` — установка, конфиги, типовые ошибки.
3. `docs/ARCHITECTURE.md` — компоненты, потоки, схема БД.
4. Этот файл — инварианты и точки расширения.

Если задача не помещается в существующую архитектуру, сначала объясни почему, предложи
минимальный дифф и только потом меняй код.

## Главный инвариант

Не переписывай проект с нуля, не меняй стек и не добавляй фреймворки без прямой просьбы.
Здесь уже есть рабочая схема:

- Python 3.12 + FastAPI + stdlib `sqlite3`, без ORM.
- Одна HTML-страница панели, встроенный CSS/JS без сборки и фронтенд-фреймворков.
- Playwright-core подключается к настоящему Chrome по CDP.
- PowerShell 5.1 на Windows, никаких внешних модулей.
- MCP-сервер на Node stdio.

## Карта файлов

| Файл | Ответственность |
|---|---|
| `api/app.py` | весь API, схема БД-инициализация, HTML-панель, графики |
| `api/schema.sql` | таблицы `products`, `prices`, `runs`, `agent_status`, `alerts` |
| `fetcher/fetch.js` | прогон: `/api/due` → Chrome → `/api/prices`, статусы ошибок |
| `fetcher/sources.js` | селекторы площадок и извлечение цены |
| `fetcher/diag.js` | диагностика одной ссылки, скриншот и найденные селекторы |
| `mcp/server.js` | восемь MCP-инструментов поверх HTTP API |
| `scripts/run-fetcher.ps1` | поднять Chrome при необходимости, запустить `fetch.js`, закрыть |
| `scripts/run-if-requested.ps1` | забрать запрос проверки с сайта, запустить фетчер |
| `scripts/retry-if-error.ps1` | повтор после ошибки, не дольше 2 часов |
| `scripts/install-task.ps1` | задачи `DealsFetcher`, `DealsRetry`, `DealsRequests`, ярлык окна |
| `scripts/common.ps1` | поиск Chrome, профиль, чтение `config.json` |
| `ui/status.ps1` | окно статуса, кнопки «Сайт», «Проверить», «Открыть страницу», «API» |
| `tests/test_api.py` | pytest: жизненный цикл товара, цены, алерты, статусы |
| `tests/sources.test.mjs` | node:test: извлечение цены с мок-DOM |
| `llms.txt`, `llms-full.txt` | карта и полный справочник для ИИ; держать в синхроне с API |

## Данные и семантика

- `products.url` уникален. `POST /api/products` с существующим URL обновляет запись, а не
  создаёт дубль.
- `DELETE /api/products/{id}` — **мягкое** удаление: `active=0`. История `prices` остаётся,
  `PATCH {"active": true}` возвращает товар. Не делай физическое удаление без просьбы.
- `target_price IS NULL` — цели нет. `PATCH {"target_price": null}` очищает цель, не
  игнорируй это поле.
- `check_interval_minutes` — 15…10080. `last_checked_at` — UTC, строка
  `YYYY-MM-DD HH:mm:ss`. Все SQL-сравнения времени идут в UTC.
- `agent_status` — одна строка `id=1`. `check_requested_at` — запрос внеочередной проверки
  с сайта. Его забирают `DealsRequests` или окно статуса и очищают через `/ack`.
- `alerts` — не чаще одного уведомления на товар в сутки.

## Что нельзя ломать

1. **Ключи не в git.** `config.json`, `.env`, `logs/`, `data/`, `.venv/` исключены.
   Не добавляй их, не печатай содержимое в документации и коммитах.
2. **Пути не хардкодить.** Windows-пути берутся из `config.json`
   (`chromeExe`, `chromeProfile`) или из `$env:USERPROFILE`. MCP находит конфиг рядом с
   собой, если не задан `DEALS_CONFIG`.
3. **Chrome принадлежит пользователю.** После `connectOverCDP` нельзя вызывать
   `browser.close()` — это закроет обычный Chrome. Закрывай только созданную страницу.
4. **Ошибки не маскировать.** Если браузер закрыли, ставь `CHROME_CLOSED`; если вкладку —
   `TAB_CLOSED`; если капча — `ANTIBOT`. Не пиши цену, которой не видел.
5. **Запись только с ключом.** `POST/PATCH/DELETE` требуют `X-API-Key` или cookie
   `deals_key`. Не ослабляй проверку.
6. **Панель без сборки.** HTML/CSS/JS живут в `api/app.py`. Не добавляй npm, React, CDN.
   Ключ в браузере — только `localStorage`, наружу не отправляй.
7. **Совместимость PowerShell 5.1.** Без тернарного оператора, `&&`, `??`, `?.` и
   модулей, которых нет в Windows по умолчанию. Все `.ps1` — UTF-8 с BOM (проверяет CI).
8. **Никаких подписей ИИ в git.** Не добавляй `Co-authored-by`, `Generated-by` и подобные
   трейлеры. Автор — владелец репозитория.

## Как расширять

### Новая площадка или изменилась вёрстка

1. `node fetcher/diag.js "<url>"` — посмотри title, body, найденные цены и скриншот.
2. Добавь источник в `fetcher/sources.js`: ветку `detectSource` и селекторы в
   `sourceSelectors`.
3. При необходимости добавь источник в `detect_source` в `api/app.py`.
4. Проверь вручную прогон и точку в `/product/{id}`.

Не меняй порядок извлечения цены без причины: сначала видимая цена, потом meta, потом
JSON-LD, потом общий fallback. Для маркетплейсов видимая цена важнее JSON-LD.

### Новое поле товара

1. Колонка в `api/schema.sql` + миграция в `init_db()` (`ALTER TABLE ...` при отсутствии).
2. Поле в `ProductIn`/`ProductPatch`/`ProductPatch.model_fields_set`.
3. `SELECT p.*` уже отдаст поле в списке; добавь его в панель и MCP, если нужно.
4. Обнови README и этот файл.

### Новая операция

API → панель → MCP → документация. Не добавляй операцию только в одном слое: агенты и
люди должны видеть одинаковые возможности.

## Проверки перед сдачей

```powershell
# Python: синтаксис и тесты
.\.venv\Scripts\python.exe -m pytest -q

# JS: синтаксис и тесты селекторов
node --check fetcher\fetch.js
node --check fetcher\sources.js
node --check mcp\server.js
node --test tests\sources.test.mjs

# PowerShell: разбор без выполнения (и BOM для CI)
$files = @('scripts\common.ps1','scripts\run-fetcher.ps1','scripts\run-if-requested.ps1',
           'scripts\retry-if-error.ps1','scripts\install-task.ps1','ui\status.ps1')
foreach ($f in $files) {
    $errs = $null
    [System.Management.Automation.Language.Parser]::ParseFile(
        (Resolve-Path $f), [ref]$null, [ref]$errs) | Out-Null
    if ($errs.Count) { "$f FAIL"; $errs } else { "$f OK" }
}
```

Зависимости для тестов: `pip install -r requirements-dev.txt`. Подробнее — `CONTRIBUTING.md`.

Перед коммитом вручную проверь: добавление, редактирование интервала, очистку цели,
удаление, восстановление, `check-now`, `/dashboard`, `/product/{id}`.

## Стиль

- Комментарии — только там, где логика неочевидна (порядок извлечения цены, CDP, UTC).
- Не добавляй «на будущее»: флаги, абстракции, конфиги, которых никто не просил.
- Не рефактори соседний код в том же диффе. Один дифф — одна задача.
- Сообщения коммитов — по делу, без упоминания ИИ.

## Если сомневаешься

Сначала посмотри, нет ли уже готового механизма: `deals_update` вместо нового endpoint,
`config.json` вместо нового флага, `sources.js` вместо нового фетчера. Скорее всего, он
уже есть.

# Установка и настройка Deals tracker

Ниже полный путь с нуля: сервер на Linux (LXC/VM), фетчер на Windows, Chrome-профиль,
планировщик, MCP и веб-панель. Если что-то уже установлено — переходи к нужному шагу.

## Что понадобится

- **Сервер**: Linux с Docker (проще всего) или Python 3.12. Подойдёт LXC/VM в локальной
  сети. Наружу порт публиковать не нужно.
- **Windows**: Windows 10/11, Google Chrome, Node.js 20 или новее, PowerShell 5.1.
- **Сеть**: Windows и сервер видят друг друга по LAN. В примерах сервер —
  `192.168.0.52`, но подставь свой адрес.

Схема:

```text
Windows Chrome (профиль real-deals, CDP 127.0.0.1:9222)
        │  playwright-core
        ▼
scripts/run-fetcher.ps1  →  fetcher/fetch.js
        │  HTTP + X-API-Key
        ▼
Linux  deals-api (FastAPI)  →  SQLite /data/deals.db
        │
        ├─ /dashboard  (добавить, изменить, удалить)
        ├─ /product/{id} (график)
        └─ MCP deals (для ИИ-агентов)
```

## Шаг 1. Сервер (Linux, Docker)

```bash
# 1. Код
sudo mkdir -p /opt/services
cd /opt/services
git clone https://github.com/Faferer/deals-tracker.git deals
cd deals

# 2. Ключ и окружение
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
# вставь ключ в .env -> DEALS_API_KEY=...
nano .env

# 3. База и бэкапы
sudo mkdir -p /mnt/backups/deals
# если хочешь другое место — поправь volume в docker-compose.yml

# 4. Запуск
docker compose up -d --build
docker compose ps
docker logs deals-api --tail 50

# 5. Проверка
curl http://127.0.0.1:8096/healthz
```

Ожидаемый ответ:

```json
{"ok":true,"products":0,"prices":0,"time":"..."}
```

Открой `http://192.168.0.52:8096/dashboard`. Панель откроется и без ключа, но для
добавления товаров нажми **API-ключ** и вставь значение `DEALS_API_KEY` из `.env`.
Ключ сохранится в localStorage этого браузера; на другом устройстве его нужно ввести снова.

### Сервер без Docker

```bash
cd /opt/services/deals
python3.12 -m venv .venv
. .venv/bin/activate
pip install -r api/requirements.txt

export DEALS_DB=/var/lib/deals/deals.db
export DEALS_API_KEY='тот-же-ключ'
mkdir -p /var/lib/deals
cd api
uvicorn app:app --host 0.0.0.0 --port 8096
```

Для автозапуска можно завернуть в systemd:

```ini
# /etc/systemd/system/deals-api.service
[Unit]
Description=Deals tracker API
After=network.target

[Service]
WorkingDirectory=/opt/services/deals/api
Environment=DEALS_DB=/var/lib/deals/deals.db
Environment=DEALS_API_KEY=change-me
ExecStart=/opt/services/deals/.venv/bin/uvicorn app:app --host 0.0.0.0 --port 8096
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now deals-api
```

## Шаг 2. Windows-фетчер

Фетчер работает на твоём компьютере, потому что площадки требуют обычный Chrome с
твоим аккаунтом. Он не краулит весь интернет: проверяет только товары из базы.

```powershell
# 1. Код
cd D:\
git clone https://github.com/Faferer/deals-tracker.git deals
cd D:\deals

# 2. Конфиг
copy config.example.json config.json
notepad config.json
```

Заполни `config.json`:

| Поле | Что писать |
|---|---|
| `apiUrl` | `http://192.168.0.52:8096` — адрес сервера |
| `apiKey` | тот же ключ, что `DEALS_API_KEY` в `.env` |
| `cdpUrl` | `http://127.0.0.1:9222` — обычно не меняется |
| `limit` | сколько товаров проверять за один прогон, по умолчанию 10 |
| `delayMinMs`, `delayMaxMs` | пауза между товарами, чтобы меньше ловить капчу |
| `chromeExe` | пусто = найти Chrome автоматически; можно указать полный путь |
| `chromeProfile` | пусто = `%USERPROFILE%\.agent-browser\profiles\real-deals` |

`config.json` и `.env` в `.gitignore` — они не должны попадать в репозиторий.

```powershell
# 3. Зависимости
cd D:\deals\fetcher
npm install
cd D:\deals\mcp
npm install
cd D:\deals

# 4. Первый ручной прогон
powershell -ExecutionPolicy Bypass -File scripts\run-fetcher.ps1
```

Скрипт сам поднимет Chrome с отдельным профилем и CDP-портом 9222, сделает проверки и
закроет Chrome после чистого прогона. Если товаров ещё нет, в логе будет `nothing due` —
это нормально, сначала добавь товар на дашборде.

## Шаг 3. Chrome-профиль и первый вход

Профиль хранится отдельно от повседневного браузера, поэтому входы на Ozon/WB не
пересекаются с обычным Chrome.

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" `
  --remote-debugging-port=9222 `
  --user-data-dir="$env:USERPROFILE\.agent-browser\profiles\real-deals"
```

Войди в Ozon, Wildberries и другие площадки, закрой окно. Профиль сохранится.

Если при проверке появилась капча:

1. Окно статуса станет красным и покажет кнопку **Открыть страницу**.
2. Пройди капчу в этом Chrome.
3. Нажми **Проверить** в окне статуса или кнопку **Проверить** у товара на дашборде.

## Шаг 4. Планировщик и окно статуса

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install-task.ps1
```

Создаются три задачи и ярлык автозапуска:

| Задача | Когда | Что делает |
|---|---|---|
| `DealsFetcher` | каждые 4 часа | обычная проверка всех товаров, у которых подошёл интервал |
| `DealsRetry` | каждые 30 минут | повтор после ошибки/капчи, но не дольше 2 часов |
| `DealsRequests` | каждые 5 минут | запускает проверку, если её попросили с сайта |
| `DealsStatus.lnk` | при входе | окно статуса, стартует скрытым |

Проверить:

```powershell
Get-ScheduledTask -TaskName "Deals*" | Format-Table TaskName,State
Get-ScheduledTaskInfo -TaskName DealsFetcher
```

Запустить вручную:

```powershell
Start-ScheduledTask -TaskName DealsFetcher
powershell -ExecutionPolicy Bypass -File scripts\run-if-requested.ps1
```

Окно статуса можно открыть без консоли:

```powershell
powershell -NoProfile -WindowStyle Hidden -File ui\status.ps1
```

В окне статуса кнопка **«Сайт»** открывает дашборд `http://<сервер>:8096/dashboard`,
кнопка **«Проверить»** запускает `DealsFetcher`, а **«API»** — Swagger. Кнопка «Сайт»
есть и в состоянии ожидания («ожидаю следующую проверку»), и при работе/ошибке.

Если `install-task.ps1` выдаёт «Access denied», запусти PowerShell от администратора.
Задачи регистрируются для текущего пользователя и не требуют отдельного сервиса.

## Шаг 5. MCP для ИИ-агента

MCP-сервер даёт агенту инструменты `deals_status`, `deals_list`, `deals_history`,
`deals_add`, `deals_update`, `deals_delete`, `deals_check_now`, `deals_graph`.

Для Command Code:

```powershell
cmdc mcp add --scope user `
  --env DEALS_CONFIG=D:\deals\config.json `
  deals -- node D:\deals\mcp\server.js

cmdc mcp list
cmdc mcp get deals
```

В некоторых установках бинарник называется `cmd` вместо `cmdc` — команда та же.
Затем перезапусти сессию и выполни `/mcp`: должен быть сервер `deals` с восемью
инструментами.

Другие клиенты (Claude Desktop, Cursor и т.п.) используют обычный JSON:

```json
{
  "mcpServers": {
    "deals": {
      "command": "node",
      "args": ["D:/deals/mcp/server.js"],
      "env": { "DEALS_CONFIG": "D:/deals/config.json" }
    }
  }
}
```

`DEALS_CONFIG` нужен, если `config.json` лежит не рядом с `mcp/server.js`.
Путь можно не указывать — сервер найдёт `../config.json` сам.

## Шаг 6. Уведомления (необязательно)

1. Создай тему на `https://ntfy.sh` или подними свой ntfy.
2. Вставь URL в `.env` на сервере: `NTFY_URL=https://ntfy.sh/твоя-тема`.
3. Перезапусти API: `docker compose up -d`.

Алерт приходит, когда цена стала меньше или равна `target_price`, не чаще раза в сутки
на товар. Цена в уведомлении — цена товара без доставки и таможни.

## Проверка после установки

- [ ] `http://192.168.0.52:8096/healthz` отвечает `ok`.
- [ ] `/dashboard` открывается, API-ключ принимается.
- [ ] Товар добавляется, редактируется и удаляется.
- [ ] «Проверить» на дашборде запускает `DealsFetcher` (в течение 5 минут или сразу из окна).
- [ ] В `/api/status` после прогона есть `last_run` и `checked > 0`.
- [ ] На `/product/{id}` появилась хотя бы одна точка.
- [ ] `cmdc mcp list` показывает `deals`.
- [ ] Окно статуса скрывается в простое и появляется при работе/ошибке.
- [ ] Кнопка «Сайт» в окне статуса открывает дашборд.

## Обновление

```bash
cd /opt/services/deals
git pull
docker compose up -d --build
```

```powershell
cd D:\deals
git pull
cd fetcher; npm install; cd ..
# задачи переустанавливать не нужно, если не менялся install-task.ps1
```

## Удаление

```powershell
Unregister-ScheduledTask -TaskName DealsFetcher -Confirm:$false
Unregister-ScheduledTask -TaskName DealsRetry -Confirm:$false
Unregister-ScheduledTask -TaskName DealsRequests -Confirm:$false
Remove-Item "$([Environment]::GetFolderPath('Startup'))\DealsStatus.lnk"
```

```bash
cd /opt/services/deals
docker compose down
# база останется в /mnt/backups/deals/deals.db — удаляй отдельно, если она больше не нужна
```

## Частые проблемы

**401 invalid api key.** `apiKey` в `config.json` на Windows не совпадает с
`DEALS_API_KEY` в `.env` на сервере. Поменяй одно из двух и перезапусти API.

**`nothing due`.** У всех товаров ещё не подошёл интервал. Кнопка «Проверить» сбрасывает
`last_checked_at` и заказывает внеочередной прогон.

**`PRICE_NOT_FOUND`.** Площадка поменяла вёрстку или не догрузила страницу. Запусти
`node fetcher/diag.js <url>`, посмотри селекторы в `fetcher/sources.js` и добавь новый
селектор. Не переписывай фетчер целиком.

**`CHROME_CLOSED` / окно «БРАУЗЕР ЗАКРЫТ».** Кто-то закрыл Chrome во время проверки.
Прогон помечается ошибкой, следующие товары не проверяются, точки не выдумываются.
Нажми «Проверить» — скрипт поднимет Chrome заново. Не закрывай Chrome, пока идёт проверка.

**`TAB_CLOSED` / «ВКЛАДКА ЗАКРЫТА».** Закрыта вкладка проверки, сам Chrome жив. Повтори
проверку кнопкой.

**MCP-сервер не стартует.** Проверь, что `npm install` выполнен в `mcp/`, а
`DEALS_CONFIG` указывает на существующий `config.json`. Запусти вручную:
`node mcp/server.js` — он должен написать `deals MCP server connected` в stderr.

**Дашборд снова просит ключ.** Ключ хранится в localStorage конкретного браузера и
профиля. Это ожидаемо; просто введи его ещё раз.

## Разработка и тесты

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
node --test tests\sources.test.mjs
```

Подробности для контрибьюторов — в `CONTRIBUTING.md`, правила для ИИ — в `AGENTS.md`,
полный технический справочник — в `docs/ARCHITECTURE.md` и `llms-full.txt`.

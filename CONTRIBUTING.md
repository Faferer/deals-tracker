# Как участвовать

Спасибо, что помогаете развивать Deals tracker. Проект специально устроен так, чтобы его
можно было расширять без переписывания: новые площадки — это селекторы, новые операции —
API + панель + MCP.

## С чего начать

1. Прочитайте `README.md`, `AGENTS.md` и `docs/ARCHITECTURE.md`.
2. Поставьте проект по `docs/INSTALL.md`.
3. Если нашли баг или площадка поменяла вёрстку, откройте issue с примером ссылки и
   выводом `node fetcher/diag.js "<url>"` (скриншот не обязателен, но помогает).

## Куда что класть

| Задача | Файлы |
|---|---|
| Новая площадка / селекторы | `fetcher/sources.js`, при необходимости `detect_source` в `api/app.py` |
| Новое поле или операция | `api/schema.sql`, `api/app.py`, панель там же, `mcp/server.js`, `README.md` |
| Ошибки/статусы фетчера | `fetcher/fetch.js`, `ui/status.ps1`, `scripts/run-*.ps1` |
| Проверки | `tests/test_api.py`, `tests/sources.test.mjs`, `.github/workflows/ci.yml` |
| Документация | `README.md`, `README.en.md`, `docs/*`, `AGENTS.md`, `llms*.txt` |

## Требования к изменениям

Перед пушем прогоните локальные проверки:

```powershell
# Python
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q

# JS
node --check fetcher\fetch.js
node --check fetcher\sources.js
node --check mcp\server.js
node --test tests\sources.test.mjs

# PowerShell: синтаксис и UTF-8 BOM
$files = @('scripts\common.ps1','scripts\run-fetcher.ps1','scripts\run-if-requested.ps1',
           'scripts\retry-if-error.ps1','scripts\install-task.ps1','ui\status.ps1')
foreach ($f in $files) {
    $errs = $null
    [System.Management.Automation.Language.Parser]::ParseFile(
        (Resolve-Path $f), [ref]$null, [ref]$errs) | Out-Null
    if ($errs.Count) { throw "$f : $($errs[0].Message)" }
}
```

Правила:

- Не переписывайте проект на другой стек и не добавляйте фронтенд-фреймворк.
- Не коммитьте `config.json`, `.env`, `logs/`, `data/`, `*.db`.
- Не добавляйте трейлеры ИИ в коммиты (`Co-authored-by`, `Generated-by` и т.п.).
- Пишите понятные сообщения пользователю на русском; код и имена — по существующему стилю.
- Один PR — одна задача. Не рефакторьте соседний код попутно.
- Для новых площадок приложите реальную ссылку, на которой проверяли извлечение цены.

## Pull Request

1. Ветка от `main`, короткое имя (`fix/wb-selector`, `feat/site-button`).
2. Тесты проходят, в описании — что проверено вручную.
3. Если меняется API или MCP — обновите таблицу в `README.md` и `llms-full.txt`.
4. Скриншоты UI приветствуются, если менялся вид панели или окна статуса.

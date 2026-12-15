# Security Policy / Политика безопасности

## Supported Versions / Поддерживаемые версии

| Version | Supported |
|---|---|
| `1.x` / `main` | :white_check_mark: Yes |
| `< 1.0` | :x: No |

## Reporting a Vulnerability / Сообщение об уязвимости

Не открывайте публичный issue с деталями эксплуатации. Сообщите приватно через
**[GitHub Private Vulnerability Reporting](https://github.com/Faferer/deals-tracker/security/advisories/new)**
(`Security` → `Advisories` → `Report a vulnerability`).

Укажите:

- затронутые файлы, endpoint или версию;
- шаги воспроизведения или минимальный PoC;
- возможное влияние и предложенное исправление.

Ожидайте подтверждение в течение **72 часов** и согласованное исправление после проверки.

## Security Model / Модель безопасности

- **LAN only.** Сервер рассчитан на домашнюю/офисную локальную сеть. Не публикуйте порт
  `8096` в интернет. Если нужен внешний доступ — только через reverse proxy с HTTPS,
  VPN или аутентификацией на уровне прокси.
- **API key.** Запись (`POST`, `PATCH`, `DELETE`) требует `X-API-Key` или cookie
  `deals_key`. Ключ задаётся в `.env` (`DEALS_API_KEY`) и в `config.json` на Windows.
  Чтение (`GET /api/products`, `/dashboard`, `/product/{id}`) намеренно открыто в LAN.
- **Secrets never committed.** `config.json`, `.env`, `logs/`, `data/`, `*.db` исключены
  `.gitignore`. Не добавляйте в репозиторий реальные ключи, URL с токенами и дампы базы.
- **Browser profile.** Фетчер использует отдельный Chrome-профиль `real-deals` с
  `--remote-debugging-port=9222` на `127.0.0.1`. Не открывайте CDP-порт наружу: любой,
  кто подключится к нему, получает управление браузером и его сессиями.
- **Dashboard key storage.** Ключ хранится в `localStorage` конкретного браузера и
  отправляется только на `apiUrl` из того же origin. Он не пишется в логи.
- **Destructive actions.** Удаление товара мягкое (`active=0`), история цен и алерты
  сохраняются. Обновление схемы выполняется идемпотентно при старте API.
- **NTFY.** Если задан `NTFY_URL`, название товара и цена уходят в выбранный ntfy-топик.
  Не используйте публичный топик с предсказуемым именем для чувствительных покупок.

## Out of scope / Вне области

- Уязвимости сторонних площадок и их антибот-защиты.
- Утечка данных из Chrome-профиля, если пользователь сам установил вредоносное
  расширение или открыл CDP-порт в сеть.
- Слабый `DEALS_API_KEY`, выбранный пользователем вручную (используйте
  `python -c "import secrets; print(secrets.token_urlsafe(32))"`).

Сборщик упаковывает Telegram-бота для Windows 10 в один .exe без зашитых токена и ID: он отправляет уведомление о старте ПК, присылает скриншоты без системных тостов и работает через локальный прокси, чтобы его можно было безопасно переносить.

Как он работает

При первом запуске (без config.env) открывает окно настройки с подсказками и сохраняет BOT_TOKEN, ADMIN_ID и прокси локально.

Ждёт локальный порт прокси (если он задан), иначе пробует подключиться напрямую.

Поднимает polling через aiogram, шлёт уведомление о включении и отдаёт inline-меню.

По /screen или кнопке временно глушит уведомления Windows через PowerShell, снимает экран через mss и отправляет PNG в чат; логи пишет в bot.log.

Как собрать

Положите bot.py и build.bat в папку без кириллицы (например, C:\Users\user\Desktop\tg_bot).

Запустите build.bat — установятся зависимости и соберётся dist\tg_bot.exe.

Запустите dist\tg_bot.exe, заполните окно настройки (создастся config.env); для автозапуска добавьте ярлык или .vbs в shell:startup.

Примичание.
Если у вас не работает телеграмм, значительно советую установить HAPP и использовать VPNчтобы у вас всё заработало, т.к. бот работает через SOCKSS прокси (по умолчанию стоит 10808).


EN
The builder packages a Telegram bot for Windows 10 into a single .exe file, without any hardcoded tokens or IDs. It sends a notification when the PC starts, captures screenshots (without triggering system toast notifications), and operates via a local proxy, making it safe to move between different environments.
How it works

Upon the first launch (if `config.env` is missing), it opens a setup window with prompts and saves the `BOT_TOKEN`, `ADMIN_ID`, and proxy settings locally.

It checks for a local proxy port (if specified); otherwise, it attempts a direct connection.

It initiates polling via `aiogram`, sends a startup notification, and displays an inline menu.

When the `/screen` command is used (or the corresponding button is pressed), it temporarily mutes Windows notifications via PowerShell, captures the screen using `mss`, and sends the resulting PNG to the chat. Logs are written to `bot.log`.

How to build (briefly)

Place `bot.py` and `build.bat` in a directory with a path containing only Latin characters (e.g., `C:\Users\user\Desktop\tg_bot`).

Run `build.bat` — this will install the necessary dependencies and generate `dist\tg_bot.exe`.

Run `dist\tg_bot.exe` and complete the setup window (this will create `config.env`). To enable automatic startup, add a shortcut or a `.vbs` script to the `shell:startup` folder.

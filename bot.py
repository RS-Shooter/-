import asyncio
import io
import os
import platform
import socket
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.filters import Command
from aiogram.types import (
    BotCommand,
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiohttp_socks import ProxyConnector
import mss
from PIL import Image


def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


CONFIG_PATH = get_app_dir() / "config.env"
LOG_PATH = get_app_dir() / "bot.log"


def setup_frozen_logging() -> None:
    if not getattr(sys, "frozen", False):
        return
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        log_fp = open(LOG_PATH, "a", encoding="utf-8", buffering=1)
        sys.stdout = log_fp
        sys.stderr = log_fp
    except Exception:
        pass


def load_env_file(path: Path = CONFIG_PATH) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def save_env_file(token: str, admin_id: str, proxy: str, path: Path = CONFIG_PATH) -> None:
    content = (
        f"BOT_TOKEN={token.strip()}\n"
        f"ADMIN_ID={admin_id.strip()}\n"
        f"HAPP_PROXY={proxy.strip()}\n"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def is_valid_config(token: str, admin_id: str) -> bool:
    return bool(token.strip()) and admin_id.strip().isdigit()


def prompt_setup_dialog(initial_token: str, initial_admin_id: str, initial_proxy: str) -> tuple[str, str, str] | None:
    """Открывает окно с подсказками и запросом BOT_TOKEN, ADMIN_ID и прокси."""
    try:
        import tkinter as tk
        from tkinter import messagebox, ttk
    except Exception:
        return None

    result: tuple[str, str, str] | None = None

    root = tk.Tk()
    root.title("Настройка Telegram-бота")
    root.geometry("580x460")
    root.minsize(520, 420)
    root.configure(bg="#111827")

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TLabel", background="#111827", foreground="#e5e7eb", font=("Segoe UI", 10))
    style.configure("Header.TLabel", font=("Segoe UI", 14, "bold"), foreground="#f9fafb")
    style.configure("Hint.TLabel", font=("Segoe UI", 9), foreground="#9ca3af")
    style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), padding=8)

    container = ttk.Frame(root, padding=18)
    container.pack(fill="both", expand=True)

    ttk.Label(container, text="Первый запуск — укажите данные бота", style="Header.TLabel").pack(anchor="w")
    ttk.Label(
        container,
        text="Данные сохранятся локально в config.env рядом с программой и не зашиваются в код.",
        style="Hint.TLabel",
    ).pack(anchor="w", pady=(2, 12))

    # Подсказка где и как достать
    guide_box = tk.LabelFrame(
        container,
        text=" Где и как достать ",
        bg="#1f2937",
        fg="#93c5fd",
        font=("Segoe UI", 9, "bold"),
        padx=10,
        pady=8,
        bd=1,
        relief="solid",
    )
    guide_box.pack(fill="x", pady=(0, 14))

    guide_text = (
        "1. Токен бота (BOT_TOKEN):\n"
        "   Откройте @BotFather в Telegram -> /newbot -> следуйте шагам -> скопируйте токен вида 123456:ABC-DEF.\n"
        "2. Ваш Admin ID (ADMIN_ID):\n"
        "   Откройте @userinfobot или @getmyid_bot в Telegram -> /start -> скопируйте числовой Id (только цифры).\n"
        "3. Локальный прокси (HAPP_PROXY):\n"
        "   По умолчанию socks5://127.0.0.1:10808 (если прокси не нужен, оставьте пустым)."
    )
    tk.Label(
        guide_box,
        text=guide_text,
        justify="left",
        anchor="w",
        bg="#1f2937",
        fg="#d1d5db",
        font=("Segoe UI", 9),
    ).pack(fill="x")

    form = ttk.Frame(container)
    form.pack(fill="x")

    ttk.Label(form, text="Токен бота (BOT_TOKEN):").pack(anchor="w")
    token_var = tk.StringVar(value=initial_token)
    token_entry = tk.Entry(form, textvariable=token_var, show="*", bg="#1f2937", fg="#f9fafb", insertbackground="#fff", relief="flat", font=("Consolas", 10))
    token_entry.pack(fill="x", ipady=6, pady=(3, 4))

    show_token_var = tk.BooleanVar(value=False)

    def toggle_token() -> None:
        token_entry.config(show="" if show_token_var.get() else "*")

    ttk.Checkbutton(form, text="Показать токен", variable=show_token_var, command=toggle_token).pack(anchor="w", pady=(0, 8))

    ttk.Label(form, text="Admin ID (только цифры):").pack(anchor="w")
    admin_var = tk.StringVar(value=initial_admin_id)
    tk.Entry(form, textvariable=admin_var, bg="#1f2937", fg="#f9fafb", insertbackground="#fff", relief="flat", font=("Consolas", 10)).pack(fill="x", ipady=6, pady=(3, 10))

    ttk.Label(form, text="Прокси (SOCKS5 / HTTP, опционально):").pack(anchor="w")
    proxy_var = tk.StringVar(value=initial_proxy)
    tk.Entry(form, textvariable=proxy_var, bg="#1f2937", fg="#f9fafb", insertbackground="#fff", relief="flat", font=("Consolas", 10)).pack(fill="x", ipady=6, pady=(3, 14))

    def on_save() -> None:
        nonlocal result
        t = token_var.get().strip()
        a = admin_var.get().strip()
        p = proxy_var.get().strip()
        if not t:
            messagebox.showwarning("Проверка", "Введите токен бота из @BotFather.", parent=root)
            return
        if not a.isdigit():
            messagebox.showwarning("Проверка", "Admin ID должен состоять только из цифр.", parent=root)
            return
        save_env_file(t, a, p)
        result = (t, a, p)
        root.destroy()

    def on_cancel() -> None:
        root.destroy()

    btns = ttk.Frame(container)
    btns.pack(fill="x", pady=(6, 0))
    ttk.Button(btns, text="Сохранить и запустить", style="Accent.TButton", command=on_save).pack(side="right")
    ttk.Button(btns, text="Отмена", command=on_cancel).pack(side="right", padx=(0, 8))

    root.protocol("WM_DELETE_WINDOW", on_cancel)
    root.mainloop()
    return result


setup_frozen_logging()
load_env_file()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID_RAW = os.getenv("ADMIN_ID", "").strip()
HAPP_PROXY = os.getenv("HAPP_PROXY", "socks5://127.0.0.1:10808").strip()

if not is_valid_config(BOT_TOKEN, ADMIN_ID_RAW):
    configured = prompt_setup_dialog(BOT_TOKEN, ADMIN_ID_RAW, HAPP_PROXY)
    if not configured:
        raise SystemExit("Настройка отменена пользователем.")
    BOT_TOKEN, ADMIN_ID_RAW, HAPP_PROXY = configured
    os.environ["BOT_TOKEN"] = BOT_TOKEN
    os.environ["ADMIN_ID"] = ADMIN_ID_RAW
    os.environ["HAPP_PROXY"] = HAPP_PROXY

ADMIN_ID = int(ADMIN_ID_RAW)
START_TIME = time.monotonic()


class ProxyAiohttpSession(AiohttpSession):
    def __init__(self, proxy_url: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self.proxy_url = proxy_url

    async def create_session(self):
        if self._session is None or self._session.closed:
            import aiohttp

            if self.proxy_url:
                connector = ProxyConnector.from_url(self.proxy_url)
                self._session = aiohttp.ClientSession(connector=connector)
            else:
                self._session = aiohttp.ClientSession()
        return self._session


def parse_proxy_host_port(proxy_url: str) -> tuple[str, int] | None:
    if not proxy_url:
        return None
    try:
        after_scheme = proxy_url.split("://", 1)[-1]
        host_port = after_scheme.split("@", 1)[-1]
        host, port_str = host_port.rsplit(":", 1)
        return host, int(port_str)
    except Exception:
        return None


def is_port_open(host: str, port: int, timeout: float = 1.0) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


async def wait_for_proxy(proxy_url: str, max_wait_sec: int = 60) -> None:
    parsed = parse_proxy_host_port(proxy_url)
    if not parsed:
        return
    host, port = parsed
    deadline = time.monotonic() + max_wait_sec
    while time.monotonic() < deadline:
        if is_port_open(host, port):
            print(f"[OK] Порт {host}:{port} доступен.")
            return
        print(f"[WAIT] Ожидаю локальный прокси {host}:{port}...")
        await asyncio.sleep(2)
    print(f"[WARN] Порт {host}:{port} не открылся за {max_wait_sec} сек.")


def set_dnd_windows(enable: bool) -> None:
    if platform.system() != "Windows":
        return
    val = 0 if enable else 1
    ps_script = (
        "try { "
        "$p='HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Notifications\\Settings'; "
        "if (-not (Test-Path $p)) { New-Item -Path $p -Force | Out-Null } "
        f"Set-ItemProperty -Path $p -Name 'NOC_GLOBAL_SETTING_TOASTS_ENABLED' -Value {val} -ErrorAction SilentlyContinue "
        "} catch {}"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
            capture_output=True,
            timeout=5,
        )
    except Exception:
        pass


def take_screenshot_bytes(all_monitors: bool = False) -> bytes:
    was_windows = platform.system() == "Windows"
    if was_windows:
        set_dnd_windows(True)
        time.sleep(0.35)
    try:
        with mss.mss() as sct:
            monitor = sct.monitors[0] if all_monitors else sct.monitors[1]
            raw = sct.grab(monitor)
            img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
            buf = io.BytesIO()
            img.save(buf, format="PNG", optimize=True)
            return buf.getvalue()
    finally:
        if was_windows:
            set_dnd_windows(False)


def main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📸 Скриншот экрана", callback_data="menu:screen_main"),
                InlineKeyboardButton(text="🖥 Все экраны", callback_data="menu:screen_all"),
            ],
            [
                InlineKeyboardButton(text="💻 Статус ПК", callback_data="menu:status"),
                InlineKeyboardButton(text="❓ Помощь", callback_data="menu:help"),
            ],
        ]
    )


def back_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅️ В главное меню", callback_data="menu:home")]]
    )


def format_menu_text() -> str:
    now_str = datetime.now().strftime("%d.%m.%Y • %H:%M:%S")
    return (
        "🖥 <b>Панель управления ПК</b>\n"
        f"<i>{platform.node()} • {now_str}</i>\n\n"
        "Выберите действие в меню ниже:"
    )


def format_status_text() -> str:
    uptime_sec = int(time.monotonic() - START_TIME)
    uptime_str = str(timedelta(seconds=uptime_sec))
    parsed = parse_proxy_host_port(HAPP_PROXY)
    if parsed:
        host, port = parsed
        proxy_state = "🟢 открыт" if is_port_open(host, port) else "🔴 закрыт"
        proxy_line = f"{HAPP_PROXY} ({proxy_state})"
    else:
        proxy_line = HAPP_PROXY or "не используется"
    return (
        "📊 <b>Состояние системы</b>\n\n"
        f"• <b>ПК:</b> <code>{platform.node()}</code>\n"
        f"• <b>ОС:</b> {platform.system()} {platform.release()}\n"
        f"• <b>Аптайм бота:</b> <code>{uptime_str}</code>\n"
        f"• <b>Прокси:</b> <code>{proxy_line}</code>"
    )


def format_help_text() -> str:
    return (
        "❓ <b>Справка</b>\n\n"
        "• /start или /menu — открыть главное меню\n"
        "• /screen — сделать скриншот экрана\n"
        "• /status — проверить статус ПК и прокси"
    )


async def send_screenshot_to_target(
    bot: Bot,
    chat_id: int,
    all_monitors: bool = False,
    status_message: Message | None = None,
) -> None:
    try:
        png_bytes = await asyncio.to_thread(take_screenshot_bytes, all_monitors)
        scope_label = "все экраны" if all_monitors else "основной экран"
        filename = f"screen_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        photo = BufferedInputFile(png_bytes, filename=filename)
        await bot.send_photo(
            chat_id=chat_id,
            photo=photo,
            caption=f"📸 <b>Скриншот ({scope_label})</b>\n🖥 <code>{platform.node()}</code>",
            parse_mode="HTML",
            reply_markup=main_menu_keyboard(),
        )
    except Exception as e:
        await bot.send_message(
            chat_id=chat_id,
            text=f"❌ Не удалось сделать скриншот: <code>{e}</code>",
            parse_mode="HTML",
            reply_markup=main_menu_keyboard(),
        )
    finally:
        if status_message:
            try:
                await status_message.delete()
            except Exception:
                pass


dp = Dispatcher()


@dp.message(Command("start", "menu"))
async def cmd_menu(message: Message) -> None:
    if not message.from_user or message.from_user.id != ADMIN_ID:
        return
    await message.answer(format_menu_text(), parse_mode="HTML", reply_markup=main_menu_keyboard())


@dp.message(Command("status"))
async def cmd_status(message: Message) -> None:
    if not message.from_user or message.from_user.id != ADMIN_ID:
        return
    await message.answer(format_status_text(), parse_mode="HTML", reply_markup=back_menu_keyboard())


@dp.message(Command("screen"))
async def cmd_screen(message: Message) -> None:
    if not message.from_user or message.from_user.id != ADMIN_ID:
        return
    wait_msg = await message.answer("⏳ <i>Делаю скриншот без уведомлений...</i>", parse_mode="HTML")
    await send_screenshot_to_target(message.bot, message.chat.id, False, wait_msg)


@dp.callback_query(F.data.startswith("menu:"))
async def on_menu_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or callback.from_user.id != ADMIN_ID:
        await callback.answer("Нет доступа", show_alert=True)
        return
    action = callback.data.split(":", 1)[1]
    await callback.answer()

    if action == "home" and callback.message:
        await callback.message.edit_text(format_menu_text(), parse_mode="HTML", reply_markup=main_menu_keyboard())
    elif action == "status" and callback.message:
        await callback.message.edit_text(format_status_text(), parse_mode="HTML", reply_markup=back_menu_keyboard())
    elif action == "help" and callback.message:
        await callback.message.edit_text(format_help_text(), parse_mode="HTML", reply_markup=back_menu_keyboard())
    elif action in ("screen_main", "screen_all") and callback.message:
        all_screens = action == "screen_all"
        wait_msg = await callback.message.answer(
            "⏳ <i>Делаю скриншот всех экранов...</i>" if all_screens else "⏳ <i>Делаю скриншот экрана...</i>",
            parse_mode="HTML",
        )
        await send_screenshot_to_target(callback.bot, callback.message.chat.id, all_screens, wait_msg)


async def setup_bot_commands(bot: Bot) -> None:
    try:
        await bot.set_my_commands(
            [
                BotCommand(command="menu", description="Открыть меню управления"),
                BotCommand(command="screen", description="Сделать скриншот экрана"),
                BotCommand(command="status", description="Статус ПК и прокси"),
            ]
        )
    except Exception:
        pass


async def on_startup(bot: Bot) -> None:
    await setup_bot_commands(bot)
    host = platform.node()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        await bot.send_message(
            chat_id=ADMIN_ID,
            text=(
                "🟢 <b>ПК включён и готов к работе</b>\n"
                f"• <b>Хост:</b> <code>{host}</code>\n"
                f"• <b>Время:</b> <code>{now_str}</code>"
            ),
            parse_mode="HTML",
            reply_markup=main_menu_keyboard(),
        )
    except Exception as e:
        print(f"[ERROR] Не удалось отправить стартовое сообщение: {repr(e)}")


async def main() -> None:
    await wait_for_proxy(HAPP_PROXY, max_wait_sec=60)
    session = ProxyAiohttpSession(proxy_url=HAPP_PROXY if HAPP_PROXY else None)
    bot = Bot(token=BOT_TOKEN, session=session)
    dp.startup.register(on_startup)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
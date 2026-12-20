@echo off
cd /d "%~dp0"

echo [1/2] Installing PyInstaller and dependencies...
python -m pip install --upgrade pip pyinstaller aiogram aiohttp aiohttp-socks pillow mss

echo [2/2] Building single-file EXE...
python -m PyInstaller --onefile --noconsole --clean --name tg_bot bot.py

echo.
echo DONE! Ready file: dist\tg_bot.exe
echo On first launch without config.env a setup window will open.
pause

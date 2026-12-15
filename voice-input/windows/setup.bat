@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul || (echo Python が見つかりません。https://www.python.org/downloads/ から Python 3.10 以降を入れてください。& pause & exit /b 1)
py -3 -m venv .venv || (pause & exit /b 1)
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt || (pause & exit /b 1)
.venv\Scripts\python -m koe --selftest || (pause & exit /b 1)
echo.
echo セットアップ完了。run.bat で起動できます。
pause

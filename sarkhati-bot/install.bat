@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul || (echo Python 3.11 یا بالاتر نصب نیست. از python.org نصب کنید و گزینه Add to PATH را بزنید. & pause & exit /b 1)
python -m venv .venv || (pause & exit /b 1)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt || (pause & exit /b 1)
python -m playwright install chromium || (pause & exit /b 1)
if not exist panel_profile.json copy panel_profile.example.json panel_profile.json >nul
echo.
echo نصب تمام شد. برای تست بدون ریسک: run.bat sim
pause

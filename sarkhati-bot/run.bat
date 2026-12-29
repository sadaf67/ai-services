@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv\Scripts\activate.bat (echo ابتدا install.bat را اجرا کنید. & pause & exit /b 1)
call .venv\Scripts\activate.bat
rem  run.bat        -> اجرای برنامه با پروفایل پنل (panel_profile.json)
rem  run.bat sim    -> اجرا روی پنل شبیه‌ساز محلی (کاملاً بی‌خطر)
rem  run.bat inspect -> کمک به پر کردن پروفایل (selectorها را از صفحه‌ی شما می‌خواند)
rem  run.bat check  -> بررسی ساعت (NTP) و کامل‌بودن پروفایل
if /i "%1"=="sim"   (python -m sarkhati ui --sim & goto :end)
if /i "%1"=="inspect" (python -m sarkhati inspect & goto :end)
if /i "%1"=="check" (python -m sarkhati check & goto :end)
python -m sarkhati ui
:end
pause

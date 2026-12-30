@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 啟動中，第一次可能要等一分鐘。
for %%p in (py python) do (
  %%p -c "" >nul 2>nul
  if not errorlevel 1 (
    start "" %%pw gluelog.pyw
    exit /b
  )
)
echo.
echo 這台電腦還沒有 Python，請先安裝：
echo   1. 複製下面這行，貼到這個視窗，按 Enter
echo      winget install 9NQ7512CXL7T -e --accept-package-agreements --accept-source-agreements
echo   2. 裝完關掉視窗，再點兩下 start.bat
echo.
cmd /k

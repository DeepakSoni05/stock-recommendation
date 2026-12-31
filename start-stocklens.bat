@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv .venv || goto failed
  ) else (
    py -3 -m venv .venv || goto failed
  )
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
echo.
echo StockLens local server: http://127.0.0.1:8000/market.html
echo Open the link in your browser. Press Ctrl+C to stop the server.
".venv\Scripts\python.exe" -m uvicorn stocklens.server:app --host 127.0.0.1 --port 8000
goto done
:failed
echo Setup failed. Install Python 3.11 or newer and check your network connection.
pause
:done
endlocal

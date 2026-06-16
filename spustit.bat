@echo off
cd /d "%~dp0app"
echo Spoustim Kaufland Letak Analyzator...
echo Aplikace bezi na: http://localhost:8000
echo Stiskni Ctrl+C pro ukonceni.
echo.
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
pause

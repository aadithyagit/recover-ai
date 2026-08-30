@echo off
echo ============================================
echo   RecoverAI - Autonomous Payment Recovery
echo   Starting application...
echo ============================================
echo.

:: Start backend
echo [1/2] Starting backend server on port 8000...
cd /d "%~dp0backend"
start "RecoverAI Backend" cmd /c "python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload"

:: Wait for backend to initialize
timeout /t 3 /nobreak > nul

:: Start frontend
echo [2/2] Starting frontend on port 3000...
cd /d "%~dp0frontend"
start "RecoverAI Frontend" cmd /c "npm run dev"

echo.
echo ============================================
echo   RecoverAI is starting up!
echo.
echo   Backend:  http://localhost:8000
echo   Frontend: http://localhost:3000
echo   API Docs: http://localhost:8000/docs
echo.
echo   Open http://localhost:3000 in your browser
echo ============================================
echo.
pause

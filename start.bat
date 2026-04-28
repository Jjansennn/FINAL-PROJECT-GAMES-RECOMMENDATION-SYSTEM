@echo off
echo ==========================================
echo 🎮 Starting Game Recommender System
echo ==========================================
echo.

REM Check if virtual environment exists
if not exist "venv" (
    echo ❌ Virtual environment not found. Please run setup.bat first
    pause
    exit /b 1
)

REM Check if models exist
if not exist "models" (
    echo ❌ Models directory not found. Please run setup.bat first
    pause
    exit /b 1
)

echo 🚀 Starting Flask API on http://localhost:5000
echo 🚀 Starting Laravel on http://localhost:8000
echo.
echo Press Ctrl+C to stop all services
echo.

REM Start Flask API in new window
start "Flask API" cmd /k "venv\Scripts\activate.bat && python api/app.py"

REM Wait for Flask to start
timeout /t 3 /nobreak >nul

REM Start Laravel in new window
start "Laravel App" cmd /k "cd laravel-app && php artisan serve"

echo.
echo ✅ Both services started in separate windows
echo.
echo 📱 Open http://localhost:8000 in your browser
echo.
echo To stop: Close both command windows
echo.
pause

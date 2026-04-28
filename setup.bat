@echo off
echo ==========================================
echo 🎮 Game Recommender System - Auto Setup
echo ==========================================
echo.

REM Step 1: Python Virtual Environment
echo 📦 Step 1/7: Creating Python virtual environment...
python -m venv venv
if %errorlevel% neq 0 (
    echo ❌ Failed to create virtual environment
    exit /b 1
)

REM Activate virtual environment
echo ✅ Activating virtual environment...
call venv\Scripts\activate.bat

REM Step 2: Install Python Dependencies
echo.
echo 📦 Step 2/7: Installing Python dependencies...
pip install -r requirements.txt --quiet
if %errorlevel% neq 0 (
    echo ❌ Failed to install Python dependencies
    exit /b 1
)
echo ✅ Python dependencies installed

REM Step 3: Train Models
echo.
echo 🤖 Step 3/7: Training ML models (this may take a few minutes)...
python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=600 notebook/game_recommender_system.ipynb
if %errorlevel% neq 0 (
    echo ❌ Failed to train models
    exit /b 1
)
echo ✅ Models trained and exported to models/

REM Step 4: Laravel Dependencies
echo.
echo 📦 Step 4/7: Installing Laravel dependencies...
cd laravel-app
call composer install --quiet --no-interaction
if %errorlevel% neq 0 (
    echo ❌ Failed to install Composer dependencies
    exit /b 1
)
echo ✅ Composer dependencies installed

call npm install --silent
if %errorlevel% neq 0 (
    echo ❌ Failed to install npm dependencies
    exit /b 1
)
echo ✅ npm dependencies installed

REM Step 5: Laravel Environment
echo.
echo ⚙️  Step 5/7: Configuring Laravel environment...
if not exist .env (
    copy .env.example .env
    echo ✅ .env file created
)

php artisan key:generate --force
if %errorlevel% neq 0 (
    echo ❌ Failed to generate application key
    exit /b 1
)
echo ✅ Application key generated

REM Step 6: Database Migration
echo.
echo 🗄️  Step 6/7: Running database migrations...
php artisan migrate --force
if %errorlevel% neq 0 (
    echo ❌ Failed to run migrations
    exit /b 1
)
echo ✅ Database migrated

REM Step 7: Build Assets
echo.
echo 🎨 Step 7/7: Building frontend assets...
call npm run build
if %errorlevel% neq 0 (
    echo ❌ Failed to build assets
    exit /b 1
)
echo ✅ Assets built

cd ..

echo.
echo ==========================================
echo ✅ Setup Complete!
echo ==========================================
echo.
echo To start the application, run:
echo   start.bat
echo.
pause

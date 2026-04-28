#!/bin/bash

echo "=========================================="
echo "🎮 Game Recommender System - Auto Setup"
echo "=========================================="
echo ""

# Step 1: Python Virtual Environment
echo "📦 Step 1/7: Creating Python virtual environment..."
python -m venv venv
if [ $? -ne 0 ]; then
    echo "❌ Failed to create virtual environment"
    exit 1
fi

# Activate virtual environment
echo "✅ Activating virtual environment..."
source venv/Scripts/activate

# Step 2: Install Python Dependencies
echo ""
echo "📦 Step 2/7: Installing Python dependencies..."
pip install -r requirements.txt --quiet
if [ $? -ne 0 ]; then
    echo "❌ Failed to install Python dependencies"
    exit 1
fi
echo "✅ Python dependencies installed"

# Step 3: Train Models
echo ""
echo "🤖 Step 3/7: Training ML models (this may take a few minutes)..."
python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.timeout=600 notebook/game_recommender_system.ipynb
if [ $? -ne 0 ]; then
    echo "❌ Failed to train models"
    exit 1
fi
echo "✅ Models trained and exported to models/"

# Step 4: Laravel Dependencies
echo ""
echo "📦 Step 4/7: Installing Laravel dependencies..."
cd laravel-app
composer install --quiet --no-interaction
if [ $? -ne 0 ]; then
    echo "❌ Failed to install Composer dependencies"
    exit 1
fi
echo "✅ Composer dependencies installed"

npm install --silent
if [ $? -ne 0 ]; then
    echo "❌ Failed to install npm dependencies"
    exit 1
fi
echo "✅ npm dependencies installed"

# Step 5: Laravel Environment
echo ""
echo "⚙️  Step 5/7: Configuring Laravel environment..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo "✅ .env file created"
fi

php artisan key:generate --force
if [ $? -ne 0 ]; then
    echo "❌ Failed to generate application key"
    exit 1
fi
echo "✅ Application key generated"

# Step 6: Database Migration
echo ""
echo "🗄️  Step 6/7: Running database migrations..."
php artisan migrate --force
if [ $? -ne 0 ]; then
    echo "❌ Failed to run migrations"
    exit 1
fi
echo "✅ Database migrated"

# Step 7: Build Assets
echo ""
echo "🎨 Step 7/7: Building frontend assets..."
npm run build
if [ $? -ne 0 ]; then
    echo "❌ Failed to build assets"
    exit 1
fi
echo "✅ Assets built"

cd ..

echo ""
echo "=========================================="
echo "✅ Setup Complete!"
echo "=========================================="
echo ""
echo "To start the application, run:"
echo "  ./start.sh"
echo ""

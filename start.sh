#!/bin/bash

echo "=========================================="
echo "🎮 Starting Game Recommender System"
echo "=========================================="
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "❌ Virtual environment not found. Please run ./setup.sh first"
    exit 1
fi

# Check if models exist
if [ ! -d "models" ]; then
    echo "❌ Models directory not found. Please run ./setup.sh first"
    exit 1
fi

echo "🚀 Starting Flask API on http://localhost:5000"
echo "🚀 Starting Laravel on http://localhost:8000"
echo ""
echo "Press Ctrl+C to stop all services"
echo ""

# Activate virtual environment and start Flask API in background
source venv/Scripts/activate
python api/app.py &
FLASK_PID=$!

# Wait for Flask to start
sleep 3

# Start Laravel
cd laravel-app
php artisan serve &
LARAVEL_PID=$!

cd ..

# Wait for both processes
wait $FLASK_PID $LARAVEL_PID

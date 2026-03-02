#!/bin/bash

# --- Helper Functions ---
error_exit() {
    echo -e "\033[0;31m[ERROR] $1\033[0m" >&2
    echo -e "\033[0;33m[RESOLUTION] $2\033[0m" >&2
    exit 1
}

echo "======================================"
echo " Starting SF-Agentic-Delivery-OS"
echo "======================================"

# --- Pre-flight Checks ---
if [ ! -d "backend/venv" ]; then
    error_exit "Backend virtual environment missing." "Run ./setup.sh first to install backend dependencies."
fi

if [ ! -d "frontend/node_modules" ]; then
    error_exit "Frontend node_modules missing." "Run ./setup.sh first to install frontend dependencies."
fi

# Function to clean up background processes on exit
cleanup() {
    echo ""
    echo -e "\033[0;33mShutting down services gracefully...\033[0m"
    kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null
    exit
}

# Register the cleanup function to run when the script receives SIGINT (Ctrl+C) or SIGTERM
trap cleanup SIGINT SIGTERM

# --- 1. Start Backend ---
echo "Starting Backend API Server on port 8000..."
cd backend
# Check if uvicorn is actually installed in the venv before starting
if ! ./venv/bin/python -c "import uvicorn" 2>/dev/null; then
    error_exit "uvicorn not found in virtual environment." "Run ./setup.sh to reinstall backend dependencies."
fi
(source venv/bin/activate && uvicorn main:app --port 8000) &
BACKEND_PID=$!
cd ..

# Wait a moment for the backend to initialize
sleep 2

# --- 2. Start Frontend ---
echo "Starting Frontend Development Server..."
cd frontend
npm run dev &
FRONTEND_PID=$!
cd ..

echo "======================================"
echo -e "\033[0;32m Services are running!\033[0m"
echo " Backend API: http://localhost:8000/api"
echo " Frontend UI: http://localhost:5173"
echo ""
echo -e "\033[0;33m Press Ctrl+C to stop all services.\033[0m"
echo "======================================"

wait

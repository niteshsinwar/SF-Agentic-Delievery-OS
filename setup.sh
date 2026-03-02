#!/bin/bash

# Exit immediately if a command exits with a non-zero status
set -e

# --- Helper Functions ---
error_exit() {
    echo -e "\033[0;31m[ERROR] $1\033[0m" >&2
    echo -e "\033[0;33m[RESOLUTION] $2\033[0m" >&2
    exit 1
}

command_exists() {
    command -v "$1" >/dev/null 2>&1
}

echo "======================================"
echo " Setting up SF-Agentic-Delivery-OS"
echo "======================================"
echo ""

# --- System Requirements Checking ---
echo "Checking system requirements..."

if ! command_exists node; then
    error_exit "Node.js is not installed." "Please install Node.js (v18+) from https://nodejs.org/"
fi

if ! command_exists npm; then
    error_exit "npm is not installed." "npm is usually installed with Node.js. Please verify your Node installation."
fi

# Detect Python version
PYTHON_CMD=""
if command_exists python3.11; then
    PYTHON_CMD="python3.11"
elif command_exists python3; then
    PYTHON_CMD="python3"
else
    error_exit "Python 3 is not installed." "Please install Python 3.11+ from https://www.python.org/downloads/"
fi

echo -e "\033[0;32m✓ Requirements met! (Node, npm, Python)\033[0m"
echo ""

# --- 1. Backend Setup ---
echo "[1/2] Setting up Backend (FastAPI)..."
cd backend

if [ ! -d "venv" ]; then
    echo "Creating Python virtual environment using $PYTHON_CMD..."
    if ! $PYTHON_CMD -m venv venv; then
        error_exit "Failed to create virtual environment." "Ensure your Python installation includes the 'venv' module (e.g., sudo apt install python3.11-venv on Ubuntu)."
    fi
else
    echo "Virtual environment already exists."
fi

echo "Activating virtual environment and installing dependencies..."
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Check for .env file
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        echo ""
        echo -e "\033[0;33m⚠ No .env file found. Creating from .env.example...\033[0m"
        cp .env.example .env
        echo -e "\033[0;33m  Please edit backend/.env with your API keys and database URL\033[0m"
    fi
fi

# Deactivate to return to a clean state for the next step
deactivate
cd ..
echo -e "\033[0;32m✓ Backend setup complete!\033[0m"

# --- 2. Frontend Setup ---
echo ""
echo "[2/2] Setting up Frontend (React/Vite)..."
cd frontend

echo "Installing Node.js dependencies..."
if ! npm install; then
     error_exit "npm install failed." "Try deleting frontend/node_modules and frontend/package-lock.json, then run this script again."
fi

cd ..
echo -e "\033[0;32m✓ Frontend setup complete!\033[0m"

echo ""
echo "======================================"
echo -e "\033[0;32m Setup Finished Successfully!\033[0m"
echo " You can now run the project using:"
echo " ./start.sh"
echo "======================================"

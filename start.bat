@echo off
title Pioneer API Key Rotator Service
echo ===================================================
echo   Starting Pioneer API Key Rotator & Passthrough
echo ===================================================

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not added to PATH.
    echo Please install Python 3.8+ and try again.
    pause
    exit /b 1
)

:: Check for virtual environment .venv
if not exist ".venv" (
    echo [INFO] Virtual environment not found. Creating one...
    python -m venv .venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo [INFO] Virtual environment created successfully.
)

:: Activate virtual environment
echo [INFO] Activating virtual environment...
call .venv\Scripts\activate

:: Install/Upgrade dependencies
echo [INFO] Checking and installing dependencies...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

:: Start the application
echo [INFO] Starting the application server...
python app.py

if %errorlevel% neq 0 (
    echo [ERROR] The application stopped unexpectedly.
    pause
)

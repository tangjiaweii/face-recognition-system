@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Face Recognition System

:: Find Python
set PYTHON_CMD=
py --version >nul 2>&1 && set PYTHON_CMD=py
if "%PYTHON_CMD%"=="" python --version >nul 2>&1 && set PYTHON_CMD=python
if "%PYTHON_CMD%"=="" python3 --version >nul 2>&1 && set PYTHON_CMD=python3
if "%PYTHON_CMD%"=="" (
    echo [ERROR] Python not found!
    pause
    exit /b 1
)

echo ============================================
echo   Face Recognition System
echo ============================================
echo.
echo   Starting server...
echo   Browser will open automatically...
echo.
echo   Admin: admin / admin123
echo   Press Ctrl+C to stop
echo ============================================
echo.

%PYTHON_CMD% app.py
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Failed to start. Run install.bat first.
    echo.
    pause
)

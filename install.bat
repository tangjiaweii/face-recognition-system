@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo   Face Recognition System Installer
echo ============================================
echo.

:: Try different Python commands
set PYTHON_CMD=

py --version >nul 2>&1
if %errorlevel% equ 0 (
    set PYTHON_CMD=py
    goto :found_python
)

python --version >nul 2>&1
if %errorlevel% equ 0 (
    set PYTHON_CMD=python
    goto :found_python
)

python3 --version >nul 2>&1
if %errorlevel% equ 0 (
    set PYTHON_CMD=python3
    goto :found_python
)

echo [ERROR] Python not found!
echo.
echo Please install Python 3.8+ from https://www.python.org/downloads/
echo Make sure to check "Add Python to PATH" during installation.
echo.
pause
exit /b 1

:found_python
echo [OK] Python found: %PYTHON_CMD%
%PYTHON_CMD% --version

echo.
echo [Step 1/3] Installing dependencies...
echo.
%PYTHON_CMD% -m pip install flask flask-cors opencv-python opencv-contrib-python numpy Pillow werkzeug
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Failed to install dependencies
    pause
    exit /b 1
)

echo.
echo [Step 2/3] Creating desktop shortcut...
echo Set oWS = WScript.CreateObject("WScript.Shell") > "%temp%\shortcut.vbs"
echo sLinkFile = oWS.SpecialFolders("Desktop") ^& "\FaceRecognition.lnk" >> "%temp%\shortcut.vbs"
echo Set oLink = oWS.CreateShortcut(sLinkFile) >> "%temp%\shortcut.vbs"
echo oLink.TargetPath = "%CD%\start.bat" >> "%temp%\shortcut.vbs"
echo oLink.WorkingDirectory = "%CD%" >> "%temp%\shortcut.vbs"
echo oLink.Description = "Face Recognition System" >> "%temp%\shortcut.vbs"
echo oLink.Save >> "%temp%\shortcut.vbs"
cscript //nologo "%temp%\shortcut.vbs"
del "%temp%\shortcut.vbs"

echo.
echo [Step 3/3] Initializing database...
%PYTHON_CMD% -c "import sys; sys.path.insert(0,'backend'); from models import init_db; init_db()"

echo.
echo ============================================
echo   Installation Complete!
echo ============================================
echo.
echo   Desktop shortcut: FaceRecognition
echo   Double-click start.bat to run
echo.
echo   URL: http://127.0.0.1:5000
echo   Admin: admin / admin123
echo.
echo ============================================
echo.
pause

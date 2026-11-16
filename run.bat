@echo off
chcp 65001 > nul
title Auto Code Redeemer (Administrator)

:: 1. Kiem tra va yeu cau quyen Administrator (Can thiet cho Where Winds Meet)
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo ========================================================
    echo   AUTO CODE REDEEMER - TOOL TU DONG NHAP GIFTCODE
    echo ========================================================
    echo.
    echo [THONG BAO] Where Winds Meet chay voi quyen Administrator.
    echo Dang yeu cau quyen Administrator de cho phep click chuot vao game...
    powershell -Command "Start-Process cmd -ArgumentList '/c \"\"%~f0\"\"' -Verb RunAs"
    exit /b
)

:: Chuyen thu muc lam viec ve dung thu muc cua tool
cd /d "%~dp0"

echo ========================================================
echo     AUTO CODE REDEEMER - TOOL TU DONG NHAP GIFTCODE
echo               [CHAY VOI QUYEN ADMIN]
echo ========================================================
echo.
echo Dang kiem tra moi truong va thu vien...
python -c "import cv2, numpy, mss, pydirectinput, pynput, PIL" 2>nul
if errorlevel 1 (
    echo [THONG BAO] Dang tu dong cai dat cac thu vien can thiet tu requirements.txt...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo [LOI] Khong the cai dat thu vien! Vui long kiem tra ket noi Internet.
        pause
        exit /b 1
    )
)

echo Dang khoi dong cong cu...
python main.py
if errorlevel 1 (
    echo.
    echo [LOI] Khong the khoi dong tool!
    pause
)

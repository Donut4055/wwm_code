@echo off
chcp 65001 > nul
title Build WWM Code Redeemer App
echo ========================================================
echo        DONG GOI UNG DUNG WWM CODE REDEEMER (.EXE)
echo ========================================================
echo.
echo Dang tien hanh dong goi bang PyInstaller...
pyinstaller -y --clean --onefile --windowed --uac-admin --icon "assets/icon.ico" --add-data "assets;assets" --name "WWM_Code_Redeemer" main.py
if errorlevel 1 (
    echo.
    echo [LOI] Khong the dong goi ung dung!
    pause
    exit /b 1
)
echo.
echo ========================================================
echo [HOAN TAT] File thuc thi da duoc tao tai:
echo dist\WWM_Code_Redeemer.exe
echo ========================================================
pause

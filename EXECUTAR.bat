@echo off
chcp 65001 >nul
echo ========================================
echo   GICAR Login Tester
echo ========================================
echo.

REM Obtenir el directori on està el script
set "APP_DIR=%~dp0"
cd /d "%APP_DIR%"

REM Comprovar si hi ha Python local
if exist "%APP_DIR%python\python.exe" (
    echo ✅ Utilitzant Python local
    set "PYTHON_EXE=%APP_DIR%python\python.exe"
    set "PATH=%APP_DIR%python;%APP_DIR%python\Scripts;%PATH%"
) else (
    REM Comprovar si Python està instal·lat al sistema
    python --version >nul 2>&1
    if %errorlevel% neq 0 (
        echo ❌ Python no trobat!
        echo.
        echo Executa primer INSTALAR.bat per instal·lar Python i les dependències.
        echo.
        pause
        goto :EOF
    )
    echo ✅ Utilitzant Python del sistema
    set "PYTHON_EXE=python"
)

echo 🚀 Iniciant aplicació...
echo.

REM Executar Streamlit
"%PYTHON_EXE%" -m streamlit run "%APP_DIR%streamlit_app.py"

if %errorlevel% neq 0 (
    echo.
    echo ❌ Error executant l'aplicació
    echo.
    echo Possibles solucions:
    echo 1. Executa INSTALAR.bat per reinstal·lar dependències
    echo 2. Comprova que tens connexió a internet
    echo.
    pause
)

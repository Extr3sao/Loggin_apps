@echo off
chcp 65001 >nul
echo ========================================
echo   GICAR Login Tester - Instal·lador
echo ========================================
echo.

REM Obtenir el directori on està el script
set "APP_DIR=%~dp0"
cd /d "%APP_DIR%"

echo 📁 Directori d'instal·lació: %APP_DIR%
echo.

REM Comprovar si Python està instal·lat
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ⚠️  Python no detectat al sistema
    echo.
    echo Opcions:
    echo 1. Instal·lar Python automàticament ^(recomanat^)
    echo 2. Descarregar Python manualment
    echo 3. Sortir
    echo.
    choice /C 123 /M "Selecciona una opció"
    
    if errorlevel 3 goto :EOF
    if errorlevel 2 (
        echo.
        echo 🌐 Obre el navegador i descarrega Python 3.12 de:
        echo    https://www.python.org/downloads/
        echo.
        echo Després d'instal·lar Python, torna a executar aquest script.
        start https://www.python.org/downloads/
        pause
        goto :EOF
    )
    if errorlevel 1 (
        echo.
        echo 📥 Descarregant Python 3.12...
        echo    ^(Això pot trigar uns minuts^)
        
        REM Crear carpeta temporal
        if not exist "%APP_DIR%temp" mkdir "%APP_DIR%temp"
        
        REM Descarregar Python embeddable
        powershell -Command "& {[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.12.1/python-3.12.1-embed-amd64.zip' -OutFile '%APP_DIR%temp\python.zip'}"
        
        if %errorlevel% neq 0 (
            echo ❌ Error descarregant Python
            pause
            goto :EOF
        )
        
        echo ✅ Python descarregat
        echo.
        echo 📦 Descomprimint Python...
        
        REM Descomprimir Python
        powershell -Command "& {Expand-Archive -Path '%APP_DIR%temp\python.zip' -DestinationPath '%APP_DIR%python' -Force}"
        
        if %errorlevel% neq 0 (
            echo ❌ Error descomprimint Python
            pause
            goto :EOF
        )
        
        echo ✅ Python instal·lat a: %APP_DIR%python
        
        REM Netejar fitxers temporals
        rmdir /s /q "%APP_DIR%temp"
        
        REM Configurar pip
        echo.
        echo 📦 Configurant pip...
        "%APP_DIR%python\python.exe" -m ensurepip
        
        REM Afegir Python al PATH temporalment
        set "PATH=%APP_DIR%python;%APP_DIR%python\Scripts;%PATH%"
        set "PYTHON_EXE=%APP_DIR%python\python.exe"
    )
) else (
    echo ✅ Python detectat
    python --version
    set "PYTHON_EXE=python"
)

echo.
echo 📦 Instal·lant dependències...
echo    ^(Això pot trigar 2-5 minuts^)
echo.

REM Instal·lar dependències
"%PYTHON_EXE%" -m pip install --upgrade pip
"%PYTHON_EXE%" -m pip install -r "%APP_DIR%requirements.txt"

if %errorlevel% neq 0 (
    echo.
    echo ❌ Error instal·lant dependències
    pause
    goto :EOF
)

echo.
echo 📦 Instal·lant navegadors de Playwright...
"%PYTHON_EXE%" -m playwright install chromium

if %errorlevel% neq 0 (
    echo.
    echo ⚠️  Advertència: Error instal·lant navegadors
    echo    L'aplicació pot no funcionar correctament
)

echo.
echo ========================================
echo   ✅ INSTAL·LACIÓ COMPLETADA!
echo ========================================
echo.
echo Per executar l'aplicació:
echo    1. Fes doble clic a EXECUTAR.bat
echo    2. O executa: python streamlit_app.py
echo.
echo Vols executar l'aplicació ara? ^(S/N^)
choice /C SN /M "Executar ara"

if errorlevel 2 goto :EOF
if errorlevel 1 (
    echo.
    echo 🚀 Iniciant GICAR Login Tester...
    call "%APP_DIR%EXECUTAR.bat"
)

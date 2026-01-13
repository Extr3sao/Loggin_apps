@echo off
REM Script per crear un accés directe que executa l'aplicació sense consola

echo Creant accés directe...

REM Crear accés directe amb PowerShell
powershell -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%~dp0GICAR Login Tester.lnk'); $Shortcut.TargetPath = '%~dp0EXECUTAR_SILENCIÓS.vbs'; $Shortcut.WorkingDirectory = '%~dp0'; $Shortcut.IconLocation = '%~dp0logo\icon.ico'; $Shortcut.Description = 'GICAR Login Tester - Sense Consola'; $Shortcut.Save()"

if exist "%~dp0GICAR Login Tester.lnk" (
    echo.
    echo ✅ Accés directe creat correctament!
    echo.
    echo 📌 Pots utilitzar "GICAR Login Tester.lnk" per executar l'aplicació sense veure la consola.
    echo.
) else (
    echo.
    echo ❌ Error creant l'accés directe
    echo.
)

pause

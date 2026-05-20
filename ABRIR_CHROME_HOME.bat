@echo off
echo Abriendo Chrome con modo debug...
echo.

:: Buscar Chrome en las rutas mas comunes
set CHROME=""
if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" (
    set CHROME="C:\Program Files\Google\Chrome\Application\chrome.exe"
)
if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" (
    set CHROME="C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
)

if %CHROME%=="" (
    echo No se encontro Chrome. Busca chrome.exe en tu PC y edita este archivo.
    pause
    exit
)

echo Cerrando Chrome si estaba abierto...
taskkill /f /im chrome.exe >nul 2>&1
timeout /t 2 >nul

echo Abriendo Chrome en modo debug...
start "" %CHROME% --remote-debugging-port=9222 --user-data-dir="%APPDATA%\ChromeDebug" https://x.com/home

echo.
echo Chrome abierto. Inicia sesion en Twitter si hace falta.
echo Cuando estes en el home, corre HOME_FOLLOW.bat
echo.
pause

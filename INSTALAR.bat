@echo off
echo ╔══════════════════════════════════════════╗
echo ║   Instalacion Twitter AI Bot (Ollama)    ║
echo ╚══════════════════════════════════════════╝
echo.

echo Python encontrado en:
where python
echo.

echo [1/3] Instalando librerias Python...
python -m pip install --upgrade pip
python -m pip install playwright openai python-dotenv
echo.

echo [2/3] Instalando Chromium para Playwright...
python -m playwright install chromium
echo.

echo [3/3] Descargando modelo DeepSeek en Ollama...
echo (Necesitas tener Ollama instalado: https://ollama.com/download)
echo.
ollama pull deepseek-r1:32b

echo.
echo ══════════════════════════════════════════
echo  Listo! Ahora doble click en FOLLOW_LOOP.bat
echo ══════════════════════════════════════════
pause

@echo off
python -m playwright install chromium >nul 2>&1
python follow_loop.py
pause

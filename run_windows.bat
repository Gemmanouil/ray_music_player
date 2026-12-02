@echo off
rem Ray Music Player for Windows - double-click to start (no console window).
rem First time only:   py -m pip install -r requirements.txt
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw ray.py %*) || (start "" pythonw ray.py %*)

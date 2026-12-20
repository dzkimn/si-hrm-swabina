@echo off
cd /d "%~dp0"
echo Memulai SI-HRM PT. Swabina Gatra pada http://127.0.0.1:8500 ...
python -m uvicorn server:app --host 127.0.0.1 --port 8500
pause

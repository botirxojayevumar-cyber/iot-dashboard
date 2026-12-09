@echo off
REM One-click demo for Windows: venv, dependencies, tests, dashboard.
REM Usage: start_demo.bat            (real broker 192.168.232.253)
REM        start_demo.bat localhost  (own broker, e.g. Mosquitto + tools\simulator.py)
cd /d "%~dp0"
if not exist .venv (
  python -m venv .venv || (echo Python 3.10+ is required: https://www.python.org/downloads/ & pause & exit /b 1)
)
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements-dev.txt || (pause & exit /b 1)
echo.
echo === Automated tests ===
python -m pytest || (echo Tests failed & pause & exit /b 1)
echo.
echo === RAG knowledge base ===
python agent\agent.py build-kb
python agent\agent.py search "reconnect after broker connection lost" -k 2
if not "%~1"=="" set MQTT_HOST=%~1
echo.
echo === Dashboard: http://localhost:5000  (Ctrl+C to stop) ===
start "" http://localhost:5000
python app.py

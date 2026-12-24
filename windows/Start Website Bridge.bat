@echo off
title JARVIS website bridge
cd /d "%~dp0"
if exist "python\python.exe" (
  "python\python.exe" web_bridge.py
) else (
  py web_bridge.py 2>nul || python web_bridge.py
)
pause

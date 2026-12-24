@echo off
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
python\python.exe record_my_voice.py

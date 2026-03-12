@echo off
cd /d "%~dp0"
call grammar\Scripts\activate.bat
start pythonw grammar.py
exit
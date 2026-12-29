@echo off
cd /d "%~dp0"
runtime\python.exe check_windows.py --video sample.mp4
pause

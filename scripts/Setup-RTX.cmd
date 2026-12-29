@echo off
cd /d "%~dp0"
echo Download NVIDIA CUDA 12 and cuDNN 9 from PyPI for this application only.
echo Requires internet, NVIDIA driver and 6 GiB free. See WINDOWS.md for licenses.
choice /M "Continue"
if errorlevel 2 exit /b
runtime\python.exe setup_gpu.py
pause

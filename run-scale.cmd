@echo off
rem Mi scale tool. No arguments = watch weighings (Ctrl+C to stop). Try: run-scale.cmd --help
"%~dp0.venv\Scripts\python.exe" "%~dp0miscale.py" %*

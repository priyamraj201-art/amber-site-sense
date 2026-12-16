@echo off
rem Amber from the terminal on Windows: amber --help (see scripts/amber_cli.py)
"%~dp0.venv\Scripts\python.exe" "%~dp0scripts\amber_cli.py" %*

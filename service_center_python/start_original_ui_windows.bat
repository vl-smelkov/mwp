@echo off
setlocal
cd /d "%~dp0"
python main_original_ui.py
if errorlevel 1 (
  echo.
  echo Application failed. See the error above.
  pause
)

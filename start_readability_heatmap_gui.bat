@echo off
setlocal
cd /d "%~dp0"

where pythonw >nul 2>nul
if %errorlevel%==0 (
  start "" pythonw "%~dp0run_readability_heatmap_gui.py"
) else (
  start "" python "%~dp0run_readability_heatmap_gui.py"
)

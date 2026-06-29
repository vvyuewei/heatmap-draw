@echo off
setlocal

cd /d "%~dp0"

set "CSV_FILE=%~1"
if "%CSV_FILE%"=="" (
  echo Drag a CSV file onto this BAT, or enter the CSV path below.
  set /p "CSV_FILE=CSV file: "
)

if "%CSV_FILE%"=="" (
  echo No CSV file was provided.
  pause
  exit /b 1
)

set "TITLE=Traditional LC"
set /p "TITLE=Title [Traditional LC]: "
if "%TITLE%"=="" set "TITLE=Traditional LC"

set "YSCALE=log"
set /p "YSCALE=Y scale: log or linear [log]: "
if "%YSCALE%"=="" set "YSCALE=log"

set "THRESHOLD=3"
set /p "THRESHOLD=Threshold [3]: "
if "%THRESHOLD%"=="" set "THRESHOLD=3"

set "VMIN="
set /p "VMIN=Color vmin, blank for auto: "

set "VMAX="
set /p "VMAX=Color vmax, blank for auto: "

set "HC=y"
set /p "HC=High contrast centered at threshold? y/n [y]: "
if "%HC%"=="" set "HC=y"

set "EXTRA_ARGS="
if /i "%HC%"=="y" set "EXTRA_ARGS=--high-contrast"
if not "%VMIN%"=="" set "EXTRA_ARGS=%EXTRA_ARGS% --vmin %VMIN%"
if not "%VMAX%"=="" set "EXTRA_ARGS=%EXTRA_ARGS% --vmax %VMAX%"

python "%~dp0plot_readability_heatmap.py" ^
  --input "%CSV_FILE%" ^
  --output-dir "%~dp0output_heatmap" ^
  --title "%TITLE%" ^
  --y-scale "%YSCALE%" ^
  --threshold %THRESHOLD% ^
  %EXTRA_ARGS%

echo.
pause

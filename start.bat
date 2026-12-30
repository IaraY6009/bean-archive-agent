@echo off
chcp 65001 >nul
cd /d "%~dp0"
where uv >nul 2>nul
if errorlevel 1 goto nouv
if not exist web\dist\index.html (
  pushd web
  call npm ci
  call npm run build
  popd
)
uv run --no-dev --group ocr run.py
pause
exit /b
:nouv
echo uv is required. Run this in PowerShell, then try again:  winget install astral-sh.uv
pause

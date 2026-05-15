@echo off
setlocal

set "PROJECT_PYTHON=%~dp0..\.python312\python.exe"

if exist "%PROJECT_PYTHON%" (
  set "PYTHON_EXE=%PROJECT_PYTHON%"
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Python is not installed or not in PATH.
    exit /b 1
  )
  set "PYTHON_EXE=python"
)

"%PYTHON_EXE%" -m venv --clear .venv
if errorlevel 1 (
  echo Failed to create virtual environment.
  exit /b 1
)

call .venv\Scripts\activate.bat
set "PIP_INDEX_URL=https://pypi.org/simple"
python -m pip install --upgrade pip
pip install -r requirements.txt

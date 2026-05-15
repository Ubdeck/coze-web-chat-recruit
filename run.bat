@echo off
setlocal

if not exist .venv\Scripts\python.exe (
  echo Missing virtual environment. Run install.bat first.
  exit /b 1
)

call .venv\Scripts\activate.bat
python app.py

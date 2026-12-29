@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 goto fail
)
fc /b "requirements.txt" ".venv\installed-requirements.txt" >nul 2>&1
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto fail
    copy /y "requirements.txt" ".venv\installed-requirements.txt" >nul
    if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m streamlit run app.py --server.address localhost
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check Python 3.12, internet access and the error above.
pause
exit /b 1

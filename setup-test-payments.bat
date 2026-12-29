@echo off
setlocal
pushd "%~dp0WastageTracker\backend"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" setup_test_payments.py %*
) else (
    python setup_test_payments.py %*
)
set "RESULT=%ERRORLEVEL%"
popd
pause
exit /b %RESULT%

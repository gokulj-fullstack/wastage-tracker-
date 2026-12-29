@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "ROOT=%~dp0WastageTracker"
set "BACKEND=%ROOT%\backend"
set "MOBILE=%ROOT%\mobile"
set "EXPO_MODE=go"
if /I "%~1"=="dev" set "EXPO_MODE=dev-client"
set "ENV_FILE=%BACKEND%\.local_env.bat"
set "ALT_ENV_FILE=%BACKEND%\local.env.bat"

echo ========================================
echo   Wastage Tracker - Start
echo ========================================
echo.

:: 1. Standardize and load backend environment file (never echo secrets)
if exist "%ENV_FILE%" goto :env_ready
if not exist "%ALT_ENV_FILE%" goto :create_env
echo [INFO] Standardizing local.env.bat to .local_env.bat ...
move /Y "%ALT_ENV_FILE%" "%ENV_FILE%" >nul
if exist "%ENV_FILE%" goto :env_ready

:create_env
echo [INFO] Creating local backend environment template .local_env.bat ...
for /f "usebackq tokens=*" %%k in (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) do set "GEN_SECRET=%%k"
> "%ENV_FILE%" echo @echo off
>> "%ENV_FILE%" echo set "DJANGO_SECRET_KEY=!GEN_SECRET!"
>> "%ENV_FILE%" echo set "DJANGO_DEBUG=1"
>> "%ENV_FILE%" echo set "DJANGO_LOCAL_SQLITE=0"
>> "%ENV_FILE%" echo set "DB_ENGINE=mysql"
>> "%ENV_FILE%" echo set "DB_HOST=localhost"
>> "%ENV_FILE%" echo set "DB_PORT=3306"
>> "%ENV_FILE%" echo set "DB_USER=root"
>> "%ENV_FILE%" echo set "DB_PASSWORD="
>> "%ENV_FILE%" echo set "DB_NAME=veg"
echo [ACTION REQUIRED] Fill DB_PASSWORD in WastageTracker\backend\.local_env.bat if your MySQL account uses a password, then re-run start.bat.
pause
exit /b 1

:env_ready
call "%ENV_FILE%"

:: 2. Check required runtimes
where python >nul 2>&1
if errorlevel 1 goto :err_python

where npm >nul 2>&1
if errorlevel 1 goto :err_npm

if /I "%DB_ENGINE%"=="mysql" goto :check_mysql_cli
goto :detect_ip

:check_mysql_cli
where mysql >nul 2>&1
if errorlevel 1 echo [INFO] mysql CLI not found on PATH; will verify connectivity via PyMySQL driver.
if not errorlevel 1 echo [OK] MySQL client detected.

:detect_ip
:: 3. Detect local LAN IP for mobile <-> backend communication
set "LAN_IP=127.0.0.1"
for /f "usebackq tokens=*" %%i in (`powershell -NoProfile -Command "$ips = Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -notmatch 'Loopback|vEthernet' -and $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1 -ExpandProperty IPAddress; if ($ips) { $ips }"`) do if not "%%i"=="" set "LAN_IP=%%i"
echo [INFO] Detected LAN IP: %LAN_IP%
set "DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,%LAN_IP%"

:: 4. Skip Docker / PostgreSQL when using MySQL or local SQLite
set "USING_SQLITE=0"
set "DOCKER_STARTED=0"
if /I "%DB_ENGINE%"=="mysql" goto :mode_mysql
if "%DJANGO_DEBUG%"=="1" if "%DJANGO_LOCAL_SQLITE%"=="1" goto :mode_sqlite

where docker >nul 2>&1
if errorlevel 1 goto :mode_pg_local
echo [INFO] Starting PostgreSQL container with Docker Compose...
pushd "%ROOT%"
docker compose up -d
if not errorlevel 1 set "DOCKER_STARTED=1"
popd
goto :setup_venv

:mode_pg_local
echo [INFO] Docker not found. Ensure local PostgreSQL is running on %POSTGRES_HOST%:%POSTGRES_PORT%.
goto :setup_venv

:mode_sqlite
set "USING_SQLITE=1"
echo [INFO] Local SQLite mode enabled. Skipping Docker and PostgreSQL startup.
goto :setup_venv

:mode_mysql
echo [INFO] MySQL mode enabled: %DB_HOST%:%DB_PORT%/%DB_NAME%. PostgreSQL and Docker skipped.

:setup_venv
:: 5. Setup Python virtual environment & install missing dependencies
if exist "%BACKEND%\.venv\Scripts\python.exe" goto :venv_exists
echo [INFO] Creating Python virtual environment...
python -m venv "%BACKEND%\.venv"
if errorlevel 1 goto :err_venv

:venv_exists
set "VENV_PY=%BACKEND%\.venv\Scripts\python.exe"
if exist "%BACKEND%\.venv\.deps_installed" goto :deps_ok
echo [INFO] Installing backend Python dependencies...
"%VENV_PY%" -m pip install --upgrade pip
"%VENV_PY%" -m pip install -r "%BACKEND%\requirements-lock.txt"
if errorlevel 1 goto :err_pip
echo ok> "%BACKEND%\.venv\.deps_installed"
goto :check_pymysql

:deps_ok
echo [INFO] Backend dependencies already installed.

:check_pymysql
if /I "%DB_ENGINE%"=="mysql" goto :verify_pymysql_driver
goto :mysql_setup

:verify_pymysql_driver
"%VENV_PY%" -c "import pymysql" >nul 2>&1
if not errorlevel 1 goto :mysql_setup
echo [INFO] Installing PyMySQL driver...
"%VENV_PY%" -m pip install "PyMySQL>=1.1,<2"
if errorlevel 1 goto :err_pymysql

:mysql_setup
:: 6. Verify MySQL connectivity, check/create DB safely, and take verified pre-migration backup
if /I "%DB_ENGINE%"=="mysql" goto :run_mysql_helper
goto :run_migrations

:run_mysql_helper
echo [INFO] Verifying MySQL server and database %DB_NAME%...
"%VENV_PY%" "%BACKEND%\ensure_mysql_db.py"
if errorlevel 1 goto :err_mysql

:run_migrations
:: 7. Validate and apply Django migrations + run system checks
echo [INFO] Checking migration consistency...
pushd "%BACKEND%"
"%VENV_PY%" manage.py makemigrations --check --dry-run
if errorlevel 1 goto :err_makemigrations

echo [INFO] Applying database migrations...
"%VENV_PY%" manage.py migrate
if errorlevel 1 goto :err_migrate

echo [INFO] Running Django system checks...
"%VENV_PY%" manage.py check
if errorlevel 1 goto :err_check

echo [INFO] Ensuring default wastage reasons and shop-specific starter items exist...
"%VENV_PY%" -c "import os, django; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); django.setup(); from django.core.management import call_command; call_command('seed_catalogue')"

if not exist "%BACKEND%\razorpay-keys.env" goto :done_backend_prep
"%VENV_PY%" -c "from pathlib import Path; from config.payment_env import read_payment_env; c = read_payment_env(Path('razorpay-keys.env')); has_plans = bool((c.get('RAZORPAY_MONTHLY_PLAN_ID') or c.get('RAZORPAY_PLAN_ID')) and c.get('RAZORPAY_YEARLY_PLAN_ID')); is_test = c.get('RAZORPAY_KEY_ID','').startswith('rzp_test_') and bool(c.get('RAZORPAY_KEY_SECRET')); raise SystemExit(2 if (is_test and not has_plans) else 0)"
if errorlevel 2 goto :init_test_payments
echo [OK] Razorpay test plans configured.
goto :done_backend_prep

:init_test_payments
echo [INFO] Setting up Razorpay test-mode subscription plans automatically...
"%VENV_PY%" setup_test_payments.py
if errorlevel 1 echo [WARN] Could not auto-verify Razorpay test plans. Check internet connection or razorpay-keys.env.

:done_backend_prep
popd

:: 8. Setup mobile dependencies & API URL
if exist "%MOBILE%\node_modules\expo-document-picker\package.json" goto :mobile_deps_ok
echo [INFO] Installing mobile npm dependencies...
pushd "%MOBILE%"
call npm ci
if errorlevel 1 goto :err_npm_install
popd
goto :update_mobile_env

:mobile_deps_ok
echo [INFO] Mobile dependencies already installed.

:update_mobile_env
echo [INFO] Updating mobile\.env with EXPO_PUBLIC_API_URL=http://%LAN_IP%:8000/api
echo EXPO_PUBLIC_API_URL=http://%LAN_IP%:8000/api> "%MOBILE%\.env"

:: 9. Start Backend and Mobile servers in separate windows
echo.
echo [INFO] Starting Django backend on http://%LAN_IP%:8000 ...
echo [INFO] Starting Expo mobile app ...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-servers.ps1" -ProjectRoot "%ROOT%" -DockerStarted %DOCKER_STARTED% -ExpoMode %EXPO_MODE%
if errorlevel 1 goto :err_servers

echo.
echo ========================================
echo   Started!
echo   App (Web):   http://localhost:8081
echo   Backend API: http://%LAN_IP%:8000
echo   To stop everything, run stop.bat
echo ========================================
pause
exit /b 0

:err_python
echo [ERROR] Python is not installed or not in PATH.
echo         Install Python 3.12+ from https://www.python.org/downloads/
pause
exit /b 1

:err_npm
echo [ERROR] Node.js / npm is not installed or not in PATH.
echo         Install Node.js 22.13+ LTS from https://nodejs.org/
pause
exit /b 1

:err_venv
echo [ERROR] Failed to create virtual environment.
pause
exit /b 1

:err_pip
echo [ERROR] Failed to install backend dependencies.
pause
exit /b 1

:err_pymysql
echo [ERROR] Failed to install PyMySQL.
pause
exit /b 1

:err_mysql
echo [ERROR] MySQL database verification failed. Startup aborted safely.
pause
exit /b 1

:err_makemigrations
echo [ERROR] Model changes detected without matching migrations. Resolve migrations before starting.
popd
pause
exit /b 1

:err_migrate
echo [ERROR] Database migrations failed. Check database logs and credentials.
popd
pause
exit /b 1

:err_check
echo [ERROR] Django system checks failed. Startup aborted.
popd
pause
exit /b 1

:err_npm_install
echo [ERROR] Failed to install mobile dependencies.
popd
pause
exit /b 1

:err_servers
echo [ERROR] Could not start both application servers.
pause
exit /b 1

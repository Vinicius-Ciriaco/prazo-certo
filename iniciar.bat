@echo off
setlocal
chcp 65001 >nul
title PrazoCerto
cd /d "%~dp0"

if not exist backend\.venv\Scripts\python.exe (
  echo Rode instalar.bat primeiro.
  pause & exit /b 1
)
if not exist frontend\dist\index.html (
  echo A interface nao foi compilada. Rode instalar.bat primeiro.
  pause & exit /b 1
)

rem carrega variaveis do arquivo .env, se existir
if exist .env for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do set "%%a=%%b"

echo PrazoCerto rodando em http://127.0.0.1:8000  (feche esta janela para encerrar)
start "" /b cmd /c "timeout /t 3 >nul & start http://127.0.0.1:8000"
rem 127.0.0.1 = acessivel apenas neste computador (nao fica exposto na rede)
backend\.venv\Scripts\python -m uvicorn --app-dir backend app.main:app --host 127.0.0.1 --port 8000 --no-server-header

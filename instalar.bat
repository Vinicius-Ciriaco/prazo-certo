@echo off
setlocal
chcp 65001 >nul
title PrazoCerto - Instalacao
cd /d "%~dp0"

echo.
echo  === PrazoCerto: instalacao ===
echo.

where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
%PY% --version >nul 2>nul || (
  echo [ERRO] Python 3.11+ nao encontrado. Instale com:  winget install Python.Python.3.12
  pause & exit /b 1
)
where npm >nul 2>nul || (
  echo [ERRO] Node.js nao encontrado. Instale com:  winget install OpenJS.NodeJS.LTS
  pause & exit /b 1
)

echo [1/3] Criando ambiente Python e instalando o backend...
if not exist backend\.venv ( %PY% -m venv backend\.venv || goto :erro )
backend\.venv\Scripts\python -m pip install -q --disable-pip-version-check -r backend\requirements.txt || goto :erro

echo [2/3] Instalando e compilando a interface...
pushd frontend
call npm install --no-audit --no-fund || (popd & goto :erro)
call npm run build || (popd & goto :erro)
popd

echo [3/3] Quer criar uma empresa de demonstracao com dados ficticios? (S/N)
set /p DEMO=">"
if /i "%DEMO%"=="S" backend\.venv\Scripts\python backend\scripts\demo_data.py

echo.
echo  Pronto! Agora de dois cliques em iniciar.bat
pause
exit /b 0

:erro
echo.
echo [ERRO] A instalacao falhou. Veja a mensagem acima.
pause
exit /b 1

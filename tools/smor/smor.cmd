@echo off
setlocal
set "SMOR_DIR=%~dp0dist\SMOR"
if not exist "%SMOR_DIR%\smor-infl" (
  echo SMOR distribution not found at "%SMOR_DIR%" 1>&2
  exit /b 1
)
for /f "delims=" %%i in ('wsl wslpath -a "%SMOR_DIR%"') do set "WSL_SMOR_DIR=%%i"
if "%WSL_SMOR_DIR%"=="" (
  echo Could not resolve WSL path for SMOR directory. 1>&2
  exit /b 1
)
wsl bash -lc "cd \"$WSL_SMOR_DIR\" && ./smor-infl"

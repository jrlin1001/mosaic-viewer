@echo off
setlocal
pushd "%~dp0" || exit /b 1
title Mosaic Library
if exist "runtime\python.exe" (
  "runtime\python.exe" -X utf8 -B "library\server.py" %*
) else (
  python -X utf8 -B "library\server.py" %*
)
if errorlevel 1 pause
popd

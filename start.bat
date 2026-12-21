@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo 未找到 Python。请先安装 Python 3.9 或更高版本，并在安装时勾选 "Add Python to PATH"。
  echo.
  pause
  exit /b 1
)

python -c "import flask, requests, bs4, lxml" >nul 2>nul
if errorlevel 1 (
  echo 正在安装运行所需的依赖，这只需要一次...
  python -m pip install -r requirements.txt
  if errorlevel 1 (
    echo.
    echo 依赖安装失败，请检查网络后重试。
    echo.
    pause
    exit /b 1
  )
)

python app.py %*
if errorlevel 1 (
  echo.
  echo 程序异常退出，请查看上方报错或 data\app.log。
  echo.
  pause
)

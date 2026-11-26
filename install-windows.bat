@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================
echo  Goofish Agent Toolkit 安装
echo ========================================
echo.

set "PY="
for %%C in (python py) do (
  if not defined PY (
    %%C -c "import sys;raise SystemExit(0 if sys.version_info>=(3,10) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY=%%C"
  )
)

if not defined PY (
  echo [X] 没有找到 Python 3.10+。
  echo     请从 https://www.python.org/downloads/ 安装，安装时勾选 "Add python.exe to PATH"。
  goto :fail
)

for /f "delims=" %%V in ('%PY% -c "import sys;print(sys.version.split()[0])"') do set "PYVER=%%V"
echo [1/3] Python !PYVER!  OK
echo.

echo [2/3] 安装依赖与 CLI（editable install）...
%PY% -m pip install --upgrade pip >nul 2>nul
%PY% -m pip install -e .
if errorlevel 1 (
  echo.
  echo [!] 默认源安装失败，改用清华镜像重试...
  %PY% -m pip install -e . -i https://pypi.tuna.tsinghua.edu.cn/simple
)
if errorlevel 1 (
  echo [X] 安装失败，请把上面的报错发给维护者。
  goto :fail
)

echo.
echo [3/3] 自检...
%PY% -m goofish_agent doctor --skip-browser
if errorlevel 1 (
  echo [X] 自检失败。
  goto :fail
)

echo.
echo ========================================
echo  安装完成
echo ========================================
echo.
echo  下一步：
echo    1) python -m goofish_agent doctor
echo    2) python -m goofish_agent login      （扫码，一次就够）
echo    3) python -m goofish_agent search "简历优化" "BOSS直聘"
echo    4) python -m goofish_agent analyze
echo.
echo  如果 goofish-agent 不在 PATH，就用 python -m goofish_agent。
echo.
pause
exit /b 0

:fail
echo.
pause
exit /b 1

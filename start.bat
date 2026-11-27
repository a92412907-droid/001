@echo off
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo [!] 没找到 python 命令。
    echo     请先到 https://www.python.org/downloads/ 安装 Python 3.10 或更高版本，
    echo     安装时务必勾选 "Add python.exe to PATH"，装完重开一个窗口再双击本文件。
    echo.
    pause
    exit /b 1
)

rem 虚拟环境不完整（缺 pip）时重建，避免半成品环境卡住启动
if not exist ".venv\Scripts\pip.exe" (
    echo [1/3] 创建虚拟环境...
    if exist ".venv" rmdir /s /q ".venv"
    python -m venv .venv || goto :error
)

echo [2/3] 安装依赖...
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto :error

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo.
    echo [!] 已生成 .env，但还没填 API Key。
    echo     用记事本打开 .env，把 API_KEY 换成本人的 key，保存后重新双击本文件。
    echo.
    pause
    exit /b 0
)

echo [3/3] 启动应用，浏览器会自动打开 http://localhost:8501
echo     关闭这个窗口即可停止服务。
".venv\Scripts\python.exe" -m streamlit run app.py
goto :eof

:error
echo.
echo 出错了，请把上面的报错发给我。
pause

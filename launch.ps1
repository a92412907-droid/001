# 秘苑 · 启动脚本
# 由 start.bat 调用。中文提示放这里，因为 PowerShell 能正确处理 UTF-8。

$ErrorActionPreference = 'Stop'
Set-Location -Path $PSScriptRoot

function Pause-Exit($code) {
    Write-Host ""
    Read-Host "按回车键退出"
    exit $code
}

# 1. 找 Python：优先项目自带的便携版
$python = Join-Path $PSScriptRoot '.python\python.exe'

if (-not (Test-Path $python)) {
    $system = Get-Command python -ErrorAction SilentlyContinue
    if (-not $system) {
        Write-Host "没找到可用的 Python。" -ForegroundColor Red
        Write-Host "要么把便携版解压到本目录的 .python 文件夹，"
        Write-Host "要么到 https://www.python.org/downloads/ 安装 Python 3.10+（勾选 Add to PATH）。"
        Pause-Exit 1
    }

    $venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path $venvPython)) {
        Write-Host "[1/3] 创建虚拟环境..."
        if (Test-Path (Join-Path $PSScriptRoot '.venv')) {
            Remove-Item (Join-Path $PSScriptRoot '.venv') -Recurse -Force
        }
        & python -m venv .venv
        Write-Host "[2/3] 安装依赖..."
        & $venvPython -m pip install -q -r requirements.txt
    }
    $python = $venvPython
}

# 2. 检查配置
$envFile = Join-Path $PSScriptRoot '.env'
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $PSScriptRoot '.env.example') $envFile
    Write-Host ""
    Write-Host "已生成 .env，但还没填 API Key。" -ForegroundColor Yellow
    Write-Host "用记事本打开 .env，把 API_KEY 换成你自己的 key，保存后重新双击 start.bat。"
    Pause-Exit 0
}

# 3. 启动
Write-Host "[3/3] 启动站点，浏览器会自动打开 http://localhost:8501" -ForegroundColor Green
Write-Host "      关闭这个窗口即可停止。"
& $python -m streamlit run app.py

# 秘苑 · 启动脚本
# 由 start.bat / admin.bat 调用。中文提示放这里，因为 PowerShell 能正确处理 UTF-8。
#
#   默认        启动对外站点（web/ + 知识库问答接口）
#   -Streamlit  启动后台工作台（栏目导读生成、会话管理等）

param(
    [switch]$Streamlit
)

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
        $req = if ($Streamlit) { 'requirements-admin.txt' } else { 'requirements.txt' }
        Write-Host "[2/3] 安装依赖（$req）..."
        & $venvPython -m pip install -q -r $req
    }
    $python = $venvPython
}

# 2. 检查配置
$envFile = Join-Path $PSScriptRoot '.env'
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $PSScriptRoot '.env.example') $envFile
    Write-Host ""
    Write-Host "已生成 .env，但还没填 API Key。" -ForegroundColor Yellow
    Write-Host "用记事本打开 .env，把 API_KEY 换成你自己的 key，保存后重新双击。"
    Pause-Exit 0
}

# 3. 启动
if ($Streamlit) {
    Write-Host "[3/3] 启动后台工作台 http://localhost:8501" -ForegroundColor Green
    Write-Host "      用于生成栏目导读、管理会话。关闭窗口即停止。"
    & $python -m streamlit run app.py
    exit $LASTEXITCODE
}

Write-Host "[3/3] 启动站点 http://localhost:8501" -ForegroundColor Green
Write-Host "      子夜星台 · 关闭这个窗口即可停止。"
& $python server.py --port 8501

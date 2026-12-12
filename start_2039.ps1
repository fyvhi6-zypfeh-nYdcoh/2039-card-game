# 2039: 军科纪元 - 启动脚本
# 自动启动 Flask 后端并打开浏览器

$ErrorActionPreference = "Stop"

# 配置
$Port = 5000
$Url = "http://localhost:$Port"
$GameDir = "$env:USERPROFILE\.qclaw\workspace-tfxjjhfnjialcuju\game"
$VenvPython = "$env:USERPROFILE\.qclaw\workspace-tfxjjhfnjialcuju\venv\Scripts\python.exe"

# 检查端口是否已被占用（Flask 是否已在运行）
function Test-PortInUse {
    param($Port)
    $connection = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue
    return $null -ne $connection
}

# 检查 Flask 是否已在运行
if (Test-PortInUse -Port $Port) {
    Write-Host "✓ Flask 已在运行 (端口 $Port)" -ForegroundColor Green
} else {
    Write-Host "正在启动 Flask 后端..." -ForegroundColor Yellow
    
    # 检查虚拟环境 Python 是否存在
    $PythonExe = if (Test-Path $VenvPython) { $VenvPython } else { "python" }
    
    # 启动 Flask（后台进程）
    $env:FLASK_APP = "app.py"
    $env:FLASK_ENV = "development"
    
    Start-Process -FilePath $PythonExe -ArgumentList "-m", "flask", "run", "--host=0.0.0.0", "--port=$Port" -WorkingDirectory $GameDir -WindowStyle Hidden
    
    # 等待 Flask 启动
    Write-Host "等待 Flask 启动..." -ForegroundColor Yellow
    $maxWait = 30
    $waited = 0
    while (-not (Test-PortInUse -Port $Port) -and $waited -lt $maxWait) {
        Start-Sleep -Milliseconds 500
        $waited++
        Write-Host "." -NoNewline
    }
    Write-Host ""
    
    if (Test-PortInUse -Port $Port) {
        Write-Host "✓ Flask 启动成功" -ForegroundColor Green
    } else {
        Write-Host "✗ Flask 启动失败，请检查日志" -ForegroundColor Red
        Read-Host "按回车键退出"
        exit 1
    }
}

# 打开浏览器
Write-Host "正在打开浏览器..." -ForegroundColor Cyan
Start-Process $Url

Write-Host "✓ 2039: 军科纪元 已启动" -ForegroundColor Green
Write-Host "  地址: $Url" -ForegroundColor Gray

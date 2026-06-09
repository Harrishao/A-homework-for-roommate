# 一键启动：后端(FastAPI) + 前端(Vite)。在项目根目录运行： ./start.ps1
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$py = Join-Path $root "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $py)) {
  Write-Host "未找到后端虚拟环境，请先执行：" -ForegroundColor Yellow
  Write-Host "  cd backend; uv venv .venv --python 3.12; uv pip install --python .venv\Scripts\python.exe -r requirements.txt"
  exit 1
}

Write-Host "[1/3] 导入示例数据（如已导入会自动跳过）..." -ForegroundColor Cyan
& $py (Join-Path $root "backend\scripts\seed.py")

Write-Host "[2/3] 启动后端 http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process -FilePath $py -ArgumentList @("-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000") -WorkingDirectory (Join-Path $root "backend")

Write-Host "[3/3] 启动前端 http://localhost:4396 ..." -ForegroundColor Cyan
Start-Process -FilePath "pnpm" -ArgumentList @("dev") -WorkingDirectory (Join-Path $root "frontend")

Write-Host "已启动。后端: http://127.0.0.1:8000/docs  前端: http://localhost:4396" -ForegroundColor Green

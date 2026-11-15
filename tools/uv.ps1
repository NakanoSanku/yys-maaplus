# 将安装、构建、临时文件和缓存限定在本工作目录。
$root = Split-Path -Parent $PSScriptRoot
$env:UV_CACHE_DIR = Join-Path $root '.uv-cache'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $root '.python'
$env:UV_PYTHON_BIN_DIR = Join-Path $root '.python-bin'
$env:UV_TOOL_DIR = Join-Path $root '.uv-tools'
$env:UV_TOOL_BIN_DIR = Join-Path $root '.uv-tools-bin'
$env:TEMP = Join-Path $root '.tmp'
$env:TMP = $env:TEMP
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '1'
New-Item -ItemType Directory -Force $env:TEMP | Out-Null
& uv @args
exit $LASTEXITCODE

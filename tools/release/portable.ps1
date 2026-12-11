param(
    [Parameter(Mandatory)] [string] $Wheel,
    [Parameter(Mandatory)] [string] $Destination,
    [switch] $Installer,
    [string] $CompilerPath,
    [string] $ExpectedVersion,
    [switch] $ValidateOnly
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$root = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '../..')).FullName
$wheelPath = (Get-Item -LiteralPath $Wheel).FullName
$name = [IO.Path]::GetFileName($wheelPath)
if ($name -notmatch '^yys_maaplus-(?<version>\d+\.\d+\.\d+)-[a-zA-Z0-9_.-]+\.whl$') {
    throw 'Packaging requires a stable yys-maaplus wheel'
}
$wheelVersion = $Matches['version']
if ($ExpectedVersion -and $wheelVersion -ne $ExpectedVersion) {
    throw "Wheel version $wheelVersion does not match release version $ExpectedVersion"
}
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
if (Test-Path -LiteralPath $out) {
    throw 'Packaging requires a new output directory'
}
$extras = @('--extra', 'console', '--extra', 'desktop', '--extra', 'cloud', '--extra', 'observability', '--extra', 'bots')
if ($ValidateOnly) {
    uv export --project $root --locked --no-dev --no-emit-project @extras --quiet | Out-Null
    Write-Output "Packaging inputs validated for $wheelVersion"
    return
}
$portable = Join-Path $out 'portable'
New-Item -ItemType Directory -Path $portable | Out-Null

$existingPythonDir = $env:UV_PYTHON_INSTALL_DIR
$env:UV_PYTHON_INSTALL_DIR = Join-Path $out 'managed-python'
try {
    uv python install 3.14 --no-bin
    $source = Split-Path (uv python find --managed-python --no-project 3.14)
    $runtime = Join-Path $portable 'python'
    Copy-Item -LiteralPath $source -Destination $runtime -Recurse
} finally {
    $env:UV_PYTHON_INSTALL_DIR = $existingPythonDir
}
$python = Join-Path $runtime 'python.exe'
$packages = Join-Path $runtime 'Lib/site-packages'
$requirements = Join-Path $out 'requirements.txt'
uv export --project $root --locked --no-dev --no-emit-project @extras --output-file $requirements --quiet
uv pip sync --python $python --target $packages $requirements
uv pip install --python $python --target $packages --no-deps $wheelPath
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Launch.vbs') -Destination $portable
Copy-Item -LiteralPath (Join-Path $root 'CHANGELOG.md') -Destination $portable
Push-Location $portable
try {
    $version = & $python -c "from importlib.metadata import version; print(version('yys-maaplus'))"
    if ($version -ne $wheelVersion) { throw "Installed version $version does not match wheel $wheelVersion" }
    & $python -m yys list | Out-Null
    & $python (Join-Path $PSScriptRoot 'smoke-wheel.py')
} finally {
    Pop-Location
}
$archive = Join-Path $out "YYS-MaaPlus-$version-Windows.zip"
Compress-Archive -Path (Join-Path $portable '*') -DestinationPath $archive
Copy-Item -LiteralPath $wheelPath -Destination $out
Copy-Item -LiteralPath (Join-Path $root 'CHANGELOG.md') -Destination $out
if ($Installer) {
    $compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($CompilerPath) {
        $iscc = (Get-Item -LiteralPath $CompilerPath).FullName
    } elseif ($compiler) {
        $iscc = $compiler.Source
    } else {
        $iscc = @("${env:ProgramFiles(x86)}\Inno Setup 7\ISCC.exe", "$env:ProgramFiles\Inno Setup 7\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") |
            Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    }
    if (-not $iscc) { throw 'Inno Setup compiler ISCC.exe is required' }
    & $iscc /Q "/DAppVersion=$version" "/DPortableSource=$portable" "/DOutputDirectory=$out" (Join-Path $PSScriptRoot 'windows.iss')
}
Get-ChildItem -LiteralPath $out -File |
    Where-Object Extension -in '.exe', '.zip', '.whl' |
    Sort-Object Name |
    ForEach-Object { "{0}  {1}" -f (Get-FileHash -LiteralPath $_.FullName).Hash.ToLowerInvariant(), $_.Name } |
    Set-Content -Encoding ascii -LiteralPath (Join-Path $out 'SHA256SUMS.txt')

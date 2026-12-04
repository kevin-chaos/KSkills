# Windows bootstrap: no Python, Git or Codex installation helper required.
[CmdletBinding()]
param(
    [switch]$AllowPythonInstall,
    [switch]$Check,
    [string]$Python,
    [ValidateSet('github', 'gitee')][string]$Source = 'github',
    [string]$Ref = 'main',
    [string]$Destination,
    [string]$SourceDir,
    [string]$Archive,
    [string]$Sha256,
    [switch]$Media,
    [switch]$FilesOnly,
    [switch]$SkipBrowser,
    [switch]$AllowBrowserInstall,
    [switch]$Headless,
    [switch]$AdoptExisting
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

function Get-HttpsFile([string]$Url, [string]$Output) {
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        try {
            $options = @{ UseBasicParsing = $true; Uri = $Url; OutFile = $Output; TimeoutSec = 120 }
            if ($env:HTTPS_PROXY) { $options.Proxy = $env:HTTPS_PROXY }
            Invoke-WebRequest @options
            return
        } catch {
            if ($attempt -eq 3) { throw }
            Start-Sleep -Seconds $attempt
        }
    }
}

function Find-CompatiblePython {
    $candidates = @()
    if ($Python) { $candidates += ,@($Python) }
    else {
        foreach ($name in @('python', 'python3', 'py')) {
            $command = Get-Command $name -ErrorAction SilentlyContinue
            if ($command -and $command.Source -notlike '*WindowsApps*') {
                if ($name -eq 'py') { $candidates += ,@($command.Source, '-3') }
                else { $candidates += ,@($command.Source) }
            }
        }
        $managed = Join-Path $env:LOCALAPPDATA 'KSkills/runtime/python'
        if (Test-Path -LiteralPath $managed) {
            foreach ($item in Get-ChildItem -LiteralPath $managed -Filter python.exe -Recurse) {
                $candidates += ,@($item.FullName)
            }
        }
    }
    foreach ($candidate in $candidates) {
        try {
            $executable = $candidate[0]
            $arguments = @($candidate | Select-Object -Skip 1)
            $answer = & $executable @arguments -c 'import sys,venv,ensurepip; assert sys.version_info >= (3,10); print(sys.executable)' 2>$null
            if ($LASTEXITCODE -eq 0 -and $answer) { return [string](@($answer)[-1]) }
        } catch { continue }
    }
    return $null
}

try {
    if (-not $env:LOCALAPPDATA) { throw 'This bootstrap requires Windows. Use install.sh on macOS/Linux.' }
    $pythonPath = Find-CompatiblePython
    if ($Check -or (-not $pythonPath -and -not $AllowPythonInstall)) {
        $status = if ($pythonPath) { 'PYTHON_READY' } else { 'PYTHON_INSTALL_REQUIRED' }
        @{
            status = $status; python = $pythonPath
            plan = 'Install verified uv 0.9.21 and managed Python 3.11 under LOCALAPPDATA/KSkills/runtime; no global PATH changes or administrator rights.'
            consent = 'Ask the user to authorize this plan, then rerun with -AllowPythonInstall.'
        } | ConvertTo-Json -Compress
        if ($pythonPath) { exit 0 } else { exit 3 }
    }
    if (-not $pythonPath) {
        $architecture = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
        $triplet = switch ($architecture) {
            'X64' { 'x86_64-pc-windows-msvc' }
            'Arm64' { 'aarch64-pc-windows-msvc' }
            default { throw "Unsupported Windows architecture: $architecture" }
        }
        $runtime = Join-Path $env:LOCALAPPDATA 'KSkills/runtime'
        $uvHome = Join-Path $runtime 'uv-0.9.21'
        $null = New-Item -ItemType Directory -Force -Path $uvHome
        $uvPath = Join-Path $uvHome 'uv.exe'
        $temporary = Join-Path ([System.IO.Path]::GetTempPath()) ('kskills-bootstrap-' + [guid]::NewGuid())
        $null = New-Item -ItemType Directory -Path $temporary
        try {
            $asset = "uv-$triplet.zip"
            $base = 'https://github.com/astral-sh/uv/releases/download/0.9.21/'
            $archivePath = Join-Path $temporary $asset
            Write-Host 'Downloading and verifying the managed Python bootstrap...'
            Get-HttpsFile ($base + $asset) $archivePath
            $checksumPath = Join-Path $temporary 'checksum.txt'
            Get-HttpsFile ($base + $asset + '.sha256') $checksumPath
            $checksum = [System.IO.File]::ReadAllText($checksumPath)
            $expected = ([regex]::Match([string]$checksum, '(?i)\b[0-9a-f]{64}\b')).Value
            $hasher = [System.Security.Cryptography.SHA256]::Create()
            $stream = [System.IO.File]::OpenRead($archivePath)
            try { $actual = ([System.BitConverter]::ToString($hasher.ComputeHash($stream))).Replace('-', '') }
            finally { $stream.Dispose(); $hasher.Dispose() }
            if (-not $expected -or $actual -ne $expected) {
                throw 'uv SHA-256 verification failed.'
            }
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            $zip = [System.IO.Compression.ZipFile]::OpenRead($archivePath)
            try {
                $entries = @($zip.Entries | Where-Object { $_.FullName -eq 'uv.exe' -or $_.FullName -eq "uv-$triplet/uv.exe" })
                if ($entries.Count -ne 1) { throw 'Unexpected uv archive layout.' }
                [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entries[0], $uvPath, $true)
            } finally { $zip.Dispose() }
        } finally {
            $resolved = [System.IO.Path]::GetFullPath($temporary)
            $tempRoot = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath())
            if (-not $resolved.StartsWith($tempRoot, [System.StringComparison]::OrdinalIgnoreCase) -or
                (Split-Path $resolved -Leaf) -notlike 'kskills-bootstrap-*') { throw 'Invalid cleanup path.' }
            Remove-Item -LiteralPath $resolved -Recurse -Force
        }
        $env:UV_PYTHON_INSTALL_DIR = Join-Path $runtime 'python'
        if (-not $env:UV_HTTP_TIMEOUT) { $env:UV_HTTP_TIMEOUT = '300' }
        & $uvPath python install 3.11 --no-bin --no-registry
        if ($LASTEXITCODE -ne 0) { throw 'Managed Python download/installation failed. Rerun after resolving connectivity.' }
        $pythonPath = & $uvPath python find --managed-python 3.11
        if ($LASTEXITCODE -ne 0) { throw 'Managed Python verification failed.' }
        $pythonPath = [string](@($pythonPath)[-1])
    }
    & $pythonPath -c 'import sys,venv,ensurepip; assert sys.version_info >= (3,10)'
    if ($LASTEXITCODE -ne 0) { throw 'Python is incompatible or missing venv.' }
    $installer = Join-Path $PSScriptRoot 'install.py'
    $downloaded = $null
    try {
        if (-not (Test-Path -LiteralPath $installer)) {
            $downloaded = Join-Path ([System.IO.Path]::GetTempPath()) ('kskills-install-' + [guid]::NewGuid() + '.py')
            $encodedRef = [uri]::EscapeDataString($Ref)
            $url = if ($Source -eq 'github') { "https://raw.githubusercontent.com/kevin-chaos/KSkills/$encodedRef/install.py" }
                   else { "https://gitee.com/kevinchaos/KSkills/raw/$encodedRef/install.py" }
            Get-HttpsFile $url $downloaded
            $installer = $downloaded
        }
        $arguments = @($installer, 'inbrowser', '--source', $Source, '--ref', $Ref)
        foreach ($pair in @(@('--destination', $Destination), @('--source-dir', $SourceDir), @('--archive', $Archive), @('--sha256', $Sha256))) {
            if ($pair[1]) { $arguments += $pair }
        }
        foreach ($pair in @(@('--media', $Media), @('--files-only', $FilesOnly), @('--skip-browser', $SkipBrowser), @('--allow-browser-install', $AllowBrowserInstall), @('--headless', $Headless), @('--adopt-existing', $AdoptExisting))) {
            if ($pair[1]) { $arguments += $pair[0] }
        }
        & $pythonPath @arguments
        $resultCode = $LASTEXITCODE
    } finally {
        if ($downloaded) { Remove-Item -LiteralPath $downloaded -Force }
    }
    exit $resultCode
} catch {
    @{ status = 'BOOTSTRAP_FAILED'; message = $_.Exception.Message } | ConvertTo-Json -Compress
    exit 1
}

param(
    [int]$Batch = 1,
    [int]$BatchSize = 100,
    [string]$EnvFile = "C:\Users\100505118\Dev\Secrets\TheCanadaList\gemini.env"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $EnvFile)) {
    throw "Environment file not found: $EnvFile"
}

Get-Content -LiteralPath $EnvFile | ForEach-Object {
    $line = $_.Trim()
    if (-not $line -or $line.StartsWith("#")) {
        return
    }

    $name, $value = $line -split '=', 2
    if (-not $name -or -not $value) {
        return
    }

    Set-Item -Path "Env:$($name.Trim())" -Value $value.Trim()
}

if (-not $env:GOOGLE_API_KEY -and -not $env:GEMINI_API_KEY) {
    throw "The env file must define GOOGLE_API_KEY or GEMINI_API_KEY."
}

$pythonExe = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $pythonExe)) {
    throw "Python virtual environment not found: $pythonExe"
}

& $pythonExe "$PSScriptRoot\run_agents.py" $Batch $BatchSize
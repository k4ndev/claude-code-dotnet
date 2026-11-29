$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

$python = Get-Command python -ErrorAction SilentlyContinue
$pythonPrefix = @()
if ($python) {
    & $python.Source '--version'
    if ($LASTEXITCODE -ne 0) { $python = $null }
}
if (-not $python) {
    $python = Get-Command py -ErrorAction SilentlyContinue
    if ($python) {
        & $python.Source '-3' '--version'
        if ($LASTEXITCODE -ne 0) { $python = $null }
        else { $pythonPrefix = @('-3') }
    }
}
if (-not $python) {
    throw 'Python 3.10+ is required for repository checks.'
}

function Invoke-Checked([string]$Executable, [string[]]$Arguments) {
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code $LASTEXITCODE`: $Executable $($Arguments -join ' ')"
    }
}

Invoke-Checked $python.Source ($pythonPrefix + @((Join-Path $root 'tools\validate.py')))
Invoke-Checked $python.Source ($pythonPrefix + @('-m', 'unittest', 'discover', '-s', (Join-Path $root 'tests'), '-v'))
Invoke-Checked $python.Source ($pythonPrefix + @((Join-Path $root 'evals\run_routing_eval.py'), '--backend', 'reference'))

$dotnet = Get-Command dotnet -ErrorAction SilentlyContinue
if ($dotnet) {
    Invoke-Checked $dotnet.Source @('run', '--project', (Join-Path $root 'tools\snippet-check'), '--', (Join-Path $root 'skills'))
} else {
    Write-Warning 'SKIP: .NET SDK unavailable; C# fence syntax check not run.'
}

$bashPath = $null
$bashCandidates = @(
    (Join-Path $env:ProgramFiles 'Git\bin\bash.exe'),
    (Join-Path $env:ProgramFiles 'Git\usr\bin\bash.exe'),
    (Join-Path $env:LocalAppData 'Programs\Git\bin\bash.exe')
)
foreach ($candidate in $bashCandidates) {
    if (Test-Path $candidate) {
        $bashPath = $candidate
        break
    }
}
if (-not $bashPath) {
    $candidate = Get-Command bash -ErrorAction SilentlyContinue
    if ($candidate -and $candidate.Source -notmatch '\\Windows\\System32\\bash\.exe$') {
        $bashPath = $candidate.Source
    }
}
if ($bashPath) {
    Get-ChildItem (Join-Path $root 'scripts') -Filter '*.sh' | ForEach-Object {
        Invoke-Checked $bashPath @('-n', $_.FullName)
    }
} else {
    Write-Warning 'SKIP: Bash unavailable; shell script syntax checks not run.'
}

Write-Output 'All available repository checks passed.'
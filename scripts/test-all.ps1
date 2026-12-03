$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$skipped = @()

# No embedded double quotes: Windows PowerShell 5.1 does not escape them for native commands.
$versionGate = 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'
$python = $null
$pythonPrefix = @()
$pythonCandidates = @(
    @{ Name = 'python'; Prefix = @() },
    @{ Name = 'python3'; Prefix = @() },
    @{ Name = 'py'; Prefix = @('-3') }
)
foreach ($entry in $pythonCandidates) {
    foreach ($command in @(Get-Command $entry.Name -CommandType Application -All -ErrorAction SilentlyContinue)) {
        # A name on PATH can be a non-working launcher (for example a Windows Store alias), so execute it.
        $gateArguments = @($entry.Prefix) + @('-c', $versionGate)
        try {
            & $command.Source @gateArguments
            $accepted = ($LASTEXITCODE -eq 0)
        } catch {
            $accepted = $false
        }
        if ($accepted) {
            $python = $command
            $pythonPrefix = @($entry.Prefix)
            break
        }
    }
    if ($python) { break }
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

Invoke-Checked $python.Source ($pythonPrefix + @('--version'))

$dotnet = Get-Command dotnet -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $dotnet -and $env:CCDN_REQUIRE_DOTNET -eq '1') {
    throw 'CCDN_REQUIRE_DOTNET=1 but the .NET SDK (dotnet) was not found on PATH; the C# fence syntax check is mandatory.'
}

Invoke-Checked $python.Source ($pythonPrefix + @((Join-Path $root 'tools\validate.py')))

$psScripts = @(Get-ChildItem -LiteralPath (Join-Path $root 'scripts') -File | Where-Object { $_.Extension -eq '.ps1' })
foreach ($script in $psScripts) {
    $tokens = $null
    $parseErrors = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile($script.FullName, [ref]$tokens, [ref]$parseErrors)
    if ($parseErrors -and $parseErrors.Count -gt 0) {
        $details = ($parseErrors | ForEach-Object { "$($script.FullName):$($_.Extent.StartLineNumber): $($_.Message)" }) -join [Environment]::NewLine
        throw "PowerShell syntax check failed:$([Environment]::NewLine)$details"
    }
}
Write-Output "PowerShell syntax check passed: $($psScripts.Count) script(s)"

Invoke-Checked $python.Source ($pythonPrefix + @('-m', 'unittest', 'discover', '-s', (Join-Path $root 'tests'), '-v'))
Invoke-Checked $python.Source ($pythonPrefix + @((Join-Path $root 'evals\run_routing_eval.py'), '--backend', 'reference'))

if ($dotnet) {
    Invoke-Checked $dotnet.Source @('run', '--project', (Join-Path $root 'tools\snippet-check'), '--', (Join-Path $root 'skills'))
    Invoke-Checked $dotnet.Source @('test', (Join-Path $root 'tests\csharp-examples'), '--nologo')
} else {
    Write-Warning 'SKIP: .NET SDK unavailable; C# fence syntax check and compiled example tests not run (snippet-check unit tests are skipped too; set CCDN_REQUIRE_DOTNET=1 to make this a failure).'
    $skipped += 'C# fence syntax check and compiled example tests (dotnet not found)'
}

$bashPath = $null
$bashCandidates = @()
if ($env:ProgramFiles) {
    $bashCandidates += (Join-Path $env:ProgramFiles 'Git\bin\bash.exe'), (Join-Path $env:ProgramFiles 'Git\usr\bin\bash.exe')
}
if ($env:LocalAppData) {
    $bashCandidates += (Join-Path $env:LocalAppData 'Programs\Git\bin\bash.exe')
}
foreach ($candidate in $bashCandidates) {
    if (Test-Path -LiteralPath $candidate -PathType Leaf) {
        $bashPath = $candidate
        break
    }
}
if (-not $bashPath) {
    # Ignore the WSL launchers: they may have no distribution, or one without the required tools.
    $candidate = @(Get-Command bash -CommandType Application -All -ErrorAction SilentlyContinue |
        Where-Object { $_.Source -notmatch '\\(Windows\\System32|Microsoft\\WindowsApps)\\bash\.exe$' }) | Select-Object -First 1
    if ($candidate) {
        $bashPath = $candidate.Source
    }
}
if ($bashPath) {
    $shScripts = @(Get-ChildItem -LiteralPath (Join-Path $root 'scripts') -File | Where-Object { $_.Extension -eq '.sh' })
    foreach ($script in $shScripts) {
        Invoke-Checked $bashPath @('-n', $script.FullName)
    }
    Write-Output "Shell syntax check passed: $($shScripts.Count) script(s) with $bashPath"
} else {
    Write-Warning 'SKIP: Bash unavailable; shell script syntax checks not run (unit tests that need Bash report their own skips).'
    $skipped += 'shell script syntax check (Git Bash not found)'
}

if ($skipped.Count -gt 0) {
    Write-Output "All available repository checks passed; skipped: $($skipped -join '; ')"
} else {
    Write-Output 'All repository checks passed'
}
# Windows smoke test for KeyBrain's PowerShell scripts. Runs in CI under
# PowerShell 7 (pwsh) and Windows PowerShell 5.1 (powershell). It never touches
# the real profile or vault: everything happens in a temporary folder.
#
#   pwsh -NoProfile -File tests\windows\smoke.ps1
param([string]$Python = "python")

$ErrorActionPreference = "Continue"  # native stderr must not abort a check on 5.1
$Repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Shell = if ($PSVersionTable.PSEdition -eq "Core") { "pwsh" } else { "powershell" }
$script:Failures = 0

function Check {
    param([string]$Name, [scriptblock]$Test)
    try {
        $ok = & $Test
        if ($ok) { Write-Host "  PASS  $Name" } else { Write-Host "  FAIL  $Name"; $script:Failures++ }
    } catch {
        Write-Host "  FAIL  $Name : $_"
        $script:Failures++
    }
}

function Parse-Errors {
    param([string]$Text)
    $tokens = $null; $errors = $null
    [System.Management.Automation.Language.Parser]::ParseInput($Text, [ref]$tokens, [ref]$errors) | Out-Null
    return $errors
}

Write-Host "KeyBrain Windows smoke test ($Shell $($PSVersionTable.PSVersion))"

# 1. Every .ps1 in the repo parses in this PowerShell, read the way it reads them.
foreach ($f in Get-ChildItem -Path $Repo -Recurse -Filter *.ps1 -File | Where-Object { $_.FullName -notmatch '\\\.git\\' }) {
    $rel = $f.FullName.Substring($Repo.Length + 1)
    Check "parses: $rel" {
        $tokens = $null; $errors = $null
        [System.Management.Automation.Language.Parser]::ParseFile($f.FullName, [ref]$tokens, [ref]$errors) | Out-Null
        if ($errors) { $errors | ForEach-Object { Write-Host "        line $($_.Extent.StartLineNumber): $($_.Message)" } }
        -not $errors
    }
}

# 2. Build the kb.ps1 that install.ps1 writes, from its own template.
$work = Join-Path ([IO.Path]::GetTempPath()) ("kb-smoke-" + [guid]::NewGuid().ToString("N"))
$vault = Join-Path $work "Knowledge"
New-Item -ItemType Directory -Path "$vault\inbox", "$vault\bin", "$vault\wiki" -Force | Out-Null
Copy-Item "$Repo\bin\*" "$vault\bin\" -Recurse
"0.0.0" | Out-File "$vault\VERSION" -Encoding ascii
"# Nota`n`nHola desde Windows." | Out-File "$vault\wiki\nota.md" -Encoding utf8

$install = Get-Content -Raw -Encoding UTF8 "$Repo\setup\install.ps1"
$m = [regex]::Match($install, '(?s)\$kbScript = @"\r?\n(.*?)\r?\n"@')
Check "install.ps1 has the kb.ps1 template" { $m.Success }
$venvDir = Join-Path $work "venv"
$chromadbDir = Join-Path $work "chromadb"
$ProcessAgent = ""
$generated = $ExecutionContext.InvokeCommand.ExpandString($m.Groups[1].Value)
Check "generated kb.ps1 parses" { -not (Parse-Errors $generated) }
$generatedPath = Join-Path $work "kb-generated.ps1"
# Same encoding the installer uses (Out-File utf8: with BOM on 5.1).
$generated | Out-File -FilePath $generatedPath -Encoding utf8

# 3. A small venv so the Python-backed commands run.
& $Python -m venv $venvDir
if ($LASTEXITCODE -ne 0) { throw "could not create venv" }

$env:KB_VAULT = $vault
$env:KB_VENV = $venvDir
$env:KB_CHROMADB = $chromadbDir

foreach ($kb in @("$vault\bin\kb.ps1", $generatedPath)) {
    $label = if ($kb -eq $generatedPath) { "installer kb.ps1" } else { "bin\kb.ps1" }
    Get-ChildItem "$vault\inbox" -File | Remove-Item

    $out = & $Shell -NoProfile -File $kb hola desde windows 2>&1 | Out-String
    $saved = @(Get-ChildItem "$vault\inbox" -File -Filter *.md)
    Check "$label saves a note" { $saved.Count -eq 1 -and $out -match "Saved to inbox" }
    Check "$label note text" { $saved.Count -eq 1 -and (Get-Content -Raw $saved[0].FullName) -match "hola desde windows" }

    New-Item -ItemType Directory -Path "$vault\inbox\.archive\run1" -Force | Out-Null
    "done" | Out-File "$vault\inbox\.archive\run1\old.md"
    $out = & $Shell -NoProfile -File $kb status 2>&1 | Out-String
    Check "$label status counts 1 (archive skipped)" { $out -match "Inbox: 1 pending" }
    # With Git Bash, kb.ps1 first moves those copies to %LOCALAPPDATA%\KeyBrain\vaults\<id>.
    if (Get-Command bash -ErrorAction SilentlyContinue) {
        Check "$label moves old inbox copies out of the vault" { -not (Test-Path "$vault\inbox\.archive\run1") }
    }
    if (Test-Path "$vault\inbox\.archive") { Remove-Item -Recurse -Force "$vault\inbox\.archive" }

    $out = & $Shell -NoProfile -File $kb status --json 2>&1 | Out-String
    Check "$label status --json" {
        $j = $out | ConvertFrom-Json
        $j.inbox.pending -eq 1
    }

    $out = & $Shell -NoProfile -File $kb get-note wiki/nota.md 2>&1 | Out-String
    Check "$label get-note" { $out -match "Hola desde Windows" }

    $src = Join-Path $work "adjunto.txt"
    "adjunto" | Out-File $src -Encoding utf8
    $out = & $Shell -NoProfile -File $kb add $src 2>&1 | Out-String
    Check "$label add" { (Test-Path "$vault\inbox\adjunto.txt") -and $out -match "Added" }
    Remove-Item "$vault\inbox\adjunto.txt"

    # kb review followed by free text is a note, as before kb review existed.
    $before = @(Get-ChildItem "$vault\inbox" -File -Filter *.md | ForEach-Object { $_.FullName })
    $out = & $Shell -NoProfile -File $kb review the Q3 numbers 2>&1 | Out-String
    $new = @(Get-ChildItem "$vault\inbox" -File -Filter *.md | Where-Object { $before -notcontains $_.FullName })
    Check "$label review with free text saves a note" { $new.Count -eq 1 -and $out -match "Saved to inbox" -and (Get-Content -Raw $new[0].FullName) -match "review the Q3 numbers" }
    $new | Remove-Item

    # Team mode: a read-only computer saves nothing; kb use picks a vault per folder.
    $env:XDG_CONFIG_HOME = Join-Path $work "config"
    $env:KB_READ_ONLY = "true"
    $out = & $Shell -NoProfile -File $kb idea en solo lectura 2>&1 | Out-String
    $ro = $LASTEXITCODE
    $env:KB_READ_ONLY = $null
    Check "$label read-only saves nothing" { $ro -eq 1 -and $out -match "only reads the vault" -and @(Get-ChildItem "$vault\inbox" -File -Filter *.md).Count -eq 1 }

    $out = & $Shell -NoProfile -File $kb policy 2>&1 | Out-String
    Check "$label policy without rules" { $out -match "no rules" }

    $vault2 = Join-Path $work ("equipo-" + [guid]::NewGuid().ToString("N").Substring(0, 6))
    New-Item -ItemType Directory -Path "$vault2\inbox", "$vault2\bin" -Force | Out-Null
    Copy-Item "$Repo\bin\process-inbox.sh" "$vault2\bin\"
    "# vault" | Out-File "$vault2\CLAUDE.md" -Encoding ascii
    $proj = Join-Path $work ("proyecto-" + [guid]::NewGuid().ToString("N").Substring(0, 6))
    New-Item -ItemType Directory -Path "$proj\src" -Force | Out-Null
    Push-Location $proj
    $out = & $Shell -NoProfile -File $kb use $vault2 2>&1 | Out-String
    Check "$label kb use writes .keybrain-vault" { (Test-Path "$proj\.keybrain-vault") -and $out -match "now use the vault" }
    Push-Location "$proj\src"
    & $Shell -NoProfile -File $kb nota del proyecto 2>&1 | Out-Null
    Pop-Location
    Pop-Location
    Check "$label kb use sends notes to the folder's vault" { @(Get-ChildItem "$vault2\inbox" -File -Filter *.md).Count -eq 1 }
    $env:XDG_CONFIG_HOME = $null

    & $Shell -NoProfile -File $kb 2>&1 | Out-Null
    Check "$label without arguments exits 1" { $LASTEXITCODE -eq 1 }
}

# 4. get.ps1, the one-line installer, against a fake release on 127.0.0.1.
$getWork = Join-Path $work "get"
New-Item -ItemType Directory -Path $getWork | Out-Null
$server = Start-Process -FilePath $Python -ArgumentList @("$Repo\tests\windows\fake_release.py", $getWork) -PassThru -WindowStyle Hidden
try {
    for ($i = 0; $i -lt 50 -and -not (Test-Path "$getWork\port"); $i++) { Start-Sleep -Milliseconds 200 }
    $port = (Get-Content "$getWork\port" -ErrorAction SilentlyContinue | Select-Object -First 1)
    $record = "$getWork\install-args.txt"

    $env:KB_GET_API_BASE = "http://127.0.0.1:$port/good"
    $out = & $Shell -NoProfile -ExecutionPolicy Bypass -File "$Repo\setup\get.ps1" -Yes -VaultPath "C:\KB Test" 2>&1 | Out-String
    Check "get.ps1 verifies the checksum" { $out -match "Checksum verified" }
    Check "get.ps1 runs install.ps1 with the options" {
        (Test-Path $record) -and ((Get-Content -Raw $record) -match "-NonInteractive") -and ((Get-Content -Raw $record) -match "KB Test")
    }
    Remove-Item $record -ErrorAction SilentlyContinue

    $env:KB_GET_API_BASE = "http://127.0.0.1:$port/bad"
    $out = & $Shell -NoProfile -ExecutionPolicy Bypass -File "$Repo\setup\get.ps1" -Yes 2>&1 | Out-String
    Check "get.ps1 refuses a wrong checksum" { ($LASTEXITCODE -ne 0) -and $out -match "doesn't match" -and -not (Test-Path $record) }
} finally {
    Remove-Item Env:KB_GET_API_BASE -ErrorAction SilentlyContinue
    if ($server -and -not $server.HasExited) { Stop-Process -Id $server.Id -Force }
}

# The Obsidian plugin: copied in, other plugins kept, data.json kept, no BOM.
$pv = Join-Path $work "plugin-vault"
New-Item -ItemType Directory -Path "$pv\setup", "$pv\.obsidian\plugins\keybrain" -Force | Out-Null
Copy-Item -Recurse -LiteralPath "$Repo\setup\obsidian-plugin" -Destination "$pv\setup\obsidian-plugin"
[IO.File]::WriteAllText("$pv\.obsidian\community-plugins.json", '["dataview"]')
Set-Content -LiteralPath "$pv\.obsidian\plugins\keybrain\data.json" -Value '{"results":3}'
$env:KB_STATE_HOME = "$work\plugin-state"
$installPlugin = { & $Shell -NoProfile -ExecutionPolicy Bypass -File "$Repo\setup\obsidian-plugin\install-plugin.ps1" -VaultPath $pv }
& $installPlugin
$listBytes = [IO.File]::ReadAllBytes("$pv\.obsidian\community-plugins.json")
$parsedList = [Text.Encoding]::UTF8.GetString($listBytes) | ConvertFrom-Json
$list = @($parsedList)
Check "Obsidian plugin files are copied" { Test-Path "$pv\.obsidian\plugins\keybrain\main.js" }
Check "Obsidian plugin is turned on and other plugins stay" { ($list -contains "keybrain") -and ($list -contains "dataview") }
Check "Obsidian plugin list has no BOM" { $listBytes[0] -eq [byte][char]'[' }
Check "Obsidian plugin settings are kept" { (Get-Content -Raw "$pv\.obsidian\plugins\keybrain\data.json") -match '"results":3' }
$pluginMark = Get-ChildItem -Recurse -Filter "obsidian-plugin" -Path "$work\plugin-state" | Select-Object -First 1
Check "Obsidian plugin install is recorded for kb update" { $pluginMark -and ((Get-Content $pluginMark.FullName -TotalCount 1) -like "installed *") }
# Turned off in Obsidian: the next update doesn't turn it back on.
[IO.File]::WriteAllText("$pv\.obsidian\community-plugins.json", '["dataview"]')
& $installPlugin
Check "Obsidian plugin stays off after the user turns it off" { (Get-Content -Raw "$pv\.obsidian\community-plugins.json") -notmatch 'keybrain' }
# Deleted in Obsidian: the next update doesn't bring it back.
Remove-Item -Recurse -Force "$pv\.obsidian\plugins\keybrain"
& $installPlugin
Check "Obsidian plugin stays removed after the user deletes it" { -not (Test-Path "$pv\.obsidian\plugins\keybrain\main.js") }
Remove-Item Env:\KB_STATE_HOME

Remove-Item -Recurse -Force $work
if ($script:Failures -gt 0) {
    Write-Host "$script:Failures check(s) failed."
    exit 1
}
Write-Host "All checks passed."

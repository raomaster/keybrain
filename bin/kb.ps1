# kb - KeyBrain capture for Windows PowerShell
# kb.ps1 shipped with KeyBrain. The installer writes its own copy here with
# your settings, and `kb update` keeps that copy. This file is only used when
# an older `kb update` removed it: it finds the vault from its own location and
# uses the installer's default folders unless KB_VAULT, KB_VENV, KB_CHROMADB or
# KB_PROCESS_AGENT say otherwise.
param([string]$Command, [Parameter(ValueFromRemainingArguments=$true)][string[]]$KbArgs)
# kb use writes .keybrain-vault in a folder, so kb uses that vault there and in
# the folders below it. Only vaults chosen with kb use on this computer count.
function Get-KbConfigDir { $base = $env:XDG_CONFIG_HOME; if (-not $base) { $base = Join-Path $HOME ".config" }; Join-Path $base "keybrain" }
function Test-KbVault([string]$Path) { (Test-Path -LiteralPath (Join-Path $Path "CLAUDE.md")) -and (Test-Path -LiteralPath (Join-Path $Path "bin\process-inbox.sh")) }
function Test-KbTrusted([string]$Path) { $f = Join-Path (Get-KbConfigDir) "vaults"; (Test-Path -LiteralPath $f) -and (@(Get-Content -LiteralPath $f) -contains $Path) }
function Find-KbPointer {
    $dir = (Get-Location).ProviderPath
    while ($dir) {
        $file = Join-Path $dir ".keybrain-vault"
        if (Test-Path -LiteralPath $file -PathType Leaf) { return $file }
        $parent = Split-Path -Parent $dir
        if (-not $parent -or $parent -eq $dir) { break }
        $dir = $parent
    }
    return $null
}
function Resolve-KbPointer([string]$File, [string]$Line) {
    if (-not $Line) { $Line = @(Get-Content -LiteralPath $File | Where-Object { $_.Trim() -and -not $_.Trim().StartsWith("#") })[0] }
    if (-not $Line) { return $null }
    $Line = $Line.Trim()
    if ($Line.StartsWith("~/") -or $Line.StartsWith("~\")) { $Line = Join-Path $HOME $Line.Substring(2) }
    if (-not [IO.Path]::IsPathRooted($Line)) { $Line = Join-Path (Split-Path -Parent $File) $Line }
    $item = Get-Item -LiteralPath $Line -ErrorAction SilentlyContinue
    if ($item -and $item.PSIsContainer) { return $item.FullName.TrimEnd('\', '/') }
    return $null
}
# KB_READ_ONLY in the environment or the config file: this computer only reads.
function Test-KbReadOnly {
    $v = $env:KB_READ_ONLY
    $cfg = Join-Path (Get-KbConfigDir) "config"
    if (-not $v -and (Test-Path -LiteralPath $cfg)) {
        $line = @(Get-Content -LiteralPath $cfg | Where-Object { $_ -like "KB_READ_ONLY=*" }) | Select-Object -Last 1
        if ($line) { $v = $line.Substring(13) }
    }
    return @("true", "1", "yes", "on") -contains ("" + $v).Trim().ToLower()
}
function Assert-KbWritable {
    if (Test-KbReadOnly) { Write-Host "kb: this computer only reads the vault (KB_READ_ONLY), so nothing was saved. Fix: kb read-only off"; exit 1 }
}
$POINTER_VAULT = $null
$KbPointer = Find-KbPointer
if ($KbPointer) {
    $pv = Resolve-KbPointer $KbPointer
    if ($pv -and (Test-KbVault $pv) -and (Test-KbTrusted $pv)) { $POINTER_VAULT = $pv }
    elseif ($Command -ne "use") { Write-Warning "$KbPointer points to a vault you haven't chosen on this computer, so it is ignored. To use it: kb use <vault path>" }
}
$VAULT = $POINTER_VAULT
if (-not $VAULT) { $VAULT = $env:KB_VAULT }
if (-not $VAULT) { $VAULT = Split-Path -Parent $PSScriptRoot }
$RUNTIME = "$env:LOCALAPPDATA\KeyBrain"
$VENV = $env:KB_VENV
if (-not $VENV) { $VENV = "$RUNTIME\venv" }
# Telemetry off for onnxruntime and ChromaDB, unless you set these yourself.
if (-not $env:ORT_DISABLE_TELEMETRY) { $env:ORT_DISABLE_TELEMETRY = "1" }
if (-not $env:ANONYMIZED_TELEMETRY) { $env:ANONYMIZED_TELEMETRY = "False" }
$CHROMADB = $env:KB_CHROMADB
if (-not $CHROMADB) { $CHROMADB = "$RUNTIME\chromadb" }
$env:KB_VAULT = $VAULT
# The vault came from kb use: never take the computer's shared search index.
if ($POINTER_VAULT) { $env:KB_VAULT_POINTER = "1" } else { Remove-Item Env:KB_VAULT_POINTER -ErrorAction SilentlyContinue }
$env:KB_VENV = $VENV
$env:KB_CHROMADB = $CHROMADB
if (-not $env:KB_PROCESS_AGENT) {
    if (Get-Command opencode -ErrorAction SilentlyContinue) { $env:KB_PROCESS_AGENT = "opencode" }
    elseif (Get-Command claude -ErrorAction SilentlyContinue) { $env:KB_PROCESS_AGENT = "claude" }
}
# Move what older versions kept in the vault (backups, logs, inbox copies) to
# this computer's state folder, %LOCALAPPDATA%\KeyBrain\vaults\<id>.
if (((Test-Path "$VAULT\logs") -or (Test-Path "$VAULT\inbox\.archive")) -and (Get-Command bash -ErrorAction SilentlyContinue)) {
    bash "$VAULT\bin\kb-migrate"
}
$INBOX = "$VAULT\inbox"
$TIMESTAMP = Get-Date -Format "yyyyMMdd-HHmmss"
$ArgText = ($KbArgs -join " ").Trim()

switch ($Command) {
    "add" {
        Assert-KbWritable
        if (-not $ArgText) { Write-Host "Usage: kb add <file>"; exit 1 }
        Copy-Item $ArgText $INBOX\
        Write-Host "Added: $(Split-Path -Leaf $ArgText) -> inbox/"
    }
    "process" {
        Assert-KbWritable
        # --here: process on this computer even if another one processes this vault.
        $forceBefore = $env:KB_PROCESS_FORCE
        if ($KbArgs -contains "--here") { $env:KB_PROCESS_FORCE = "true" }
        Write-Host "Processing inbox..."
        try { bash "$VAULT\bin\process-inbox.sh" }
        finally { $env:KB_PROCESS_FORCE = $forceBefore }
    }
    "processor" {
        bash "$VAULT\bin\kb-processor" @KbArgs
    }
    "obsidian" {
        $env:KB_VAULT = $VAULT
        bash "$VAULT\bin\kb-obsidian" @KbArgs
    }
    "index" {
        & "$VENV\Scripts\python.exe" "$VAULT\bin\kb-index.py" @KbArgs
    }
    "ask" {
        if (-not $ArgText) { Write-Host "Usage: kb ask <question>"; exit 1 }
        $env:KB_VAULT = $VAULT
        & "$VENV\Scripts\python.exe" "$VAULT\bin\kb_ask.py" @KbArgs
        exit $LASTEXITCODE
    }
    "search" {
        if (-not $ArgText) { Write-Host "Usage: kb search <query>"; exit 1 }
        & "$VENV\Scripts\python.exe" "$VAULT\bin\kb-search-semantic.py" @KbArgs
    }
    "status" {
        if ($KbArgs -contains "--json") { & "$VENV\Scripts\python.exe" "$VAULT\bin\kb_cli.py" status --json; exit $LASTEXITCODE }
        $archivePath = Join-Path $INBOX ".archive"
        $count = (Get-ChildItem -LiteralPath $INBOX -File -Recurse | Where-Object { $_.Name -ne ".gitkeep" -and -not $_.FullName.StartsWith($archivePath + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase) }).Count
        Write-Host "Inbox: $count pending file(s)"
        Push-Location $VAULT; $last = git log -1 --format="%ar - %s" 2>$null; Pop-Location
        Write-Host "Last commit: $last"
        $lang = if ((Get-UICulture).Name -like "es*") { "es" } else { "en" }
        if (Test-Path "$VAULT\bin\kb_cli.py") { & "$VENV\Scripts\python.exe" "$VAULT\bin\kb_cli.py" privacy --lang $lang 2>$null }
        if (Test-KbReadOnly) { Write-Host "Read only: this computer doesn't save, add or process (kb read-only off to change it)" }
    }
    "get-note" {
        & "$VENV\Scripts\python.exe" "$VAULT\bin\kb_cli.py" get-note @KbArgs
        exit $LASTEXITCODE
    }
    "review" {
        $first = if ($KbArgs -and $KbArgs.Count) { [string]$KbArgs[0] } else { "" }
        if ($first -notin @("", "list", "ok", "on", "off", "status", "--json", "-h", "--help")) {
            # kb review the Q3 numbers is still saved as a note, as before kb review existed.
            Assert-KbWritable
            "$Command $ArgText" | Out-File -FilePath "$INBOX\$TIMESTAMP.md" -Encoding utf8
            Write-Host "Saved to inbox: $TIMESTAMP.md"
            exit 0
        }
        $env:KB_VAULT = $VAULT
        & "$VENV\Scripts\python.exe" "$VAULT\bin\kb_review.py" @KbArgs
        exit $LASTEXITCODE
    }
    "use" {
        $here = Join-Path (Get-Location).ProviderPath ".keybrain-vault"
        if (-not $ArgText) {
            Write-Host "Vault: $VAULT"
            if ($POINTER_VAULT) { Write-Host "From:  $KbPointer" }
            Write-Host "Choose a vault for this folder and the ones below it with: kb use <vault path>"
        } elseif ($ArgText -eq "--clear") {
            if (Test-Path -LiteralPath $here) { Remove-Item -LiteralPath $here; Write-Host "Removed $here. kb uses your usual vault here again." }
            else { Write-Host "No vault was chosen for this folder ($here doesn't exist)." }
        } else {
            $full = Resolve-KbPointer $here $ArgText
            if (-not $full -or -not (Test-KbVault $full)) { Write-Host "kb: $ArgText is not a KeyBrain vault (it needs CLAUDE.md and bin\process-inbox.sh)."; exit 1 }
            $trusted = Join-Path (Get-KbConfigDir) "vaults"
            New-Item -ItemType Directory -Force -Path (Get-KbConfigDir) | Out-Null
            if (-not (Test-KbTrusted $full)) { Add-Content -LiteralPath $trusted -Value $full }
            $written = if ([IO.Path]::IsPathRooted($ArgText)) { $full } else { $ArgText }
            Set-Content -LiteralPath $here -Value $written
            Write-Host "This folder and the ones below it now use the vault in $full."
            Write-Host "Saved in $here. Undo with: kb use --clear"
        }
    }
    "policy" {
        $env:KB_VAULT = $VAULT
        & "$VENV\Scripts\python.exe" "$VAULT\bin\kb_policy.py" @KbArgs
        exit $LASTEXITCODE
    }
    "read-only" {
        $lang = if ((Get-UICulture).Name -like "es*") { "es" } else { "en" }
        & "$VENV\Scripts\python.exe" "$VAULT\bin\kb_cli.py" read-only @KbArgs --lang $lang
        exit $LASTEXITCODE
    }
    "connect" {
        $env:KB_VAULT = $VAULT
        & "$VENV\Scripts\python.exe" "$VAULT\bin\kb_connect.py" @KbArgs
        exit $LASTEXITCODE
    }
    "mcp" {
        $env:KB_VAULT = $VAULT
        & "$VENV\Scripts\python.exe" "$VAULT\bin\kb_mcp.py" @KbArgs
        exit $LASTEXITCODE
    }
    "hermes-memory" {
        & "$VENV\Scripts\python.exe" "$VAULT\bin\kb_hermes_memory.py" @KbArgs
        exit $LASTEXITCODE
    }
    "cron" {
        bash "$VAULT\bin\kb-cron" @KbArgs
    }
    "doctor" {
        bash "$VAULT\bin\kb-doctor" @KbArgs
    }
    "open" { Start-Process explorer.exe $VAULT }
    default {
        if (-not $Command) { Write-Host "Usage: kb <text> | kb add <file> | kb search <query> | kb process | kb status | kb cron status | kb doctor"; exit 1 }
        Assert-KbWritable
        $content = $Command
        if ($ArgText) { $content += " $ArgText" }
        $content | Out-File -FilePath "$INBOX\$TIMESTAMP.md" -Encoding utf8
        Write-Host "Saved to inbox: $TIMESTAMP.md"
    }
}

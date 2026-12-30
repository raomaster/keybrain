# kb - KeyBrain capture for Windows PowerShell
# kb.ps1 shipped with KeyBrain. The installer writes its own copy here with
# your settings, and `kb update` keeps that copy. This file is only used when
# an older `kb update` removed it: it finds the vault from its own location and
# uses the installer's default folders unless KB_VAULT, KB_VENV, KB_CHROMADB or
# KB_PROCESS_AGENT say otherwise.
param([string]$Command, [Parameter(ValueFromRemainingArguments=$true)][string[]]$KbArgs)
$VAULT = $env:KB_VAULT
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
        if (-not $ArgText) { Write-Host "Usage: kb add <file>"; exit 1 }
        Copy-Item $ArgText $INBOX\
        Write-Host "Added: $(Split-Path -Leaf $ArgText) -> inbox/"
    }
    "process" {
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
    }
    "get-note" {
        & "$VENV\Scripts\python.exe" "$VAULT\bin\kb_cli.py" get-note @KbArgs
        exit $LASTEXITCODE
    }
    "review" {
        $env:KB_VAULT = $VAULT
        & "$VENV\Scripts\python.exe" "$VAULT\bin\kb_review.py" @KbArgs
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
        $content = $Command
        if ($ArgText) { $content += " $ArgText" }
        $content | Out-File -FilePath "$INBOX\$TIMESTAMP.md" -Encoding utf8
        Write-Host "Saved to inbox: $TIMESTAMP.md"
    }
}

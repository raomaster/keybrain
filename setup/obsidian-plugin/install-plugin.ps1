# install-plugin.ps1 - copy KeyBrain's Obsidian plugin into a vault and turn it on.
# Same rules and the same state file as bin/kb-obsidian --if-needed, so
# kb update on any computer respects what you chose in Obsidian:
#   - first time: copy the files and turn it on;
#   - installed before: refresh the files only, never turn it back on;
#   - removed (or its folder deleted in Obsidian): leave it alone.
# Its settings (data.json) are kept, other plugins in community-plugins.json
# stay, and an unreadable list is left alone. ASCII only, for PowerShell 5.1.
param([Parameter(Mandatory = $true)][string]$VaultPath)
$ErrorActionPreference = "Stop"

$src = Join-Path $VaultPath "setup\obsidian-plugin"
$obsidianDir = Join-Path $VaultPath ".obsidian"
$dest = Join-Path $obsidianDir "plugins\keybrain"
if ($env:KB_OBSIDIAN_PLUGIN -eq "false") { return }
if (-not (Test-Path (Join-Path $src "main.js"))) { return }
if (-not (Test-Path $obsidianDir)) { return }   # only vaults Obsidian has opened

function Get-Version([string]$manifest) {
    if (-not (Test-Path $manifest)) { return "" }
    try { return [string](Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json).version } catch { return "" }
}

# The state folder, as kb-lib.sh's kb_state_or_legacy finds it.
function Get-StateDir {
    $idFile = Join-Path $VaultPath ".keybrain\id"
    $id = ""
    if (Test-Path $idFile) { $id = ((Get-Content -LiteralPath $idFile -TotalCount 1) -as [string]).Trim() }
    if ($id -notmatch '^[A-Za-z0-9_-]{4,64}$') {
        $bytes = New-Object byte[] 8
        [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
        $id = -join ($bytes | ForEach-Object { $_.ToString("x2") })
        try {
            New-Item -ItemType Directory -Path (Split-Path $idFile) -Force | Out-Null
            [IO.File]::WriteAllText($idFile, "$id`n", (New-Object Text.UTF8Encoding($false)))
        } catch { return (Join-Path $VaultPath "logs") }
    }
    $root = if ($env:KB_STATE_HOME) { $env:KB_STATE_HOME } else { Join-Path $env:LOCALAPPDATA "KeyBrain" }
    $dir = Join-Path $root "vaults\$id"
    try { New-Item -ItemType Directory -Path $dir -Force | Out-Null; return $dir }
    catch { return (Join-Path $VaultPath "logs") }
}

function Set-Mark([string]$text) {
    try {
        New-Item -ItemType Directory -Path (Split-Path $mark) -Force | Out-Null
        [IO.File]::WriteAllText($mark, "$text`n", (New-Object Text.UTF8Encoding($false)))
    } catch { }
}

function Copy-PluginFiles {
    New-Item -ItemType Directory -Path $dest -Force | Out-Null
    foreach ($f in @("main.js", "manifest.json", "styles.css")) {
        Copy-Item -LiteralPath (Join-Path $src $f) -Destination (Join-Path $dest $f) -Force
    }
}

$mark = Join-Path (Get-StateDir) "obsidian-plugin"
$state = ""
if (Test-Path $mark) { $state = [string](Get-Content -LiteralPath $mark -TotalCount 1) }
$want = Get-Version (Join-Path $src "manifest.json")

if ($state -eq "removed") { return }
if ($state -like "installed*") {
    $have = Join-Path $dest "manifest.json"
    if (-not (Test-Path $have)) { Set-Mark "removed"; return }
    if ((Get-Version $have) -eq $want) { return }
    Copy-PluginFiles
    Set-Mark "installed $want"
    return
}

Copy-PluginFiles
$listPath = Join-Path $obsidianDir "community-plugins.json"
$plugins = @()
$readable = $true
if (Test-Path $listPath) {
    try {
        # Assign first: Windows PowerShell 5.1 sends a JSON array down the
        # pipeline as one object, so @(... | ConvertFrom-Json) would nest it.
        $parsed = Get-Content -LiteralPath $listPath -Raw | ConvertFrom-Json
        $plugins = @($parsed)
    } catch { $readable = $false }
}
if ($readable) {
    if ($plugins -notcontains "keybrain") { $plugins += "keybrain" }
    # No BOM: Obsidian reads this file as plain JSON.
    $json = ConvertTo-Json -InputObject @($plugins | ForEach-Object { [string]$_ })
    [IO.File]::WriteAllText($listPath, $json, (New-Object Text.UTF8Encoding($false)))
}
Set-Mark "installed $want"

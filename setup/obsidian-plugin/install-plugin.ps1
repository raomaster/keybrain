# install-plugin.ps1 - copy KeyBrain's Obsidian plugin into a vault and turn it on.
# Same rules as bin/kb-obsidian: its settings (data.json) are kept, other
# plugins in community-plugins.json stay as they are, and an unreadable list is
# left alone. Used by setup/install.ps1. ASCII only, for Windows PowerShell 5.1.
param([Parameter(Mandatory = $true)][string]$VaultPath)
$ErrorActionPreference = "Stop"

$src = Join-Path $VaultPath "setup\obsidian-plugin"
$obsidianDir = Join-Path $VaultPath ".obsidian"
$dest = Join-Path $obsidianDir "plugins\keybrain"
if (-not (Test-Path (Join-Path $src "main.js"))) { return }

New-Item -ItemType Directory -Path $dest -Force | Out-Null
foreach ($f in @("main.js", "manifest.json", "styles.css")) {
    Copy-Item -LiteralPath (Join-Path $src $f) -Destination (Join-Path $dest $f) -Force
}

$listPath = Join-Path $obsidianDir "community-plugins.json"
$plugins = @()
if (Test-Path $listPath) {
    $plugins = @(Get-Content -LiteralPath $listPath -Raw | ConvertFrom-Json)
}
if ($plugins -notcontains "keybrain") { $plugins += "keybrain" }
# No BOM: Obsidian reads this file as plain JSON.
$json = ConvertTo-Json -InputObject @($plugins | ForEach-Object { [string]$_ })
[IO.File]::WriteAllText($listPath, $json, (New-Object Text.UTF8Encoding($false)))

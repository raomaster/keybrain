# ============================================================
# KeyBrain - one-line installer (Windows)
# ============================================================
#   powershell -ExecutionPolicy Bypass -c "irm https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.ps1 | iex"
#
# With options (the pattern Scoop documents for its installer):
#   iex "& {$(irm https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.ps1)} -Yes"
#
# Downloads the latest KeyBrain release, checks it against the release's
# SHA256SUMS (the same check `kb update` makes) and runs setup\install.ps1
# from it. Nothing is run before the checksum matches.
#
#   -Yes               No questions: default vault and the agent found here
#   -Version vX.Y.Z    Install that release instead of the latest
#   -VaultPath PATH    Passed to install.ps1
#   -SkipObsidian      Passed to install.ps1
#
# Environment (for tests and mirrors): KEYBRAIN_VERSION, KB_GET_API_BASE.
# ============================================================
param(
    [switch]$Yes,
    [string]$Version = $env:KEYBRAIN_VERSION,
    [string]$VaultPath = "",
    [switch]$SkipObsidian
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # much faster downloads on 5.1

function Say { param($msg) Write-Host "[KB] $msg" -ForegroundColor Green }
# throw, not exit: run through `irm | iex`, exit would close the user's window.
function Fail { param($msg) Write-Host "[KB ERROR] $msg" -ForegroundColor Red; throw "KeyBrain was not installed." }

$Repo = "raomaster/keybrain"
$ApiBase = if ($env:KB_GET_API_BASE) { $env:KB_GET_API_BASE } else { "https://api.github.com/repos/$Repo" }

# Windows PowerShell 5.1 may not offer TLS 1.2 to GitHub by default.
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
} catch { }

if (-not (Get-Command tar -ErrorAction SilentlyContinue)) {
    Fail "KeyBrain's installer needs tar, which comes with Windows 10 (1803) and later."
}

if ($Version -and -not $Version.StartsWith("v")) { $Version = "v$Version" }
$label = if ($Version) { $Version } else { "latest" }
Say "Looking for the $label KeyBrain release..."
try {
    if ($Version) {
        $release = Invoke-RestMethod -UseBasicParsing -Uri "$ApiBase/releases/tags/$Version"
    } else {
        $release = Invoke-RestMethod -UseBasicParsing -Uri "$ApiBase/releases/latest"
    }
} catch {
    if ($Version) { Fail "Could not find release $Version. The list is at https://github.com/$Repo/releases" }
    Fail "Could not reach GitHub to find the latest release. Check your connection and try again."
}
$tag = [string]$release.tag_name
if (-not $tag) { Fail "GitHub answered without a release name. Try again in a minute." }

$package = "keybrain-$($tag.TrimStart('v')).tar.gz"
function AssetUrl {
    param([string]$Name)
    foreach ($a in $release.assets) {
        $url = [string]$a.browser_download_url
        if ($url.Split("/")[-1] -ne $Name) { continue }
        if ($env:KB_GET_API_BASE -or $url.StartsWith("https://github.com/$Repo/releases/download/")) { return $url }
    }
    return $null
}
$packageUrl = AssetUrl $package
$sumsUrl = AssetUrl "SHA256SUMS"
if (-not $packageUrl -or -not $sumsUrl) {
    Fail "Release $tag has no checked package (releases before 0.6.0 don't). Install 0.6.0 or newer."
}

$tmp = Join-Path ([IO.Path]::GetTempPath()) ("keybrain-get-" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $tmp | Out-Null
try {
    Say "Downloading KeyBrain $tag..."
    $pkgFile = Join-Path $tmp $package
    $sumsFile = Join-Path $tmp "SHA256SUMS"
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $packageUrl -OutFile $pkgFile
        Invoke-WebRequest -UseBasicParsing -Uri $sumsUrl -OutFile $sumsFile
    } catch {
        Fail "Could not download $tag. Nothing was installed."
    }

    $expected = $null
    foreach ($line in Get-Content -Path $sumsFile) {
        $parts = $line.Trim() -split "\s+", 2
        if ($parts.Count -eq 2 -and ($parts[1] -eq $package -or $parts[1] -eq "*$package")) {
            $expected = $parts[0].ToLowerInvariant(); break
        }
    }
    if (-not $expected) { Fail "SHA256SUMS of $tag doesn't list $package. Nothing was installed." }
    $actual = (Get-FileHash -Algorithm SHA256 -Path $pkgFile).Hash.ToLowerInvariant()
    if ($expected -ne $actual) {
        Fail "The download doesn't match the checksum published with $tag. It may be damaged or altered. Nothing was installed."
    }
    Say "Checksum verified."

    $srcRoot = Join-Path $tmp "src"
    New-Item -ItemType Directory -Path $srcRoot | Out-Null
    & tar -xzf $pkgFile -C $srcRoot
    if ($LASTEXITCODE -ne 0) { Fail "The download is not a valid archive. Nothing was installed." }
    $src = Join-Path $srcRoot "keybrain-$($tag.TrimStart('v'))"
    $installer = Join-Path $src "setup\install.ps1"
    if (-not (Test-Path $installer) -or -not (Test-Path (Join-Path $src "bin\kb.ps1"))) {
        Fail "The release $tag doesn't look like KeyBrain. Nothing was installed."
    }

    $installArgs = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $installer)
    if ($Yes) { $installArgs += "-NonInteractive" }
    if ($VaultPath) { $installArgs += @("-VaultPath", $VaultPath) }
    if ($SkipObsidian) { $installArgs += "-SkipObsidian" }

    Say "Starting the installer..."
    $shellExe = (Get-Process -Id $PID).Path
    & $shellExe @installArgs
    if ($LASTEXITCODE -ne 0) { throw "The KeyBrain installer stopped with code $LASTEXITCODE." }
} finally {
    Remove-Item -Recurse -Force -Path $tmp -ErrorAction SilentlyContinue
}

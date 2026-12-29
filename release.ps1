# L4mp release script: checks payload, builds the installer, writes SHA256SUMS.txt, updates the hash in README.md,
# assembles out\L4mp-<ver>\ and makes out\L4mp-<ver>-UNZIP-FIRST.zip. Needs the .NET SDK (8 or newer). No network use.
# To update a module: put the new .wotmod into payload\mods, delete the old one of the same module, run release.cmd.
$ErrorActionPreference = 'Stop'
$ver = '1.1.7'
$root = $PSScriptRoot
Set-Location $root

function Fail($msg) { Write-Host ''; Write-Host ('STOP: ' + $msg) -ForegroundColor Red; exit 1 }

# ---- 1. checks on payload ----
if (-not (Test-Path 'payload\mods')) { Fail 'payload\mods folder not found.' }
$seen = @{}
foreach ($f in Get-ChildItem 'payload\mods' -File) {
    if ($f.Name -notmatch '^(.+?)_\d[0-9.]*(\.cb|\.std)?\.wotmod$') { Fail ('Unexpected file name in payload\mods: ' + $f.Name) }
    $key = $Matches[1] + $Matches[2]
    if ($seen.ContainsKey($key)) { Fail ('Two versions of the same module in payload\mods: ' + $seen[$key] + ' and ' + $f.Name + ' - keep only one.') }
    $seen[$key] = $f.Name
}
$priv = Get-ChildItem 'payload' -Recurse -File | Where-Object { $_.Name -match 'diag|shot_?log' }
if ($priv) { Fail ('Private/diagnostic file in payload: ' + ($priv | Select-Object -First 1).FullName) }
Write-Host ('Payload OK: ' + $seen.Count + ' wotmod files, one of each module.')

# ---- 2. build ----
if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) { Fail 'dotnet not found. Install the .NET SDK (8 or newer).' }
if (Test-Path 'out') { Remove-Item 'out' -Recurse -Force }
& dotnet publish 'L4mp-Installer.csproj' -c Release -o 'out\pub'
if ($LASTEXITCODE -ne 0) { Fail 'Build failed - send the error lines above.' }
$builtExe = Join-Path $root 'out\pub\L4mp-Installer.exe'
if (-not (Test-Path $builtExe)) { Fail 'Built exe not found.' }

# ---- 3. assemble the release folder ----
$rel = Join-Path $root ('out\L4mp-' + $ver)
New-Item -ItemType Directory -Path $rel | Out-Null
Copy-Item $builtExe (Join-Path $rel 'START-HERE-L4mp-Installer.exe')
Copy-Item 'payload' (Join-Path $rel 'payload') -Recurse
Copy-Item 'READ-ME-FIRST.txt' (Join-Path $rel 'READ-ME-FIRST.txt')

# ---- 4. SHA256SUMS.txt (payload files + exe) ----
$enc = New-Object System.Text.UTF8Encoding($false)
$payloadRoot = (Resolve-Path 'payload').Path
$names = @()
foreach ($f in Get-ChildItem 'payload' -Recurse -File) {
    $names += ($f.FullName.Substring($payloadRoot.Length + 1).Replace('\', '/'))
}
[Array]::Sort($names, [StringComparer]::Ordinal)
$lines = @()
foreach ($n in $names) {
    $h = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $payloadRoot ($n.Replace('/', '\')))).Hash.ToLower()
    $lines += ($h + '  payload/' + $n)
}
$exeHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $builtExe).Hash.ToLower()
$lines += ($exeHash + '  START-HERE-L4mp-Installer.exe (release; built as L4mp-Installer.exe)')
[System.IO.File]::WriteAllText((Join-Path $root 'SHA256SUMS.txt'), (($lines -join "`r`n") + "`r`n"), $enc)

# ---- 5. hash in README.md ----
$readme = [System.IO.File]::ReadAllText((Join-Path $root 'README.md'))
$pattern = 'shipped as `START-HERE-L4mp-Installer.exe`\): SHA-256 `[0-9a-f]{64}`'
if ($readme -notmatch $pattern) { Fail 'The SHA-256 line was not found in README.md.' }
$readme = [regex]::Replace($readme, $pattern, ('shipped as `START-HERE-L4mp-Installer.exe`): SHA-256 `' + $exeHash + '`'))
[System.IO.File]::WriteAllText((Join-Path $root 'README.md'), $readme, $enc)

# ---- 6. zip for players ----
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = Join-Path $root ('out\L4mp-' + $ver + '-UNZIP-FIRST.zip')
if (Test-Path $zip) { Remove-Item $zip -Force }
# entry names are written with forward slashes (standard zip), not Windows backslashes
$relRoot = (Resolve-Path $rel).Path
$topName = Split-Path $relRoot -Leaf
$fs = [System.IO.File]::Open($zip, [System.IO.FileMode]::Create)
$za = New-Object System.IO.Compression.ZipArchive($fs, [System.IO.Compression.ZipArchiveMode]::Create)
foreach ($f in (Get-ChildItem $relRoot -Recurse -File)) {
    $entryName = $topName + '/' + $f.FullName.Substring($relRoot.Length + 1).Replace('\', '/')
    [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($za, $f.FullName, $entryName, [System.IO.Compression.CompressionLevel]::Optimal)
}
$za.Dispose()
$fs.Dispose()

Write-Host ''
Write-Host 'DONE.' -ForegroundColor Green
Write-Host ('  Player zip : ' + $zip + '  (' + [math]::Round((Get-Item $zip).Length / 1MB, 1) + ' MB)')
Write-Host ('  Exe SHA-256: ' + $exeHash)
Write-Host '  Updated    : SHA256SUMS.txt and the hash line in README.md (commit both in GitHub Desktop).'
Write-Host '  Next       : upload the exe to VirusTotal, test it in the game, then publish.'

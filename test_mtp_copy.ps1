$ErrorActionPreference = 'Continue'
$shell = New-Object -ComObject Shell.Application

function Get-PhoneRoot {
    for ($i = 0; $i -lt 8; $i++) {
        try {
            $pc = $shell.NameSpace(17)
            $dev = $pc.Items() | Where-Object { $_.Name -like '*OPPO*' } | Select-Object -First 1
            if ($dev) {
                $devNs = $shell.NameSpace($dev.Path)
                if ($devNs) {
                    $tops = @($devNs.Items())
                    if ($tops.Count -gt 0) { $f = $tops[0].GetFolder; if ($f) { return $f } }
                }
            }
        } catch { }
        Start-Sleep -Seconds 2
    }
    return $null
}
function Kids($folder) {
    if (-not $folder) { return @() }
    for ($i = 0; $i -lt 3; $i++) {
        try { $r = @($folder.Items()); if ($r.Count -gt 0) { return $r } } catch { }
        Start-Sleep -Milliseconds 400
    }
    return @()
}
function Open($folder, [string]$name) {
    foreach ($it in (Kids $folder)) {
        if ($it.Name -eq $name) { try { $f = $it.GetFolder; if ($f) { return $f } } catch { } }
    }
    return $null
}

$DEST = 'C:\Users\c1135\Desktop\WECHAT\phone_cache_test'
if (Test-Path $DEST) { Remove-Item $DEST -Recurse -Force }
New-Item -ItemType Directory -Path $DEST -Force | Out-Null

$root = Get-PhoneRoot
if (-not $root) { Write-Output "PHONE NOT REACHABLE"; exit 1 }
$mmPkg = Open (Open (Open $root 'Android') 'data') 'com.tencent.mm'
$cache = Open $mmPkg 'cache'
if (-not $cache) { Write-Output "cache not accessible"; exit 1 }

$files = @()
$folders = @()
foreach ($it in (Kids $cache)) {
    if ($it.IsFolder) { $folders += $it } else { $files += $it }
}
Write-Output ("files: {0}  folders: {1}" -f $files.Count, $folders.Count)
Write-Output "folders:"
foreach ($f in $folders) { Write-Output ("  [D] " + $f.Name) }
Write-Output "files (first 15):"
foreach ($f in ($files | Select-Object -First 15)) {
    $sz = 0
    try { $sz = $f.Size } catch {}
    Write-Output ("  [F] {0}  {1:N0} B" -f $f.Name, $sz)
}

Write-Output ""
Write-Output "=== single file copy test ==="
$destNs = $shell.NameSpace($DEST)
$tested = 0
foreach ($f in $files) {
    if ($tested -ge 3) { break }
    $before = @(Get-ChildItem $DEST -File -Recurse).Count
    try {
        $destNs.CopyHere($f, 4 -bor 16)
    } catch {
        Write-Output ("  CopyHere exception: " + $_.Exception.Message)
    }
    Start-Sleep -Seconds 4
    $after = @(Get-ChildItem $DEST -File -Recurse).Count
    Write-Output ("  {0}: before={1} after={2}" -f $f.Name, $before, $after)
    $tested++
}

Write-Output ""
$got = Get-ChildItem $DEST -Recurse -File -ErrorAction SilentlyContinue
Write-Output ("copied {0} files, {1:N0} bytes" -f $got.Count, (($got | Measure-Object Length -Sum).Sum))
foreach ($g in $got) { Write-Output ("  " + $g.Name + "  " + $g.Length + "B") }

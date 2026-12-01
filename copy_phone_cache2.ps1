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

$ROOT_DEST = 'C:\Users\c1135\Desktop\WECHAT\phone_cache'
$LOG = 'C:\Users\c1135\Desktop\WECHAT\phone_cache_copy.log'
New-Item -ItemType Directory -Path $ROOT_DEST -Force | Out-Null
Set-Content -Path $LOG -Value "start $(Get-Date -Format 'HH:mm:ss')" -Encoding UTF8

function Log($msg) {
    Add-Content -Path $LOG -Value $msg -Encoding UTF8
    Write-Output $msg
}

$script:copied = 0
$script:failed = 0

function Copy-FolderRecursive($folder, [string]$relPath, [int]$depth, [int]$maxDepth) {
    if (-not $folder) { return }
    if ($depth -gt $maxDepth) { return }
    $local = Join-Path $ROOT_DEST $relPath
    if (-not (Test-Path $local)) { New-Item -ItemType Directory -Path $local -Force | Out-Null }
    $destNs = $shell.NameSpace($local)

    $items = Kids $folder
    $fileCount = 0
    $dirCount = 0
    foreach ($it in $items) {
        if ($it.IsFolder) { $dirCount++ } else { $fileCount++ }
    }
    Log ("  [" + $relPath + "] files=" + $fileCount + " dirs=" + $dirCount)

    foreach ($it in $items) {
        if ($it.IsFolder) {
            $sub = Open $folder $it.Name
            $newRel = Join-Path $relPath $it.Name
            Copy-FolderRecursive $sub $newRel ($depth + 1) $maxDepth
        } else {
            $target = Join-Path $local $it.Name
            if (Test-Path $target) {
                $len = (Get-Item $target).Length
                if ($len -gt 0) { continue }
            }
            $ok = $false
            for ($try = 0; $try -lt 3; $try++) {
                try { $destNs.CopyHere($it, 4 -bor 16) } catch { }
                for ($w = 0; $w -lt 10; $w++) {
                    Start-Sleep -Milliseconds 300
                    if ((Test-Path $target) -and ((Get-Item $target).Length -gt 0)) { $ok = $true; break }
                }
                if ($ok) { break }
                Start-Sleep -Milliseconds 500
            }
            if ($ok) {
                $script:copied++
                if ($script:copied % 25 -eq 0) { Log ("    progress: " + $script:copied + " files copied") }
            } else {
                $script:failed++
            }
        }
    }
}

Log "connecting phone ..."
$root = Get-PhoneRoot
if (-not $root) { Log "PHONE NOT REACHABLE"; exit 1 }
$mmPkg = Open (Open (Open $root 'Android') 'data') 'com.tencent.mm'
if (-not $mmPkg) { Log "com.tencent.mm not accessible"; exit 1 }
$cache = Open $mmPkg 'cache'
if (-not $cache) { Log "cache not accessible"; exit 1 }

Log "copying cache tree (depth<=3) ..."
Copy-FolderRecursive $cache 'cache' 0 3

Log ""
Log ("DONE copied=" + $script:copied + " failed=" + $script:failed)
$all = Get-ChildItem $ROOT_DEST -Recurse -File -ErrorAction SilentlyContinue
$sz = ($all | Measure-Object Length -Sum).Sum
Log ("total files=" + $all.Count + " size=" + [math]::Round($sz/1MB,1) + "MB")

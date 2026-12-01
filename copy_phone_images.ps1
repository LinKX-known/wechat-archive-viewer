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
$LOG = 'C:\Users\c1135\Desktop\WECHAT\phone_cache_copy2.log'
New-Item -ItemType Directory -Path $ROOT_DEST -Force | Out-Null
Set-Content -Path $LOG -Value "start $(Get-Date -Format 'HH:mm:ss')" -Encoding UTF8
function Log($m) { Add-Content -Path $LOG -Value $m -Encoding UTF8; Write-Output $m }

$script:copied = 0
$script:exist = 0

function Copy-FilesIn($folder, [string]$relPath) {
    if (-not $folder) { return }
    $local = Join-Path $ROOT_DEST $relPath
    if (-not (Test-Path $local)) { New-Item -ItemType Directory -Path $local -Force | Out-Null }
    $destNs = $shell.NameSpace($local)
    $files = @()
    foreach ($it in (Kids $folder)) { if (-not $it.IsFolder) { $files += $it } }
    Log ("  " + $relPath + " -> " + $files.Count + " files")
    foreach ($it in $files) {
        $target = Join-Path $local $it.Name
        if ((Test-Path $target) -and ((Get-Item $target).Length -gt 0)) { $script:exist++; continue }
        $ok = $false
        for ($try = 0; $try -lt 2; $try++) {
            try { $destNs.CopyHere($it, 4 -bor 16) } catch { }
            for ($w = 0; $w -lt 12; $w++) {
                Start-Sleep -Milliseconds 250
                if ((Test-Path $target) -and ((Get-Item $target).Length -gt 0)) { $ok = $true; break }
            }
            if ($ok) { break }
        }
        if ($ok) {
            $script:copied++
            if ($script:copied % 20 -eq 0) { Log ("    copied " + $script:copied) }
        }
    }
}

Log "connecting ..."
$root = Get-PhoneRoot
if (-not $root) { Log "PHONE NOT REACHABLE"; exit 1 }
$mmPkg = Open (Open (Open $root 'Android') 'data') 'com.tencent.mm'
$cache = Open $mmPkg 'cache'
if (-not $cache) { Log "cache not accessible"; exit 1 }

# 1) 顶层文件
Log "== top-level files =="
Copy-FilesIn $cache 'cache'

# 2) 图片/视频相关子目录
foreach ($nm in @('imgcache','ThumbVideoCache','videocache','Cache','download')) {
    $sub = Open $cache $nm
    if ($sub) {
        Log ("== " + $nm + " ==")
        Copy-FilesIn $sub ('cache\' + $nm)
        # 再一层
        foreach ($it in (Kids $sub)) {
            if ($it.IsFolder) {
                $s2 = Open $sub $it.Name
                Copy-FilesIn $s2 ('cache\' + $nm + '\' + $it.Name)
            }
        }
    }
}

Log ""
Log ("DONE copied=" + $script:copied + " existed=" + $script:exist)
$all = Get-ChildItem $ROOT_DEST -Recurse -File -ErrorAction SilentlyContinue
Log ("total=" + $all.Count + " size=" + [math]::Round((($all | Measure-Object Length -Sum).Sum)/1MB,1) + "MB")

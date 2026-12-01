$ErrorActionPreference = 'Continue'
$shell = New-Object -ComObject Shell.Application

function Get-PhoneRoot {
    for ($i=0; $i -lt 8; $i++) {
        try {
            $pc = $shell.NameSpace(17)
            $dev = $pc.Items() | Where-Object { $_.Name -like '*OPPO*' } | Select-Object -First 1
            if ($dev) {
                $devNs = $shell.NameSpace($dev.Path)
                if ($devNs) {
                    $tops = @($devNs.Items())
                    if ($tops.Count -gt 0) {
                        $f = $tops[0].GetFolder
                        if ($f) { return $f }
                    }
                }
            }
        } catch { }
        Start-Sleep -Seconds 2
    }
    return $null
}

function Kids($folder) {
    if (-not $folder) { return @() }
    try { return @($folder.Items()) } catch { return @() }
}

function Open($folder, $name) {
    foreach ($it in (Kids $folder)) {
        if ($it.Name -eq $name) {
            try { return $it.GetFolder } catch { return $null }
        }
    }
    return $null
}

$ROOT_DEST = 'C:\Users\c1135\Desktop\WECHAT\phone_cache'
$LOG = 'C:\Users\c1135\Desktop\WECHAT\cache_copy3.log'
New-Item -ItemType Directory -Path $ROOT_DEST -Force | Out-Null
"start $(Get-Date -Format 'HH:mm:ss')" | Out-File $LOG -Encoding UTF8

function Log($m) {
    $m | Out-File $LOG -Append -Encoding UTF8
    Write-Output $m
}

$root = Get-PhoneRoot
if (-not $root) { Log "PHONE NOT REACHABLE"; exit 1 }
$mmPkg = Open (Open (Open $root 'Android') 'data') 'com.tencent.mm'
$cache = Open $mmPkg 'cache'
if (-not $cache) { Log "cache not accessible"; exit 1 }

$copied = 0
$skipped = 0

# 收集要复制的 (folder, relpath) 列表
$jobs = @()
$jobs += @{ f = $cache; rel = 'cache' }
foreach ($nm in @('imgcache','ThumbVideoCache','videocache','Cache','download')) {
    $s = Open $cache $nm
    if ($s) {
        $jobs += @{ f = $s; rel = "cache\$nm" }
        foreach ($it in (Kids $s)) {
            if ($it.IsFolder) {
                $s2 = Open $s $it.Name
                if ($s2) { $jobs += @{ f = $s2; rel = "cache\$nm\$($it.Name)" } }
            }
        }
    }
}

Log ("jobs: " + $jobs.Count)

foreach ($job in $jobs) {
    $local = Join-Path $ROOT_DEST $job.rel
    New-Item -ItemType Directory -Path $local -Force | Out-Null
    $destNs = $shell.NameSpace($local)
    $files = @()
    foreach ($it in (Kids $job.f)) { if (-not $it.IsFolder) { $files += $it } }
    Log ("[" + $job.rel + "] files=" + $files.Count)
    foreach ($it in $files) {
        $target = Join-Path $local $it.Name
        $needCopy = $true
        if (Test-Path $target) {
            if ((Get-Item $target).Length -gt 0) { $needCopy = $false; $skipped++ }
        }
        if (-not $needCopy) { continue }
        $ok = $false
        for ($try = 0; $try -lt 2; $try++) {
            try { $destNs.CopyHere($it, 4 -bor 16) } catch { }
            for ($w = 0; $w -lt 12; $w++) {
                Start-Sleep -Milliseconds 250
                if (Test-Path $target) {
                    if ((Get-Item $target).Length -gt 0) { $ok = $true; break }
                }
            }
            if ($ok) { break }
        }
        if ($ok) {
            $copied++
            if (($copied % 20) -eq 0) { Log ("  copied " + $copied) }
        }
    }
}

Log ("DONE copied=" + $copied + " skipped=" + $skipped)
$all = Get-ChildItem $ROOT_DEST -Recurse -File -ErrorAction SilentlyContinue
$sum = 0
foreach ($x in $all) { $sum += $x.Length }
Log ("total=" + $all.Count + " sizeMB=" + [math]::Round($sum/1MB,1))

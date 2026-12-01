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
    for ($i = 0; $i -lt 3; $i++) {
        try { $r = @($folder.Items()); if ($r.Count -gt 0) { return $r } } catch { }
        Start-Sleep -Milliseconds 500
    }
    return @()
}

function Open($folder, [string]$name) {
    foreach ($it in (Kids $folder)) {
        if ($it.Name -eq $name) { try { $f = $it.GetFolder; if ($f) { return $f } } catch { } }
    }
    return $null
}

function Get-Item2($folder, [string]$name) {
    foreach ($it in (Kids $folder)) {
        if ($it.Name -eq $name) { return $it }
    }
    return $null
}

$DEST = 'C:\Users\c1135\Desktop\WECHAT\phone_cache'
New-Item -ItemType Directory -Path $DEST -Force | Out-Null

Write-Output "connect phone ..."
$root = Get-PhoneRoot
if (-not $root) { Write-Output "PHONE NOT REACHABLE"; exit 1 }

$mmPkg = Open (Open (Open $root 'Android') 'data') 'com.tencent.mm'
if (-not $mmPkg) { Write-Output "com.tencent.mm NOT accessible"; exit 1 }
Write-Output "OK: com.tencent.mm"

# 目标文件夹列表: cache 整目录 + MicroMsg/<hash>/oneday
$targets = @()

$cacheItem = Get-Item2 $mmPkg 'cache'
if ($cacheItem) { $targets += @{ item = $cacheItem; name = 'cache' } }

$mm = Open $mmPkg 'MicroMsg'
if ($mm) {
    foreach ($it in (Kids $mm)) {
        if ($it.IsFolder -and $it.Name -match '^[0-9a-fA-F]{32}$') {
            $acc = Open $mm $it.Name
            $onedayItem = Get-Item2 $acc 'oneday'
            if ($onedayItem) {
                $targets += @{ item = $onedayItem; name = ('oneday_' + $it.Name.Substring(0,8)) }
            }
        }
    }
}

Write-Output ""
Write-Output ("copy targets: " + $targets.Count)
foreach ($t in $targets) { Write-Output ("  - " + $t.name) }

if ($targets.Count -eq 0) { Write-Output "nothing to copy"; exit 1 }

$destNs = $shell.NameSpace($DEST)
foreach ($t in $targets) {
    $sub = Join-Path $DEST $t.name
    if (Test-Path $sub) { Remove-Item $sub -Recurse -Force -ErrorAction SilentlyContinue }
    Write-Output ""
    Write-Output ("copying " + $t.name + " ...")
    try {
        # 4 = 不显示进度框, 16 = 全部是
        $destNs.CopyHere($t.item, 4 -bor 16)
    } catch {
        Write-Output ("  CopyHere error: " + $_.Exception.Message)
    }
    # 等待复制完成
    $prev = -1
    for ($i = 0; $i -lt 120; $i++) {
        Start-Sleep -Seconds 2
        $p = Join-Path $DEST $t.name
        $n = 0
        $sz = 0
        if (Test-Path $p) {
            $files = Get-ChildItem $p -Recurse -File -ErrorAction SilentlyContinue
            $n = $files.Count
            if ($n -gt 0) { $sz = ($files | Measure-Object Length -Sum).Sum }
        }
        if ($n -eq $prev -and $n -gt 0) {
            Write-Output ("  done: {0} files, {1:N1} MB" -f $n, ($sz/1MB))
            break
        }
        $prev = $n
        if ($i % 5 -eq 0) { Write-Output ("  ... {0} files" -f $n) }
    }
}

Write-Output ""
Write-Output "=== final ==="
$all = Get-ChildItem $DEST -Recurse -File -ErrorAction SilentlyContinue
Write-Output ("total {0} files, {1:N1} MB" -f $all.Count, (($all | Measure-Object Length -Sum).Sum/1MB))

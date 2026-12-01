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

$root = Get-PhoneRoot
if (-not $root) { Write-Output "PHONE NOT REACHABLE"; exit 1 }
$mmPkg = Open (Open (Open $root 'Android') 'data') 'com.tencent.mm'

foreach ($nm in @('cache','files')) {
    Write-Output ""
    Write-Output ("========== com.tencent.mm/" + $nm + " ==========")
    $f = Open $mmPkg $nm
    if (-not $f) { Write-Output "  not found"; continue }
    $k = Kids $f
    Write-Output ("  {0} items:" -f $k.Count)
    foreach ($it in $k) { Write-Output ("    [{0}] {1}" -f $(if($it.IsFolder){'D'}else{'F'}), $it.Name) }
}

# 账号目录里的 oneday / textstatus / image 抽样
Write-Output ""
Write-Output "========== account subfolders sample =========="
$mm = Open $mmPkg 'MicroMsg'
$acc = Open $mm 'ad7937611ca1fba93f553fc1b8831e04'
foreach ($nm in @('oneday','textstatus','image')) {
    $f = Open $acc $nm
    if (-not $f) { Write-Output ("  " + $nm + ": not found"); continue }
    $k = Kids $f
    Write-Output ("  " + $nm + ": {0} items" -f $k.Count)
    foreach ($it in ($k | Select-Object -First 8)) {
        $sz = ''
        try { if (-not $it.IsFolder) { $sz = (" {0:N0}B" -f $it.Size) } } catch {}
        Write-Output ("     [{0}] {1}{2}" -f $(if($it.IsFolder){'D'}else{'F'}), $it.Name, $sz)
    }
}

# 全局搜索: 任何名字含 sns 的文件夹 (在 Android/data/com.tencent.mm 下两层内)
Write-Output ""
Write-Output "========== search 'sns' in com.tencent.mm (depth 2) =========="
$found = 0
foreach ($l1 in (Kids $mmPkg)) {
    if (-not $l1.IsFolder) { continue }
    if ($l1.Name -match 'sns') { Write-Output ("  FOUND: " + $l1.Name); $found++ }
    $f1 = Open $mmPkg $l1.Name
    foreach ($l2 in (Kids $f1)) {
        if ($l2.Name -match 'sns') {
            Write-Output ("  FOUND: " + $l1.Name + "/" + $l2.Name)
            $found++
        }
    }
}
Write-Output ("  total sns-named folders: " + $found)

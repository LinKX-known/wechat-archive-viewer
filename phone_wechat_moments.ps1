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
        try {
            $r = @($folder.Items())
            if ($r.Count -gt 0) { return $r }
        } catch { }
        Start-Sleep -Milliseconds 500
    }
    return @()
}

function Open($folder, [string]$name) {
    if (-not $folder) { return $null }
    foreach ($it in (Kids $folder)) {
        if ($it.Name -eq $name) {
            try {
                $f = $it.GetFolder
                if ($f) { return $f }
            } catch { }
        }
    }
    return $null
}

$root = Get-PhoneRoot
if (-not $root) { Write-Output "PHONE NOT REACHABLE"; exit 1 }

Write-Output "navigating: Android/data/com.tencent.mm ..."
$android = Open $root 'Android'
$data = Open $android 'data'
$mmPkg = Open $data 'com.tencent.mm'
if (-not $mmPkg) { Write-Output "com.tencent.mm not accessible"; exit 1 }
Write-Output "OK: com.tencent.mm opened"
Write-Output ""
Write-Output "=== com.tencent.mm children ==="
foreach ($it in (Kids $mmPkg)) {
    Write-Output ("  [{0}] {1}" -f $(if($it.IsFolder){'D'}else{'F'}), $it.Name)
}

Write-Output ""
Write-Output "navigating: MicroMsg ..."
$mm = Open $mmPkg 'MicroMsg'
if (-not $mm) { Write-Output "MicroMsg NOT found"; exit 1 }
$mmKids = Kids $mm
Write-Output ("OK: MicroMsg has {0} children" -f $mmKids.Count)
Write-Output ""
Write-Output "=== MicroMsg children ==="
foreach ($it in $mmKids) {
    Write-Output ("  [{0}] {1}" -f $(if($it.IsFolder){'D'}else{'F'}), $it.Name)
}

Write-Output ""
Write-Output "=== enter each account (32-hex) folder ==="
foreach ($it in $mmKids) {
    if (-not $it.IsFolder) { continue }
    if ($it.Name -notmatch '^[0-9a-fA-F]{32}$') { continue }
    Write-Output ("ACCOUNT: " + $it.Name)
    $acc = Open $mm $it.Name
    if (-not $acc) { Write-Output "  cannot open"; continue }
    $subs = Kids $acc
    Write-Output ("  children: {0}" -f $subs.Count)
    $hasSns = $false
    foreach ($s in $subs) {
        $mark = ''
        if ($s.Name -match 'sns') { $mark = '  <<< SNS'; $hasSns = $true }
        Write-Output ("    [{0}] {1}{2}" -f $(if($s.IsFolder){'D'}else{'F'}), $s.Name, $mark)
    }
    if ($hasSns) {
        $snsF = Open $acc 'sns'
        if ($snsF) {
            Write-Output ""
            Write-Output "  --- sns contents ---"
            foreach ($x in (Kids $snsF)) {
                $cnt = ''
                if ($x.IsFolder) {
                    try { $c = @($x.GetFolder.Items()).Count; $cnt = " ($c items)" } catch { $cnt = " (?)" }
                }
                Write-Output ("    [{0}] {1}{2}" -f $(if($x.IsFolder){'D'}else{'F'}), $x.Name, $cnt)
            }
        }
    }
}

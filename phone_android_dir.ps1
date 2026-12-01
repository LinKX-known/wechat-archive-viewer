$ErrorActionPreference = 'Continue'
$shell = New-Object -ComObject Shell.Application

function Get-PhoneRoot {
    for ($i = 0; $i -lt 6; $i++) {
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

function Open-Child($folder, [string]$name) {
    foreach ($it in (Kids $folder)) {
        if ($it.Name -eq $name) {
            try { return $it.GetFolder } catch { }
        }
    }
    return $null
}

$root = Get-PhoneRoot
if (-not $root) { Write-Output "phone not reachable"; exit 1 }

Write-Output "=== phone root children ==="
foreach ($it in (Kids $root)) {
    Write-Output ("  [{0}] {1}" -f $(if($it.IsFolder){'D'}else{'F'}), $it.Name)
}

Write-Output ""
Write-Output "=== Android folder children ==="
$android = Open-Child $root 'Android'
if ($android) {
    $k = Kids $android
    Write-Output ("  total {0}:" -f $k.Count)
    foreach ($it in $k) {
        Write-Output ("    [{0}] {1}" -f $(if($it.IsFolder){'D'}else{'F'}), $it.Name)
    }
    Write-Output ""
    Write-Output "=== try Android/data ==="
    $data = Open-Child $android 'data'
    if ($data) {
        $dk = Kids $data
        Write-Output ("  data total {0}:" -f $dk.Count)
        foreach ($it in $dk) { Write-Output ("    [{0}] {1}" -f $(if($it.IsFolder){'D'}else{'F'}), $it.Name) }
    } else {
        Write-Output "  Android/data NOT accessible via MTP (Android 13+ scoped storage)"
    }
} else {
    Write-Output "  Android folder not accessible"
}

Write-Output ""
Write-Output "=== DCIM / Pictures (any wechat media?) ==="
foreach ($nm in @('DCIM','Pictures','Download')) {
    $f = Open-Child $root $nm
    if ($f) {
        $k = Kids $f
        Write-Output ("  {0}: {1} items" -f $nm, $k.Count)
        foreach ($it in ($k | Select-Object -First 12)) { Write-Output ("     " + $it.Name) }
    }
}

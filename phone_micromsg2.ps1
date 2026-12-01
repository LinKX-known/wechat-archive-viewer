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
        Write-Output ("  retry {0} ..." -f ($i+1))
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
        Start-Sleep -Milliseconds 600
    }
    return @()
}

function Descend($folder, [string]$name) {
    # navigate by exact name, re-fetching at each level
    if (-not $folder) { return $null }
    foreach ($it in (Kids $folder)) {
        if ($it.Name -eq $name) {
            try {
                $f = $it.GetFolder
                if ($f) { return @{ item = $it; folder = $f } }
            } catch { }
        }
    }
    return $null
}

Write-Output "connect phone ..."
$root = Get-PhoneRoot
if (-not $root) { Write-Output "FAILED: phone not reachable. Please unlock the phone and set USB mode to File Transfer."; exit 1 }
Write-Output "OK: storage opened"

Write-Output ""
Write-Output "navigate: tencent"
$t = Descend $root 'tencent'
if (-not $t) { Write-Output "FAILED: tencent not found"; exit 1 }
Write-Output ("  tencent items: " + (Kids $t.folder).Count)

Write-Output ""
Write-Output "navigate: tencent/MicroMsg"
$m = Descend $t.folder 'MicroMsg'
if (-not $m) {
    Write-Output "FAILED: MicroMsg not found. Listing tencent:"
    foreach ($it in (Kids $t.folder)) { Write-Output ("   - " + $it.Name) }
    exit 1
}
Write-Output ("  MicroMsg items: " + (Kids $m.folder).Count)

Write-Output ""
Write-Output "=== MicroMsg children ==="
foreach ($it in (Kids $m.folder)) {
    Write-Output ("  [{0}] {1}" -f $(if($it.IsFolder){'D'}else{'F'}), $it.Name)
}

Write-Output ""
Write-Output "=== look for 32-hex account dirs and their sns subfolder ==="
foreach ($it in (Kids $m.folder)) {
    if (-not $it.IsFolder) { continue }
    if ($it.Name -notmatch '^[0-9a-fA-F]{32}$') { continue }
    Write-Output ("account: " + $it.Name)
    $acc = Descend $m.folder $it.Name
    if (-not $acc) { Write-Output "  cannot open"; continue }
    $subs = Kids $acc.folder
    Write-Output ("  children: " + $subs.Count)
    $snsItem = $null
    foreach ($s in $subs) {
        $mark = ''
        if ($s.Name -match 'sns|Sns|moment|Moment') { $mark = '  <<< MOMENTS'; $snsItem = $s }
        Write-Output ("   [{0}] {1}{2}" -f $(if($s.IsFolder){'D'}else{'F'}), $s.Name, $mark)
    }
    if ($snsItem) {
        $sf = $snsItem.GetFolder
        if ($sf) {
            Write-Output ("  --- sns content ---")
            foreach ($x in (Kids $sf)) {
                $n = 0
                try { $n = @($x.GetFolder.Items()).Count } catch { $n = -1 }
                Write-Output ("     [{0}] {1}   (children={2})" -f $(if($x.IsFolder){'D'}else{'F'}), $x.Name, $n)
            }
        }
    }
}

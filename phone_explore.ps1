$ErrorActionPreference = 'Continue'
$shell = New-Object -ComObject Shell.Application

function Get-Root {
    $pc = $shell.NameSpace(17)
    $dev = $pc.Items() | Where-Object { $_.Name -like '*OPPO*' } | Select-Object -First 1
    if (-not $dev) { return $null }
    $devNs = $shell.NameSpace($dev.Path)
    return (@($devNs.Items())[0]).GetFolder
}

function Find-Child($folder, [string]$name) {
    if (-not $folder) { return $null }
    try {
        foreach ($it in $folder.Items()) {
            if ($it.Name -eq $name) { return $it }
        }
    } catch { }
    return $null
}

function List-Children($item, [int]$limit = 40) {
    if (-not $item) { Write-Output "  (null)"; return }
    try {
        $f = $item.GetFolder
        if (-not $f) { Write-Output "  (not a folder)"; return }
        $items = @($f.Items())
        Write-Output ("  total {0} items:" -f $items.Count)
        $items | Select-Object -First $limit | ForEach-Object {
            $sz = ''
            try { if (-not $_.IsFolder) { $sz = " {0:N0}B" -f $_.Size } } catch {}
            Write-Output ("    [{0}] {1}{2}" -f $(if($_.IsFolder){'D'}else{'F'}), $_.Name, $sz)
        }
        if ($items.Count -gt $limit) { Write-Output ("    ... {0} more" -f ($items.Count - $limit)) }
    } catch {
        Write-Output ("  list failed: " + $_.Exception.Message)
    }
}

Write-Output "========== connect phone =========="
$root = Get-Root
if (-not $root) { Write-Output "phone not reachable"; exit 1 }
Write-Output "connected: Internal shared storage"

Write-Output ""
Write-Output "========== 1. Android/data/com.tencent.mm =========="
$android = Find-Child $root 'Android'
if ($android) {
    $data = Find-Child $android 'data'
    if ($data) {
        $wx = Find-Child $data 'com.tencent.mm'
        if ($wx) {
            Write-Output "FOUND com.tencent.mm:"
            List-Children $wx
            $mm = Find-Child $wx 'MicroMsg'
            if ($mm) {
                Write-Output ""
                Write-Output "--- MicroMsg ---"
                List-Children $mm
            }
        } else {
            Write-Output "com.tencent.mm NOT found under Android/data. Listing Android/data:"
            List-Children $data 50
        }
    } else { Write-Output "Android/data not found" }
} else { Write-Output "Android folder not found" }

Write-Output ""
Write-Output "========== 2. tencent (legacy path) =========="
$tencent = Find-Child $root 'tencent'
if ($tencent) {
    List-Children $tencent
    $mm2 = Find-Child $tencent 'MicroMsg'
    if ($mm2) {
        Write-Output ""
        Write-Output "--- tencent/MicroMsg ---"
        List-Children $mm2
    }
} else { Write-Output "no tencent folder" }

Write-Output ""
Write-Output "========== 3. backups =========="
$bk = Find-Child $root 'backups'
if ($bk) { List-Children $bk } else { Write-Output "no backups folder" }

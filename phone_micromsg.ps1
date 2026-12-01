$ErrorActionPreference = 'Continue'
$shell = New-Object -ComObject Shell.Application

function Get-Root {
    $pc = $shell.NameSpace(17)
    $dev = $pc.Items() | Where-Object { $_.Name -like '*OPPO*' } | Select-Object -First 1
    if (-not $dev) { return $null }
    $devNs = $shell.NameSpace($dev.Path)
    return (@($devNs.Items())[0]).GetFolder
}

function Child-Items($folder) {
    if (-not $folder) { return @() }
    try { return @($folder.Items()) } catch { return @() }
}

function Find-ChildFuzzy($folder, [string]$pattern) {
    foreach ($it in (Child-Items $folder)) {
        if ($it.Name -match $pattern) { return $it }
    }
    return $null
}

function Show($item, [int]$limit = 50) {
    if (-not $item) { Write-Output "  (null)"; return }
    try {
        $f = $item.GetFolder
        if (-not $f) { Write-Output "  (not folder)"; return }
        $items = @($f.Items())
        Write-Output ("  total {0}:" -f $items.Count)
        $items | Select-Object -First $limit | ForEach-Object {
            $sz = ''
            try { if (-not $_.IsFolder) { $sz = (" {0:N0}B" -f $_.Size) } } catch {}
            Write-Output ("    [{0}] {1}{2}" -f $(if($_.IsFolder){'D'}else{'F'}), $_.Name, $sz)
        }
        if ($items.Count -gt $limit) { Write-Output ("    ... {0} more" -f ($items.Count - $limit)) }
    } catch { Write-Output ("  fail: " + $_.Exception.Message) }
}

$root = Get-Root
$tencent = Find-ChildFuzzy $root '^tencent$'
$mm = Find-ChildFuzzy $tencent '^MicroMsg$'
Write-Output "========== tencent/MicroMsg =========="
Show $mm 50

Write-Output ""
Write-Output "========== account folders (32 hex) =========="
foreach ($it in (Child-Items $mm)) {
    if ($it.IsFolder -and $it.Name -match '^[0-9a-fA-F]{32}$') {
        Write-Output ""
        Write-Output ("--- account: " + $it.Name + " ---")
        Show $it 60

        # 深入 sns
        $sns = Find-ChildFuzzy $it '^sns$'
        if ($sns) {
            Write-Output "  ### sns folder found!"
            Show $sns 30
            $sub = Child-Items $sns
            if ($sub.Count -gt 0) {
                $first = $sub[0]
                Write-Output ("  --- sns/" + $first.Name + " ---")
                Show $first 30
            }
        } else {
            Write-Output "  (no sns folder)"
        }
    }
}

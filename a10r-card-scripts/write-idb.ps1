param([int]$DiskNumber = 2)
$ErrorActionPreference = 'Stop'
$idbPath = Join-Path $PSScriptRoot 'MiniLoaderAll.bin'
if (-not (Test-Path $idbPath)) { throw "IDB not found: $idbPath" }

$disk = Get-Disk -Number $DiskNumber
Write-Host "Target disk ${DiskNumber}: $($disk.FriendlyName)  $([math]::Round($disk.Size/1GB,2)) GB"
if ($disk.FriendlyName -notmatch 'Micro SD') { throw "ABORT: disk $DiskNumber is '$($disk.FriendlyName)', expected the Micro SD reader." }
if ($disk.Size -lt 40GB -or $disk.Size -gt 80GB) { throw "ABORT: unexpected size $($disk.Size)" }

Write-Host ""
Write-Host "This will ERASE the card's partition table (the card is blank, nothing to lose)." -ForegroundColor Yellow
Write-Host "It then writes 471 KB of Rockchip IDB at sector 64 (offset 32768)." -ForegroundColor Yellow
$ans = Read-Host "Type YES to continue"
if ($ans -ne 'YES') { Write-Host "Cancelled."; exit 1 }

# take disk offline so Windows releases the volume
try { Set-Disk -Number $DiskNumber -IsOffline $true -ErrorAction Stop } catch { Write-Host "warn: could not set offline: $($_.Exception.Message)" }

$bytes = [IO.File]::ReadAllBytes($idbPath)
$pad = (4096 - ($bytes.Length % 4096)) % 4096
if ($pad -gt 0) { $bytes = $bytes + (New-Object byte[] $pad) }
$offset = 64 * 512

$dev = "\\.\PhysicalDrive$DiskNumber"
try {
    $fs = [IO.File]::Open($dev, [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
    try {
        $fs.Seek($offset, [IO.SeekOrigin]::Begin) | Out-Null
        $fs.Write($bytes, 0, $bytes.Length)
        $fs.Flush()
    } finally { $fs.Close() }

    $fs = [IO.File]::Open($dev, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::ReadWrite)
    try {
        $fs.Seek($offset, [IO.SeekOrigin]::Begin) | Out-Null
        $buf = New-Object byte[] $bytes.Length
        $read = 0
        while ($read -lt $buf.Length) {
            $n = $fs.Read($buf, $read, $buf.Length - $read)
            if ($n -le 0) { break }
            $read += $n
        }
    } finally { $fs.Close() }
} finally {
    try { Set-Disk -Number $DiskNumber -IsOffline $false -ErrorAction Stop } catch { Write-Host "warn: could not set online" }
}

$sha = [Security.Cryptography.SHA256]::Create()
$h1 = [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','')
$h2 = [BitConverter]::ToString($sha.ComputeHash($buf)).Replace('-','')
Write-Host ""
Write-Host "first 4 bytes : $([System.Text.Encoding]::ASCII.GetString($buf,0,4))"
Write-Host "readback sha256: $h2"
Write-Host "expected sha256: $h1"
if ($h1 -eq $h2) { Write-Host "OK - IDB written and verified. Safe to test in tablet." -ForegroundColor Green }
else { Write-Host "MISMATCH - do NOT boot the card" -ForegroundColor Red }
Write-Host ""
Read-Host "Press Enter to close"

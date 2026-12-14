$ErrorActionPreference = 'Stop'
Write-Host "=== A10R SD boot card writer ===" -ForegroundColor Cyan
$d = Get-Disk -Number 2 -ErrorAction SilentlyContinue
if (-not $d) { Write-Host "Disk 2 not found. Plug the card reader." -ForegroundColor Red; Read-Host; exit 1 }
Write-Host ("Target: disk 2 = " + $d.FriendlyName + "  " + [math]::Round($d.Size/1GB,2) + " GB")
if ($d.FriendlyName -notmatch 'Micro SD') {
    Write-Host "ABORT: disk 2 is not the Micro SD reader." -ForegroundColor Red
    Read-Host; exit 1
}
Write-Host ""
Write-Host "This will ERASE the card and write:" -ForegroundColor Yellow
Write-Host "  GPT (6 partitions) + IDB + uboot + misc + patched boot + recovery + rootfs 11.5GiB"
Write-Host "Takes about 6-10 minutes. Do not unplug."
$ans = Read-Host "Type YES to start"
if ($ans -ne 'YES') { Write-Host "Cancelled."; Read-Host; exit 1 }

Write-Host "cleaning partition table ..."
diskpart /s D:\A10R-card\clean.txt
if ($LASTEXITCODE -ne 0) { Write-Host "diskpart failed" -ForegroundColor Red; Read-Host; exit 1 }

$py = 'C:\Users\YeLing\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py D:\A10R-card\write-card.py 2
Write-Host ""
Write-Host "finished. Remove the card and insert it into the tablet." -ForegroundColor Green
Read-Host "Press Enter to close"

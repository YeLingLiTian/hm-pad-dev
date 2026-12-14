$ErrorActionPreference = 'Stop'
$log = 'D:\A10R-card\write.log'
function Say($m) { $t = (Get-Date -Format 'HH:mm:ss'); "$t $m" | Tee-Object -FilePath $log -Append }
'' | Set-Content $log
Say "=== start ==="
$d = Get-Disk -Number 2 -ErrorAction SilentlyContinue
if (-not $d) { Say "ERROR disk 2 not found"; exit 1 }
Say ("target: " + $d.FriendlyName + " " + [math]::Round($d.Size/1GB,2) + " GB")
if ($d.FriendlyName -notmatch 'Micro SD') { Say "ERROR not the SD reader"; exit 1 }

Say "cleaning partition table ..."
diskpart /s D:\A10R-card\clean.txt | Out-Null
Say ("diskpart exit " + $LASTEXITCODE)
if ($LASTEXITCODE -ne 0) { Say "ERROR diskpart failed"; exit 1 }

$py = 'C:\Users\YeLing\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
Say "running writer ..."
& $py D:\A10R-card\write-card.py 2 2>&1 | Tee-Object -FilePath $log -Append
Say ("writer exit " + $LASTEXITCODE)
Say "=== end ==="

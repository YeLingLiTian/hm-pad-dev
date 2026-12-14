param([string]$Cmd, [int]$WaitMs = 1500)
$p = New-Object System.IO.Ports.SerialPort "COM3",115200,"None",8,"One"
$p.DtrEnable = $true
$p.ReadTimeout = 500
try {
  $p.Open()
  Start-Sleep -Milliseconds 200
  $p.ReadExisting() | Out-Null
  $p.Write($Cmd + "`r")
  Start-Sleep -Milliseconds $WaitMs
  $buf = ""
  $deadline = (Get-Date).AddMilliseconds($WaitMs + 2500)
  while ((Get-Date) -lt $deadline) {
    try { $buf += $p.ReadExisting() } catch {}
    Start-Sleep -Milliseconds 150
  }
  $buf
  $p.Close()
} catch { "ERROR: " + $_.Exception.Message }

param([string]$Cmd)
$o = "C:\Users\YeLing\AppData\Local\Temp\h.txt"
$e = "C:\Users\YeLing\AppData\Local\Temp\h.err"
$p = Start-Process -FilePath C:\hdc\hdc.exe -ArgumentList @("shell", $Cmd) -RedirectStandardOutput $o -RedirectStandardError $e -NoNewWindow -PassThru
if (-not $p.WaitForExit(60000)) { $p.Kill(); "TIMEOUT" }
$out = Get-Content $o -ErrorAction SilentlyContinue
$err = Get-Content $e -ErrorAction SilentlyContinue
if ($out) { $out }
if ($err) { "ERR: " + ($err -join " ") }

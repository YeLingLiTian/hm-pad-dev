$cmd = $env:A10R_CMD
if ($null -eq $cmd) { $cmd = "" }
$port = if ($env:A10R_PORT) { $env:A10R_PORT } else { "COM3" }
$idle = if ($env:A10R_IDLE) { [int]$env:A10R_IDLE } else { 2000 }
$max = if ($env:A10R_MAX) { [int]$env:A10R_MAX } else { 20000 }

$sp = New-Object System.IO.Ports.SerialPort $port, 115200, 'None', 8, 'One'
$sp.ReadTimeout = 200
$sp.WriteTimeout = 2000
try {
    $sp.Open()
} catch {
    Write-Output "OPEN_FAIL: $($_.Exception.Message)"
    exit 1
}
Start-Sleep -Milliseconds 200
$sp.DiscardInBuffer()

$sb = New-Object System.Text.StringBuilder
$sp.Write($cmd + "`r")

$sw = [System.Diagnostics.Stopwatch]::StartNew()
$last = $sw.ElapsedMilliseconds
while ($sw.ElapsedMilliseconds -lt $max) {
    $chunk = $sp.ReadExisting()
    if ($chunk.Length -gt 0) {
        [void]$sb.Append($chunk)
        $last = $sw.ElapsedMilliseconds
    } else {
        Start-Sleep -Milliseconds 100
    }
    if (($sw.ElapsedMilliseconds - $last) -gt $idle -and $sb.Length -gt 0) { break }
}
$sp.Close()
$sb.ToString()

$out = 'D:\AIbrower\MediaEyeBrowser\_dev\ev.txt'
$lines = @()
$procs = Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue
$lines += 'proc count: ' + (($procs | Measure-Object).Count)
$e = Get-WinEvent -FilterHashtable @{LogName='Application'; Id=1000} -MaxEvents 6 -ErrorAction SilentlyContinue |
     Where-Object { $_.Message -like '*MediaEyeBrowser*' } | Select-Object -First 1
if ($e) {
  $lines += 'crash time: ' + $e.TimeCreated.ToString()
  $lines += ($e.Message -split "`n" | Select-Object -First 8)
} else { $lines += 'no crash events' }
[IO.File]::WriteAllLines($out, $lines, [Text.UTF8Encoding]::new($false))

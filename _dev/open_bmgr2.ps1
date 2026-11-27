$p = Get-Process chrome | Where-Object { $_.MainWindowTitle -ne "" } | Select-Object -First 1
$w = New-Object -ComObject WScript.Shell
$null = $w.AppActivate($p.Id)
Start-Sleep -Milliseconds 900
$w.SendKeys("^l")
Start-Sleep -Milliseconds 500
$w.SendKeys("chrome://bookmarks/")
Start-Sleep -Milliseconds 500
$w.SendKeys("{ENTER}")
Start-Sleep -Seconds 5
Write-Output ("title=" + (Get-Process -Id $p.Id).MainWindowTitle)

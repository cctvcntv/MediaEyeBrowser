Add-Type -AssemblyName System.Windows.Forms
$p = Get-Process chrome | Where-Object { $_.MainWindowTitle -ne "" } | Select-Object -First 1
if ($p) {
  [Microsoft.VisualBasic.Interaction]::AppActivate($p.Id)
  Start-Sleep -Milliseconds 800
  [System.Windows.Forms.SendKeys]::SendWait("^l")
  Start-Sleep -Milliseconds 400
  [System.Windows.Forms.SendKeys]::SendWait("chrome://bookmarks/")
  Start-Sleep -Milliseconds 400
  [System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
  Start-Sleep -Seconds 4
  Write-Output ("navigated: " + $p.MainWindowTitle)
}

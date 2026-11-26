# get latest MediaEyeBrowser crash event
powershell -NoProfile -Command "$ev = Get-WinEvent -FilterHashtable @{LogName='Application'; Id=1000} -MaxEvents 8 -ErrorAction SilentlyContinue | Where-Object { $_.Message -like '*MediaEyeBrowser*' } | Select-Object -First 1; if ($ev) { $ev.TimeCreated.ToString('HH:mm:ss'); ($ev.Message -split \"`n\") | Select-Object -First 8 } else { 'no crash events' }"

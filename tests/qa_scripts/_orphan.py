import subprocess
ps = ('Get-CimInstance Win32_Process -Filter "Name=\'msedgewebview2.exe\'" | '
      'Where-Object { $_.CommandLine -notmatch \'--type=\' } | '
      'Select-Object ProcessId,ParentProcessId,CreationDate | Format-Table -AutoSize')
r = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True, timeout=30)
print(r.stdout)
# 查 MediaEyeBrowser 进程 id
r2 = subprocess.run(['powershell', '-NoProfile', '-Command',
    'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Select-Object Id | Format-Table -AutoSize'],
    capture_output=True, text=True, timeout=30)
print('MediaEyeBrowser:', r2.stdout.strip())

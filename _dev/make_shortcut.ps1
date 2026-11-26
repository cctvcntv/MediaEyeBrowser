# 更新桌面快捷方式：舆情AI安全浏览器 -> 安全浏览器（并指向新图标）
$exe = 'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'
$work = 'D:\AIbrower\MediaEyeBrowser'
$desktop = [Environment]::GetFolderPath('Desktop')

$new = Join-Path $desktop '安全浏览器.lnk'
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut($new)
$lnk.TargetPath = $exe
$lnk.WorkingDirectory = $work
$lnk.IconLocation = "$exe,0"
$lnk.Description = '安全浏览器（舆情AI）'
$lnk.Save()
Write-Output "created: $new"

# 删除旧快捷方式（桌面 + 开始菜单）
$old = Join-Path $desktop '舆情AI安全浏览器.lnk'
if (Test-Path $old) { Remove-Item $old -Force; Write-Output "removed: $old" }
$sm = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs"
Get-ChildItem -Path $sm -Filter '*安全浏览器*.lnk' -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
    if ($_.Name -like '舆情AI*') {
        $s2 = $ws.CreateShortcut((Join-Path $sm ('安全浏览器.lnk')))
        $s2.TargetPath = $exe; $s2.WorkingDirectory = $work; $s2.IconLocation = "$exe,0"; $s2.Save()
        Remove-Item $_.FullName -Force
        Write-Output "startmenu updated: $($_.FullName) -> $sm\安全浏览器.lnk"
    }
}

# 读回校验
$chk = $ws.CreateShortcut($new)
Write-Output ("verify: name={0} target={1} icon={2} workdir={3}" -f (Split-Path $new -Leaf), $chk.TargetPath, $chk.IconLocation, $chk.WorkingDirectory)
Write-Output '--- 桌面上的相关快捷方式 ---'
Get-ChildItem $desktop -Filter '*.lnk' | Where-Object { $_.Name -like '*安全浏览器*' -or $_.Name -like '*舆情*' } | Select-Object Name, LastWriteTime | Format-Table -AutoSize

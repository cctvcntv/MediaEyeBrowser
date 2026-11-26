# 激活 MediaEyeBrowser 窗口后截屏（AppActivate 比 SetForegroundWindow 可靠）
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Win32 {
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int cmd);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
}
"@
$p = Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $p) { Write-Output "NO_PROCESS"; exit 1 }
# 激活（AppActivate 通过标题）
$ws = New-Object -ComObject WScript.Shell
$null = $ws.AppActivate("MediaEye 全网媒体智能监测")
Start-Sleep -Milliseconds 600
[Win32]::ShowWindow($p.MainWindowHandle, 9) | Out-Null
[Win32]::SetWindowPos($p.MainWindowHandle, [IntPtr]::Zero, 20, 20, 0, 0, 0x0001 -bor 0x0004) | Out-Null  # SWP_NOSIZE|SHOWWINDOW
Start-Sleep -Milliseconds 700
$rect = New-Object Win32+RECT
[Win32]::GetWindowRect($p.MainWindowHandle, [ref]$rect) | Out-Null
$w = $rect.Right - $rect.Left; $h = $rect.Bottom - $rect.Top
Write-Output "WINDOW: ${w}x${h} at ($($rect.Left),$($rect.Top))"
$bmp = New-Object System.Drawing.Bitmap($w, $h)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($rect.Left, $rect.Top, 0, 0, (New-Object System.Drawing.Size($w, $h)))
$bmp.Save("D:\AIbrower\MediaEyeBrowser\window_check.png", [System.Drawing.Imaging.ImageFormat]::Png)
Write-Output "SAVED"

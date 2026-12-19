$ErrorActionPreference = "Stop"
$env:PYTHONIOENCODING = "utf-8"; [Console]::OutputEncoding = [Text.Encoding]::UTF8
$base = (Get-ChildItem C:\ -Directory | Where-Object { Test-Path "$($_.FullName)\AXIS\AXIS.exe" })[0].FullName + "\AXIS"
New-Item -ItemType Directory out -Force | Out-Null
# 1) المكونات: python الوحيد في الحزمة هو pythonw، فنكتب النتيجة في ملف
$p = Start-Process "$base\python\pythonw.exe" -ArgumentList "`"$PWD\test\smoke.py`" `"$PWD\out`" `"$base`"" -PassThru -Wait
Get-Content out\smoke.txt -Encoding UTF8
$code = $p.ExitCode
# 2) التطبيق نفسه من AXIS.exe
Start-Process "$base\AXIS.exe"
Start-Sleep 12
$w = Get-Process pythonw -ErrorAction SilentlyContinue | Where-Object MainWindowTitle -eq "AXIS"
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b = [Windows.Forms.Screen]::PrimaryScreen.Bounds
$i = New-Object Drawing.Bitmap $b.Width, $b.Height
[Drawing.Graphics]::FromImage($i).CopyFromScreen(0, 0, 0, 0, $i.Size)
$i.Save("$PWD\out\app.png")
if (Test-Path "$env:APPDATA\AXIS\error.txt") { Get-Content "$env:APPDATA\AXIS\error.txt" -Encoding UTF8; $code = 1 }
if ($w) { "AXIS.exe window: OK" } else { "AXIS.exe window: MISSING"; Get-Process | Where-Object MainWindowTitle | Select-Object Name, MainWindowTitle; $code = 1 }
exit $code

#requires -version 5.1
<#
  register_protocol.ps1 — 注册 media:// 自定义协议到当前用户（HKCU，无需管理员）。
  注册后 HTML 里的 media:// 链接会调起 media_open.ps1，用资源管理器定位影片。
  用法：
    .\register_protocol.ps1 -Handler C:\path\to\media_open.ps1
#>
param(
  [Parameter(Mandatory=$true)][string]$Handler
)
if (-not (Test-Path -LiteralPath $Handler)) { throw "找不到处理器: $Handler" }
$base = 'HKCU:\Software\Classes\media'
New-Item -Path $base -Force | Out-Null
New-Item -Path "$base\shell\open\command" -Force | Out-Null
Set-ItemProperty -Path $base -Name '(Default)' -Value 'URL:Media'
Set-ItemProperty -Path $base -Name 'URL Protocol' -Value ''
$cmd = 'powershell.exe -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $Handler + '" "%1"'
Set-ItemProperty -Path "$base\shell\open\command" -Name '(Default)' -Value $cmd
Write-Output '已注册 media:// 协议：'
Write-Output ('  ' + $cmd)
Write-Output '注销：reg delete HKCU\Software\Classes\media /f'

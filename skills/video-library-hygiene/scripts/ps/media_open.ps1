# media_open.ps1 — media:// 自定义协议处理器
# 由注册表 HKCU\Software\Classes\media\shell\open\command 调用，%1 传入形如：
#   media://F:/Video%20Series/%E7%94%B5%E5%BD%B1/...
# 浏览器已 URL 编码；文件用 explorer /select 定位并选中，文件夹直接打开。
# 注册命令（当前用户，无需管理员）：
#   New-Item -Path 'HKCU:\Software\Classes\media' -Force | Out-Null
#   New-Item -Path 'HKCU:\Software\Classes\media\shell\open\command' -Force | Out-Null
#   Set-ItemProperty -Path 'HKCU:\Software\Classes\media' -Name '(Default)' -Value 'URL:Media'
#   Set-ItemProperty -Path 'HKCU:\Software\Classes\media' -Name 'URL Protocol' -Value ''
#   $cmd = 'powershell.exe -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\...\media_open.ps1" "%1"'
#   Set-ItemProperty -Path 'HKCU:\Software\Classes\media\shell\open\command' -Name '(Default)' -Value $cmd
param([string]$url)
if (-not $url) { exit }
$path = $url -replace '^media://',''
$path = [System.Uri]::UnescapeDataString($path)
$path = $path -replace '/','\'
if (Test-Path -LiteralPath $path) {
  $item = Get-Item -LiteralPath $path
  if ($item.PSIsContainer) {
    Start-Process -FilePath 'explorer.exe' -ArgumentList $path
  } else {
    $arg = '/select,"' + $path + '"'
    Start-Process -FilePath 'explorer.exe' -ArgumentList $arg
  }
} else {
  Add-Type -AssemblyName System.Windows.Forms
  [System.Windows.Forms.MessageBox]::Show("路径不存在:`n$path", '媒体目录', 'OK', 'Warning') | Out-Null
}

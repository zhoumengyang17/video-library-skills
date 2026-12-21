#requires -version 5.1
<#
  delete_empty_folders.ps1 — 找出（并删除）不含任何视频文件的一级文件夹。
  空壳通常只剩 nfo/字幕/图片/ad.png。默认 dry-run 列清单，加 -Apply 才删。
  用法：
    .\delete_empty_folders.ps1 -Root 'D:\VideoLibrary\迪士尼'
    .\delete_empty_folders.ps1 -Root 'D:\VideoLibrary\迪士尼' -Apply
#>
param(
  [Parameter(Mandatory=$true)][string]$Root,
  [switch]$Apply
)
$videoExt = @('.mkv','.mp4','.avi','.mov','.wmv','.flv','.ts','.m4v','.mpg','.mpeg','.rmvb','.rm','.webm','.m2ts','.iso','.vob')

# 全库视频集合（一次枚举）
$vids = Get-ChildItem -LiteralPath $Root -Recurse -File -ErrorAction SilentlyContinue |
  Where-Object { $videoExt -contains $_.Extension.ToLower() }

$empty = foreach ($d in Get-ChildItem -LiteralPath $Root -Directory -ErrorAction SilentlyContinue) {
  $has = $vids | Where-Object { $_.DirectoryName -like ($d.FullName + '*') }
  if (-not $has) {
    $left = Get-ChildItem -LiteralPath $d.FullName -Recurse -File -ErrorAction SilentlyContinue
    [PSCustomObject]@{
      folder = $d.FullName
      leftFiles = $left.Count
      kinds = (($left | Group-Object Extension | ForEach-Object { $_.Name }) -join ',')
    }
  }
}

Write-Output ('一级文件夹总数 {0}，无视频 {1} 个' -f (Get-ChildItem -LiteralPath $Root -Directory).Count, $empty.Count)
$empty | ForEach-Object { Write-Output ('  空壳: ' + (Split-Path $_.folder -Leaf) + '  余留 ' + $_.leftFiles + ' 件 [' + $_.kinds + ']') }

if ($Apply) {
  $n=0
  foreach ($e in $empty) {
    if (Test-Path -LiteralPath $e.folder) {
      Remove-Item -LiteralPath $e.folder -Recurse -Force
      $n++
    }
  }
  Write-Output ('已删除 ' + $n + ' 个空壳文件夹（系统删除确认弹窗为准）')
} else {
  Write-Output 'DRY-RUN：核对清单无误后加 -Apply 执行。'
}

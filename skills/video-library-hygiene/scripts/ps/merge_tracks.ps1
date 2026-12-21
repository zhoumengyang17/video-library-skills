#requires -version 5.1
<#
  merge_tracks.ps1 — 以 Base（视频最优版）为基底，无损并入 Donor（另一版本）独有的音轨/字幕。
  全程 mkvmerge 流复制，不重编码。单部串行，机械盘不要并发。
  用法：
    .\merge_tracks.ps1 -Base B.mkv -Donor A.mkv -Out D:\out\merged.mkv
  可选：
    -KeepAudio 1,2,3   只并入 Donor 的 1/2/3 号音轨（0 基，mkvmerge -J 查轨号）
    -KeepSubs  0,1,2   只并入 Donor 的 0/1/2 号字幕轨
  合并后必须跑验证链（见 references/version-comparison-and-mux.md 第 6 节）。
#>
param(
  [Parameter(Mandatory=$true)][string]$Base,
  [Parameter(Mandatory=$true)][string]$Donor,
  [Parameter(Mandatory=$true)][string]$Out,
  [int[]]$KeepAudio,
  [int[]]$KeepSubs
)
$mkv = $env:MKVMERGE_PATH
if ($mkv -and -not (Test-Path -LiteralPath $mkv)) { $mkv = $null }
if (-not $mkv) {
  $found = Get-Command mkvmerge.exe -ErrorAction SilentlyContinue
  if ($found) { $mkv = $found.Source }
}
if (-not $mkv) {
  $cands = @(
    (Join-Path $env:ProgramFiles 'MKVToolNix\mkvmerge.exe'),
    (Join-Path ${env:ProgramFiles(x86)} 'MKVToolNix\mkvmerge.exe')
  )
  foreach ($c in $cands) { if ($c -and (Test-Path -LiteralPath $c)) { $mkv = $c; break } }
}
if (-not $mkv) { throw '找不到 mkvmerge.exe，请安装 MKVToolNix、加入 PATH 或设置 MKVMERGE_PATH' }

# 用 mkvmerge -J 取 Donor 的轨道清单，按编号筛选
$ji = & $mkv -J $Donor | ConvertFrom-Json
$audioIds = @($ji.tracks | Where-Object { $_.type -eq 'audio' } | ForEach-Object { $_.id })
$subIds   = @($ji.tracks | Where-Object { $_.type -eq 'subtitles' } | ForEach-Object { $_.id })
if ($KeepAudio) { $audioIds = $audioIds | Where-Object { $KeepAudio -contains $_ } }
if ($KeepSubs)  { $subIds   = $subIds   | Where-Object { $KeepSubs -contains $_ } }

# 对 Donor 输入：不要视频、不要章节、不要附件；只挑选定的音轨/字幕
$argList = @('-o', $Out, '--title', '', $Base)
$argList += @('--no-video', '--no-chapters', '--no-attachments', '--no-buttons',
              '--audio-tracks', ($audioIds -join ','),
              '--subtitle-tracks', ($subIds -join ','),
              $Donor)

Write-Output ('基底: ' + $Base)
Write-Output ('来源: ' + $Donor + '  并入音轨 [' + ($audioIds -join ',') + '] 字幕 [' + ($subIds -join ',') + ']')
Write-Output ('输出: ' + $Out)
# 必须用调用运算符 + 参数数组；Start-Process 对含空格/中文/& 的参数转义有缺陷
& $mkv @argList
$rc = $LASTEXITCODE
if ($rc -ne 0) { Write-Output ('mkvmerge 失败，退出码 ' + $rc); exit $rc }

# 验证：轨数与时长
$pj = & $mkv -J $Out | ConvertFrom-Json
$bv = (& $mkv -J $Base | ConvertFrom-Json).tracks
Write-Output ('输出轨数: ' + $pj.tracks.Count + '（基底 ' + $bv.Count + ' + 新增 ' + ($audioIds.Count + $subIds.Count) + '）')
Write-Output '提示：再跑 ffprobe 整文件 demux 验证（-c copy -f null -），过滤 dts 后错误应为 0。'

#requires -version 5.1
<#
  normalize_names.ps1 — 批量剥离文件名/文件夹名里的 release 技术段，规范成 "中文名.English.Name.年份"。
  只改名字不动内容。默认 dry-run 预览，加 -Apply 才执行。
  用法：
    .\normalize_names.ps1 -Root 'D:\VideoLibrary\迪士尼'                # 预览
    .\normalize_names.ps1 -Root 'D:\VideoLibrary\迪士尼' -Apply          # 执行（先文件后文件夹）
  规则与坑见 references/naming-normalization.md：
    坑1 续集编号裸数字保留（Toy.Story.2 / Cars.3）；裸数字仅作 DD5.1 伴随位消费。
    坑2 字幕语言变体(chs/cht/eng)保留并区分多语言；视频文件里语言标记当技术段删。
    坑3 DD5.1 切出的数字 1 预先合并回音轨 token。
#>
param(
  [Parameter(Mandatory=$true)][string]$Root,
  [switch]$Apply,
  [switch]$IncludeFolders
)
$videoExt = @('.mkv','.mp4','.avi','.mov','.wmv','.flv','.ts','.m4v','.mpg','.mpeg','.rmvb','.rm','.webm','.m2ts','.iso','.vob')
$subExt   = @('.srt','.ass','.ssa','.vtt','.sub','.sup','.idx')
$skipExt  = @('.jpg','.jpeg','.png','.gif','.bmp','.nfo')   # 图片/nfo 不动

$res = '480p|720p|1080p|2160p|4k|uhd|8k|2160p4k'
$bit = '8-?bit|10-?bit|12-?bit'
$src = 'blurayremux|bluray|bdremux|bdrip|dvdrip|hdtv|hdrip|web-?dl|webdl|webrip|web|itunes|amzn|hmax|remux'
$codec = 'x264|x265|h264|h265|hevc|avc|v1|v2'
$audio = 'dts-?hd|dts|truehd|true-?hd|atmos|eac3|e-?ac3|ac3|ddp?5|dd2|aac|flac|lpcm|5\.1|7\.1'
$multi = 'n\.audio|naudio|multi'
$group = 'mnhd-frds|rarbg|x264-abm|abm|cmct|btdx8|yify|chs-eng|eng-bt4k|repack?|proper|fl|short|extras|3d|half-sbs|完整版|合集'
$tech = '^(' + $res + '|' + $bit + '|' + $src + '|' + $codec + '|' + $audio + '|' + $multi + '|' + $group + ')$'
# 强技术段（不含发布组）：字幕文件以它为硬切点；发布组单独识别，紧跟语言变体时保留
$strong = '^(' + $res + '|' + $bit + '|' + $src + '|' + $codec + '|' + $audio + '|' + $multi + ')$'
$groupRe = '^(' + $group + ')$'
$lang = '^(chs|cht|eng|english|gb|big5|zh-cn|zh-tw)$'
$yearRe = '^(19\d{2}|20[0-3]\d)$'

function New-Name($oldName, $isSub) {
  $ext = [System.IO.Path]::GetExtension($oldName)
  $stem = [System.IO.Path]::GetFileNameWithoutExtension($oldName)
  $tokens = $stem -split '\.'

  # 坑3：合并 DD5 + 1 / 1(1) 为一个音轨 token
  $merged = New-Object System.Collections.Generic.List[string]
  for ($i=0; $i -lt $tokens.Count; $i++) {
    if ($tokens[$i] -match '^ddp?5$' -and ($i+1) -lt $tokens.Count -and $tokens[$i+1] -match '^1(\(1\))?$') {
      $merged.Add($tokens[$i] + '.1'); $i++
    } else { $merged.Add($tokens[$i]) }
  }
  $tokens = $merged

  # 定位硬切点：视频用全部技术词（含发布组）；字幕只用强技术段（发布组按变体来源处理）
  $cutPattern = if ($isSub) { $strong } else { $tech }
  $cut = -1
  for ($i=0; $i -lt $tokens.Count; $i++) {
    if ($tokens[$i].ToLower() -match $cutPattern) { $cut = $i; break }
  }
  $end = if ($cut -ge 0) { $cut } else { $tokens.Count }
  $head = New-Object System.Collections.Generic.List[string]
  $variant = ''
  $langIdx = -1
  # 切点之前：保留片名与年份；字幕的语言变体抽出；字幕的发布组 token 跳过（稍后作为变体来源）
  for ($i=0; $i -lt $end; $i++) {
    $t = $tokens[$i]
    if ($t.ToLower() -match $yearRe) { $head.Add($t); continue }
    if ($isSub -and $t -match $lang) { if ($langIdx -lt 0) { $langIdx = $i; $variant = $t }; continue }
    if ($isSub -and $t.ToLower() -match $groupRe) { continue }
    # 坑1：其余裸数字（续集编号）等一律保留
    $head.Add($t)
  }
  # 语言变体后若紧跟发布组（如 Cht.YIFY），作为变体后缀保留，避免多语言重名
  if ($isSub -and $langIdx -ge 0 -and ($langIdx+1) -lt $tokens.Count -and $tokens[$langIdx+1].ToLower() -match $groupRe) {
    $variant += '.' + $tokens[$langIdx+1]
  }
  # 坑2：语言变体常出现在技术段之后（...x265.Chs），在切点之后继续找
  if ($isSub -and -not $variant -and $cut -ge 0) {
    for ($i=$cut+1; $i -lt $tokens.Count; $i++) {
      if ($tokens[$i] -match $lang) {
        $variant = $tokens[$i]
        if (($i+1) -lt $tokens.Count -and $tokens[$i+1].ToLower() -match $groupRe) {
          $variant += '.' + $tokens[$i+1]
        }
        break
      }
    }
  }
  $new = ($head -join '.')
  if ($variant) { $new = $new + '.' + $variant }
  if (-not $new) { return $null }
  return $new + $ext
}

$targets = Get-ChildItem -LiteralPath $Root -Recurse -File -ErrorAction SilentlyContinue |
  Where-Object { ($videoExt + $subExt) -contains $_.Extension.ToLower() -and $skipExt -notcontains $_.Extension.ToLower() }

$plan = foreach ($f in $targets) {
  $isSub = $subExt -contains $f.Extension.ToLower()
  $nn = New-Name $f.Name $isSub
  if ($null -eq $nn) { [PSCustomObject]@{old=$f.FullName;new=$null;status='EMPTY'} ; continue }
  $newPath = Join-Path $f.DirectoryName $nn
  if ($newPath -eq $f.FullName) { [PSCustomObject]@{old=$f.FullName;new=$newPath;status='SAME'}; continue }
  if (Test-Path -LiteralPath $newPath) { [PSCustomObject]@{old=$f.FullName;new=$newPath;status='TARGET_EXISTS'}; continue }
  [PSCustomObject]@{old=$f.FullName;new=$newPath;status='PENDING'}
}

$pending = $plan | Where-Object status -eq 'PENDING'
Write-Output ('文件总数 {0}，待改名 {1}，无需改 {2}，目标冲突 {3}' -f $plan.Count, $pending.Count,
  ($plan | Where-Object status -eq 'SAME').Count, ($plan | Where-Object status -eq 'TARGET_EXISTS').Count)
$plan | Where-Object status -ne 'SAME' | Select-Object -First 40 | ForEach-Object {
  Write-Output ('  [{0}] {1} -> {2}' -f $_.status, (Split-Path $_.old -Leaf), (Split-Path $_.new -Leaf))
}
if ($Apply) {
  $n=0
  foreach ($r in $pending) {
    try { Rename-Item -LiteralPath $r.old -NewName (Split-Path $r.new -Leaf); $r.status='RENAMED'; $n++ }
    catch { $r.status='FAIL: '+$_.Exception.Message }
  }
  Write-Output ('已改名 ' + $n + ' 个文件')
  # 文件夹改名：从深到浅，对每个含视频的文件夹用同一 head 规则（不带变体）
  if ($IncludeFolders) {
    $dirs = Get-ChildItem -LiteralPath $Root -Recurse -Directory -ErrorAction SilentlyContinue | Sort-Object FullName -Descending
    foreach ($d in $dirs) {
      $hasVid = Get-ChildItem -LiteralPath $d.FullName -File -ErrorAction SilentlyContinue |
        Where-Object { $videoExt -contains $_.Extension.ToLower() }
      if (-not $hasVid) { continue }
      $nn = New-Name ($d.Name + '.mkv') $false
      if ($nn) { $nn = $nn -replace '\.mkv$','' }
      if ($nn -and $nn -ne $d.Name) {
        $np = Join-Path $d.Parent.FullName $nn
        if (-not (Test-Path -LiteralPath $np)) {
          Rename-Item -LiteralPath $d.FullName -NewName $nn
          Write-Output ('  文件夹: ' + $d.Name + ' -> ' + $nn)
        }
      }
    }
  }
} else {
  Write-Output 'DRY-RUN：确认无误后加 -Apply 执行；同时改文件夹名加 -IncludeFolders。'
}

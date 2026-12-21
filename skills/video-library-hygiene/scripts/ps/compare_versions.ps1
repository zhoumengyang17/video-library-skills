#requires -version 5.1
<#
  compare_versions.ps1 — 同片两个版本逐维度对比（分辨率/码率/帧数/时长/HDR/音轨/字幕）
  用法：
    .\compare_versions.ps1 A.mkv B.mkv
  说明：
  - 容器级 ffprobe 对 MKV 常不输出 HDR 元数据（side_data 为空），HDR 必须再读帧 SEI（见 -Frames）。
  - 判定同源还需抽帧 tonemapping 与音轨 hash，见 references/version-comparison-and-mux.md。
#>
param(
  [Parameter(Mandatory=$true)][string]$A,
  [Parameter(Mandatory=$true)][string]$B,
  [int]$FrameAt = 120
)
function Probe($file) {
  ffprobe -v error -show_format -show_streams -of json $file 2>$null | ConvertFrom-Json
}
function FrameMeta($file, $at) {
  $j = ffprobe -v error -select_streams v:0 -show_frames -read_intervals ("{0}%+#5" -f $at) -of json $file 2>$null | ConvertFrom-Json
  if (-not $j.frames) { return $null }
  $f = $j.frames[0]
  $sd = @{}
  foreach ($s in $f.side_data_list) {
    $sd[$s.side_data_type] = $s
  }
  [PSCustomObject]@{
    mastering = if ($sd.ContainsKey('Mastering display metadata')) { $sd['Mastering display metadata'] } else { $null }
    cll       = if ($sd.ContainsKey('Content light level metadata')) { $sd['Content light level metadata'] } else { $null }
    hdr10plus = $sd.ContainsKey('HDR Dynamic Metadata SMPTE2094-40 (HDR10+)')
  }
}
function Summ($label, $file) {
  $j = Probe $file
  $v = $j.streams | Where-Object codec_type -eq 'video' | Select-Object -First 1
  $auds = $j.streams | Where-Object codec_type -eq 'audio'
  $subs = $j.streams | Where-Object codec_type -eq 'subtitle'
  $bps = if ($v.tags.BPS) { $v.tags.BPS } else { $v.bit_rate }
  Write-Output ("===== {0} =====" -f $label)
  Write-Output ("  文件: {0}" -f (Split-Path $file -Leaf))
  Write-Output ("  大小: {0:N2} GB" -f ((Get-Item -LiteralPath $file).Length/1GB))
  Write-Output ("  视频: {0}x{1}  {2} {3}  level {4}  {5}  r={6}" -f $v.width,$v.height,$v.codec_name,$v.profile,$v.level,$v.pix_fmt,$v.r_frame_rate)
  Write-Output ("  视频码率: {0:N1} Mbps   帧数: {1}   时长: {2}" -f ($bps/1MB), $v.tags.NUMBER_OF_FRAMES, $v.tags.DURATION)
  Write-Output ("  音频轨 {0} 条, 字幕轨 {1} 条, 附件 {2}" -f $auds.Count, $subs.Count, ($j.streams | Where-Object codec_type -eq 'attachment').Count)
  $i=0
  foreach ($a in $auds) {
    $lang = $a.tags.language; $tt = $a.tags.title
    Write-Output ("    [a{0}] {1} ch={2} {3:N0} kbps {4} {5}" -f $i,$a.codec_name,$a.channels,($a.tags.BPS/1kb),$lang,$tt)
    $i++
  }
  $i=0
  foreach ($s in $subs) {
    Write-Output ("    [s{0}] {1} {2} {3}" -f $i,$s.codec_name,$s.tags.language,$s.tags.title)
    $i++
  }
  $fm = FrameMeta $file $FrameAt
  if ($fm) {
    $m = $fm.mastering
    if ($m) {
      Write-Output ("  HDR母版: max={0} nit min={1} nit" -f ($m.max_luminance/10000), ($m.min_luminance/10000))
    }
    if ($fm.cll) {
      Write-Output ("  MaxCLL={0}  MaxFALL={1}" -f $fm.cll.max_content, $fm.cll.max_average)
    }
    Write-Output ("  HDR10+动态元数据: {0}" -f $(if($fm.hdr10plus){'有'}else{'无（仅HDR10静态）'}))
  }
}
Summ 'A' $A
Write-Output ''
Summ 'B' $B
Write-Output ''
Write-Output '下一步：核对母版色坐标/时长/帧数；抽帧 tonemapping 与音轨 SHA256 判同源（见 references/version-comparison-and-mux.md）。'

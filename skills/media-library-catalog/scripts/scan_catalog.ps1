#requires -version 5.1
<#
  scan_catalog.ps1 — 扫描媒体库，按"直接含视频的文件夹"分组，生成可检索 catalog.json
  用法：
    .\scan_catalog.ps1 -Root 'D:\VideoLibrary' -Out '.\catalog.json'           # 全品类
    .\scan_catalog.ps1 -Root 'D:\VideoLibrary' -Out '.\movies.json' -Category '电影'  # 仅电影
  输出：每条目 name/path/sizeGB/files/category/studio/year/top；分类关键词按本库改 Get-Category/Get-Studio。
  注意：含中文的 .ps1 必须存为 UTF-8 BOM（PS5.1 按 GBK 解析无 BOM 脚本会报错）。
#>
param(
  [Parameter(Mandatory=$true)][string]$Root,
  [string]$Out  = '.\catalog.json',
  [string]$Category = ''
)
$videoExt = @('.mkv','.mp4','.avi','.mov','.wmv','.flv','.ts','.m4v','.mpg','.mpeg','.rmvb','.rm','.webm','.m2ts','.iso','.vob')

# 类别：按顶层目录关键词（按本库实际目录名调整）
function Get-Category($top) {
  switch -Regex ($top) {
    '动漫|动画'                  { return '动漫' }
    '纪录片|阿波罗'              { return '纪录片' }
    'TV|剧集|综艺|四大名著|权力的游戏|甄嬛传|动物世界' { return '电视剧/综艺' }
    default                      { return '电影' }
  }
}

# 制片公司：仅对 category=电影 调用；非电影类目不套用好莱坞片厂规则（防误分类）
# 关键反例：纪录片《动物世界》一集名"速度与激情"会被误判环球，必须先按类别拦截。
function Get-Studio($path, $name) {
  $p = $path + '\' + $name
  if ($p -match '哈利波特|黑客帝国|指环王|霍比特人|洛汗之战|小丑|芭比|Pacific\.Rim\.2013') { return '华纳兄弟' }
  if ($p -match '蝙蝠侠|超人|海王|沙赞|神奇女侠|正义联盟|猛禽小队') { return '华纳兄弟(DC)' }
  if ($p -match '钢铁侠|复仇者联盟|复联|雷神|美国队长|银河护卫队|蚁人|奇异博士|黑豹|黑寡妇|永恒族') { return '华特迪士尼(漫威)' }
  if ($p -match '阿凡达|死侍|金刚狼') { return '华特迪士尼(二十世纪影业)' }
  if ($p -match '花木兰|加勒比海盗|Disney|迪士尼') { return '华特迪士尼' }
  if ($p -match '蜘蛛侠|毒液|精灵旅社') { return '索尼影业' }
  if ($p -match '速度与激情|Uprising|雷霆再起|奥本海默|无敌浩克|留校联盟|Holdovers|鬼妈妈|Coraline|小黄人') { return '环球影业' }
  if ($p -match '变形金刚|驯龙高手') { return '派拉蒙' }
  if ($p -match '泰坦尼克号') { return '派拉蒙/二十世纪福克斯' }
  if ($p -match '爱乐之城|暮光之城') { return '狮门(Summit)' }
  if ($p -match '利益区域') { return 'A24' }
  if ($p -match '美国小说') { return 'Amazon MGM' }
  if ($p -match '亨利.休格') { return 'Netflix' }
  if ($p -match '你的名字|言叶之庭') { return '日本动画' }
  if ($p -match '封神|流浪地球|哪吒|白蛇|长安三万里|深海|新神榜|大圣归来|大鱼海棠|霸王别姬|金陵十三钗|飞驰人生|战狼|长津湖|南京照相馆') { return '华语电影' }
  return '其他'
}

$files = Get-ChildItem -LiteralPath $Root -Recurse -File -ErrorAction SilentlyContinue |
  Where-Object { $videoExt -contains $_.Extension.ToLower() }

$groups = @{}
foreach ($f in $files) {
  $dir = $f.DirectoryName
  $top = $dir.Substring($Root.Length).TrimStart('\').Split('\')[0]
  $isLoose = ($dir -eq (Join-Path $Root $top))   # 散装在顶层类目下的视频：单独成条
  $key = if ($isLoose) { $f.FullName } else { $dir }
  if (-not $groups.ContainsKey($key)) {
    $groups[$key] = [PSCustomObject]@{ Key=$key; IsFile=$isLoose; Top=$top; Size=0; Files=0 }
  }
  $groups[$key].Size += $f.Length
  $groups[$key].Files++
}

$entries = foreach ($g in $groups.Values) {
  $name = if ($g.IsFile) { [System.IO.Path]::GetFileNameWithoutExtension($g.Key) } else { Split-Path $g.Key -Leaf }
  $cat  = Get-Category $g.Top
  $studio = if ($cat -eq '电影') { Get-Studio $g.Key $name } else { $cat }
  $year = ''
  if ($name -match '(19\d{2}|20[0-3]\d)') { $year = $matches[1] }
  [PSCustomObject]@{
    name     = $name
    path     = $g.Key
    sizeGB   = [math]::Round($g.Size/1GB,2)
    files    = $g.Files
    category = $cat
    studio   = $studio
    year     = $year
    top      = $g.Top
  }
}

if ($Category) { $entries = $entries | Where-Object { $_.category -eq $Category } }
$entries = $entries | Sort-Object category, studio, name
if ($entries -isnot [array]) { $entries = @($entries) }
$json = $entries | ConvertTo-Json -Depth 3
$outFull = if ([System.IO.Path]::IsPathRooted($Out)) { $Out } else { Join-Path (Get-Location) $Out }
[System.IO.File]::WriteAllText($outFull, $json, (New-Object System.Text.UTF8Encoding($false)))
Write-Output ('索引条目数: ' + $entries.Count)
Write-Output ('总容量: ' + [math]::Round(($entries | Measure-Object sizeGB -Sum).Sum/1KB,2) + ' TB')
$entries | Group-Object category | ForEach-Object {
  Write-Output ('  ' + $_.Name + ': ' + $_.Count + ' 条 / ' + [math]::Round(($_.Group | Measure-Object sizeGB -Sum).Sum,1) + ' GB')
}

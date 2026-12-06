# Draft 3-minute video: the silent scene clips (record_clips.mjs) + the robot voice guide (make_voice.ps1),
# one part per VOICE-OVER segment, each as long as the longer of its clips and its voice. A timing draft only:
# record a human voice for the real submission (replace voice_guide\segN_voice_guide.wav and run again).
# Usage (repo root, needs ffmpeg on PATH):  powershell -File docs/07_Submission/make_draft_video.ps1
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$clips = Join-Path $here "video_clips"; $voice = Join-Path $here "voice_guide"; $tmp = Join-Path $clips "_parts"
New-Item -ItemType Directory -Force $tmp | Out-Null
function Get-Seconds($file) {
  $d = (& ffmpeg -hide_banner -i $file 2>&1 | Select-String "Duration: (\d+):(\d+):([\d.]+)").Matches[0].Groups
  [double]$d[1].Value * 3600 + [double]$d[2].Value * 60 + [double]$d[3].Value
}
# string keys: an [int] index on an ordered dictionary means position, not key
$segments = [ordered]@{
  "1" = @("seg1_problem_landing"); "2" = @("seg2_solution_login")
  "3" = @("seg3a_demo_shop_nasima", "seg3b_demo_farm_rokeya", "seg3c_demo_lender_shirin")
  "4" = @("seg4a_ai_receipt", "seg4b_ai_advisor_bangla", "seg4c_supply_graph_whatif"); "5" = @("seg5_impact_close")
}
$parts = @()
foreach ($n in $segments.Keys) {
  $files = $segments[$n] | ForEach-Object { Join-Path $clips "$_.webm" }
  $wav = Join-Path $voice ("seg{0}_voice_guide.wav" -f $n)
  $videoLen = ($files | ForEach-Object { Get-Seconds $_ } | Measure-Object -Sum).Sum
  $voiceLen = Get-Seconds $wav
  # clips longer than the voice play faster (at most 1.5x) so the part ends with its voice
  $speed = [math]::Max(1.0 / 1.5, [math]::Min(1.0, [double]$voiceLen / [double]$videoLen))  # 1.0: an int would round the ratio
  $len = [math]::Max($videoLen * $speed, $voiceLen) + 0.5
  $in = @(); $files | ForEach-Object { $in += "-i", $_ }; $in += "-i", $wav
  $k = $files.Count
  $chain = (0..($k - 1) | ForEach-Object { "[$($_):v]fps=30,scale=1280:720,setsar=1[v$_]" }) -join ";"
  $cat = (0..($k - 1) | ForEach-Object { "[v$_]" }) -join ""
  $filter = "$chain;${cat}concat=n=${k}:v=1:a=0,setpts=$([math]::Round($speed, 4))*PTS,tpad=stop_mode=clone:stop_duration=120[v];[${k}:a]apad[a]"
  $part = Join-Path $tmp "part$n.mp4"
  & ffmpeg -y -loglevel error @in -filter_complex $filter -map "[v]" -map "[a]" -t $len `
    -c:v libx264 -pix_fmt yuv420p -preset veryfast -crf 23 -c:a aac -ar 44100 $part
  "part $n : $([math]::Round($len, 1)) s (clips $([math]::Round($videoLen, 1)) s at $([math]::Round(1 / $speed, 2))x, voice $([math]::Round($voiceLen, 1)) s)"
  $parts += $part
}
$list = Join-Path $tmp "list.txt"
$parts | ForEach-Object { "file '$($_ -replace '\\', '/')'" } | Set-Content -Encoding ascii $list
$out = Join-Path $clips "DRAFT_video_robot_voice.mp4"
& ffmpeg -y -loglevel error -f concat -safe 0 -i $list -c copy $out
"draft: $out  ($([math]::Round((Get-Seconds $out), 1)) s)"

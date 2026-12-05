# Robot voice guide (Windows built-in TTS, offline) for the 5 VOICE-OVER blocks in VIDEO_SCRIPT_3MIN.txt.
# It is a timing/idea guide for the team — record a human voice for the real submission.
# Usage (repo root):  powershell -File docs/07_Submission/make_voice.ps1
Add-Type -AssemblyName System.Speech
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$lines = Get-Content (Join-Path $here "VIDEO_SCRIPT_3MIN.txt") -Encoding UTF8
$out = Join-Path $here "voice_guide"
New-Item -ItemType Directory -Force $out | Out-Null
$blocks = @(); $cur = $null
foreach ($l in $lines) {
  if ($l -match '^VOICE-OVER') { $cur = New-Object System.Collections.Generic.List[string]; continue }
  if ($null -ne $cur) {
    if ($l.Trim() -eq '' -or $l -match '^[A-Z][A-Z -]+$' -or $l -match '^BANGLA LINE') { $blocks += ,($cur -join ' '); $cur = $null }
    else { $cur.Add($l.Trim().Trim('"')) }
  }
}
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice.SelectVoice("Microsoft Zira Desktop")
$voice.Rate = 1
for ($i = 0; $i -lt $blocks.Count; $i++) {
  $file = Join-Path $out ("seg{0}_voice_guide.wav" -f ($i + 1))
  $voice.SetOutputToWaveFile($file)
  $voice.Speak($blocks[$i])
  $voice.SetOutputToNull()
  "seg$($i + 1): $((Get-Item $file).Length) bytes"
}
$voice.Dispose()

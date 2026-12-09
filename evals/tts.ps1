# Speak every eval message with the Windows Spanish voice, at varied speeds.
# Output: evals/audio_tmp/<id>.wav (converted to WhatsApp-like OGG by make_audio.py)
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SelectVoice("Microsoft Helena Desktop")
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$rates = @(-1, 0, 1, 2, 3)
Get-Content -Encoding UTF8 "$root\cases.jsonl" | ForEach-Object {
  $c = $_ | ConvertFrom-Json
  $s.Rate = $rates[$c.id % $rates.Count]
  $s.SetOutputToWaveFile("$root\audio_tmp\$($c.id).wav")
  $s.Speak($c.message)
}
$s.SetOutputToNull()

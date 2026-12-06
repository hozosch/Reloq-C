param([switch]$InstalledAttempt)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
New-Item -ItemType Directory -Force probe-output | Out-Null
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows, ContentType=WindowsRuntime] | Out-Null
[Windows.Media.SpeechSynthesis.SpeechSynthesisStream, Windows, ContentType=WindowsRuntime] | Out-Null

function Get-JapaneseVoice {
    @([Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices |
        Where-Object { $_.Language -like 'ja-*' })
}
$voices = @(Get-JapaneseVoice)
if ($voices.Count -eq 0 -and -not $InstalledAttempt) {
    Write-Output 'No Japanese OneCore voice is installed; trying Windows optional language capabilities.'
    foreach ($capability in @('Language.Basic~~~ja-JP~0.0.1.0', 'Language.TextToSpeech~~~ja-JP~0.0.1.0')) {
        & dism.exe /Online /Add-Capability "/CapabilityName:$capability" /NoRestart
        if ($LASTEXITCODE -ne 0) { Write-Warning "DISM returned $LASTEXITCODE for $capability" }
    }
    # WinRT may cache its voice inventory in the current process. Start a
    # fresh PowerShell process after installing the language capabilities.
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $PSCommandPath -InstalledAttempt
    exit $LASTEXITCODE
}
$available = @([Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices |
    ForEach-Object { @{ name = $_.DisplayName; language = $_.Language; id = $_.Id } })
@{ voices = $available; japanese_voice_count = $voices.Count } |
    ConvertTo-Json -Depth 6 | Set-Content -Encoding UTF8 probe-output/voices.json
if ($voices.Count -eq 0) {
    Get-ChildItem 'HKLM:\SOFTWARE\Microsoft\Speech_OneCore\Voices\Tokens' |
        Select-Object Name | Format-Table | Out-String | Write-Output
    Get-WindowsCapability -Online -Name 'Language.TextToSpeech~~~ja-JP~0.0.1.0' |
        Select-Object Name, State | Format-List | Out-String | Write-Output
    throw 'No Japanese OneCore voice available after capability attempt in a fresh process.'
}

$synth = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::new()
$synth.Voice = $voices[0]
$caseData = Get-Content tools/issue81_japanese_cases.json -Raw -Encoding UTF8 | ConvertFrom-Json
$cases = @()
foreach ($item in $caseData) { $cases += $item }
if ($cases.Count -ne 4) { throw "Expected four test cases, received $($cases.Count)." }
$method = [System.WindowsRuntimeSystemExtensions].GetMethods() |
    Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and
        $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } |
    Select-Object -First 1
if (-not $method) { throw 'Could not find the WinRT AsTask adapter.' }
try {
    foreach ($case in $cases) {
        if ($case.id -is [array] -or $case.text -is [array]) { throw 'Expected one text per case.' }
        $operation = $synth.SynthesizeTextToStreamAsync([string]$case.text)
        $task = $method.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null, @($operation))
        $stream = $task.GetAwaiter().GetResult()
        $inputStream = $stream.GetInputStreamAt(0)
        $source = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($inputStream)
        $destination = [System.IO.File]::Create((Join-Path $PWD ("probe-output/onecore-{0}.wav" -f $case.id)))
        try { $source.CopyTo($destination) } finally { $destination.Dispose(); $source.Dispose(); $stream.Dispose() }
    }
} finally { $synth.Dispose() }
Copy-Item tools/issue81_japanese_cases.json probe-output/cases.json

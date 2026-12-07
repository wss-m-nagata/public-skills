# PermissionRequest・AskUserQuestion 用。承認や回答の待ちを、トレイのバルーンで通知する。
# 最後の操作から -MinDurationSeconds 秒以上たったときだけ通知する。
# 時刻は record_prompt_start.py が記録する。記録がなければ通知しない。
# このファイルは UTF-8（BOM付き）で保存すること（Windows PowerShell 5.1 で日本語を読むため）。

param(
    [int]$MinDurationSeconds = 60
)

$ErrorActionPreference = "Stop"

# 標準入力はUTF-8バイト列として送られてくるため、コンソールの既定コードページに
# 依存せず明示的にUTF-8として読み込む
$stdin = [Console]::OpenStandardInput()
$reader = New-Object System.IO.StreamReader($stdin, [System.Text.Encoding]::UTF8)
$rawInput = $reader.ReadToEnd()

if ([string]::IsNullOrWhiteSpace($rawInput)) {
    exit 0
}

$data = $rawInput | ConvertFrom-Json
$promptId = [string]$data.prompt_id
$toolName = [string]$data.tool_name

if ([string]::IsNullOrWhiteSpace($promptId)) {
    exit 0
}

$statePath = "$env:TEMP\claude-prompt-start-$promptId.txt"

# 経過時間を判定できない場合は通知しない(補助的な通知のためフェイルセーフを安全側にする)
if (-not (Test-Path -LiteralPath $statePath)) {
    exit 0
}

$startEpoch = [double](Get-Content -LiteralPath $statePath -Raw)
$nowEpoch = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0
$elapsed = $nowEpoch - $startEpoch
$shouldNotify = $elapsed -ge $MinDurationSeconds

# 今回の判定が終わったら、次回以降の判定が古い時刻を引きずらないよう、
# 時刻を現在時刻にリセットする(通知する/しないに関わらず実施する)
Set-Content -Path $statePath -Value $nowEpoch -NoNewline

if (-not $shouldNotify) {
    exit 0
}

if ([string]::IsNullOrWhiteSpace($toolName)) {
    $toolName = "操作"
}

$bodyText = "${toolName}の実行許可待ちです"

# 表示上限(35文字)に合わせて省略する
$maxLength = 35

if ($bodyText.Length -gt $maxLength) {
    $bodyText = $bodyText.Substring(0, $maxLength - 1) + "…"
}

# 通知領域(システムトレイ)にバルーン通知を表示する
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$icon = New-Object System.Windows.Forms.NotifyIcon
try {
    $icon.Icon = [System.Drawing.SystemIcons]::Information
    $icon.Visible = $true
    $icon.BalloonTipTitle = "Claude Code - 入力待ち"
    $icon.BalloonTipText = $bodyText
    $icon.BalloonTipIcon = [System.Windows.Forms.ToolTipIcon]::Info
    $icon.ShowBalloonTip(8000)

    # バルーン表示中にアイコンが消えないよう、一定時間プロセスを維持する
    Start-Sleep -Seconds 8
} finally {
    $icon.Visible = $false
    $icon.Dispose()
}
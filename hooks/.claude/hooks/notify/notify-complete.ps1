# Stop フック用。応答の完了を、トレイのバルーンで通知する。
# 指示（UserPromptSubmit）から -MinDurationSeconds 秒以上かかったときだけ通知する。
# 送信時刻は record_prompt_start.py が記録する。記録がなければ通知する。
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
$response = [string]$data.last_assistant_message
$promptId = [string]$data.prompt_id

if (-not [string]::IsNullOrWhiteSpace($promptId)) {
    $statePath = "$env:TEMP\claude-prompt-start-$promptId.txt"
    if (Test-Path -LiteralPath $statePath) {
        $startEpoch = [double](Get-Content -LiteralPath $statePath -Raw)
        $nowEpoch = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0
        $elapsed = $nowEpoch - $startEpoch

        if ($elapsed -lt $MinDurationSeconds) {
            exit 0
        }
    }
}

if ([string]::IsNullOrWhiteSpace($response)) {
    $response = "作業が完了しました。"
}

# 空行を除去しつつ、各行のMarkdown記号などを整形する
$lines = $response -split "\r?\n" |
    Where-Object { -not [string]::IsNullOrWhiteSpace($_) } |
    ForEach-Object {
        ($_ -replace "^\s*#{1,6}\s*", "" `
            -replace "^\s*[-*+]\s+", "" `
            -replace "\s+", " ").Trim()
    }

$bodyText = ($lines -join "`n")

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
    $icon.BalloonTipTitle = "Claude Code - 作業完了"
    $icon.BalloonTipText = $bodyText
    $icon.BalloonTipIcon = [System.Windows.Forms.ToolTipIcon]::Info
    $icon.ShowBalloonTip(8000)

    # バルーン表示中にアイコンが消えないよう、一定時間プロセスを維持する
    Start-Sleep -Seconds 8
} finally {
    $icon.Visible = $false
    $icon.Dispose()
}
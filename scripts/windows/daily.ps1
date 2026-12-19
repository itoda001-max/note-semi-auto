# note-semi-auto を毎日動かすためのスクリプト(Windows タスクスケジューラから呼ぶ)
# やること: collect(記事を集める)→ export(APIなしで下書きの元ファイルを1件作る)→ list
# noteへの投稿はしません。できた drafts\*.md を Claude Code に渡して本文を書いてもらいます。
#
# 手で試すとき:  powershell -ExecutionPolicy Bypass -File scripts\windows\daily.ps1
# 登録のしかたは docs\定期実行.md を見てください。

$ErrorActionPreference = "Continue"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $Root

# 日本語の文字化け対策(ツール側でも対策していますが、ログファイル用に念のため)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"

$Exe = Join-Path $Root ".venv\Scripts\note-semi-auto.exe"
if (-not (Test-Path $Exe)) {
    Write-Error "見つかりません: $Exe (先に python -m venv .venv と .venv\Scripts\pip install -e . を実行してください)"
    exit 2
}

$LogDir = Join-Path $Root "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$Log = Join-Path $LogDir ("{0:yyyyMMdd}.log" -f (Get-Date))

function Run($argsList) {
    "==== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') note-semi-auto $($argsList -join ' ')" | Out-File -Append -Encoding utf8 $Log
    & $Exe @argsList 2>&1 | Out-File -Append -Encoding utf8 $Log
    return $LASTEXITCODE
}

$rc = Run @("collect", "--config", "config.toml")
Run @("export", "--config", "config.toml", "--count", "1") | Out-Null
Run @("list", "--config", "config.toml") | Out-Null
exit $rc

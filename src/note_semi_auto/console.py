"""Windows の PowerShell / コマンドプロンプトで日本語が文字化けしないようにする。

以前は実行前に [Console]::OutputEncoding=[Text.Encoding]::UTF8 と $env:PYTHONIOENCODING='utf-8' が必要でした。
同じことをツールの起動時に行います。失敗しても処理は止めません。
"""

from __future__ import annotations

import sys


def setup_utf8_console(streams=None, platform: str | None = None) -> None:
    platform = platform or sys.platform
    if platform == "win32":
        try:
            import ctypes

            ctypes.windll.kernel32.SetConsoleOutputCP(65001)  # type: ignore[attr-defined]
            ctypes.windll.kernel32.SetConsoleCP(65001)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 - コンソールでない(リダイレクト等)ときは何もしない
            pass
    for s in streams if streams is not None else (sys.stdout, sys.stderr):
        reconfigure = getattr(s, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass

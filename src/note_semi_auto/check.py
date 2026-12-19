"""公開前チェック。下書き(drafts/*.md)と小説の各話ファイルを検査する。

見るもの:
- 【要追記 の目印が残っていないか
- 本文の目印(BODY)や「下書きの書き方」のコメントが残っていないか
- AI利用表記があるか
- 小説なら「本文ここから/ここまで」がそろっているか
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .novel import END_LINE, START_LINE

AI_PATTERNS = ("AI(Claude)", "AI（Claude）", "AIを使", "AI利用")


@dataclass
class CheckResult:
    path: Path
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def check_text(text: str) -> list[str]:
    problems = []
    visible = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)  # コメント(チェックリスト等)は除いて見る
    n = len(re.findall(r"【要追記", visible))
    if n:
        problems.append(f"【要追記】が {n} か所残っています")
    if "<!-- BODY:" in text:
        problems.append("本文の目印(BODY)が残っています。本文を書いてください")
    if "下書きの書き方(本文を書いたら" in text:
        problems.append("「下書きの書き方」のコメントが残っています")
    if re.search(r"^status:\s*needs_body", text, flags=re.MULTILINE):
        problems.append("status が needs_body のままです")
    if not any(p in visible for p in AI_PATTERNS):
        problems.append("AI利用表記が見つかりません")
    has_start, has_end = bool(START_LINE.search(text)), bool(END_LINE.search(text))
    if has_start != has_end:
        problems.append("「本文ここから」と「本文ここまで」の片方しかありません")
    return problems


def check_files(paths: list[Path]) -> list[CheckResult]:
    results = []
    for p in paths:
        p = Path(p)
        files = sorted(p.glob("*.md")) if p.is_dir() else [p]
        for f in files:
            results.append(CheckResult(f, check_text(f.read_text(encoding="utf-8"))))
    return results

"""連載小説の各話ファイルから、note に貼る部分だけを抜き出す。

各話ファイルの形(企画書・各話ファイルの決まり):
    <!-- 公開メモ(noteには貼らない部分) ... -->
    ---本文ここから---
    (本文)
    ---本文ここまで---
    (AI利用表記)
抜き出すのは「本文」と「AI利用表記」。公開メモからタイトル欄とハッシュタグを読む。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

START = "---本文ここから---"
END = "---本文ここまで---"
START_LINE = re.compile(r"^" + re.escape(START) + r"[ \t]*$", re.MULTILINE)
END_LINE = re.compile(r"^" + re.escape(END) + r"[ \t]*$", re.MULTILINE)


@dataclass
class Episode:
    source: Path
    title: str  # note のタイトル欄
    hashtags: str
    body: str  # 本文 + AI利用表記

    def paste_text(self) -> str:
        return self.body


def _memo_value(memo: str, key: str) -> str:
    m = re.search(rf"^- {re.escape(key)}: (.+)$", memo, flags=re.MULTILINE)
    return m.group(1).strip() if m else ""


def parse_episode(path: Path) -> Episode:
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    # 目印は「その行だけに書かれたもの」を数える(公開メモの説明文の中の言及は数えない)
    starts, ends = START_LINE.findall(text), END_LINE.findall(text)
    if len(starts) != 1 or len(ends) != 1:
        raise ValueError(f"{path.name}: 「{START}」と「{END}」の行が1つずつありません")
    before, rest = START_LINE.split(text, maxsplit=1)
    body, after = END_LINE.split(rest, maxsplit=1)
    body = body.strip()
    if not body:
        raise ValueError(f"{path.name}: 本文が空です")
    tail = after.strip()
    memo = before.split("-->", 1)[0] if "<!--" in before else ""
    full = body + ("\n\n" + tail if tail else "") + "\n"
    return Episode(
        source=Path(path),
        title=_memo_value(memo, "noteのタイトル欄") or Path(path).stem,
        hashtags=_memo_value(memo, "ハッシュタグ"),
        body=full,
    )


def episode_files(target: Path) -> list[Path]:
    """ファイル1つ、またはフォルダ内の「NN_第N話_….md」を話の順に返す。"""
    target = Path(target)
    if target.is_file():
        return [target]
    files = [p for p in target.glob("*.md") if re.match(r"^\d+_第\d+話_", p.name)]
    return sorted(files, key=lambda p: int(p.name.split("_", 1)[0]))


def export_episodes(target: Path, out_dir: Path) -> list[tuple[Episode, Path]]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for f in episode_files(target):
        ep = parse_episode(f)
        out = out_dir / (f.stem + ".txt")
        out.write_text(ep.paste_text(), encoding="utf-8")
        results.append((ep, out))
    return results

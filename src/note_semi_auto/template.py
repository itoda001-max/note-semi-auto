"""下書きファイルの共通部品(AI利用表記・公開前チェック・前付け)。API を使わない export でも使う。"""

from __future__ import annotations

import re
from datetime import datetime

from .store import Item

AI_DISCLOSURE = "> この記事の下書きにはAI(Claude)を使っています。内容は筆者が確認し、実際に試した結果を書き足しています。"

PUBLISH_CHECKLIST = """\
<!--
公開前チェック(公開するときはこのコメントごと消してください)
- [ ] 【要追記】をすべて自分の体験・試した結果で埋めた
- [ ] 事実を元記事で確認した(数字・日付・名前)
- [ ] 誇大表現・売上をあおる表現がない
- [ ] 引用は短く、出典を書いた
- [ ] 有料にする場合、無料部分だけで「何が分かるか」が伝わる
- [ ] Amazonアソシエイトを使う場合、冒頭のAI利用表記を残した
- [ ] 同じような記事を短い間隔で連続投稿していない
-->
"""


def slugify(text: str, limit: int = 40) -> str:
    text = re.sub(r"[^\w\-]+", "-", text, flags=re.UNICODE).strip("-").lower()
    return (text[:limit].rstrip("-")) or "draft"


def render_markdown(item: Item, body: str, model: str, now: datetime, status: str = "draft") -> str:
    def q(s: str) -> str:
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

    front = "\n".join(
        [
            "---",
            f"status: {status}  # draft → 人間が確認・追記したら reviewed に変える",
            f"source_title: {q(item.title)}",
            f"source_url: {q(item.url)}",
            f"source_name: {q(item.source)}",
            f"generated_at: {now.isoformat(timespec='seconds')}",
            f"model: {model}",
            "---",
        ]
    )
    return f"{front}\n\n{AI_DISCLOSURE}\n\n{body}\n\n{PUBLISH_CHECKLIST}"


def unique_path(directory, now: datetime, title: str):
    """drafts/YYYYMMDD-タイトル.md。同名があれば -2, -3 … を付ける。"""
    from pathlib import Path

    directory = Path(directory)
    base = f"{now:%Y%m%d}-{slugify(title)}"
    path = directory / f"{base}.md"
    n = 2
    while path.exists():
        path = directory / f"{base}-{n}.md"
        n += 1
    return path

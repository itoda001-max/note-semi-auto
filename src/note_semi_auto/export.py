"""API を使わない下書き作成(無料運用)。

未処理の記事から「下書きの元ファイル」を drafts/ に作ります。ファイルには
- 前付け(status: needs_body)、AI利用表記、公開前チェック
- 書き方の指示(prompts.SYSTEM_PROMPT)と元記事の情報(HTMLコメント)
- 本文を書く場所の目印 BODY_MARKER
が入っています。Claude Code や claude.ai にこのファイルを渡して目印の部分を本文に置き換えてもらえば、
API キー(従量課金)なしで下書きができます。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .config import Config
from .prompts import SYSTEM_PROMPT, build_user_prompt
from .store import Item, ItemStore
from .template import render_markdown, unique_path

BODY_MARKER = "<!-- BODY: ここを本文に置き換える(このコメントの行ごと) -->"


@dataclass
class ExportResult:
    item: Item
    path: Path


def build_request_body(item: Item, audience: str) -> str:
    instructions = SYSTEM_PROMPT + "\n" + build_user_prompt(
        title=item.title,
        source=item.source,
        url=item.url,
        published=item.published,
        summary=item.summary,
        audience=audience,
    )
    # "--" は HTML コメントの中で使えないので置き換える
    instructions = instructions.replace("--", "ー")
    return f"<!--\n下書きの書き方(本文を書いたらこのコメントは消してください)\n\n{instructions}-->\n\n{BODY_MARKER}"


def export_pending(cfg: Config, count: int = 1, now: datetime | None = None) -> list[ExportResult]:
    """未処理(status=new)の記事を新しい順に count 件、下書きの元ファイルにする。"""
    if not 1 <= count <= 10:
        raise ValueError("count は 1〜10 にしてください")
    store = ItemStore(cfg.store_path)
    items = store.load()
    pending = sorted((it for it in items if it.status == "new"), key=lambda it: it.published, reverse=True)[:count]
    if not pending:
        return []

    now = now or datetime.now(timezone.utc)
    cfg.output_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for item in pending:
        path = unique_path(cfg.output_dir, now, item.title)
        text = render_markdown(item, build_request_body(item, cfg.audience), "manual (Claude Code / claude.ai)", now, status="needs_body")
        path.write_text(text, encoding="utf-8")
        item.status = "exported"
        item.draft_path = str(path)
        results.append(ExportResult(item=item, path=path))
        store.save(items)
    return results

"""Claude で下書き Markdown を作る。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import anthropic

from .config import Config
from .prompts import SYSTEM_PROMPT, build_user_prompt
from .store import Item, ItemStore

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


class DraftError(RuntimeError):
    pass


@dataclass
class DraftResult:
    item: Item
    path: Path


def slugify(text: str, limit: int = 40) -> str:
    text = re.sub(r"[^\w\-]+", "-", text, flags=re.UNICODE).strip("-").lower()
    return (text[:limit].rstrip("-")) or "draft"


def generate_text(client: Any, cfg: Config, item: Item) -> str:
    """Claude を呼んで下書き本文を返す。拒否や途中切れは DraftError にする。"""
    response = client.beta.messages.create(
        model=cfg.model,
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": build_user_prompt(
                    title=item.title,
                    source=item.source,
                    url=item.url,
                    published=item.published,
                    summary=item.summary,
                    audience=cfg.audience,
                ),
            }
        ],
        output_config={"effort": cfg.effort},
        # 安全判定で断られたとき、サーバー側で別モデルに自動で切り替える
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        raise DraftError(f"Claudeが下書きを断りました: {item.title}")
    if response.stop_reason == "max_tokens":
        raise DraftError(f"下書きが長すぎて途中で切れました: {item.title}")
    text = "".join(block.text for block in response.content if block.type == "text").strip()
    if not text:
        raise DraftError(f"下書きが空でした: {item.title}")
    return text


def render_markdown(item: Item, body: str, model: str, now: datetime) -> str:
    def q(s: str) -> str:
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

    front = "\n".join(
        [
            "---",
            "status: draft  # 人間が確認・追記したら reviewed に変える",
            f"source_title: {q(item.title)}",
            f"source_url: {q(item.url)}",
            f"source_name: {q(item.source)}",
            f"generated_at: {now.isoformat(timespec='seconds')}",
            f"model: {model}",
            "---",
        ]
    )
    return f"{front}\n\n{AI_DISCLOSURE}\n\n{body}\n\n{PUBLISH_CHECKLIST}"


def draft_pending(cfg: Config, client: Any | None = None, now: datetime | None = None) -> tuple[list[DraftResult], list[str]]:
    """未処理(status=new)の記事を新しい順に最大 max_drafts_per_run 件、下書きにする。"""
    store = ItemStore(cfg.store_path)
    items = store.load()
    pending = sorted((it for it in items if it.status == "new"), key=lambda it: it.published, reverse=True)
    pending = pending[: cfg.max_drafts_per_run]
    if not pending:
        return [], []

    client = client or anthropic.Anthropic()
    now = now or datetime.now(timezone.utc)
    cfg.output_dir.mkdir(parents=True, exist_ok=True)

    results: list[DraftResult] = []
    errors: list[str] = []
    for item in pending:
        try:
            body = generate_text(client, cfg, item)
        except (DraftError, anthropic.APIError) as e:
            errors.append(str(e))
            continue
        name = f"{now:%Y%m%d}-{slugify(item.title)}.md"
        path = cfg.output_dir / name
        n = 2
        while path.exists():
            path = cfg.output_dir / f"{now:%Y%m%d}-{slugify(item.title)}-{n}.md"
            n += 1
        path.write_text(render_markdown(item, body, cfg.model, now), encoding="utf-8")
        item.status = "drafted"
        item.draft_path = str(path)
        results.append(DraftResult(item=item, path=path))
        store.save(items)  # 1件ごとに保存し、途中で止まっても二重生成しない
    return results, errors

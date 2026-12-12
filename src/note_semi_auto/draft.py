"""Claude で下書き Markdown を作る。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import anthropic

from .config import Config
from .prompts import SYSTEM_PROMPT, build_user_prompt
from .store import Item, ItemStore
from .template import AI_DISCLOSURE, PUBLISH_CHECKLIST, render_markdown, slugify, unique_path  # noqa: F401

class DraftError(RuntimeError):
    pass


@dataclass
class DraftResult:
    item: Item
    path: Path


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
        path = unique_path(cfg.output_dir, now, item.title)
        path.write_text(render_markdown(item, body, cfg.model, now), encoding="utf-8")
        item.status = "drafted"
        item.draft_path = str(path)
        results.append(DraftResult(item=item, path=path))
        store.save(items)  # 1件ごとに保存し、途中で止まっても二重生成しない
    return results, errors

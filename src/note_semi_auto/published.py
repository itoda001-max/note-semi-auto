"""公開した記事の記録。note で公開したら URL を残し、同じ記事を二度書かないようにする。"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from .config import Config
from .store import Item, ItemStore


def _source_url(draft: Path) -> str:
    m = re.search(r'^source_url:\s*"(.*)"\s*$', Path(draft).read_text(encoding="utf-8"), flags=re.MULTILINE)
    return m.group(1).replace('\\"', '"').replace("\\\\", "\\") if m else ""


def mark_published(cfg: Config, draft: Path, note_url: str, now: datetime | None = None) -> Item:
    """下書きファイルの元記事を status=published にし、公開日と note の URL を記録する。"""
    if not re.match(r"^https://note\.com/", note_url):
        raise ValueError("note の記事 URL(https://note.com/…)を指定してください")
    draft = Path(draft)
    src = _source_url(draft) if draft.exists() else ""
    store = ItemStore(cfg.store_path)
    items = store.load()
    target = None
    for it in items:
        if (src and it.url == src) or (it.draft_path and Path(it.draft_path).name == draft.name):
            target = it
            break
    if target is None:
        raise LookupError(f"{draft.name} に対応する記事が items.jsonl にありません")
    now = now or datetime.now(timezone.utc)
    target.status = "published"
    target.published_url = note_url
    target.published_at = now.isoformat(timespec="seconds")
    store.save(items)
    return target

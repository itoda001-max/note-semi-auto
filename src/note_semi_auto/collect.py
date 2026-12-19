"""RSS / Atom フィードから記事情報を集める。"""

from __future__ import annotations

import html
import re
import time
from datetime import datetime, timezone
from typing import Any, Callable

import feedparser

from .config import Config, Feed
from .store import Item, ItemStore

_TAG_RE = re.compile(r"<[^>]+>")


def _clean(text: str, limit: int = 2000) -> str:
    text = html.unescape(_TAG_RE.sub(" ", text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def _published(entry: Any) -> str:
    for key in ("published_parsed", "updated_parsed"):
        t = entry.get(key)
        if t:
            return datetime.fromtimestamp(time.mktime(t), tz=timezone.utc).isoformat()
    return ""


def parse_feed(feed: Feed, max_items: int, parser: Callable[[str], Any] = feedparser.parse) -> list[Item]:
    parsed = parser(feed.url)
    if getattr(parsed, "bozo", False) and not parsed.entries:
        raise RuntimeError(f"フィードを読めませんでした: {feed.name} ({feed.url}): {parsed.get('bozo_exception')}")
    items = []
    for entry in parsed.entries[:max_items]:
        url = entry.get("link", "")
        if not url:
            continue
        items.append(
            Item(
                url=url,
                title=_clean(entry.get("title", ""), 300),
                source=feed.name,
                published=_published(entry),
                summary=_clean(entry.get("summary", "") or entry.get("description", "")),
            )
        )
    return items


def matches_keywords(item: Item, include: tuple[str, ...], exclude: tuple[str, ...]) -> bool:
    """タイトルと要約で絞り込む。include が空なら全部通す。大文字小文字は区別しない。"""
    text = f"{item.title} {item.summary}".casefold()
    if any(k.casefold() in text for k in exclude):
        return False
    return not include or any(k.casefold() in text for k in include)


def collect(cfg: Config, parser: Callable[[str], Any] = feedparser.parse) -> tuple[list[Item], list[str]]:
    """全フィードを読み、新しい記事を保存する。(追加した記事, エラー文の一覧) を返す。

    1つのフィードが失敗しても他は続ける。
    """
    store = ItemStore(cfg.store_path)
    candidates: list[Item] = []
    errors: list[str] = []
    for feed in cfg.feeds:
        try:
            candidates.extend(parse_feed(feed, cfg.max_items_per_feed, parser))
        except Exception as e:  # noqa: BLE001 - フィード単位で失敗を記録して続行する
            errors.append(str(e))
    candidates = [c for c in candidates if matches_keywords(c, cfg.include_keywords, cfg.exclude_keywords)]
    return store.add_new(candidates), errors

"""収集した記事の保存(JSON Lines)。1行1記事。URLで重複を防ぐ。"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class Item:
    url: str
    title: str
    source: str
    published: str  # ISO 8601 文字列。分からなければ空文字
    summary: str
    status: str = "new"  # new → exported / drafted → published(skipped)
    draft_path: str = ""
    published_url: str = ""  # note で公開した記事の URL(published のとき)
    published_at: str = ""


class ItemStore:
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> list[Item]:
        if not self.path.exists():
            return []
        items = []
        with self.path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    items.append(Item(**json.loads(line)))
        return items

    def save(self, items: list[Item]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            for it in items:
                f.write(json.dumps(asdict(it), ensure_ascii=False) + "\n")
        tmp.replace(self.path)

    def add_new(self, candidates: list[Item]) -> list[Item]:
        """未登録のURLだけ追加して保存し、追加した分を返す。"""
        items = self.load()
        known = {it.url for it in items}
        added = []
        for c in candidates:
            if c.url and c.url not in known:
                items.append(c)
                known.add(c.url)
                added.append(c)
        if added:
            self.save(items)
        return added

"""設定ファイル(TOML)の読み込み。"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Feed:
    name: str
    url: str


@dataclass(frozen=True)
class Config:
    feeds: list[Feed]
    max_items_per_feed: int = 10
    store_path: Path = Path("data/items.jsonl")
    output_dir: Path = Path("drafts")
    max_drafts_per_run: int = 3
    model: str = "claude-opus-5-5"
    effort: str = "medium"
    audience: str = "AIを仕事で使い始めた日本の会社員・個人事業主"
    include_keywords: tuple[str, ...] = ()
    exclude_keywords: tuple[str, ...] = ()
    base_dir: Path = field(default=Path("."))


ALLOWED_EFFORTS = {"low", "medium", "high"}


def load_config(path: str | Path) -> Config:
    """TOMLを読み、相対パスは設定ファイルのあるフォルダ基準に直して返す。"""
    path = Path(path)
    with path.open("rb") as f:
        raw = tomllib.load(f)

    feeds = [Feed(name=str(x["name"]), url=str(x["url"])) for x in raw.get("feeds", [])]
    if not feeds:
        raise ValueError(f"{path}: [[feeds]] が1件もありません")

    collect = raw.get("collect", {})
    draft = raw.get("draft", {})
    base = path.parent.resolve()

    effort = str(draft.get("effort", "medium"))
    if effort not in ALLOWED_EFFORTS:
        raise ValueError(f"{path}: effort は {sorted(ALLOWED_EFFORTS)} のどれかにしてください(今: {effort})")

    max_drafts = int(draft.get("max_drafts_per_run", 3))
    if not 1 <= max_drafts <= 10:
        raise ValueError(f"{path}: max_drafts_per_run は 1〜10 にしてください(今: {max_drafts})")

    def keywords(name: str) -> tuple[str, ...]:
        v = collect.get(name, [])
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            raise ValueError(f"{path}: {name} は文字列のリストにしてください(例: [\"ChatGPT\", \"Claude\"])")
        return tuple(x.strip() for x in v if x.strip())

    return Config(
        feeds=feeds,
        max_items_per_feed=int(collect.get("max_items_per_feed", 10)),
        store_path=base / collect.get("store_path", "data/items.jsonl"),
        output_dir=base / draft.get("output_dir", "drafts"),
        max_drafts_per_run=max_drafts,
        model=str(draft.get("model", "claude-opus-5-5")),
        effort=effort,
        audience=str(draft.get("audience", Config.audience)),
        include_keywords=keywords("include_keywords"),
        exclude_keywords=keywords("exclude_keywords"),
        base_dir=base,
    )

"""コマンドライン入口。

    note-semi-auto collect --config config.toml
    note-semi-auto export  --config config.toml [--count 1]   (APIなし。下書きの元ファイルを作る)
    note-semi-auto draft   --config config.toml
    note-semi-auto run     --config config.toml   (collect → draft)
    note-semi-auto list    --config config.toml
"""

from __future__ import annotations

import argparse
import sys

from .collect import collect
from .config import load_config
from .export import export_pending
from .store import ItemStore


def _collect(cfg) -> int:
    added, errors = collect(cfg)
    print(f"新しい記事: {len(added)}件")
    for it in added:
        print(f"  - [{it.source}] {it.title}")
    for e in errors:
        print(f"[エラー] {e}", file=sys.stderr)
    return 1 if errors and not added else 0


def _export(cfg, count: int) -> int:
    results = export_pending(cfg, count=count)
    print(f"作った下書きの元ファイル: {len(results)}件")
    for r in results:
        print(f"  - {r.path}")
    if results:
        print("次: このファイルを Claude Code か claude.ai に渡し、「BODY の目印を本文に置き換えて」と頼んでください。")
    else:
        print("未処理の記事がありません。先に collect を実行してください。")
    return 0


def _draft(cfg) -> int:
    from .draft import draft_pending  # anthropic は API を使うときだけ読み込む

    results, errors = draft_pending(cfg)
    print(f"作った下書き: {len(results)}件")
    for r in results:
        print(f"  - {r.path}")
    for e in errors:
        print(f"[エラー] {e}", file=sys.stderr)
    if results:
        print("次: 下書きを開き、【要追記】を埋めて公開前チェックを済ませてから、noteに貼り付けてください。")
    return 1 if errors and not results else 0


def _list(cfg) -> int:
    items = ItemStore(cfg.store_path).load()
    counts: dict[str, int] = {}
    for it in items:
        counts[it.status] = counts.get(it.status, 0) + 1
    print(" / ".join(f"{k}: {v}" for k, v in sorted(counts.items())) or "まだ何も収集していません")
    for it in items:
        if it.status in ("new", "exported"):
            label = "未処理" if it.status == "new" else "本文待ち"
            print(f"  [{label}] {it.published[:10]} {it.title}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="note-semi-auto", description="note向け半自動記事パイプライン")
    p.add_argument("command", choices=["collect", "export", "draft", "run", "list"])
    p.add_argument("--config", default="config.toml", help="設定ファイル(既定: config.toml)")
    p.add_argument("--count", type=int, default=1, help="export で作る件数(1〜10、既定1)")
    args = p.parse_args(argv)

    try:
        cfg = load_config(args.config)
    except FileNotFoundError:
        print(f"設定ファイルがありません: {args.config}(config.example.toml をコピーして作ってください)", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"設定ファイルの誤り: {e}", file=sys.stderr)
        return 2

    if args.command == "collect":
        return _collect(cfg)
    if args.command == "export":
        if not 1 <= args.count <= 10:
            print("--count は 1〜10 にしてください", file=sys.stderr)
            return 2
        return _export(cfg, args.count)
    if args.command == "draft":
        return _draft(cfg)
    if args.command == "list":
        return _list(cfg)
    rc = _collect(cfg)
    return _draft(cfg) or rc


if __name__ == "__main__":
    sys.exit(main())

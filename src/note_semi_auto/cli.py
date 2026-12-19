"""コマンドライン入口。

    note-semi-auto collect --config config.toml
    note-semi-auto export  --config config.toml [--count 1]   (APIなし。下書きの元ファイルを作る)
    note-semi-auto draft   --config config.toml
    note-semi-auto run     --config config.toml   (collect → draft)
    note-semi-auto list    --config config.toml
    note-semi-auto check   drafts/〇〇.md など              (公開前チェック。設定ファイル不要)
    note-semi-auto novel   小説のフォルダか各話ファイル [--out note貼り付け用]  (noteに貼る本文だけを抜き出す)
    note-semi-auto published drafts/〇〇.md --url https://note.com/…  (公開した記録を残す)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .check import check_files
from .collect import collect
from .config import load_config
from .console import setup_utf8_console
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
    published = [it for it in items if it.status == "published"]
    for it in items:
        if it.status in ("new", "exported"):
            label = "未処理" if it.status == "new" else "本文待ち"
            print(f"  [{label}] {it.published[:10]} {it.title}")
    for it in published:
        print(f"  [公開済み] {it.published_at[:10]} {it.title} → {it.published_url}")
    return 0


def _check(paths: list[str]) -> int:
    results = check_files([Path(p) for p in paths])
    if not results:
        print("チェックするファイルがありません")
        return 2
    for r in results:
        if r.ok:
            print(f"[OK] {r.path.name}")
        else:
            print(f"[要対応] {r.path.name}")
            for prob in r.problems:
                print(f"    - {prob}")
    bad = sum(not r.ok for r in results)
    print(f"{len(results)}件中 {bad}件に要対応があります" if bad else f"{len(results)}件すべて OK です")
    return 1 if bad else 0


def _novel(target: str, out: str) -> int:
    from .novel import export_episodes

    try:
        results = export_episodes(Path(target), Path(out))
    except (ValueError, FileNotFoundError) as e:
        print(f"[エラー] {e}", file=sys.stderr)
        return 1
    if not results:
        print("各話ファイル(NN_第N話_….md)が見つかりません")
        return 2
    for ep, path in results:
        print(f"- {path}")
        print(f"    タイトル欄: {ep.title}")
        if ep.hashtags:
            print(f"    ハッシュタグ: {ep.hashtags}")
    print(f"{len(results)}話分を書き出しました。.txt の中身をそのまま note の本文に貼り付けてください。")
    return 0


def _published(cfg, draft: str, url: str) -> int:
    from .published import mark_published

    try:
        item = mark_published(cfg, Path(draft), url)
    except (ValueError, LookupError) as e:
        print(f"[エラー] {e}", file=sys.stderr)
        return 1
    print(f"公開済みにしました: {item.title} → {item.published_url}")
    return 0


def _load(path: str):
    try:
        return load_config(path)
    except FileNotFoundError:
        print(f"設定ファイルがありません: {path}(config.example.toml をコピーして作ってください)", file=sys.stderr)
    except ValueError as e:
        print(f"設定ファイルの誤り: {e}", file=sys.stderr)
    return None


def main(argv: list[str] | None = None) -> int:
    setup_utf8_console()
    p = argparse.ArgumentParser(prog="note-semi-auto", description="note向け半自動記事パイプライン")
    sub = p.add_subparsers(dest="command", required=True)

    def with_config(name: str, help: str):
        sp = sub.add_parser(name, help=help)
        sp.add_argument("--config", default="config.toml", help="設定ファイル(既定: config.toml)")
        return sp

    with_config("collect", "フィードから記事を集める")
    sp = with_config("export", "APIなしで下書きの元ファイルを作る")
    sp.add_argument("--count", type=int, default=1, help="作る件数(1〜10、既定1)")
    with_config("draft", "Claude API で下書きを作る")
    with_config("run", "collect → draft")
    with_config("list", "状態の一覧")
    sp = with_config("published", "note で公開した記録を残す")
    sp.add_argument("draft", help="公開した下書きファイル")
    sp.add_argument("--url", required=True, help="note の記事 URL")
    sp = sub.add_parser("check", help="公開前チェック(【要追記】の残り、AI利用表記など)")
    sp.add_argument("paths", nargs="+", help="ファイルかフォルダ")
    sp = sub.add_parser("novel", help="小説の各話から note に貼る本文だけを抜き出す")
    sp.add_argument("target", help="小説のフォルダか、各話ファイル")
    sp.add_argument("--out", default="note貼り付け用", help="書き出し先フォルダ(既定: note貼り付け用)")
    args = p.parse_args(argv)

    if args.command == "check":
        return _check(args.paths)
    if args.command == "novel":
        return _novel(args.target, args.out)

    cfg = _load(args.config)
    if cfg is None:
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
    if args.command == "published":
        return _published(cfg, args.draft, args.url)
    rc = _collect(cfg)
    return _draft(cfg) or rc


if __name__ == "__main__":
    sys.exit(main())

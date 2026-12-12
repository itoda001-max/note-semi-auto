from datetime import datetime, timezone

import pytest

from note_semi_auto.cli import main
from note_semi_auto.export import BODY_MARKER, export_pending
from note_semi_auto.store import Item, ItemStore
from note_semi_auto.template import AI_DISCLOSURE

NOW = datetime(2026, 12, 12, 15, 0, tzinfo=timezone.utc)


def seed(cfg, n=3):
    items = [
        Item(url=f"https://e.com/{i}", title=f"News {i}", source="Feed A", published=f"2026-12-0{i}T00:00:00+00:00", summary="a -- b")
        for i in range(1, n + 1)
    ]
    ItemStore(cfg.store_path).save(items)


def test_export_newest_one(cfg):
    seed(cfg)
    results = export_pending(cfg, count=1, now=NOW)
    assert [r.item.title for r in results] == ["News 3"]
    md = results[0].path.read_text(encoding="utf-8")
    assert md.startswith("---\nstatus: needs_body")
    assert AI_DISCLOSURE in md and BODY_MARKER in md and "公開前チェック" in md
    assert "https://e.com/3" in md and "【要追記" in md
    # 指示の HTML コメントの中に "--" が残っていない(コメントが途中で閉じないように)
    comment = md.split("<!--\n下書きの書き方", 1)[1].split("-->", 1)[0]
    assert "--" not in comment

    statuses = {i.title: i.status for i in ItemStore(cfg.store_path).load()}
    assert statuses == {"News 1": "new", "News 2": "new", "News 3": "exported"}


def test_export_does_not_need_anthropic(cfg, monkeypatch):
    import builtins

    real_import = builtins.__import__

    def guard(name, *a, **k):
        if name == "anthropic":
            raise AssertionError("export で anthropic を読み込んだ")
        return real_import(name, *a, **k)

    seed(cfg, 1)
    monkeypatch.setattr(builtins, "__import__", guard)
    assert len(export_pending(cfg, count=1, now=NOW)) == 1


def test_export_count_limits(cfg):
    with pytest.raises(ValueError):
        export_pending(cfg, count=0)


def test_cli_export(cfg, tmp_path, capsys):
    seed(cfg, 2)
    rc = main(["export", "--config", str(tmp_path / "config.toml"), "--count", "2"])
    assert rc == 0
    assert "2件" in capsys.readouterr().out
    assert main(["export", "--config", str(tmp_path / "config.toml"), "--count", "11"]) == 2

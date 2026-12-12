from datetime import datetime, timezone
from types import SimpleNamespace

from note_semi_auto.draft import AI_DISCLOSURE, draft_pending, slugify
from note_semi_auto.store import Item, ItemStore

NOW = datetime(2026, 12, 12, 15, 0, tzinfo=timezone.utc)


class FakeClient:
    def __init__(self, stop_reason="end_turn", text="## 3行でわかる要点\n本文 【要追記: 試した結果】"):
        self.calls = []
        self.stop_reason = stop_reason
        self.text = text
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            stop_reason=self.stop_reason,
            content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=self.text)],
        )


def seed(cfg, n=3):
    items = [
        Item(url=f"https://e.com/{i}", title=f"News {i}", source="Feed A", published=f"2026-12-0{i}T00:00:00+00:00", summary="s")
        for i in range(1, n + 1)
    ]
    ItemStore(cfg.store_path).save(items)


def test_drafts_newest_first_up_to_limit(cfg):
    seed(cfg, 3)
    client = FakeClient()
    results, errors = draft_pending(cfg, client=client, now=NOW)
    assert errors == []
    assert [r.item.title for r in results] == ["News 3", "News 2"]  # 上限2件・新しい順
    md = results[0].path.read_text(encoding="utf-8")
    assert md.startswith("---\nstatus: draft")
    assert AI_DISCLOSURE in md
    assert "【要追記" in md and "公開前チェック" in md
    assert results[0].path.name == "20261212-news-3.md"

    call = client.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["fallbacks"] == "default"
    assert "https://e.com/3" in call["messages"][0]["content"]

    statuses = {i.title: i.status for i in ItemStore(cfg.store_path).load()}
    assert statuses == {"News 1": "new", "News 2": "drafted", "News 3": "drafted"}


def test_refusal_leaves_item_pending(cfg):
    seed(cfg, 1)
    results, errors = draft_pending(cfg, client=FakeClient(stop_reason="refusal"), now=NOW)
    assert results == [] and "断りました" in errors[0]
    assert ItemStore(cfg.store_path).load()[0].status == "new"


def test_nothing_pending_does_not_call_api(cfg):
    results, errors = draft_pending(cfg, client=None, now=NOW)
    assert results == [] and errors == []


def test_slugify_handles_japanese_and_symbols():
    assert slugify("Claude 5.5 発表!") == "claude-5-5-発表"
    assert slugify("!!!") == "draft"

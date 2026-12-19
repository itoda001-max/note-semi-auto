"""0.3.0 で足した機能のテスト: 文字化け対策 / 小説の抜き出し / 公開前チェック / キーワード絞り込み / 公開記録。"""

from datetime import datetime, timezone
from pathlib import Path

import pytest

from note_semi_auto.check import check_text
from note_semi_auto.cli import main
from note_semi_auto.collect import collect, matches_keywords
from note_semi_auto.config import load_config
from note_semi_auto.console import setup_utf8_console
from note_semi_auto.novel import parse_episode
from note_semi_auto.published import mark_published
from note_semi_auto.store import Item, ItemStore
from note_semi_auto.template import AI_DISCLOSURE, render_markdown

EPISODE = """<!--
公開メモ(noteには貼らない部分)
- noteのタイトル欄: 終着駅の落とし物係 第1話「片方だけの赤い手袋」
- ハッシュタグ: #小説 #連載小説
- 下の「---本文ここから---」から「---本文ここまで---」までを貼り付ける
-->

---本文ここから---

汐見駅は、汐見線の終着駅だ。

---本文ここまで---

この作品は、構成と下書きにAI(Claude)を使い、作者が加筆・修正しています。
"""


# --- 6 文字化け対策 ---
class FakeStream:
    def __init__(self):
        self.kw = None

    def reconfigure(self, **kw):
        self.kw = kw


def test_console_reconfigures_streams_to_utf8():
    s = FakeStream()
    setup_utf8_console([s, object()], platform="linux")  # reconfigure の無いものは飛ばす
    assert s.kw == {"encoding": "utf-8", "errors": "replace"}


# --- 7 小説の抜き出し ---
def test_novel_extracts_body_and_ai_note(tmp_path):
    src = tmp_path / "novel"
    src.mkdir()
    (src / "01_第1話_片方だけの赤い手袋.md").write_text(EPISODE, encoding="utf-8")
    (src / "02_第2話_年賀状.md").write_text(EPISODE.replace("第1話", "第2話"), encoding="utf-8")
    (src / "00_企画書.md").write_text("# 企画書", encoding="utf-8")
    out = tmp_path / "out"
    assert main(["novel", str(src), "--out", str(out)]) == 0
    assert sorted(p.name for p in out.iterdir()) == ["01_第1話_片方だけの赤い手袋.txt", "02_第2話_年賀状.txt"]
    txt = (out / "01_第1話_片方だけの赤い手袋.txt").read_text(encoding="utf-8")
    assert txt.startswith("汐見駅は") and "AI(Claude)" in txt
    assert "公開メモ" not in txt and "本文ここ" not in txt
    ep = parse_episode(src / "01_第1話_片方だけの赤い手袋.md")
    assert ep.title == "終着駅の落とし物係 第1話「片方だけの赤い手袋」" and ep.hashtags == "#小説 #連載小説"


def test_novel_rejects_file_without_markers(tmp_path):
    f = tmp_path / "03_第3話_x.md"
    f.write_text("本文だけ", encoding="utf-8")
    assert main(["novel", str(f), "--out", str(tmp_path / "o")]) == 1


# --- 8 公開前チェック ---
def test_check_finds_problems_in_unfinished_draft():
    item = Item(url="https://e.com/1", title="T", source="S", published="", summary="")
    md = render_markdown(item, "前置き【要追記: 試した結果】\n<!-- BODY: ここを本文に置き換える -->", "m", datetime(2026, 12, 19), status="needs_body")
    probs = check_text(md)
    assert any("【要追記】が 1 か所" in p for p in probs)
    assert any("BODY" in p for p in probs) and any("needs_body" in p for p in probs)


def test_check_passes_finished_draft_and_episode(tmp_path):
    item = Item(url="https://e.com/1", title="T", source="S", published="", summary="")
    md = render_markdown(item, "本文。自分で試した結果。", "m", datetime(2026, 12, 19))
    assert AI_DISCLOSURE in md and check_text(md) == []
    assert check_text(EPISODE) == []
    assert "AI利用表記が見つかりません" in check_text("本文だけ")
    f = tmp_path / "a.md"
    f.write_text("【要追記: x】", encoding="utf-8")
    assert main(["check", str(f)]) == 1


# --- 16 キーワード絞り込み ---
def test_keywords_include_and_exclude():
    it = Item(url="u", title="Claude の新機能", source="s", published="", summary="採用情報もあります")
    assert matches_keywords(it, (), ())
    assert matches_keywords(it, ("claude",), ())
    assert not matches_keywords(it, ("Gemini",), ())
    assert not matches_keywords(it, ("claude",), ("採用情報",))


def test_collect_applies_keyword_filter(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text(
        '[[feeds]]\nname = "A"\nurl = "https://example.com/a.xml"\n[collect]\ninclude_keywords = ["AI"]\nexclude_keywords = ["求人"]\n',
        encoding="utf-8",
    )
    cfg = load_config(p)

    class Parsed(dict):
        bozo = False
        entries = [
            {"link": "https://e.com/1", "title": "AI の使い方", "summary": ""},
            {"link": "https://e.com/2", "title": "天気", "summary": ""},
            {"link": "https://e.com/3", "title": "AI 求人", "summary": ""},
        ]

    added, errors = collect(cfg, parser=lambda url: Parsed())
    assert errors == [] and [i.url for i in added] == ["https://e.com/1"]


def test_keywords_must_be_list(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text('[[feeds]]\nname = "A"\nurl = "u"\n[collect]\ninclude_keywords = "AI"\n', encoding="utf-8")
    with pytest.raises(ValueError):
        load_config(p)


# --- 17 公開記録 ---
def test_published_records_url_and_old_lines_still_load(cfg, tmp_path):
    cfg.store_path.parent.mkdir(parents=True, exist_ok=True)
    # 0.2.0 までの形式(published_url なし)の行も読めること
    cfg.store_path.write_text(
        '{"url": "https://e.com/1", "title": "News", "source": "A", "published": "", "summary": "", "status": "drafted", "draft_path": "drafts/20261219-news.md"}\n',
        encoding="utf-8",
    )
    draft = tmp_path / "20261219-news.md"
    draft.write_text('---\nsource_url: "https://e.com/1"\n---\n', encoding="utf-8")
    with pytest.raises(ValueError):
        mark_published(cfg, draft, "https://example.com/x")
    it = mark_published(cfg, draft, "https://note.com/someone/n/abc", now=datetime(2026, 12, 19, tzinfo=timezone.utc))
    assert it.status == "published"
    saved = ItemStore(cfg.store_path).load()[0]
    assert saved.published_url == "https://note.com/someone/n/abc" and saved.published_at.startswith("2026-12-19")


def test_published_unknown_draft(cfg, tmp_path):
    ItemStore(cfg.store_path).save([])
    with pytest.raises(LookupError):
        mark_published(cfg, tmp_path / "nothing.md", "https://note.com/a/n/b")

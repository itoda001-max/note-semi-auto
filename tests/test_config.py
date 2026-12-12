import pytest

from note_semi_auto.config import load_config


def test_relative_paths_follow_config_dir(cfg, tmp_path):
    assert cfg.store_path == tmp_path / "data/items.jsonl"
    assert cfg.output_dir == tmp_path / "drafts"
    assert cfg.model == "claude-opus-5-5"


def test_no_feeds_is_error(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text("[draft]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="feeds"):
        load_config(p)


def test_bad_effort_is_error(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('[[feeds]]\nname="a"\nurl="u"\n[draft]\neffort="max"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="effort"):
        load_config(p)


def test_example_config_loads():
    from pathlib import Path

    cfg = load_config(Path(__file__).parent.parent / "config.example.toml")
    assert len(cfg.feeds) >= 1
